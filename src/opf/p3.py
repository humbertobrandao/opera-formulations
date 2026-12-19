"""P3, P3+ and the reference LP3 (specification Sections 6, 8.4 and 8.6;
T3 and T4 approved, decision PO-D35).

P3 has the m binary columns x and one variable z_g in [0, 1] per profile. For a
pair (p, n) of a positive and a negative profile, with d = A_p - A_n, literals
l_j(x) = x_j when d_j > 0 and 1 - x_j when d_j < 0, a_j = |d_j| and
q+ = sum_j max(d_j, 0), every cover C, a set of columns with d_j != 0 and
sum_{j in C} a_j >= q+, gives the valid cut

    z_p - z_n <= sum_{j in C} l_j(x).

(If z_p = 1 and z_n = 0 under some threshold, then d.x >= 1; since
d.x = q+ - sum_j a_j (1 - l_j), some literal of C is 1.) The pair is forced on
a subcube Q (max_{x in Q} d.x <= 0) exactly when the columns whose literal is
fixed at zero form a cover (T4).

  P3      initial rows: the target sum_g w_g z_g >= K + 1 and z_p <= z_n for the
          globally forced pairs; covers are lazy constraints separated at every
          integer candidate. Exact: an accepted candidate x has no violated pair,
          so sum_g w_g z_g <= F(x).
  P3+     P3 plus covers as user cuts at fractional points: at the root always,
          then while the node count is at most 2^(delta+1) - 1 (Gurobi 14 does
          not report the depth of a node in callbacks; a tree of depth delta has
          at most that many nodes; delta = 10 by default). At most 2,000 pairs per
          round, those with the largest zbar_p - zbar_n; for each, the cover of
          least sum l_j(xbar): exact in B (the q+ smallest literals), exact by
          dynamic programming in P and R when q+ (divided by the gcd) <= 10^4,
          otherwise greedy by the ratio l_j / a_j. P3+ guarantees nothing about
          H_LP3.
  LP3     reference procedure for H_LP3(Q) (Section 8.6): cutting planes on the
          linear relaxation (maximize sum_g w_g z_g, no target row, columns fixed
          as in Q); every round examines every pair with zbar_p - zbar_n > 1e-6
          with exact separation (sorting in B, dynamic programming when
          q+ <= 10^6 after the gcd, a small integer program otherwise) and stops
          when a full round finds no cut violated by more than 1e-6. State
          'completa' only if every separator finished; otherwise 'parcial'.

The separation routines are compiled with Numba, cached and warmed up outside
the clock, like those of the D-sub; their time and number of calls are recorded
(t_separacao_s, chamadas_separacao).
"""

from __future__ import annotations

import math
import time

import numpy as np
from numba import njit

from .instance import Profiles, profiles_from_weights
from .pairs import PairState

TOL = 1e-6
P3PLUS_MAX_PAIRS = 2000
P3PLUS_DP_LIMIT = 10_000
P3PLUS_ROOT_SHARE = 0.10        # share of the budget for the root round of P3+ (PO-D47)
P3PLUS_ROOT_ROUNDS = 1000       # safety cap on the rounds of the root round
P3PLUS_DEPTH = 10
LP3_DP_LIMIT = 1_000_000


# ---------------------------------------------------------------------------
# compiled separation
# ---------------------------------------------------------------------------

@njit(cache=True)
def _reduce_cover(d, cols, qplus):
    """Drop the literals of least weight while the set stays a cover."""
    k = cols.size
    a = np.empty(k, dtype=np.int64)
    total = 0
    for i in range(k):
        a[i] = abs(d[cols[i]])
        total += a[i]
    order = np.argsort(a, kind="mergesort")
    keep = np.ones(k, dtype=np.bool_)
    for i in range(k):
        r = order[i]
        if total - a[r] >= qplus:
            total -= a[r]
            keep[r] = False
        else:
            break
    return cols[keep]


