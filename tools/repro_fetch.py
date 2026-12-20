#!/usr/bin/env python3
"""Download, check and reassemble the reproduction data of a release.

From the repository root (the commit of the release tag):

    python3 tools/repro_fetch.py --tag data-v1                 # everything
    python3 tools/repro_fetch.py --tag data-v1 --only pools results
    python3 tools/repro_fetch.py --from DIR                    # parts already downloaded

Every part is checked against MANIFEST.json, then every archive as a whole,
and only then extracted into the repository (data/pools, results/...). Files
that already exist are not overwritten unless --overwrite is given. Downloaded
parts stay in data/.repro/<tag> and are reused. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import urllib.request

REPO = "humbertobrandao/opera-formulations"
NAMES = {"pools": "pools.tar", "results": "results.tar.gz", "certificates": "certificates.tar"}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


class Joined:
    """Read-only stream over the parts, in order."""

    def __init__(self, paths):
        self.paths, self.i, self.fh = list(paths), 0, None

    def read(self, n=-1):
        out = bytearray()
        while n < 0 or len(out) < n:
            if self.fh is None:
                if self.i >= len(self.paths):
                    break
                self.fh = open(self.paths[self.i], "rb")
                self.i += 1
            chunk = self.fh.read(-1 if n < 0 else n - len(out))
            if not chunk:
                self.fh.close()
                self.fh = None
                continue
            out += chunk
        return bytes(out)


def download(url: str, dest: str) -> None:
    tmp = dest + ".download"
    with urllib.request.urlopen(url) as r, open(tmp, "wb") as fh:
        shutil.copyfileobj(r, fh, 1 << 22)
    os.replace(tmp, dest)


def safe_members(tar: tarfile.TarFile, dest: str, overwrite: bool, kept: list):
    root = os.path.realpath(dest)
    for m in tar:
        target = os.path.realpath(os.path.join(dest, m.name))
        if not (target == root or target.startswith(root + os.sep)) or os.path.isabs(m.name):
            raise RuntimeError(f"unsafe path in archive: {m.name}")
        if not (m.isfile() or m.isdir()):
            raise RuntimeError(f"unexpected member type in archive: {m.name}")
        if m.isfile() and os.path.exists(target) and not overwrite:
            kept.append(m.name)
            continue
        m.mode = (m.mode | 0o644) & 0o755
        yield m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", help="release tag, e.g. data-v1")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--from", dest="src", help="directory that already holds MANIFEST.json and the parts")
    ap.add_argument("--only", nargs="*", choices=sorted(NAMES), default=None,
                    help="archives to fetch (default: every archive of the release)")
    ap.add_argument("--dest", default=".")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)
    say = lambda m: print(f"[repro-fetch] {m}", flush=True)
    if not args.tag and not args.src:
        say("FAIL give --tag or --from")
        return 1
    cache = args.src or os.path.join(args.dest, "data", ".repro", args.tag)
    os.makedirs(cache, exist_ok=True)
    base = f"https://github.com/{args.repo}/releases/download/{args.tag}/" if args.tag else None
    man_path = os.path.join(cache, "MANIFEST.json")
    if not os.path.exists(man_path):
        if base is None:
            say(f"FAIL {man_path} not found")
            return 1
        download(base + "MANIFEST.json", man_path)
    with open(man_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    say(f"release {manifest.get('tag')} of commit {manifest.get('commit')}")
    keys = args.only if args.only is not None else [k for k, n in NAMES.items() if n in manifest["arquivos"]]
    for key in keys:
        if NAMES[key] not in manifest["arquivos"]:
            say(f"FAIL the release has no {NAMES[key]}")
            return 1
        name = NAMES[key]
        info = manifest["arquivos"][name]
        paths = []
        for p in info["parts"]:
            path = os.path.join(cache, p["file"])
            if not (os.path.exists(path) and os.path.getsize(path) == p["bytes"] and sha256_file(path) == p["sha256"]):
                if base is None:
                    say(f"FAIL part {p['file']} missing or corrupt in {cache}")
                    return 1
                say(f"downloading {p['file']} ({p['bytes'] / 1e6:.0f} MB)")
                download(base + p["file"], path)
                if sha256_file(path) != p["sha256"]:
                    say(f"FAIL part {p['file']}: SHA-256 differs from the manifest")
                    return 1
            paths.append(path)
        h, stream = hashlib.sha256(), Joined(paths)
        for chunk in iter(lambda: stream.read(1 << 22), b""):
            h.update(chunk)
        if h.hexdigest() != info["sha256"]:
            say(f"FAIL {name}: SHA-256 of the reassembled archive differs from the manifest")
            return 1
        say(f"{name}: {len(paths)} part(s) checked, archive SHA-256 {info['sha256'][:16]} ok; extracting")
        with tarfile.open(fileobj=Joined(paths), mode="r|*") as tar:
            kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
            kept = []
            for m in safe_members(tar, args.dest, args.overwrite, kept):
                tar.extract(m, args.dest, **kw)
        if kept:
            say(f"{name}: {len(kept)} file(s) already present were kept (use --overwrite to replace them)")
    say("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
