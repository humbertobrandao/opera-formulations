"""The pilot (specification Section 10): instances from the tree pools, the
calibration of the W2 budget and the screening of the 162 cells.

Grid of each development dataset (Section 9.2): representation B, P, R;
m in {20, 50, 100} (the first m trees of the pool, in training order);
rho in {1, 5, 20}; cell seeds 0, 1, 2. Query: reference h0, margin 1/100,
D = 1000, the expensive error of the dataset (FN for German and Taiwan).
"""

from __future__ import annotations

import hashlib
import json
import os
import statistics
import time
from fractions import Fraction

import numpy as np

from .instance import Payoffs, build_instance, target_from_margin
from .evaluate import reference_h0

DATASETS = ("german", "taiwan")
REPS = ("B", "P", "R")
MS = (20, 50, 100)
FRONTIER_MS = (22, 24, 26, 28, 30, 32)      # specification 010, Section 9.2: the dense grid adds these
GRID_MS = (20, 22, 24, 26, 28, 30, 32, 50, 100)
RHOS = (1, 5, 20)
SEEDS = (0, 1, 2)
D = 1000
MARGIN = Fraction(1, 100)
CALIBRATION_SECONDS = 60.0


def pool_path(pools: str, dataset: str, seed: int, kind: str = "arvores") -> str:
    return os.path.join(pools, kind, dataset, f"seed{seed}", "register.npz")


def load_pool(pools: str, dataset: str, seed: int, kind: str = "arvores") -> dict:
    if kind == "sintetico":                    # generated, never stored (specification 011, Section 11.4)
        from .synthetic import synthetic_pool
        return synthetic_pool(dataset, seed)
    path = pool_path(pools, dataset, seed, kind)
    raw = open(path, "rb").read()
    z = np.load(path, allow_pickle=True)
    return {"prob": np.asarray(z["prob_audit"], dtype=np.float64), "y": np.asarray(z["y_audit"], dtype=np.int64),
            "model_ids": [str(i) for i in z["model_ids"]], "sha256": hashlib.sha256(raw).hexdigest(), "path": path}


def cell_instance(pool: dict, rep: str, m: int, rho: int, expensive: str = "FN", d: int = D):
    """The instance of one cell: the first m columns of the pool, resolution d."""
    if pool["prob"].shape[1] < m:
        raise ValueError(f"the pool has {pool['prob'].shape[1]} models, fewer than m = {m}")
    pay = Payoffs.from_ratio(rho, expensive)
    return build_instance(pool["prob"][:, :m], pool["y"], rep, d, pay, pool["model_ids"][:m]), pay