@njit(cache=True)
def _integer_separation(A, pos, neg, x, zbar, tol):
    """Violated covers at an integer candidate: for each positive profile p with
    zbar_p > tol, the negative n with score >= score_p and least zbar_n; if
    zbar_p - zbar_n > tol, the cover of the literals at zero, reduced.
    Returns (p, n, starts, cols) in CSR form."""
    N, m = A.shape
    s = np.zeros(N, dtype=np.int64)
    for g in range(N):
        acc = 0
        for j in range(m):
            if x[j]:
                acc += A[g, j]
        s[g] = acc
    nn = neg.size
    sn = np.empty(nn, dtype=np.int64)
    for i in range(nn):
        sn[i] = s[neg[i]]
    order = np.argsort(sn, kind="mergesort")
    sorted_s = sn[order]
    # suffix minimum of zbar over the negatives sorted by score
    suf_val = np.empty(nn + 1, dtype=np.float64)
    suf_arg = np.empty(nn + 1, dtype=np.int64)
    suf_val[nn] = np.inf
    suf_arg[nn] = -1
    for i in range(nn - 1, -1, -1):
        g = neg[order[i]]
        if zbar[g] < suf_val[i + 1]:
            suf_val[i] = zbar[g]
            suf_arg[i] = g
        else:
            suf_val[i] = suf_val[i + 1]
            suf_arg[i] = suf_arg[i + 1]
    cut_p = np.empty(pos.size, dtype=np.int64)
    cut_n = np.empty(pos.size, dtype=np.int64)
    starts = np.zeros(pos.size + 1, dtype=np.int64)
    cols_all = np.empty(pos.size * m, dtype=np.int64)
    k = 0
    for ip in range(pos.size):
        p = pos[ip]
        if zbar[p] <= tol:
            continue
        i = np.searchsorted(sorted_s, s[p])        # first negative with score >= s_p
        n = suf_arg[i]
        if n < 0 or zbar[p] - suf_val[i] <= tol:
            continue
        d = A[p] - A[n]
        qplus = 0
        cnt = 0
        tmp = np.empty(m, dtype=np.int64)
        for j in range(m):
            if d[j] > 0:
                qplus += d[j]
                if x[j] == 0:
                    tmp[cnt] = j
                    cnt += 1
            elif d[j] < 0 and x[j] == 1:
                tmp[cnt] = j
                cnt += 1
        cols = _reduce_cover(d, tmp[:cnt], qplus)
        cut_p[k] = p
        cut_n[k] = n
        starts[k + 1] = starts[k] + cols.size
        cols_all[starts[k]:starts[k + 1]] = cols
        k += 1
    return cut_p[:k], cut_n[:k], starts[:k + 1], cols_all[:starts[k]]


@njit(cache=True)
def _gcd(a, b):
    while b:
        a, b = b, a % b
    return a


@njit(cache=True)
def _min_cover(d, xbar, mode, dp_limit):
    """Cover of least sum of literals at the point xbar.
    mode 0: exact (sorting when every a_j is 1, dynamic programming when q+/gcd
    <= dp_limit); returns status 1 if neither applies (an integer program is
    needed). mode 1: as mode 0 but greedy by l_j / a_j instead of status 1.
    Returns (cols, value, status)."""
    m = d.size
    idx = np.empty(m, dtype=np.int64)
    lit = np.empty(m, dtype=np.float64)
    a = np.empty(m, dtype=np.int64)
    k = 0
    qplus = 0
    g = 0
    unit = True
    for j in range(m):
        if d[j] != 0:
            idx[k] = j
            a[k] = abs(d[j])
            lit[k] = xbar[j] if d[j] > 0 else 1.0 - xbar[j]
            if a[k] != 1:
                unit = False
            g = _gcd(g, a[k])
            k += 1
            if d[j] > 0:
                qplus += d[j]
    idx, lit, a = idx[:k], lit[:k], a[:k]
    if qplus == 0:
        return np.empty(0, dtype=np.int64), 0.0, 0
    if unit:
        order = np.argsort(lit, kind="mergesort")
        sel = np.sort(idx[order[:qplus]])
        v = 0.0
        for i in range(qplus):
            v += lit[order[i]]
        return sel, v, 0
    cap = qplus // g
    if cap <= dp_limit and k * (cap + 1) <= 200_000_000:
        # 0/1 covering knapsack: dp[c] = least sum of literals reaching weight c
        # (weights clamped at cap); take[i, c] marks an improvement by item i and
        # pred_cap[i] the origin of the last improvement of dp[cap] by item i.
        w = a // g
        INF = 1e300
        dp = np.full(cap + 1, INF)
        dp[0] = 0.0
        take = np.zeros((k, cap + 1), dtype=np.bool_)
        pred_cap = np.full(k, -1, dtype=np.int64)
        for i in range(k):
            for c in range(cap, -1, -1):
                if dp[c] < INF:
                    nc = c + w[i]
                    if nc > cap:
                        nc = cap
                    v = dp[c] + lit[i]
                    if v < dp[nc] - 1e-15:
                        dp[nc] = v
                        take[i, nc] = True
                        if nc == cap:
                            pred_cap[i] = c
        chosen = np.zeros(k, dtype=np.bool_)
        c = cap
        for i in range(k - 1, -1, -1):
            if take[i, c]:
                chosen[i] = True
                c = pred_cap[i] if c == cap else c - w[i]
        return np.sort(idx[chosen]), dp[cap], 0
    if mode == 0:
        return np.empty(0, dtype=np.int64), 0.0, 1
    # greedy by ratio l_j / a_j
    ratio = lit / a
    order = np.argsort(ratio, kind="mergesort")
    tot = 0
    v = 0.0
    cnt = 0
    for i in range(k):
        if tot >= qplus:
            break
        tot += a[order[i]]
        v += lit[order[i]]
        cnt += 1
    return np.sort(idx[order[:cnt]]), v, 0


