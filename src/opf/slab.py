"""Global upper bounds by threshold bands over the normalized selection
(study of 24/11/2026; our implementation of two external proposals, written
from their descriptions).

For a selection S with q = |S| >= 3 put y = x / q, so y lies in the capped
simplex {y >= 0, sum y = 1, y_j <= 1/3}, the score is s_g = A_g y and the
threshold is tau = t / q. Adding N_neg (the absolute weight of the negative
profiles) to V turns it into a reward R = V + N_neg in which a positive profile
earns w_g when s_g >= tau and a negative one earns |w_g| when s_g < tau.

For tau in a band [l, u] any function phi_g >= 0 with phi_g >= 1 wherever g can
earn its reward bounds the indicator. With convex phi_g, Jensen over a uniform
column J of S gives phi_g(s_g) <= sum_j y_j phi_g(A_gj); summing over g,
R <= sum_j y_j C_j <= mean of the 3 largest C_j. Drawing two columns of S
without replacement, or three, and applying Jensen to their mean gives the
pair bound max over triangles of (B_jh + B_jl + B_hl) / 3 and the triple bound
max over triangles of the direct value; every triple value is at most the mean
of its three pair values (convexity), so triangles whose pair value is already
below the target need no direct evaluation.

Families of phi per profile (the reward side of each band):
  ONE    phi = 1
  ZERO   phi = 0, only when the reward is impossible in the band
  AFFINE 1 + (s - l)/d (positive) or 1 + (u - s)/d (negative), only when it is
         nonnegative over the reachable scores (exact by linearity)
  HINGE  the positive part of the same line (convex)
with d in a grid of powers of two. A mixture of members per profile, chosen by
fictitious play against the column player, is itself a valid majorant.

  M1-CARD    families ONE, ZERO, AFFINE; mean of the 3 largest prices
  M2-JENSEN  families ONE, ZERO, AFFINE, HINGE; then pairs; then triples

Selections with q <= 2 (the head) are evaluated exactly. Every bound is
computed in int64 from integer data: scores are scaled by 12 (so the means of
two, three and four columns stay integers), phi by the largest d of the grid, the
mixture by its integer counts. The certificate keeps the bands, the counts and
the stage of each band; verify() recomputes all of it.
"""

from __future__ import annotations

import time

import numba as nb
import numpy as np

from .evaluate import batch_values

ONE, ZERO, AFFINE, HINGE = 0, 1, 2, 3
SCALE = 12
INT_LIMIT = 2 ** 62


