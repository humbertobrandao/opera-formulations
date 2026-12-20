"""Cuts on the selection x alone, derived from a maximum flow at a fixed
selection (study of 23/11/2026; validity proved in the external review
'OPERA_III_melhorias_resolucao_m50_m100', Sections 6.2 to 6.5).

At a fixed selection xbar with scores s_g = A_g xbar, the pair (p, n) is forced
exactly when s_p <= s_n, and these neighbourhoods are nested by score. A greedy
matching in score order (positives of a score made available before the
negatives of the same score) gives a maximum flow f with |f| = S - F(xbar),
supported on at most N+ + N- - 1 arcs.

For every arc, the columns whose literal is zero at xbar form a cover. With
c_j the flow on the arcs whose cover uses column j and b_j(x) = x_j if
xbar_j = 0 and 1 - x_j if xbar_j = 1:

    F(x) <= F(xbar) + sum_j c_j b_j(x)            for every x       (7)

and, when F(xbar) <= K, with Delta = K + 1 - F(xbar), every GO selection obeys

    sum_j min(c_j, Delta) b_j(x) >= Delta.                          (9)

Cut (9) removes xbar itself and has at most m coefficients.
"""

from __future__ import annotations

import numpy as np

from .evaluate import evaluate
from .instance import Profiles


def sorted_flow(prof: Profiles, x) -> tuple[int, np.ndarray, np.ndarray, np.ndarray]:
    """(F(x), arcs_p, arcs_n, arcs_f): a maximum flow over the pairs forced at x."""
    x = np.asarray(x, dtype=np.int64)
    s = prof.A @ x
    w = prof.w
    pos = np.flatnonzero(w > 0)
    neg = np.flatnonzero(w < 0)
    # joint order: by score, positives before negatives of the same score
    keys = np.concatenate([s[pos] * 2, s[neg] * 2 + 1])
    idx = np.concatenate([pos, neg])
    order = idx[np.argsort(keys, kind="mergesort")]
    cap = {}
    queue = []                      # positives available (in order), with remaining capacity
    head = 0
    ap, an, af = [], [], []
    for g in order:
        if w[g] > 0:
            queue.append(int(g))
            cap[int(g)] = int(w[g])
        else:
            dem = int(-w[g])
            while dem > 0 and head < len(queue):
                p = queue[head]
                q = min(cap[p], dem)
                ap.append(p)
                an.append(int(g))
                af.append(q)
                cap[p] -= q
                dem -= q
                if cap[p] == 0:
                    head += 1
    S = int(w[pos].sum())
    flow = int(sum(af))
    F = S - flow
    return F, np.array(ap, dtype=np.int64), np.array(an, dtype=np.int64), np.array(af, dtype=np.int64)


def aggregated_cut(prof: Profiles, x) -> tuple[int, np.ndarray]:
    """(F(x), c) of inequality (7), with the full zero-literal covers."""
    x = np.asarray(x, dtype=np.int64)
    F, ap, an, af = sorted_flow(prof, x)
    m = prof.m
    if ap.size == 0:
        return F, np.zeros(m, dtype=np.int64)
    d = prof.A[ap] - prof.A[an]                      # (arcs, m)
    zero = ((d > 0) & (x[None, :] == 0)) | ((d < 0) & (x[None, :] == 1))
    c = (af[:, None] * zero).sum(axis=0).astype(np.int64)
    return F, c


def decision_cut(prof: Profiles, x, K: int):
    """None when F(x) >= K + 1 (x is GO); otherwise (coef, Delta, F) of cut (9),
    with coef = min(c_j, Delta)."""
    F, c = aggregated_cut(prof, x)
    if F >= K + 1:
        return None
    delta = K + 1 - F
    return np.minimum(c, delta), int(delta), F


def b_vector(x_bar, x) -> np.ndarray:
    x_bar = np.asarray(x_bar)
    x = np.asarray(x)
    return np.where(x_bar == 0, x, 1 - x)


# ---------------------------------------------------------------------------
# P3A and MX with Gurobi
# ---------------------------------------------------------------------------