@njit(cache=True)
def _candidate_pairs(pos, neg, zbar, max_pairs, tol):
    """Pairs with zbar_p - zbar_n > tol; at most max_pairs, the largest first
    (they lie among the max_pairs positives of largest zbar and the max_pairs
    negatives of least zbar)."""
    zp = np.empty(pos.size)
    for i in range(pos.size):
        zp[i] = zbar[pos[i]]
    zn = np.empty(neg.size)
    for i in range(neg.size):
        zn[i] = zbar[neg[i]]
    op = np.argsort(-zp, kind="mergesort")[:max_pairs] if max_pairs > 0 else np.argsort(-zp, kind="mergesort")
    on = np.argsort(zn, kind="mergesort")[:max_pairs] if max_pairs > 0 else np.argsort(zn, kind="mergesort")
    cnt = 0
    for a in range(op.size):
        for b in range(on.size):
            if zp[op[a]] - zn[on[b]] > tol:
                cnt += 1
    P = np.empty(cnt, dtype=np.int64)
    Nn = np.empty(cnt, dtype=np.int64)
    D = np.empty(cnt)
    k = 0
    for a in range(op.size):
        for b in range(on.size):
            diff = zp[op[a]] - zn[on[b]]
            if diff > tol:
                P[k] = pos[op[a]]
                Nn[k] = neg[on[b]]
                D[k] = diff
                k += 1
    if max_pairs > 0 and cnt > max_pairs:
        keep = np.argsort(-D, kind="mergesort")[:max_pairs]
        return P[keep], Nn[keep], D[keep]
    return P, Nn, D


@njit(cache=True)
def _fractional_separation(A, P, Nn, D, xbar, mode, dp_limit, tol):
    """Violated covers for the candidate pairs at the fractional point xbar.
    Returns (p, n, starts, cols, need_ip) where need_ip lists the pairs whose
    exact separation needs an integer program (mode 0 only)."""
    m = A.shape[1]
    k = P.size
    cut_p = np.empty(k, dtype=np.int64)
    cut_n = np.empty(k, dtype=np.int64)
    starts = np.zeros(k + 1, dtype=np.int64)
    cols_all = np.empty(k * m, dtype=np.int64)
    need = np.empty(k, dtype=np.int64)
    c = 0
    nneed = 0
    for i in range(k):
        d = A[P[i]] - A[Nn[i]]
        cols, val, status = _min_cover(d, xbar, mode, dp_limit)
        if status == 1:
            need[nneed] = i
            nneed += 1
            continue
        if D[i] - val > tol:
            cut_p[c] = P[i]
            cut_n[c] = Nn[i]
            starts[c + 1] = starts[c] + cols.size
            cols_all[starts[c]:starts[c + 1]] = cols
            c += 1
    return cut_p[:c], cut_n[:c], starts[:c + 1], cols_all[:starts[c]], need[:nneed]


SEPARATION_CHUNK = 4096


def _fractional_separation_until(A, P, Nn, D, xbar, mode, dp_limit, tol, deadline):
    """_fractional_separation over the pairs in chunks of SEPARATION_CHUNK, with
    the deadline (a time.perf_counter() value, or None) checked between chunks.
    Each pair is separated on its own, so the result is identical to one call
    when the deadline is not reached. Returns the five arrays and whether the
    deadline stopped the separation."""
    k = P.size
    if deadline is None or k <= SEPARATION_CHUNK:
        if deadline is not None and time.perf_counter() > deadline:
            e = np.zeros(0, dtype=np.int64)
            return e, e, np.zeros(1, dtype=np.int64), e, e, True
        return (*_fractional_separation(A, P, Nn, D, xbar, mode, dp_limit, tol), False)
    cps, cns, sts, colss, needs = [], [], [], [], []
    offset_cols = 0
    stopped = False
    for lo in range(0, k, SEPARATION_CHUNK):
        if time.perf_counter() > deadline:
            stopped = True
            break
        hi = min(k, lo + SEPARATION_CHUNK)
        cp, cn, st, cols, need = _fractional_separation(A, np.ascontiguousarray(P[lo:hi]),
                                                        np.ascontiguousarray(Nn[lo:hi]),
                                                        np.ascontiguousarray(D[lo:hi]), xbar, mode, dp_limit, tol)
        cps.append(cp)
        cns.append(cn)
        sts.append(st[1:] + offset_cols)
        colss.append(cols)
        needs.append(need + lo)
        offset_cols += int(cols.size)
    cat = lambda xs: np.concatenate(xs) if xs else np.zeros(0, dtype=np.int64)
    starts = np.concatenate([np.zeros(1, dtype=np.int64)] + sts) if sts else np.zeros(1, dtype=np.int64)
    return cat(cps), cat(cns), starts, cat(colss), cat(needs), stopped


