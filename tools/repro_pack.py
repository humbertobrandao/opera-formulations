#!/usr/bin/env python3
"""Pack the data needed to reproduce the article into release parts.

Run on the execution machine, from the repository root, after every campaign
of the article has finished (it refuses while a campaign container runs):

    nice -n 19 python3 tools/repro_pack.py --out repro --tag data-v1

Three archives, each split into parts below the size of a GitHub release asset:
  pools.tar          data/pools: the classifier pools (validation and test
                     predictions, labels, split); synthetic pools are generated
                     by code and are not stored
  results.tar.gz     for each campaign of the article: campaign.json, plan,
                     run records and collected records; the query registries and
                     the reports under results/avaliacao, results/apoio and
                     results/desenvolvimento
  certificates.tar   results/campaigns/*/certificates: the NO-GO certificates
                     (zstd), checked by `python -m opf verify-certificates`
Claims (scheduling locks) and instances (rebuilt from the pools, hash checked)
are not stored; their directories are kept empty.

MANIFEST.json lists every part and archive with its SHA-256, the commit and
the record counts per campaign. tools/repro_fetch.py downloads, checks and
reassembles the parts. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import tarfile

CAMPAIGNS = ("triagem-avaliacao", "avaliacao", "avaliacao-orfaos", "verdade-avaliacao", "desenvolvimento",
             "ablacoes", "certificados-raiz", "mecanismo", "triagem-apoio", "apoio", "apoio-orfaos",
             "pools-arvores", "pools-heterogeneo")
RESULT_DIRS = ("results/avaliacao", "results/apoio", "results/desenvolvimento")
EMPTY_SUBDIRS = ("claims", "instances")
GIB = 1024 ** 3


class PartWriter:
    """Write-only stream cut into numbered part files; hashes each part and the whole."""

    def __init__(self, out_dir: str, name: str, part_bytes: int):
        self.out_dir, self.name, self.part_bytes = out_dir, name, part_bytes
        self.whole, self.total, self.parts = hashlib.sha256(), 0, []
        self.fh = None
        self._next()

    def _next(self):
        self._close_part()
        fname = f"{self.name}.part{len(self.parts):03d}"
        self.fh = open(os.path.join(self.out_dir, fname), "xb")
        self.cur = {"file": fname, "sha": hashlib.sha256(), "bytes": 0}

    def _close_part(self):
        if self.fh is not None:
            self.fh.close()
            self.parts.append({"file": self.cur["file"], "sha256": self.cur["sha"].hexdigest(),
                               "bytes": self.cur["bytes"]})
            self.fh = None

    def write(self, data) -> int:
        data = memoryview(data)
        n = len(data)
        while len(data):
            room = self.part_bytes - self.cur["bytes"]
            if room == 0:
                self._next()
                continue
            chunk = data[:room]
            self.fh.write(chunk)
            self.cur["sha"].update(chunk)
            self.whole.update(chunk)
            self.cur["bytes"] += len(chunk)
            self.total += len(chunk)
            data = data[room:]
        return n

    def flush(self):
        pass

    def close(self) -> dict:
        self._close_part()
        return {"sha256": self.whole.hexdigest(), "bytes": self.total, "parts": self.parts}


def campaign_counts(d: str) -> dict:
    plan = 0
    with open(os.path.join(d, "plan.jsonl"), encoding="utf-8") as fh:
        plan = sum(1 for line in fh if line.strip())
    runs = len([f for f in os.listdir(os.path.join(d, "runs")) if f.endswith(".json")])
    cdir = os.path.join(d, "certificates")
    certs = len(os.listdir(cdir)) if os.path.isdir(cdir) else 0
    return {"jobs_planejados": plan, "registros": runs, "certificados": certs}


def add_tree(tar: tarfile.TarFile, top: str, skip_subdirs=()) -> int:
    n = 0
    tar.add(top, recursive=False)
    for root, dirs, files in os.walk(top):
        dirs.sort()
        rel = os.path.relpath(root, top)
        first = rel.split(os.sep)[0]
        if rel != "." and first in skip_subdirs:
            dirs[:] = []
            continue
        for d in dirs:
            tar.add(os.path.join(root, d), recursive=False)
        for f in sorted(files):
            tar.add(os.path.join(root, f), recursive=False)
            n += 1
    return n


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def containers_running() -> bool:
    try:
        out = subprocess.run(["docker", "ps", "-q", "--filter", "name=opf-"], capture_output=True, text=True)
        return bool(out.stdout.strip())
    except OSError:
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="repro")
    ap.add_argument("--tag", required=True, help="release tag the parts will be attached to, e.g. data-v1")
    ap.add_argument("--part-mb", type=int, default=1900, help="part size in MiB (GitHub assets: below 2 GiB)")
    ap.add_argument("--campaigns", nargs="*", default=list(CAMPAIGNS))
    ap.add_argument("--allow-incomplete", action="store_true", help="pack campaigns with jobs still missing")
    ap.add_argument("--force", action="store_true", help="pack while campaign containers run")
    ap.add_argument("--only", nargs="*", choices=["pools", "results", "certificates"],
                    default=["pools", "results", "certificates"],
                    help="archives to build (the article branch carries pools and results in git)")
    args = ap.parse_args(argv)
    say = lambda m: print(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} [repro-pack] {m}", flush=True)
    part = args.part_mb * 1024 ** 2
    if part >= 2 * GIB:
        say("FAIL parts must stay below 2 GiB")
        return 1
    if containers_running() and not args.force:
        say("FAIL a campaign container is running; pack after the campaigns end")
        return 1
    os.makedirs(args.out, exist_ok=True)
    if os.listdir(args.out):
        say(f"FAIL {args.out} is not empty")
        return 1
    manifest = {"tag": args.tag, "commit": git_commit(), "criado": datetime.datetime.now(datetime.timezone.utc)
                .isoformat(timespec="seconds"), "campanhas": {}, "ausentes": [], "arquivos": {}}
    camps = []
    for c in args.campaigns:
        d = os.path.join("results", "campaigns", c)
        if not os.path.isfile(os.path.join(d, "campaign.json")):
            manifest["ausentes"].append(d)
            if not args.allow_incomplete:
                say(f"FAIL campaign {d} not found")
                return 1
            say(f"missing campaign {d}")
            continue
        cnt = campaign_counts(d)
        manifest["campanhas"][c] = cnt
        if cnt["registros"] < cnt["jobs_planejados"] and not args.allow_incomplete:
            say(f"FAIL campaign {c}: {cnt['registros']} of {cnt['jobs_planejados']} jobs have a record")
            return 1
        camps.append(d)
    if not os.path.isdir("data/pools"):
        say("FAIL data/pools not found (run from the repository root)")
        return 1

    def archive(name: str, mode: str, fill) -> None:
        w = PartWriter(args.out, name, part)
        with tarfile.open(fileobj=w, mode=mode, format=tarfile.PAX_FORMAT) as tar:
            n = fill(tar)
        info = w.close()
        info["arquivos_no_tar"] = n
        manifest["arquivos"][name] = info
        say(f"{name}: {n} files, {info['bytes'] / 1e6:.1f} MB in {len(info['parts'])} part(s), "
            f"SHA-256 {info['sha256'][:16]}")

    def pools(tar):
        n = 0
        for top in sorted(os.listdir("data/pools")):
            if top == "sintetico":
                continue
            n += add_tree(tar, os.path.join("data/pools", top))
        return n

    def results(tar):
        n = 0
        for d in camps:
            n += add_tree(tar, d, skip_subdirs=EMPTY_SUBDIRS + ("certificates",))   # their entries stay, empty
        for d in RESULT_DIRS:
            if os.path.isdir(d):
                n += add_tree(tar, d)
            else:
                manifest["ausentes"].append(d)
        return n

    def certificates(tar):
        n = 0
        for d in camps:
            cd = os.path.join(d, "certificates")
            if os.path.isdir(cd):
                for f in sorted(os.listdir(cd)):
                    tar.add(os.path.join(cd, f), recursive=False)
                    n += 1
        return n

    if "pools" in args.only:
        archive("pools.tar", "w|", pools)
    if "results" in args.only:
        archive("results.tar.gz", "w|gz", results)
    if "certificates" in args.only:
        archive("certificates.tar", "w|", certificates)
    with open(os.path.join(args.out, "MANIFEST.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
    nparts = sum(len(a["parts"]) for a in manifest["arquivos"].values())
    say(f"done: {nparts} part(s) and MANIFEST.json in {args.out}; attach all of them to release {args.tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
