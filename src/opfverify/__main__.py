"""Command line of the verifier.

    python -m opfverify check --instance FILE --queries FILE --certificate FILE
        prints one JSON line; exit code 0 for VALIDO, 1 otherwise
    python -m opfverify serve
        warm process: compiles and warms up on a fixed toy instance, prints
        {"ready": true}, then answers one JSON request per stdin line
        ({"instance": ..., "queries": ..., "certificate": ...}) with one JSON line
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

import numpy as np

from .check import verify


def _toy_files(directory: str) -> tuple[str, str, str]:
    """A fixed toy instance, registry and certificate, used only to warm up."""
    import hashlib
    # Profiles (0,2) weight -1, (1,1) weight +1, (2,0) weight -1, in canonical
    # order: U* = 0, so the query K = 0 is NO-GO. One branch on column 0 and a
    # pair leaf in each child prove it.
    A = np.array([[0, 2], [1, 1], [2, 0]], dtype="<i8")
    npos, nneg = np.array([0, 1, 0], dtype="<i8"), np.array([1, 0, 1], dtype="<i8")
    data = b"OPFINST1" + np.array([1, 2, 1, 1, 3, 0], dtype="<i8").tobytes() + A.tobytes() \
        + npos.tobytes() + nneg.tobytes()
    inst = os.path.join(directory, "toy.bin")
    with open(inst, "wb") as fh:
        fh.write(data)
    h = hashlib.sha256(data).hexdigest()
    q = os.path.join(directory, "toy-queries.jsonl")
    with open(q, "w") as fh:
        fh.write(json.dumps({"query_id": "toy", "hash_instancia": h, "K": 0}) + "\n")
    c = os.path.join(directory, "toy-cert.jsonl")
    with open(c, "w") as fh:
        fh.write(json.dumps({"versao": 3, "query_id": "toy", "hash_instancia": h, "m": 2, "K": 0}) + "\n")
        fh.write(json.dumps({"no": "ramo", "col": 0, "primeiro": 0}) + "\n")
        fh.write(json.dumps({"no": "folha", "tipo": "par", "fluxo": [[1, 0, 1]]}) + "\n")
        fh.write(json.dumps({"no": "folha", "tipo": "par", "fluxo": [[1, 2, 1]]}) + "\n")
    return inst, q, c


def serve() -> int:
    with tempfile.TemporaryDirectory() as d:
        warm = verify(*_toy_files(d))
    if warm["status"] != "VALIDO":
        print(json.dumps({"ready": False, "warm": warm}), flush=True)
        return 1
    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        print(json.dumps(verify(req["instance"], req["queries"], req["certificate"])), flush=True)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="opfverify")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check")
    p.add_argument("--instance", required=True)
    p.add_argument("--queries", required=True)
    p.add_argument("--certificate", required=True)
    sub.add_parser("serve")
    args = parser.parse_args(argv)
    if args.command == "serve":
        return serve()
    res = verify(args.instance, args.queries, args.certificate)
    print(json.dumps(res))
    return 0 if res["status"] == "VALIDO" else 1


if __name__ == "__main__":
    sys.exit(main())