def warm_up() -> float:
    """Compile and load every separation routine on a fixed toy instance."""
    t = time.perf_counter()
    prof = profiles_from_weights(np.array([[1, 0, 0], [0, 1, 1], [0, 1, 0], [0, 0, 1], [1, 1, 1]]),
                                 np.array([1, 1, -1, -1, -1]))
    A = np.ascontiguousarray(prof.A, dtype=np.int64)
    pos, neg = prof.positive.astype(np.int64), prof.negative.astype(np.int64)
    _integer_separation(A, pos, neg, np.array([1, 0, 0], dtype=np.int64), np.full(prof.N, 0.5), TOL)
    P, Nn, D = _candidate_pairs(pos, neg, np.linspace(0, 1, prof.N), 10, TOL)
    for mode in (0, 1):
        _fractional_separation(A, P, Nn, D, np.array([1.0, 0.5, 0.5]), mode, 100, TOL)
    _min_cover(np.array([3, -2, 1], dtype=np.int64), np.array([0.2, 0.7, 0.1]), 0, 100)
    _min_cover(np.array([3, -2, 1], dtype=np.int64), np.array([0.2, 0.7, 0.1]), 1, 0)
    return time.perf_counter() - t


def cover_value(d: np.ndarray, cols, x) -> float:
    """Right-hand side sum_{j in C} l_j(x) of a cover cut."""
    return float(sum(x[j] if d[j] > 0 else 1.0 - x[j] for j in cols))


def min_cover_ip(d: np.ndarray, xbar: np.ndarray, time_limit: float = 60.0):
    """Exact separation by a small integer program (scipy/HiGHS), for pairs whose
    q+ is too large for the dynamic program. Returns (cols, value, finished)."""
    from scipy.optimize import Bounds, LinearConstraint, milp
    J = np.flatnonzero(d)
    if J.size == 0 or int(np.maximum(d, 0).sum()) == 0:
        return [], 0.0, True
    a = np.abs(d[J]).astype(float)
    lit = np.where(d[J] > 0, xbar[J], 1.0 - xbar[J])
    qplus = float(np.maximum(d, 0).sum())
    res = milp(lit, constraints=[LinearConstraint(a[None, :], qplus, np.inf)], integrality=np.ones(J.size),
               bounds=Bounds(0, 1), options={"time_limit": time_limit, "disp": False})
    if res.status != 0 or res.x is None:
        return [], 0.0, False
    sel = J[np.rint(res.x) > 0.5]
    return [int(j) for j in sel], cover_value(d, sel, xbar), True