def solve_cut_master(session, prof: Profiles, K: int, witness, seed: int = 0, budget: float | None = None,
                     with_profiles: bool = True):
    """P3A (with_profiles=True): P3's variables and initial rows, with cut (9) as
    the only lazy constraint. MX (with_profiles=False): only x, with cut (9).
    Every integer candidate is checked by the exact evaluator: GO when
    F(xbar) >= K + 1, otherwise cut (9) removes it."""
    import time
    from .baselines import SolverResult, _check_go, _gurobi_params
    from .p3 import global_forced_pairs
    gp = session.gp
    GRB = gp.GRB
    method = "P3A" if with_profiles else "MX"
    res = SolverResult(method, "INCONCLUSIVO", seed=seed)
    t0 = time.perf_counter()
    m, N = prof.m, prof.N
    model = gp.Model(env=session.env)
    x = model.addMVar(m, vtype=GRB.BINARY, name="x")
    pairs0 = 0
    if with_profiles:
        z = model.addMVar(N, lb=0.0, ub=1.0, name="z")
        model.addConstr(prof.w.astype(float) @ z >= K + 1)
        gp_, gn_ = global_forced_pairs(prof)
        pairs0 = int(gp_.size)
        if gp_.size:
            import scipy.sparse as sp
            rows = np.arange(gp_.size)
            M = sp.csr_matrix((np.concatenate([np.ones(gp_.size), -np.ones(gp_.size)]),
                               (np.concatenate([rows, rows]), np.concatenate([gp_, gn_]))), shape=(gp_.size, N))
            model.addConstr(M @ z <= 0)
    model.setObjective(0.0)
    model.update()
    xv = x.tolist()
    stats = {"t": 0.0, "calls": 0, "cuts": 0, "seen": set(), "repeated": 0}

    def callback(mdl, where):
        if where != GRB.Callback.MIPSOL:
            return
        xs = np.rint(np.array(mdl.cbGetSolution(xv))).astype(np.int64)
        key = xs.tobytes()
        if key in stats["seen"]:
            stats["repeated"] += 1
        stats["seen"].add(key)
        t = time.perf_counter()
        out = decision_cut(prof, xs, K)
        stats["t"] += time.perf_counter() - t
        stats["calls"] += 1
        if out is None:
            return                                   # GO: accepted, checked after optimize
        coef, delta, _ = out
        expr = gp.LinExpr()
        const = 0.0
        for j in np.flatnonzero(coef):
            cj = float(coef[j])
            if xs[j] == 0:
                expr += cj * xv[j]
            else:
                expr -= cj * xv[j]
                const += cj
        mdl.cbLazy(expr + const >= float(delta))
        stats["cuts"] += 1

    res.t_preparo_s = time.perf_counter() - t0
    limit = None if budget is None else budget - res.t_preparo_s
    _gurobi_params(model, seed, limit, {"LazyConstraints": 1, "SolutionLimit": 1})
    if witness is not None:
        x.VarHintVal = np.asarray(witness.x, dtype=float)
        res.start_passed = "dica"
    if limit is not None and limit <= 0:
        res.failure = "limite_de_busca"
        return res
    t1 = time.perf_counter()
    model.optimize(callback)
    res.t_busca_s = time.perf_counter() - t1
    res.status = str(model.Status)
    res.nodes = float(model.NodeCount)
    res.extra.update({"t_separacao_s": stats["t"], "chamadas_separacao": stats["calls"],
                      "cortes_agregados": stats["cuts"], "selecoes_distintas": len(stats["seen"]),
                      "selecoes_repetidas": stats["repeated"], "pares_iniciais": pairs0})
    if model.Status == GRB.INFEASIBLE:
        res.verdict = "NO-GO"
        return res
    if model.SolCount > 0:
        return _check_go(prof, x.X, K, res)
    res.failure = "limite_de_busca" if model.Status == GRB.TIME_LIMIT else f"status_{model.Status}"
    return res


def solve_hamming_primal(session, prof: Profiles, K: int, witness, radius: int = 6, seed: int = 0,
                         budget: float | None = None):
    """Diagnostic primal search: the S1 maximization model restricted to the
    Hamming ball of the given radius around the witness, with the incumbent stop
    at K + 1. Finds GO or nothing; an empty ball proves nothing globally."""
    import time
    from .baselines import SolverResult, _check_go, _gurobi_model, _gurobi_params, _witness_z
    gp = session.gp
    GRB = gp.GRB
    res = SolverResult(f"PRIMAL-H{radius}", "INCONCLUSIVO", seed=seed)
    t0 = time.perf_counter()
    model, x, t, z = _gurobi_model(session, prof, None, indicators=True, maximize=True)
    xb = np.asarray(witness.x, dtype=float)
    model.addConstr(((1 - xb) @ x) + (xb.sum() - xb @ x) <= radius)
    model.update()
    res.t_preparo_s = time.perf_counter() - t0
    limit = None if budget is None else budget - res.t_preparo_s
    _gurobi_params(model, seed, limit, {"BestObjStop": K + 1, "MIPGap": 0.0, "MIPGapAbs": 0.0})
    x.Start = xb
    t.Start = np.array([float(witness.t)])
    z.Start = _witness_z(prof, witness).astype(float)
    res.start_passed = "inicial"
    t1 = time.perf_counter()
    model.optimize()
    res.t_busca_s = time.perf_counter() - t1
    res.status = str(model.Status)
    res.nodes = float(model.NodeCount)
    res.bound = float(model.ObjBound) if model.SolCount else None
    if model.SolCount and model.ObjVal >= K + 1 - 1e-6:
        return _check_go(prof, x.X, K, res)
    res.failure = "bola_sem_GO" if model.Status == GRB.OPTIMAL else "limite_de_busca"
    res.extra["melhor_na_bola"] = float(model.ObjVal) if model.SolCount else None
    return res