def w2_budget(m: int, calibrated: dict[int, int]) -> int:
    """W2 budget of a grid value of m (specification 010, Section 3.4): the
    calibrated value, or the linear interpolation in m between the two
    calibrated neighbours, rounded to the nearest integer."""
    if m in calibrated:
        return int(calibrated[m])
    ks = sorted(calibrated)
    if m > ks[-1]:                      # specification 011, Section 3.4: no extrapolation
        return int(calibrated[ks[-1]])
    lo = max(k for k in ks if k < m)
    hi = min(k for k in ks if k > m)
    num = calibrated[lo] * (hi - m) + calibrated[hi] * (m - lo)
    return int((2 * num + (hi - lo)) // (2 * (hi - lo)))


def cells(datasets=DATASETS, ms=MS):
    for ds in datasets:
        for seed in SEEDS:
            for m in ms:
                for rep in REPS:
                    for rho in RHOS:
                        yield {"base": ds, "semente_celula": seed, "m": m, "representacao": rep, "rho": rho}


def expensive(base: str) -> str:
    """The expensive error of a dataset (declared before any run, PO-D36)."""
    from .pools.sources import expensive_side
    return expensive_side(base)


def label(c: dict) -> str:
    """Cell label; the support blocks append their variant after the expensive side."""
    side = c.get("erro_caro", "FN")
    out = f"{c['base']} s{c['semente_celula']} m={c['m']} {c['representacao']} D={c.get('D', D)} rho={c['rho']} {side}"
    if c.get("tipo_pool", "arvores") != "arvores":
        out += f" pool={c['tipo_pool']}"
    if c.get("margem") is not None:
        out += f" margem={c['margem']}"
    if c.get("referencia", "h0") != "h0":
        out += f" ref={c['referencia']}"
    if c.get("K_fixo") is not None:
        out += " K=U*"
    return out


def calibrate(pools: str, m: int, dataset: str = "taiwan", seconds: float = CALIBRATION_SECONDS, log=print) -> dict:
    """Evaluations of F in 60 s, per Taiwan instance of size m, run alone; the
    budget is the median. A search that ends at a local optimum before 60 s
    contributes its rate, scaled to 60 s."""
    from . import primal
    rows = []
    for seed in SEEDS:
        pool = load_pool(pools, dataset, seed)
        for rep in REPS:
            for rho in RHOS:
                inst, _ = cell_instance(pool, rep, m, rho)
                r = primal.run(inst.profiles, budget=None, seed=0, time_limit=seconds)
                per60 = r.evaluations if r.exhausted else int(round(r.evaluations / max(r.seconds, 1e-9) * seconds))
                rows.append({"semente_celula": seed, "representacao": rep, "rho": rho, "N": inst.profiles.N,
                             "avaliacoes": r.evaluations, "segundos": r.seconds, "parou_no_tempo": r.exhausted,
                             "avaliacoes_em_60s": per60})
                log(f"m={m} seed={seed} {rep} rho={rho}: N={inst.profiles.N} evaluations={r.evaluations} "
                    f"in {r.seconds:.1f} s (stopped by time: {r.exhausted}) -> {per60} per {seconds:.0f} s")
    budget = int(statistics.median(r["avaliacoes_em_60s"] for r in rows))
    return {"m": m, "base": dataset, "segundos_alvo": seconds, "orcamento_W2": budget, "instancias": rows}


def screen_cell(pools: str, c: dict, w2_budget: int, w2_seed: int = 0,
                memory_limit_bytes: int = 8 * 1024 ** 3) -> dict:
    """Screen one cell; returns the queries.jsonl record (opf.registry.query_record)."""
    from . import canonical
    from .registry import query_record
    from .screening import screen
    kind = c.get("tipo_pool", "arvores")
    d = int(c.get("D", D))
    margin = Fraction(c["margem"]) if c.get("margem") is not None else MARGIN
    ref = c.get("referencia", "h0")
    pool = load_pool(pools, c["base"], c["semente_celula"], kind)
    inst, pay = cell_instance(pool, c["representacao"], c["m"], c["rho"], c.get("erro_caro", "FN"), d)
    prof = inst.profiles
    if c.get("K_fixo") is not None:
        K = int(c["K_fixo"])                  # supplement (Section 11.7): K = U*, always NO-GO
    elif ref == "pool":                       # sensitivity: V_pool = F(1) on the audited representation
        from .evaluate import evaluate
        K = target_from_margin(evaluate(prof, np.ones(prof.m, dtype=np.int64)).value, prof.n_cases, pay, margin)
    else:
        K = target_from_margin(reference_h0(inst.P_profiles), prof.n_cases, pay, margin)
    s = screen(prof, K, w2_budget, w2_seed, memory_limit_bytes=memory_limit_bytes)
    meta = {"registro": f"pool:{kind}/{c['base']}/seed{c['semente_celula']}", "registro_sha256": pool["sha256"],
            "tipo_pool": kind, "base": c["base"], "papel_base": c.get("papel_base", "desenvolvimento"),
            "erro_caro": c.get("erro_caro", "FN"),
            "semente_celula": c["semente_celula"], "representacao": c["representacao"], "D": d, "m": c["m"],
            "a": pay.a, "b": pay.b, "rho": c["rho"], "referencia": "U*" if c.get("K_fixo") is not None else ref,
            "margem": str(margin)}
    if c.get("bloco"):
        meta["bloco_apoio"] = c["bloco"]
    rec = query_record(meta, s.as_dict(), canonical.instance_hash(prof), label(c))
    rec["N_mais"], rec["N_menos"] = int((prof.w > 0).sum()), int((prof.w < 0).sum())
    return rec
