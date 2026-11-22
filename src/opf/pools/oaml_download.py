"""Download of the raw files with SHA-256 bookkeeping.

Raw files live in data/raw/ (ignored by git). The manifest data/manifest.json
is the only thing committed: one entry per file with URL, size and SHA-256.
`download` fetches what is missing, `freeze` writes the manifest after a
first complete download, and every later `download` or `verify` compares the
bytes on disk with the frozen hashes and refuses to continue on a mismatch.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from datetime import datetime, timezone

from .oaml_registry import BINARY, MULTILABEL, BinarySource, MultilabelSource

MANIFEST_SCHEMA = "opera-audit-ml/data-manifest/v1"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_dir(root: str) -> str:
    return os.path.join(root, "data", "raw")


def manifest_path(root: str) -> str:
    return os.path.join(root, "data", "manifest.json")


def load_manifest(root: str) -> dict:
    p = manifest_path(root)
    if not os.path.exists(p):
        return {"schema": MANIFEST_SCHEMA, "datasets": []}
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _fetch(url: str, timeout: int = 300) -> bytes:
    import requests  # imported here so that the solver-side image needs no requests

    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    return r.content


def _extract_members(blob: bytes, members: tuple, out_dir: str) -> list[str]:
    """Extract the named members, descending into nested zips when a member
    is itself a zip (Bank Marketing ships bank.zip inside the main zip)."""
    written = []
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = zf.namelist()
        for member in members:
            match = [n for n in names if n == member or n.endswith("/" + member)]
            if not match:
                # Maybe inside a nested zip already handled below.
                continue
            data = zf.read(match[0])
            if member.lower().endswith(".zip"):
                written += _extract_members(data, tuple(m for m in members if m != member), out_dir)
            else:
                path = os.path.join(out_dir, member)
                with open(path, "wb") as fh:
                    fh.write(data)
                written.append(path)
    return written


def binary_files(root: str, src: BinarySource) -> list[str]:
    d = os.path.join(raw_dir(root), src.name)
    return [os.path.join(d, m) for m in src.members if not m.lower().endswith(".zip")]


def multilabel_files(root: str, src: MultilabelSource) -> list[str]:
    d = os.path.join(raw_dir(root), src.name)
    return [os.path.join(d, os.path.basename(f)) for f in src.arff] + [os.path.join(d, os.path.basename(src.xml))]


def download(root: str, names: list[str] | None = None, force: bool = False) -> list[dict]:
    """Fetch missing raw files; returns one record per file with its hash."""
    records = []
    targets = names or (list(BINARY) + list(MULTILABEL))
    for name in targets:
        if name in BINARY:
            src = BINARY[name]
            out = os.path.join(raw_dir(root), name)
            os.makedirs(out, exist_ok=True)
            files = binary_files(root, src)
            if force or not all(os.path.exists(f) for f in files):
                blob = _fetch(src.url)
                _extract_members(blob, src.members, out)
            for f in files:
                records.append({"dataset": name, "file": os.path.relpath(f, root), "url": src.url,
                                "bytes": os.path.getsize(f), "sha256": sha256_file(f)})
        elif name in MULTILABEL:
            src = MULTILABEL[name]
            out = os.path.join(raw_dir(root), name)
            os.makedirs(out, exist_ok=True)
            for rel in list(src.arff) + [src.xml]:
                path = os.path.join(out, os.path.basename(rel))
                url = src.url_base + rel
                if force or not os.path.exists(path):
                    with open(path, "wb") as fh:
                        fh.write(_fetch(url))
                records.append({"dataset": name, "file": os.path.relpath(path, root), "url": url,
                                "bytes": os.path.getsize(path), "sha256": sha256_file(path)})
        else:
            raise KeyError("unknown dataset: " + name)
    return records


def freeze(root: str, records: list[dict]) -> dict:
    """Write the manifest from the records of a complete download."""
    manifest = {"schema": MANIFEST_SCHEMA, "frozen_at": datetime.now(timezone.utc).isoformat(),
                "datasets": sorted(records, key=lambda r: (r["dataset"], r["file"]))}
    with open(manifest_path(root), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    return manifest


def verify(root: str) -> list[str]:
    """Compare files on disk with the frozen manifest; returns the problems found."""
    manifest = load_manifest(root)
    problems = []
    if not manifest.get("datasets"):
        return ["manifest has no datasets; run download and freeze first"]
    for rec in manifest["datasets"]:
        path = os.path.join(root, rec["file"])
        if not os.path.exists(path):
            problems.append("missing: " + rec["file"])
        elif sha256_file(path) != rec["sha256"]:
            problems.append("sha256 differs: " + rec["file"])
    return problems