def prepare(prof) -> dict:
    A = prof.A.astype(np.int64)
    if prof.m < 3:
        raise ValueError("the band bound needs m >= 3")
    srt = np.sort(A, axis=1)
    A6 = A * SCALE                                 # scaled scores (SCALE = 12: means of 2, 3, 4 columns stay integers)
    lo = (SCALE // 3) * srt[:, :3].sum(axis=1)     # SCALE * mean of the 3 smallest entries
    hi = (SCALE // 3) * srt[:, -3:].sum(axis=1)    # SCALE * mean of the 3 largest entries
    w = prof.w.astype(np.int64)
    aw = np.abs(w)
    span = max(1, int(hi.max() - lo.min()))
    E = int(np.ceil(np.log2(span))) + 1
    grid = (2 ** np.arange(E + 1)).astype(np.int64)
    Dmax = int(grid[-1])
    nfam = 2 + 2 * len(grid)
    bound_scale = 3 * int(aw.sum()) * Dmax * (span + 2 * Dmax) * 256
    if bound_scale >= INT_LIMIT:
        raise OverflowError("band bound would leave the int64 range")
    return {"A6": np.ascontiguousarray(A6), "w": w, "aw": aw, "pos": w > 0, "lo": lo, "hi": hi,
            "grid": grid, "Dmax": Dmax, "nfam": nfam, "Nneg": int(aw[w < 0].sum()),
            "H": int(w[w > 0].sum()), "Smin": int(lo.min()), "Smax": int(hi.max()), "m": prof.m}


@nb.njit(cache=True)
def _fam(f, ngrid):
    """(kind, index in the grid) of family f."""
    if f == 0:
        return ONE, 0
    if f == 1:
        return ZERO, 0
    if f < 2 + ngrid:
        return AFFINE, f - 2
    return HINGE, f - 2 - ngrid


@nb.njit(cache=True)
def _valid(f, ngrid, grid, pos, lo, hi, l, u, allow_aff, allow_hinge):
    kind, e = _fam(f, ngrid)
    if kind == ONE:
        return True
    if kind == ZERO:
        return (hi < l) if pos else (lo >= u)
    d = grid[e]
    if kind == AFFINE:
        if not allow_aff:
            return False
        return (d >= l - lo) if pos else (d >= hi - u)
    return allow_hinge


@nb.njit(cache=True)
def _phi(f, ngrid, grid, Dmax, pos, s, l, u):
    """Dmax * phi_f(s), an integer (s in units of A6)."""
    kind, e = _fam(f, ngrid)
    if kind == ONE:
        return Dmax
    if kind == ZERO:
        return 0
    d = grid[e]
    v = (d + s - l) if pos else (d + u - s)
    if kind == HINGE and v < 0:
        v = 0
    return v * (Dmax // d)


@nb.njit(cache=True)
def _fictitious_play(A6, pos, lo, hi, aw, l, u, grid, Dmax, nfam, allow_aff, allow_hinge, T):
    """Mixture counts (N, nfam) for the best iterate and the scaled donor value
    (3 * T_best * Dmax * bound)."""
    N, m = A6.shape
    ngrid = grid.shape[0]
    counts = np.zeros((N, nfam), dtype=np.int32)
    best_counts = np.zeros((N, nfam), dtype=np.int32)
    C = np.zeros(m, dtype=np.int64)
    mu_acc = np.full(m, 1.0 / m)
    best_ratio = 0.0
    best_T = 0
    for it in range(1, T + 1):
        mu = mu_acc / it
        for i in range(N):
            bv = 1e300
            bf = 0
            for f in range(nfam):
                if not _valid(f, ngrid, grid, pos[i], lo[i], hi[i], l, u, allow_aff, allow_hinge):
                    continue
                v = 0.0
                for j in range(m):
                    v += mu[j] * _phi(f, ngrid, grid, Dmax, pos[i], A6[i, j], l, u)
                if v < bv:
                    bv = v
                    bf = f
            counts[i, bf] += 1
            for j in range(m):
                C[j] += aw[i] * _phi(bf, ngrid, grid, Dmax, pos[i], A6[i, j], l, u)
        top = np.argsort(-C)[:3]
        ratio = (C[top[0]] + C[top[1]] + C[top[2]]) / it
        if best_T == 0 or ratio < best_ratio:
            best_ratio = ratio
            best_T = it
            best_counts[:, :] = counts
        for k in range(3):
            mu_acc[top[k]] += 1.0 / 3.0
    return best_counts, best_T


def _csr(counts):
    rows, fams = np.nonzero(counts)
    ptr = np.zeros(counts.shape[0] + 1, dtype=np.int64)
    np.add.at(ptr, rows + 1, 1)
    ptr = np.cumsum(ptr)
    return ptr, fams.astype(np.int64), counts[rows, fams].astype(np.int64)


@nb.njit(cache=True)
def _single_prices(A6, pos, aw, l, u, grid, Dmax, ptr, fam, cnt):
    N, m = A6.shape
    ngrid = grid.shape[0]
    C = np.zeros(m, dtype=np.int64)
    for i in range(N):
        for k in range(ptr[i], ptr[i + 1]):
            c = aw[i] * cnt[k]
            for j in range(m):
                C[j] += c * _phi(fam[k], ngrid, grid, Dmax, pos[i], A6[i, j], l, u)
    return C


@nb.njit(cache=True)
def _pair_prices(A6, pos, aw, l, u, grid, Dmax, ptr, fam, cnt):
    N, m = A6.shape
    ngrid = grid.shape[0]
    B = np.zeros((m, m), dtype=np.int64)
    for i in range(N):
        for k in range(ptr[i], ptr[i + 1]):
            c = aw[i] * cnt[k]
            for j in range(m):
                for h in range(j + 1, m):
                    B[j, h] += c * _phi(fam[k], ngrid, grid, Dmax, pos[i], (A6[i, j] + A6[i, h]) // 2, l, u)
    return B


@nb.njit(cache=True)
def _triangles(A6, pos, aw, l, u, grid, Dmax, ptr, fam, cnt, B, target, use_triples, deadline_steps):
    """max over triangles of 3 * (direct triple value) where the pair value
    (B_jh + B_jl + B_hl) exceeds target, else of the pair value; scaled like
    3 * T * Dmax * bound. Returns (value, triples evaluated, complete)."""
    N, m = A6.shape
    ngrid = grid.shape[0]
    best = -1
    done = 0
    complete = True
    for j in range(m):
        for h in range(j + 1, m):
            for g in range(h + 1, m):
                p = B[j, h] + B[j, g] + B[h, g]
                if use_triples and p > target and (deadline_steps < 0 or done < deadline_steps):
                    v = 0
                    for i in range(N):
                        for k in range(ptr[i], ptr[i + 1]):
                            v += aw[i] * cnt[k] * _phi(fam[k], ngrid, grid, Dmax, pos[i],
                                                       (A6[i, j] + A6[i, h] + A6[i, g]) // 3, l, u)
                    done += 1
                    p = min(p, 3 * v)
                elif use_triples and p > target:
                    complete = False
                if p > best:
                    best = p
    return best, done, complete


@nb.njit(cache=True)
def _triangle_values(A6, pos, aw, l, u, grid, Dmax, ptr, fam, cnt, B, target):
    """Value of every triangle (lexicographic order), scaled like 3 * T * Dmax:
    min(pair value, 3 * direct triple value), the direct value computed only
    where the pair value exceeds target."""
    N, m = A6.shape
    ngrid = grid.shape[0]
    n_tri = m * (m - 1) * (m - 2) // 6
    vals = np.empty(n_tri, dtype=np.int64)
    k = 0
    for j in range(m):
        for h in range(j + 1, m):
            for g in range(h + 1, m):
                p = B[j, h] + B[j, g] + B[h, g]
                if p > target:
                    v = 0
                    for i in range(N):
                        for q in range(ptr[i], ptr[i + 1]):
                            v += aw[i] * cnt[q] * _phi(fam[q], ngrid, grid, Dmax, pos[i],
                                                       (A6[i, j] + A6[i, h] + A6[i, g]) // 3, l, u)
                    p = min(p, 3 * v)
                vals[k] = p
                k += 1
    return vals


@nb.njit(cache=True)
def _quartet_values(A6, pos, aw, l, u, grid, Dmax, ptr, fam, cnt, quads):
    """3 * direct value of each 4-set (rows of quads), scaled like 3 * T * Dmax."""
    N = A6.shape[0]
    ngrid = grid.shape[0]
    out = np.empty(quads.shape[0], dtype=np.int64)
    for r in range(quads.shape[0]):
        a, b, c, d = quads[r, 0], quads[r, 1], quads[r, 2], quads[r, 3]
        v = 0
        for i in range(N):
            s4 = (A6[i, a] + A6[i, b] + A6[i, c] + A6[i, d]) // 4
            for q in range(ptr[i], ptr[i + 1]):
                v += aw[i] * cnt[q] * _phi(fam[q], ngrid, grid, Dmax, pos[i], s4, l, u)
        out[r] = 3 * v
    return out


def _triangles_list(m):
    j, h, g = [], [], []
    for a in range(m):
        for b in range(a + 1, m):
            for c in range(b + 1, m):
                j.append(a); h.append(b); g.append(c)
    return np.array([j, h, g], dtype=np.int64).T


def _lift_check(prof, P, band, goal, tri, tvals, hot_max, exact_cache):
    """Try to certify the band at the scaled goal with 4-sets. Returns
    (ok, info): ok when every 3-selection of a hot triangle has exact utility
    at most the goal and every 4-set with a hot face has value at most goal."""
    scale = 3 * band["T"] * P["Dmax"]
    hot = np.flatnonzero(tvals > goal)
    if len(hot) > hot_max:
        return False, {"motivo": "muitas_trincas_quentes", "quentes": int(len(hot))}
    goal_V = goal // scale - P["Nneg"]
    need = [int(t) for t in hot if int(t) not in exact_cache]
    if need:
        X = np.zeros((len(need), prof.m), dtype=np.int64)
        for r, t in enumerate(need):
            X[r, tri[t]] = 1
        v, _ = batch_values(prof, X)
        for t, val in zip(need, v):
            exact_cache[t] = int(val)
    worst3 = max([exact_cache[int(t)] for t in hot], default=-10 ** 18)
    quads = set()
    for t in hot:
        a, b, c = tri[t]
        for d in range(prof.m):
            if d != a and d != b and d != c:
                quads.add(tuple(sorted((int(a), int(b), int(c), d))))
    Qd = np.array(sorted(quads), dtype=np.int64).reshape(-1, 4)
    qv = _quartet_values(P["A6"], P["pos"], P["aw"], band["l"], band["u"], P["grid"], P["Dmax"],
                         band["ptr"], band["fam"], band["cnt"], Qd) if len(Qd) else np.zeros(0, np.int64)
    worst4 = int(qv.max()) if len(qv) else -1
    ok = worst3 <= goal_V and worst4 <= goal
    return ok, {"quentes": int(len(hot)), "quartetos": int(len(Qd)), "pior3_V": int(worst3),
                "pior4": worst4, "hot": hot}


def lift(prof, P, band, K, deadline, hot_max=3000) -> dict | None:
    """Goal-directed lifting of one band from triangles to 4-sets: the smallest
    scaled goal certified within the time, or None."""
    scale = 3 * band["T"] * P["Dmax"]
    B = _pair_prices(P["A6"], P["pos"], P["aw"], band["l"], band["u"], P["grid"], P["Dmax"],
                     band["ptr"], band["fam"], band["cnt"])
    target = (K + 1 + P["Nneg"]) * scale - 1
    tvals = _triangle_values(P["A6"], P["pos"], P["aw"], band["l"], band["u"], P["grid"], P["Dmax"],
                             band["ptr"], band["fam"], band["cnt"], B, target)
    tri = _triangles_list(prof.m)
    cache = {}
    hi = min(int(tvals.max()), (band["V"] + P["Nneg"] + 1) * scale - 1)
    best = None
    if hi <= target:
        return None
    ok, info = _lift_check(prof, P, band, target, tri, tvals, hot_max, cache)
    if ok:
        best = (target, info)
    lo = target
    for _ in range(14):
        if best is not None and best[0] <= target:
            break
        if time.perf_counter() >= deadline or hi - lo <= scale:
            break
        goal = (lo + hi) // 2
        ok, info = _lift_check(prof, P, band, goal, tri, tvals, hot_max, cache)
        if ok:
            best = (goal, info)
            hi = goal
        else:
            lo = goal
    if best is None:
        return None
    goal, info = best
    return {"meta": int(goal), "V_elevado": int(goal // scale - P["Nneg"]), "quentes": info["quentes"],
            "quartetos": info["quartetos"], "trincas_exatas_V": info["pior3_V"],
            "hot": [int(t) for t in info["hot"]]}


def head(prof) -> dict:
    """Exact optimum over the selections with at most two columns."""
    m = prof.m
    best = max(0, int(prof.w.sum()))
    arg = []
    X = np.eye(m, dtype=np.int64)
    v, _ = batch_values(prof, X)
    if v.max() > best:
        best, arg = int(v.max()), [int(np.argmax(v))]
    jj, hh = np.triu_indices(m, 1)
    for s in range(0, len(jj), 512):
        X = np.zeros((min(512, len(jj) - s), m), dtype=np.int64)
        X[np.arange(X.shape[0]), jj[s:s + 512]] = 1
        X[np.arange(X.shape[0]), hh[s:s + 512]] = 1
        v, _ = batch_values(prof, X)
        if v.max() > best:
            k = int(np.argmax(v))
            best, arg = int(v.max()), [int(jj[s + k]), int(hh[s + k])]
    return {"valor": best, "selecao": arg}


def _band(P, l, u, stages, K, T, deadline):
    """Bound for one band; returns a dict with the certificate data."""
    allow_aff = True
    allow_hinge = "hinge" in stages
    counts, Tb = _fictitious_play(P["A6"], P["pos"], P["lo"], P["hi"], P["aw"], l, u, P["grid"], P["Dmax"],
                                  P["nfam"], allow_aff, allow_hinge, T)
    ptr, fam, cnt = _csr(counts)
    scale = 3 * Tb * P["Dmax"]
    C = _single_prices(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt)
    val = int(np.sort(C)[-3:].sum())
    stage = "doador"
    target = (K + 1 + P["Nneg"]) * scale - 1          # scaled value at or below which the band is closed
    out = {"l": int(l), "u": int(u), "T": int(Tb), "ptr": ptr, "fam": fam, "cnt": cnt,
           "V_doador": val // scale - P["Nneg"]}
    if "pairs" in stages and val > target and time.perf_counter() < deadline:
        B = _pair_prices(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt)
        pv, _, _ = _triangles(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt, B,
                              target, False, -1)
        out["V_pares"] = int(pv) // scale - P["Nneg"]
        if pv < val:
            val, stage = int(pv), "pares"
        if "triples" in stages and val > target and time.perf_counter() < deadline:
            tv, ntri, complete = _triangles(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam,
                                            cnt, B, target, True, 400_000)
            out["V_trincas"] = int(tv) // scale - P["Nneg"]
            out["trincas_avaliadas"] = int(ntri)
            if tv < val:
                val, stage = int(tv), "trincas"
    out["estagio"] = stage
    out["V"] = int(val // scale - P["Nneg"])
    return out


def bound(prof, K: int, stages: tuple, time_limit: float, T: int = 64, bands0: int = 24,
          log=None, lift_share: float = 0.0) -> dict:
    """Refine bands until U <= K or the time runs out. U covers every rule."""
    t0 = time.perf_counter()
    deadline = t0 + time_limit * (1.0 - lift_share)
    final_deadline = t0 + time_limit
    P = prepare(prof)
    hd = head(prof)
    t_head = time.perf_counter() - t0
    edges = np.unique(np.linspace(P["Smin"], P["Smax"] + 1, bands0 + 1).astype(np.int64))
    bands = []
    for a, b in zip(edges[:-1], edges[1:]):
        bands.append(_band(P, int(a), int(b), stages, K, T, deadline))
    history = []
    splits = 0
    while True:
        top = max(bands, key=lambda r: r["V"])
        U = max(hd["valor"], max(0, int(prof.w.sum())), top["V"])
        history.append((round(time.perf_counter() - t0, 3), U))
        if U <= K or time.perf_counter() >= deadline or top["u"] - top["l"] < 2 or top["V"] <= hd["valor"]:
            break
        mid = (top["l"] + top["u"]) // 2
        bands.remove(top)
        bands.append(_band(P, top["l"], mid, stages, K, T, deadline))
        bands.append(_band(P, mid, top["u"], stages, K, T, deadline))
        splits += 1
    lifted = 0
    exact3 = -10 ** 18
    if lift_share > 0 and prof.m >= 4:
        while time.perf_counter() < final_deadline:
            top = max(bands, key=lambda r: r["V"])
            U = max(hd["valor"], max(0, int(prof.w.sum())), exact3, top["V"])
            if U <= K or top.get("elevada") or top["V"] <= max(hd["valor"], exact3):
                break
            res = lift(prof, P, top, K, final_deadline)
            top["elevada"] = True
            if res is None or res["V_elevado"] >= top["V"]:
                continue
            top.update(V_antes_elevacao=top["V"], V=res["V_elevado"], estagio="quartetos", elevacao=res)
            exact3 = max(exact3, res["trincas_exatas_V"])
            lifted += 1
        top = max(bands, key=lambda r: r["V"])
        U = max(hd["valor"], max(0, int(prof.w.sum())), exact3, top["V"])
        history.append((round(time.perf_counter() - t0, 3), U))
    bands.sort(key=lambda r: r["l"])
    by_stage = {}
    for r in bands:
        by_stage[r["estagio"]] = by_stage.get(r["estagio"], 0) + 1
    cert = {"K": int(K), "estagios": list(stages), "cabeca": hd, "faixas": bands,
            "Smin": P["Smin"], "Smax": P["Smax"]}
    return {"U": int(U), "U_cabeca": hd["valor"], "faixas_elevadas": lifted, "U_doador": max([hd["valor"]] + [r["V_doador"] for r in bands]),
            "U_pares": (max([hd["valor"]] + [r.get("V_pares", r["V"]) for r in bands]) if "pairs" in stages else None),
            "faixas": len(bands), "divisoes": splits, "faixas_por_estagio": by_stage,
            "t_cabeca_s": t_head, "t_total_s": time.perf_counter() - t0, "historico": history[-30:],
            "certificado": cert}


def verify(prof, cert: dict) -> dict:
    """Recompute the certified bound from the certificate alone, with loops of
    its own: band coverage, validity of every family member, prices, pairs and
    triangles, and the exact head."""
    P = prepare(prof)
    K = int(cert["K"])
    hd = head(prof)
    if hd["valor"] != cert["cabeca"]["valor"]:
        return {"valido": False, "motivo": "head"}
    bands = sorted(cert["faixas"], key=lambda r: r["l"])
    if bands[0]["l"] > P["Smin"] or bands[-1]["u"] < P["Smax"]:
        return {"valido": False, "motivo": "coverage"}
    for a, b in zip(bands[:-1], bands[1:]):
        if b["l"] > a["u"]:
            return {"valido": False, "motivo": "gap"}
    ngrid = len(P["grid"])
    worst = max(hd["valor"], max(0, int(prof.w.sum())))
    for r in bands:
        l, u = r["l"], r["u"]
        ptr, fam, cnt = np.asarray(r["ptr"]), np.asarray(r["fam"]), np.asarray(r["cnt"])
        rows = np.repeat(np.arange(len(ptr) - 1), np.diff(ptr))
        if (np.bincount(rows, weights=cnt, minlength=len(ptr) - 1) != r["T"]).any():
            return {"valido": False, "motivo": "mixture"}
        for i, f in zip(rows, fam):
            if not _valid(int(f), ngrid, P["grid"], bool(P["pos"][i]), int(P["lo"][i]), int(P["hi"][i]), l, u,
                          True, "hinge" in cert["estagios"]):
                return {"valido": False, "motivo": "family"}
        scale = 3 * r["T"] * P["Dmax"]
        C = _single_prices(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt)
        val = int(np.sort(C)[-3:].sum())
        if r["estagio"] == "quartetos":
            ev = r["elevacao"]
            goal = int(ev["meta"])
            B = _pair_prices(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt)
            target = (K + 1 + P["Nneg"]) * scale - 1
            tvals = _triangle_values(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt, B, target)
            hot = np.flatnonzero(tvals > goal)
            if set(int(t) for t in hot) - set(ev["hot"]):
                return {"valido": False, "motivo": "hot triangles"}
            tri = _triangles_list(prof.m)
            ok, info = _lift_check(prof, P, dict(r, ptr=ptr, fam=fam, cnt=cnt), goal, tri, tvals, 10 ** 9, {})
            if not ok:
                return {"valido": False, "motivo": "lifting"}
            worst = max(worst, info["pior3_V"])
            V = goal // scale - P["Nneg"]
            if V > r["V"]:
                return {"valido": False, "motivo": "lifted band"}
            worst = max(worst, V)
            continue
        if r["estagio"] in ("pares", "trincas"):
            B = _pair_prices(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt)
            target = (K + 1 + P["Nneg"]) * scale - 1
            tv, _, complete = _triangles(P["A6"], P["pos"], P["aw"], l, u, P["grid"], P["Dmax"], ptr, fam, cnt,
                                         B, target, r["estagio"] == "trincas", -1)
            val = min(val, int(tv))
        V = val // scale - P["Nneg"]
        if V > r["V"]:
            return {"valido": False, "motivo": f"band {l}-{u}: recomputed {V} > claimed {r['V']}"}
        worst = max(worst, V)
    return {"valido": True, "U": int(worst)}


def warm_up() -> None:
    """Compile the kernels on a tiny instance, outside any timed run."""
    from .instance import profiles_from_weights
    rng = np.random.default_rng(0)
    prof = profiles_from_weights(rng.integers(0, 5, size=(12, 4)), rng.choice([-2, -1, 1, 2], size=12))
    r = bound(prof, K=-10 ** 9, stages=("hinge", "pairs", "triples"), time_limit=0.2, T=4, bands0=2)
    verify(prof, r["certificado"])
