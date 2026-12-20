"""Gate of delivery 1b (specification Section 1.6, item 5b).

The heterogeneous pool retrained here for German and Taiwan, seed 0, must give
quantized P matrices identical to the archived ones for D in {10, 100, 1000}.
Recorded beside the verdict: the largest absolute difference of the
probabilities and the number of entries whose D*p lies within 1e-6 of an
integer (those that could change value).
"""

from __future__ import annotations

import os

import numpy as np

from ..artifacts import find_register, load_register
from ..instance import quantize

DS = (10, 100, 1000)


def compare(archive_root: str, pools: str, dataset: str, seed: int = 0) -> dict:
    arch = load_register(find_register(archive_root, dataset, seed))
    z = np.load(os.path.join(pools, "heterogeneo", dataset, f"seed{seed}", "register.npz"), allow_pickle=True)
    new_ids = [str(i) for i in z["model_ids"]]
    out = {"base": dataset, "semente": seed, "modelos_iguais": new_ids == list(arch.model_ids),
           "auditoria_igual": bool(np.array_equal(z["audit_index"], arch.audit_index))
           if arch.audit_index.size else None,
           "rotulos_iguais": bool(np.array_equal(z["y_audit"], arch.y))}
    pa = np.asarray(z["prob_audit"], dtype=np.float64)
    pb = np.asarray(arch.prob, dtype=np.float64)
    out["formas"] = [list(pa.shape), list(pb.shape)]
    if pa.shape != pb.shape or not out["modelos_iguais"]:
        out["aprovado"] = False
        return out
    out["maior_diferenca"] = float(np.abs(pa - pb).max())
    out["por_D"] = {}
    ok = out["rotulos_iguais"]
    for D in DS:
        qa, qb = quantize(pa, D), quantize(pb, D)
        frac = np.abs(D * pb - np.rint(D * pb))
        same = bool(np.array_equal(qa, qb))
        out["por_D"][str(D)] = {"identicas": same, "entradas_diferentes": int((qa != qb).sum()),
                                "entradas_na_fronteira": int((frac < 1e-6).sum())}
        ok = ok and same
    out["aprovado"] = bool(ok)
    return out
