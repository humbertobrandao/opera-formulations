"""Reproduction from the published data (pools, campaign records, certificates).

verify_campaign() checks every certificate of a campaign the way a reader
would: the instance is rebuilt from its pool and must have the recorded hash,
the certificate file must have the recorded hash, and the independent verifier
(opfverify, which imports nothing from opf) must answer VALIDO. Nothing is
trusted from the records except the paths and hashes they name.
"""

from __future__ import annotations

import hashlib
import os
import tempfile

import zstandard

from . import campaign as C
from .registry import read_jsonl


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def certified_records(camp: C.Campaign) -> list[dict]:
    """Records whose run wrote a certificate (NO-GO with a certificate)."""
    return [r for r in camp.collect() if r.get("hash_certificado") and r.get("run_id")]


def verify_campaign(camp_dir: str, every: int = 1, offset: int = 0, log=None) -> dict:
    """Check the certificates of a campaign; every=k checks records offset,
    offset+k, ... (k = 1: all). Returns counts and the list of failures."""
    from opfverify.check import verify
    camp = C.Campaign(camp_dir)
    queries = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    cache = C.InstanceCache(camp, queries)
    os.makedirs(os.path.join(camp.dir, "instances"), exist_ok=True)
    recs = certified_records(camp)[offset::every]
    out = {"campanha": os.path.basename(os.path.normpath(camp_dir)), "certificados": len(recs), "validos": 0,
           "falhas": []}
    for i, r in enumerate(recs):
        path = os.path.join(camp.dir, "certificates", r["run_id"] + ".jsonl.zst")
        fail = None
        if not os.path.exists(path):
            fail = "certificate file missing"
        else:
            try:
                _, inst = cache.get(r["query_id"])      # rebuilt from the pool, hashes checked
            except (OSError, RuntimeError, KeyError) as exc:
                inst, fail = None, f"instance not rebuilt: {exc}"
        if fail is None:
            with tempfile.TemporaryDirectory() as d:
                plain = os.path.join(d, "cert.jsonl")
                with open(path, "rb") as src, open(plain, "wb") as dst:
                    zstandard.ZstdDecompressor().copy_stream(src, dst)
                if _sha256(plain) != r["hash_certificado"]:
                    fail = "certificate hash differs from the record"
                else:
                    res = verify(inst, camp.info["consultas"], plain)
                    if res.get("status") != "VALIDO":
                        fail = f"verifier: {res}"
        if fail:
            out["falhas"].append({"job_id": r.get("job_id"), "run_id": r["run_id"], "query_id": r["query_id"],
                                  "motivo": fail})
        else:
            out["validos"] += 1
        if log and (i + 1) % 50 == 0:
            log(f"{i + 1}/{len(recs)} checked, {len(out['falhas'])} failure(s)")
    return out
