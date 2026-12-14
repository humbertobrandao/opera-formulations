"""Mechanism sample (specification 011, Section 11.3; PO-D44).

Matrices: in each evaluation dataset, cell seed 0, rho = 20, m in {20, 26, 32},
P and R. Regions: ten per matrix, the root and three subcubes at each depth
ceil(0.2 m), ceil(0.5 m) and ceil(0.8 m), drawn with a recorded seed that
depends on the dataset and m only, so P and R get the same subcubes.

In each region, against the operational K of the query:
  - H_int and its time;
  - the pair bound on the restricted network (positives kept by the rule of
    Section 5.7, the network the timed method uses) and on the complete
    network (every positive; Theorems 3 and 4): forced pairs, time to build the
    pairs and the network, flow from zero stopped at the target tau ("fechou"
    and its time), and the flow taken to its maximum, whose value gives
    H_free - v_max (only then a value is attributed);
  - the cumulative cost of reaching the region along its path with the
    inherited flow (restricted network, as the search does) and the marginal
    cost of the last child;
  - H_LP of reference (cutting planes, Gurobi, 600 s) and whether the LP ended;
  - the maximum of the region by a sub-MIP (S1 maximizing, columns fixed, 60 s).
The sample is a diagnostic of how the bounds change with the fixings; it is not
a representative sample of the nodes the search visits.
"""

from __future__ import annotations

import hashlib
import math
import time

import numpy as np

from . import flow
from .bounds import h_int
from .dsub import restricted_positives
from .pairs import PairState

MS = (20, 26, 32)
RHO = 20
CELL_SEED = 0
DEPTHS = (0.2, 0.5, 0.8)
PER_DEPTH = 3
RESTRICT = 1.4
LP_LIMIT = 600.0
MIP_LIMIT = 60.0


def region_seed(base: str, m: int) -> int:
    return int(hashlib.sha256(f"mecanismo|{base}|{int(m)}".encode()).hexdigest()[:8], 16)


def regions(base: str, m: int) -> list[dict]:
    """The ten regions of a matrix: index, depth, path [(column, value), ...]."""
    rng = np.random.default_rng(region_seed(base, m))
    out = [{"regiao": 0, "profundidade": 0, "caminho": []}]
    for frac in DEPTHS:
        d = int(math.ceil(frac * m))
        for _ in range(PER_DEPTH):
            cols = rng.choice(m, size=d, replace=False)
            vals = rng.integers(0, 2, size=d)
            out.append({"regiao": len(out), "profundidade": d,
                        "caminho": [[int(j), int(v)] for j, v in zip(cols, vals)]})
    return out


def _network(prof, K: int, keep, path, tau: int) -> dict:
    t0 = time.perf_counter()
    st = PairState(prof, positives=keep)
    for j, v in path:
        st.fix(j, v)
    P, Q = st.Mmax.shape
    arcs = flow.Arcs(st.forced_keys(), P, Q)
    t_build = time.perf_counter() - t0
    out = {"positivos": int(st.pos_index.size), "pares_forcados": int(len(arcs)), "t_rede_s": t_build}
    g = np.zeros(len(arcs), dtype=np.int64)
    r = flow.augment_arcs(arcs, st.w_pos, st.c_neg, g, target=max(0, tau))
    out.update(fechou=bool(r.reached), t_fluxo_alvo_s=r.seconds)
    g = np.zeros(len(arcs), dtype=np.int64)
    r = flow.augment_arcs(arcs, st.w_pos, st.c_neg, g, target=None)
    out.update(v_max=int(r.value), H=int(prof.h_free) - int(r.value), t_fluxo_max_s=r.seconds)
    return out


def _inherited_path(prof, K: int, keep, path, tau: int) -> dict:
    """Cost of reaching the region as the search does: flow at the root, then
    each fixing inheriting the flow of its parent (restricted network)."""
    t0 = time.perf_counter()
    st = PairState(prof, positives=keep)
    P, Q = st.Mmax.shape
    arcs = flow.Arcs(st.forced_keys(), P, Q)
    g = np.zeros(len(arcs), dtype=np.int64)
    flow.augment_arcs(arcs, st.w_pos, st.c_neg, g, target=max(0, tau))
    last = time.perf_counter() - t0
    closed_at = None
    for k, (j, v) in enumerate(path):
        t1 = time.perf_counter()
        nz = np.flatnonzero(g)
        keys, vals = arcs.keys[nz], g[nz]
        st.fix(j, v)
        arcs = flow.Arcs(st.forced_keys(), P, Q)
        g = arcs.inherit(keys, vals)
        r = flow.augment_arcs(arcs, st.w_pos, st.c_neg, g, target=max(0, tau))
        last = time.perf_counter() - t1
        if r.reached and closed_at is None:
            closed_at = k + 1
    return {"t_caminho_herdado_s": time.perf_counter() - t0, "t_ultimo_filho_herdado_s": last,
            "fechou_no_caminho_na_profundidade": closed_at}


def _region_max(session, prof, path, limit: float) -> dict:
    from .baselines import _gurobi_model, _gurobi_params
    model, x, t, z = _gurobi_model(session, prof, None, indicators=True, maximize=True)
    for j, v in path:
        x[j].lb = v
        x[j].ub = v
    _gurobi_params(model, 0, limit, {})
    t0 = time.perf_counter()
    model.optimize()
    sec = time.perf_counter() - t0
    has = model.SolCount > 0
    return {"max_regiao_status": int(model.Status), "max_regiao_melhor": float(model.ObjVal) if has else None,
            "max_regiao_limite": float(model.ObjBound), "t_max_regiao_s": sec,
            "max_regiao_otimo": int(model.Status) == 2}


def measure(prof, K: int, path, session=None, lp_limit: float = LP_LIMIT, mip_limit: float = MIP_LIMIT) -> dict:
    tau = int(prof.h_free) - int(K)
    F1 = [j for j, v in path if v == 1]
    F0 = [j for j, v in path if v == 0]
    out = {"K": int(K), "tau": tau, "H_livre": int(prof.h_free)}
    t = time.perf_counter()
    out["H_int"] = int(h_int(prof, F1, F0))
    out["t_H_int_s"] = time.perf_counter() - t
    out["fechou_int"] = out["H_int"] <= K
    keep = restricted_positives(prof, K, RESTRICT) if tau > 0 else None
    out["rede_restrita"] = _network(prof, K, keep, path, tau)
    out["rede_completa"] = _network(prof, K, None, path, tau)
    out["caminho_herdado"] = _inherited_path(prof, K, keep, path, tau)
    if session is not None:
        from .p3 import lp3_reference
        lp = lp3_reference(prof, F1, F0, backend="gurobi", session=session, time_limit=lp_limit)
        val = lp.get("valor")
        out["LP"] = {"valor": val, "estado": lp["estado"], "terminou": lp["estado"] == "completa",
                     "rodadas": lp["rodadas"], "cortes": lp["cortes"], "t_total_s": lp["t_total_s"],
                     "fechou": val is not None and math.floor(val + 1e-6) <= K}
        out.update(_region_max(session, prof, path, mip_limit))
    return out