def global_forced_pairs(prof: Profiles) -> tuple[np.ndarray, np.ndarray]:
    """Profile indices (p, n) of the pairs with A_p <= A_n in every column."""
    st = PairState(prof)
    keys = st.forced_keys()
    nn = st.neg_index.size
    return st.pos_index[keys // nn], st.neg_index[keys % nn]


# ---------------------------------------------------------------------------
# P3 and P3+ with Gurobi
# ---------------------------------------------------------------------------

def solve_p3(session, prof: Profiles, K: int, witness, seed: int = 0, budget: float | None = None,
             plus: bool = False, depth: int = P3PLUS_DEPTH):
    """P3 (plus=False) or P3+ (plus=True) in decision mode; returns a SolverResult."""
    from .baselines import SolverResult, _check_go, _gurobi_params
    gp = session.gp
    GRB = gp.GRB
    method = "P3+" if plus else "P3"
    res = SolverResult(method, "INCONCLUSIVO", seed=seed)
    t0 = time.perf_counter()
    A = np.ascontiguousarray(prof.A, dtype=np.int64)
    pos, neg = prof.positive.astype(np.int64), prof.negative.astype(np.int64)
    m, N = prof.m, prof.N
    model = gp.Model(env=session.env)
    x = model.addMVar(m, vtype=GRB.BINARY, name="x")
    z = model.addMVar(N, lb=0.0, ub=1.0, name="z")
    model.addConstr(prof.w.astype(float) @ z >= K + 1)
    gp_, gn_ = global_forced_pairs(prof)
    if gp_.size:
        import scipy.sparse as sp
        rows = np.arange(gp_.size)
        M = sp.csr_matrix((np.concatenate([np.ones(gp_.size), -np.ones(gp_.size)]),
                           (np.concatenate([rows, rows]), np.concatenate([gp_, gn_]))), shape=(gp_.size, N))
        model.addConstr(M @ z <= 0)
    model.setObjective(0.0)
    model.update()
    xv, zv = x.tolist(), z.tolist()
    stats = {"t": 0.0, "calls": 0, "lazy": 0, "user": 0, "rounds_frac": 0, "root_rounds": 0, "root_cuts": 0,
             "root_s": 0.0, "root_stop": None}
    node_limit = 2 ** (depth + 1) - 1

    def add_cuts(cb_add, cp, cn, starts, cols, xs_=None, zs_=None):
        xs_, zs_ = (xv if xs_ is None else xs_), (zv if zs_ is None else zs_)
        for k in range(cp.size):
            p, n = int(cp[k]), int(cn[k])
            d = A[p] - A[n]
            expr = zs_[p] - zs_[n]
            const = 0.0
            for j in cols[starts[k]:starts[k + 1]]:
                j = int(j)
                if d[j] > 0:
                    expr -= xs_[j]
                else:
                    expr += xs_[j]
                    const += 1.0
            cb_add(expr <= const)
        return cp.size

    def root_round(deadline):
        """P3+ separates at the root always (Section 8.4; PO-D47): the linear
        relaxation of the current model is solved and the fractional separation
        of P3+ (same pairs, same limits) is applied until it finds no violated
        cover, the share of the budget runs out or the relaxation is no longer
        optimal. The covers found become constraints of the model. Runs inside
        the clock; the solver gets only the time left."""
        t = time.perf_counter()
        model.update()
        rel = model.relax()
        rel.Params.OutputFlag = 0
        rel.Params.LogFile = ""
        rel.Params.Threads = 1
        rv = rel.getVars()
        xr_v, zr_v = rv[:m], rv[m:m + N]
        stop = "sem_cortes"
        while stats["root_rounds"] < P3PLUS_ROOT_ROUNDS:
            left = None if deadline is None else deadline - time.perf_counter()
            if left is not None and left <= 0:
                stop = "orcamento_da_raiz"
                break
            if left is not None:
                rel.Params.TimeLimit = left
            rel.optimize()
            stats["root_rounds"] += 1                   # one solve of the relaxation = one round
            if rel.Status != GRB.OPTIMAL:
                stop = {GRB.INFEASIBLE: "relaxacao_inviavel", GRB.TIME_LIMIT: "orcamento_da_raiz"}.get(
                    int(rel.Status), f"status_{int(rel.Status)}")
                break
            xr = np.array(rel.getAttr("X", xr_v), dtype=np.float64)
            zr = np.array(rel.getAttr("X", zr_v), dtype=np.float64)
            ts = time.perf_counter()
            P, Nn, D = _candidate_pairs(pos, neg, zr, P3PLUS_MAX_PAIRS, TOL)
            cp, cn, st, cols, _ = _fractional_separation(A, P, Nn, D, xr, 1, P3PLUS_DP_LIMIT, TOL)
            stats["t"] += time.perf_counter() - ts
            if cp.size == 0:
                stop = "sem_cortes"
                break
            add_cuts(rel.addConstr, cp, cn, st, cols, xr_v, zr_v)
            stats["root_cuts"] += add_cuts(model.addConstr, cp, cn, st, cols)
        else:
            stop = "teto_de_rodadas"
        rel.dispose()
        model.update()
        stats["root_s"] = time.perf_counter() - t
        stats["root_stop"] = stop

    def callback(mdl, where):
        if where == GRB.Callback.MIPSOL:
            xs = np.rint(np.array(mdl.cbGetSolution(xv))).astype(np.int64)
            zs = np.array(mdl.cbGetSolution(zv), dtype=np.float64)
            t = time.perf_counter()
            cp, cn, st, cols = _integer_separation(A, pos, neg, xs, zs, TOL)
            stats["t"] += time.perf_counter() - t
            stats["calls"] += 1
            stats["lazy"] += add_cuts(mdl.cbLazy, cp, cn, st, cols)
        elif plus and where == GRB.Callback.MIPNODE:
            if mdl.cbGet(GRB.Callback.MIPNODE_STATUS) != GRB.OPTIMAL:
                return
            if mdl.cbGet(GRB.Callback.MIPNODE_NODCNT) > node_limit:
                return
            xr = np.array(mdl.cbGetNodeRel(xv), dtype=np.float64)
            zr = np.array(mdl.cbGetNodeRel(zv), dtype=np.float64)
            t = time.perf_counter()
            P, Nn, D = _candidate_pairs(pos, neg, zr, P3PLUS_MAX_PAIRS, TOL)
            cp, cn, st, cols, _ = _fractional_separation(A, P, Nn, D, xr, 1, P3PLUS_DP_LIMIT, TOL)
            stats["t"] += time.perf_counter() - t
            stats["calls"] += 1
            stats["rounds_frac"] += 1
            stats["user"] += add_cuts(mdl.cbCut, cp, cn, st, cols)

    extra = {"LazyConstraints": 1, "SolutionLimit": 1}
    if plus:
        extra["PreCrush"] = 1
    res.t_preparo_s = time.perf_counter() - t0
    limit = None if budget is None else budget - res.t_preparo_s
    _gurobi_params(model, seed, limit, extra)
    if witness is not None:
        x.VarHintVal = np.asarray(witness.x, dtype=float)
        res.start_passed = "dica"
    if limit is not None and limit <= 0:
        res.failure = "limite_de_busca"
        return res
    t1 = time.perf_counter()
    if plus:
        share = None if limit is None else P3PLUS_ROOT_SHARE * limit
        root_round(None if share is None else t1 + share)
        if limit is not None:
            model.Params.TimeLimit = max(0.0, limit - (time.perf_counter() - t1))
    model.optimize(callback)
    res.t_busca_s = time.perf_counter() - t1
    res.status = str(model.Status)
    res.nodes = float(model.NodeCount)
    from .baselines import diagnostics
    res.extra["diagnostico"] = diagnostics(model, {"pares_iniciais": int(gp_.size),
                                                   "motivo_parada": {2: "OPTIMAL", 3: "INFEASIBLE", 9: "TIME_LIMIT",
                                                                     10: "SOLUTION_LIMIT"}.get(int(model.Status),
                                                                                               str(model.Status))})
    res.extra.update({"t_separacao_s": stats["t"], "chamadas_separacao": stats["calls"],
                      "cortes_preguicosos": stats["lazy"], "cortes_usuario": stats["user"],
                      "rodadas_fracionarias": stats["rounds_frac"], "rodadas_raiz": stats["root_rounds"],
                      "cortes_raiz": stats["root_cuts"], "t_raiz_p3plus_s": stats["root_s"],
                      "parada_raiz": stats["root_stop"], "pares_iniciais": int(gp_.size),
                      "limite_nos_P3plus": node_limit if plus else None})
    if model.Status == GRB.INFEASIBLE:
        res.verdict = "NO-GO"
        return res
    if model.SolCount > 0:
        return _check_go(prof, x.X, K, res)
    res.failure = "limite_de_busca" if model.Status == GRB.TIME_LIMIT else f"status_{model.Status}"
    return res


# ---------------------------------------------------------------------------
# reference LP3
# ---------------------------------------------------------------------------

class _HighsLP:
    def __init__(self, c, lb, ub, time_limit):
        import highspy
        self.h = highspy.Highs()
        self.h.setOptionValue("output_flag", False)
        self.h.setOptionValue("threads", 1)
        self.h.setOptionValue("primal_feasibility_tolerance", 1e-9)
        self.h.setOptionValue("dual_feasibility_tolerance", 1e-9)
        self.deadline = None if time_limit is None else time.perf_counter() + time_limit
        n = c.size
        self.h.addCols(n, -c, lb, ub, 0, np.array([], dtype=np.int32), np.array([], dtype=np.int32),
                       np.array([], dtype=float))
        self.n = n

    def add_rows(self, starts, idx, vals, upper):
        k = upper.size
        if k == 0:
            return
        self.h.addRows(k, np.full(k, -np.inf), upper, idx.size, starts[:-1].astype(np.int32),
                       idx.astype(np.int32), vals.astype(float))

    def solve(self):
        import highspy
        if self.deadline is not None:
            self.h.setOptionValue("time_limit", max(0.01, self.deadline - time.perf_counter()))
        self.h.run()
        ok = self.h.getModelStatus() == highspy.HighsModelStatus.kOptimal
        sol = np.array(self.h.getSolution().col_value)
        return ok, -self.h.getInfo().objective_function_value, sol


class _GurobiLP:
    def __init__(self, session, c, lb, ub, time_limit):
        gp = session.gp
        self.gp = gp
        self.model = gp.Model(env=session.env)
        self.v = self.model.addMVar(c.size, lb=lb, ub=ub)
        self.model.setObjective(c @ self.v, gp.GRB.MAXIMIZE)
        self.model.Params.Threads = 1
        self.model.Params.FeasibilityTol = 1e-9
        self.model.Params.OptimalityTol = 1e-9
        self.deadline = None if time_limit is None else time.perf_counter() + time_limit

    def add_rows(self, starts, idx, vals, upper):
        import scipy.sparse as sp
        k = upper.size
        if k == 0:
            return
        M = sp.csr_matrix((vals, idx, starts), shape=(k, self.v.shape[0]))
        self.model.addConstr(M @ self.v <= upper)

    def solve(self):
        if self.deadline is not None:
            self.model.Params.TimeLimit = max(0.01, self.deadline - time.perf_counter())
        self.model.optimize()
        ok = self.model.Status == self.gp.GRB.OPTIMAL
        return ok, (self.model.ObjVal if ok else float("nan")), (self.v.X if ok else None)


def _cut_rows(A, m, cp, cn, starts, cols):
    """CSR rows over the variables [x (m), z (N)] of the cuts z_p - z_n - sum l_j <= 0."""
    st, idx, vals, ub = [0], [], [], []
    for k in range(cp.size):
        p, n = int(cp[k]), int(cn[k])
        d = A[p] - A[n]
        const = 0.0
        idx += [m + p, m + n]
        vals += [1.0, -1.0]
        for j in cols[starts[k]:starts[k + 1]]:
            j = int(j)
            idx.append(j)
            if d[j] > 0:
                vals.append(-1.0)
            else:
                vals.append(1.0)
                const += 1.0
        st.append(len(idx))
        ub.append(const)
    return np.array(st, dtype=np.int64), np.array(idx, dtype=np.int64), np.array(vals), np.array(ub)


def lp3_reference(prof: Profiles, F1=(), F0=(), backend: str = "highs", session=None,
                  time_limit: float | None = 600.0, ip_time_limit: float = 60.0,
                  max_pairs: int = 0, mode: int = 0, extra_pairs=None) -> dict:
    """H_LP3 of the subcube (F1 fixed at 1, F0 at 0) by cutting planes.
    max_pairs > 0 examines only the pairs of largest zbar_p - zbar_n in each
    round and mode = 1 uses the heuristic separation of P3+ (both for large
    instances); the state is then never 'completa', but every value is still
    a valid upper bound, since any subset of valid cuts is a relaxation."""
    t0 = time.perf_counter()
    A = np.ascontiguousarray(prof.A, dtype=np.int64)
    pos, neg = prof.positive.astype(np.int64), prof.negative.astype(np.int64)
    m, N = prof.m, prof.N
    F1, F0 = set(int(j) for j in F1), set(int(j) for j in F0)
    lb = np.concatenate([[1.0 if j in F1 else 0.0 for j in range(m)], np.zeros(N)])
    ub = np.concatenate([[0.0 if j in F0 else 1.0 for j in range(m)], np.ones(N)])
    c = np.concatenate([np.zeros(m), prof.w.astype(float)])
    lp = _HighsLP(c, lb, ub, time_limit) if backend == "highs" else _GurobiLP(session, c, lb, ub, time_limit)
    gp_, gn_ = global_forced_pairs(prof)
    if extra_pairs is not None and len(extra_pairs[0]):
        # pairs forced in this region (zero right-hand side covers, T4), e.g. the
        # support of the region's flow: with them the LP is never above that flow's bound
        key = set(zip(gp_.tolist(), gn_.tolist()))
        add = [(int(a), int(b)) for a, b in zip(*extra_pairs) if (int(a), int(b)) not in key]
        if add:
            gp_ = np.concatenate([gp_, np.array([a for a, _ in add], dtype=np.int64)])
            gn_ = np.concatenate([gn_, np.array([b for _, b in add], dtype=np.int64)])
    if gp_.size:
        k = gp_.size
        starts = np.arange(0, 2 * k + 1, 2, dtype=np.int64)
        idx = np.empty(2 * k, dtype=np.int64)
        idx[0::2], idx[1::2] = m + gp_, m + gn_
        vals = np.tile([1.0, -1.0], k)
        lp.add_rows(starts, idx, vals, np.zeros(k))
    out = {"estado": "parcial", "valor": None, "rodadas": 0, "cortes": 0, "pares_examinados": 0,
           "pares_candidatos": 0, "separacoes_ip": 0, "separacoes_ip_interrompidas": 0,
           "t_separacao_s": 0.0, "chamadas_separacao": 0, "t_lp_s": 0.0, "fracao_pares_examinados": None}
    finished_separators = True
    while True:
        if time_limit is not None and time.perf_counter() - t0 > time_limit:
            break
        t = time.perf_counter()
        ok, val, sol = lp.solve()
        out["t_lp_s"] += time.perf_counter() - t
        out["rodadas"] += 1
        if not ok:
            break
        out["valor"] = float(val)
        out.setdefault("trajetoria", []).append([round(time.perf_counter() - t0, 3), float(val), out["cortes"]])
        xbar, zbar = np.asarray(sol[:m], dtype=float), np.asarray(sol[m:], dtype=float)
        t = time.perf_counter()
        P, Nn, D = _candidate_pairs(pos, neg, zbar, max_pairs, TOL)
        deadline = None if time_limit is None else t0 + time_limit
        cp, cn, st, cols, need, cut_short = _fractional_separation_until(A, P, Nn, D, xbar, mode, LP3_DP_LIMIT, TOL,
                                                                         deadline)
        if cut_short:              # the time limit stopped the separation: the last LP value stays, partial
            out["t_separacao_s"] += time.perf_counter() - t
            out["separacao_interrompida"] = True
            break
        if max_pairs > 0 or mode != 0:
            finished_separators = False
        out["chamadas_separacao"] += 1
        extra_p, extra_n, extra_cols = [], [], []
        for i in need:
            if time_limit is not None and time.perf_counter() - t0 > time_limit:
                finished_separators = False
                break
            d = A[P[i]] - A[Nn[i]]
            sel, v, done = min_cover_ip(d, xbar, ip_time_limit)
            out["separacoes_ip"] += 1
            if not done:
                out["separacoes_ip_interrompidas"] += 1
                finished_separators = False
                continue
            if D[i] - v > TOL:
                extra_p.append(int(P[i]))
                extra_n.append(int(Nn[i]))
                extra_cols.append(sel)
        out["t_separacao_s"] += time.perf_counter() - t
        out["pares_candidatos"] = int(P.size)
        out["pares_examinados"] = int(P.size)
        if extra_p:
            st2 = [0]
            for cl in extra_cols:
                st2.append(st2[-1] + len(cl))
            cp = np.concatenate([cp, np.array(extra_p, dtype=np.int64)])
            cn = np.concatenate([cn, np.array(extra_n, dtype=np.int64)])
            cols = np.concatenate([cols, np.array([j for cl in extra_cols for j in cl], dtype=np.int64)])
            st = np.concatenate([st, st[-1] + np.array(st2[1:], dtype=np.int64)])
        if cp.size == 0:
            if finished_separators:
                out["estado"] = "completa"
            break
        rows = _cut_rows(A, m, cp, cn, st, cols)
        lp.add_rows(*rows)
        out["cortes"] += int(cp.size)
    out["fracao_pares_examinados"] = 1.0 if out["estado"] == "completa" else None
    out["t_total_s"] = time.perf_counter() - t0
    out["backend"] = backend
    return out


def all_covers_lp(prof: Profiles, F1=(), F0=()) -> float:
    """H_LP3 with every cover written out (tests only; exponential in m)."""
    import itertools
    from scipy.optimize import linprog
    A = prof.A.astype(np.int64)
    m, N = prof.m, prof.N
    rows, rhs = [], []
    for p in prof.positive:
        for n in prof.negative:
            d = A[p] - A[n]
            J = [j for j in range(m) if d[j] != 0]
            qplus = int(np.maximum(d, 0).sum())
            for r in range(len(J) + 1):
                for C in itertools.combinations(J, r):
                    if sum(abs(int(d[j])) for j in C) >= qplus:
                        row = np.zeros(m + N)
                        row[m + p], row[m + n] = 1.0, -1.0
                        const = 0.0
                        for j in C:
                            if d[j] > 0:
                                row[j] -= 1.0
                            else:
                                row[j] += 1.0
                                const += 1.0
                        rows.append(row)
                        rhs.append(const)
    F1, F0 = set(F1), set(F0)
    bounds = [(1, 1) if j in F1 else (0, 0) if j in F0 else (0, 1) for j in range(m)] + [(0, 1)] * N
    c = np.concatenate([np.zeros(m), -prof.w.astype(float)])
    r = linprog(c, A_ub=np.array(rows) if rows else None, b_ub=np.array(rhs) if rows else None, bounds=bounds,
                method="highs")
    return float(-r.fun)
