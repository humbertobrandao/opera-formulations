"""Global upper bound by cross-class pairings (method 3 of 24/11/2026,
"joint scale"; our implementation, written from its description).

Write V = sum_{w>0} w_p z_p - sum_{w<0} |w_n| z_n. A pairing sends f_pn units
from positive p (capacity w_p) to negative n (capacity |w_n|). Then

    V <= (H - sum f) + sum_pn f_pn 1[s_p > s_n],

because a matched unit earns at most one, and only when p is flagged and n is
not, which needs a strictly larger score. With s = A x / q (q >= 1) and
d = A_p - A_n, 1[s_p > s_n] <= [1 + (d . y)/D]_+ <= sum_j y_j [1 + d_j/D]_+ by
Jensen (y = x / q, D > 0). Summing, V <= unm + sum_j y_j C_j <= unm + max_j C_j,
with C_j = sum f_pn [D + d_j]_+ / D. The empty selection is a constant rule.
A mixture of pairings (probabilities p_s) is valid as well; the mixture comes
from a small master LP (min z s.t. sum_s p_s (unm_s + C_sj) <= z for every j)
and new pairings are generated, greedily, against its dual column weights.
With q >= 3 the same mixture gives the mean of the 3 largest prices, combined
with the exact head (q <= 2) of opf.slab.

All certified quantities are integers: f, D (powers of two), the prices, the
integer mixture weights; the final value is a floor of an exact fraction.
"""

from __future__ import annotations

import time

import numba as nb
import numpy as np

T_MIX = 1_000_000


@nb.njit(cache=True)
def _costs(Ap, An, mu, D):
    """cost[p, n] = sum_j mu_j [D + A_pj - A_nj]_+ / D (float, only to rank pairs)."""
    P, m = Ap.shape
    N = An.shape[0]
    out = np.empty((P, N), dtype=np.float32)
    for p in range(P):
        for n in range(N):
            v = 0.0
            for j in range(m):
                d = D + Ap[p, j] - An[n, j]
                if d > 0:
                    v += mu[j] * d
            out[p, n] = v / D
    return out


@nb.njit(cache=True)
def _greedy(order, P_n, N_n, capP, capN, maxpairs):
    """Assign along increasing cost; returns (p, n, f) arrays."""
    cp = capP.copy()
    cn = capN.copy()
    ps = np.empty(maxpairs, dtype=np.int64)
    ns = np.empty(maxpairs, dtype=np.int64)
    fs = np.empty(maxpairs, dtype=np.int64)
    k = 0
    for idx in order:
        p = idx // N_n
        n = idx % N_n
        if cp[p] > 0 and cn[n] > 0:
            f = min(cp[p], cn[n])
            ps[k] = p
            ns[k] = n
            fs[k] = f
            cp[p] -= f
            cn[n] -= f
            k += 1
            if k == maxpairs:
                break
    return ps[:k], ns[:k], fs[:k]


def _prices(Ap, An, p, n, f, D):
    """Integer prices sum f [D + d_j]_+ (one per column)."""
    if len(f) == 0:
        return np.zeros(Ap.shape[1], dtype=np.int64)
    d = D + Ap[p] - An[n]
    return (np.maximum(d, 0) * f[:, None]).sum(axis=0).astype(np.int64)


class _Data:
    def __init__(self, prof):
        w = prof.w.astype(np.int64)
        self.pos = np.flatnonzero(w > 0)
        self.neg = np.flatnonzero(w < 0)
        self.Ap = np.ascontiguousarray(prof.A[self.pos].astype(np.int64))
        self.An = np.ascontiguousarray(prof.A[self.neg].astype(np.int64))
        self.capP = w[self.pos]
        self.capN = -w[self.neg]
        self.H = int(self.capP.sum())
        self.m = prof.m
        span = int(prof.A.max() - prof.A.min()) if prof.A.size else 1
        self.grid = [2 ** e for e in range(0, int(np.ceil(np.log2(max(2, span)))) + 2)]


def _strategy(dt, mu, D, budget_pairs):
    cost = _costs(dt.Ap, dt.An, mu.astype(np.float64), D)
    flat = cost.ravel()
    cand = np.flatnonzero(flat < 1.0)
    order = cand[np.argsort(flat[cand], kind="stable")]
    p, n, f = _greedy(order, dt.Ap.shape[0], dt.An.shape[0], dt.capP, dt.capN, budget_pairs)
    C = _prices(dt.Ap, dt.An, p, n, f, D)
    return {"p": p, "n": n, "f": f, "D": int(D), "unm": int(dt.H - f.sum()), "C": C}


def _value(s):
    return s["unm"] + s["C"] / s["D"]


def _master(strats, m):
    from scipy.optimize import linprog
    S = len(strats)
    V = np.array([_value(s) for s in strats])            # (S, m)
    c = np.r_[np.zeros(S), 1.0]
    A_ub = np.hstack([V.T, -np.ones((m, 1))])
    A_eq = np.r_[np.ones(S), 0.0][None, :]
    r = linprog(c, A_ub=A_ub, b_ub=np.zeros(m), A_eq=A_eq, b_eq=[1.0],
                bounds=[(0, None)] * S + [(None, None)], method="highs")
    p = np.clip(r.x[:S], 0, None)
    mu = -np.asarray(r.ineqlin.marginals)
    mu = np.clip(mu, 0, None)
    mu = mu / mu.sum() if mu.sum() > 0 else np.full(m, 1.0 / m)
    return p / p.sum(), mu, float(r.x[-1])


def exact_bound(strats, weights, m) -> tuple[int, int]:
    """(U over q >= 1 by max_j, numerator data for q >= 3): exact, in Python ints.
    weights are nonnegative integers summing to T."""
    T = int(sum(weights))
    Dmax = max(s["D"] for s in strats)
    tot = [0] * m
    for s, k in zip(strats, weights):
        if k == 0:
            continue
        sc = Dmax // s["D"]
        base = s["unm"] * s["D"]
        for j in range(m):
            tot[j] += k * (base + int(s["C"][j])) * sc
    den = T * Dmax
    u1 = max(tot) // den
    top3 = sorted(tot)[-3:]
    u3 = sum(top3) // (3 * den) if m >= 3 else u1
    return int(u1), int(u3)


def bound(prof, K: int, time_limit: float, head_value: int | None = None, max_rounds: int = 200,
          budget_pairs: int = 2_000_000) -> dict:
    t0 = time.perf_counter()
    deadline = t0 + time_limit
    dt = _Data(prof)
    m = prof.m
    const = max(0, int(prof.w.sum()))
    empty = {"p": np.zeros(0, np.int64), "n": np.zeros(0, np.int64), "f": np.zeros(0, np.int64), "D": 1,
             "unm": dt.H, "C": np.zeros(m, dtype=np.int64)}
    strats = [empty]
    mu = np.full(m, 1.0 / m)
    hist = []
    best = (dt.H, None)
    rounds = 0
    while rounds < max_rounds and time.perf_counter() < deadline:
        cands = []
        if rounds == 0:
            trial = dt.grid
        else:
            i = dt.grid.index(best_D)
            trial = dt.grid[max(0, i - 1):i + 2]
        for D in trial:
            if time.perf_counter() >= deadline:
                break
            s = _strategy(dt, mu, D, budget_pairs)
            cands.append((float(mu @ _value(s)), s))
        if not cands:
            break
        cands.sort(key=lambda c: c[0])
        strats.append(cands[0][1])
        best_D = cands[0][1]["D"]
        p, mu, z = _master(strats, m)
        w = np.floor(p * T_MIX).astype(np.int64)
        w[int(np.argmax(p))] += T_MIX - int(w.sum())
        u1, u3 = exact_bound(strats, w, m)
        u = max(const, u1)
        if head_value is not None and m >= 3:
            u = min(u, max(const, head_value, u3))
        rounds += 1
        hist.append((round(time.perf_counter() - t0, 2), u))
        if u < best[0]:
            best = (u, ([dict(s) for s in strats], w.copy(), u1, u3))
        if u <= K:
            break
    U = best[0]
    cert = None
    if best[1] is not None:
        ss, w, u1, u3 = best[1]
        keep = [(s, int(k)) for s, k in zip(ss, w) if k > 0]
        cert = {"K": int(K), "estrategias": [{"p": dt.pos[s["p"]].tolist(), "n": dt.neg[s["n"]].tolist(),
                                              "f": s["f"].tolist(), "D": s["D"], "peso": k} for s, k in keep],
                "U_q1": u1, "U_q3": u3, "cabeca": head_value, "U": U}
    return {"U": int(U), "rodadas": rounds, "estrategias": len(strats), "historico": hist[-30:],
            "t_total_s": time.perf_counter() - t0, "certificado": cert}


def verify(prof, cert: dict) -> dict:
    """Recompute capacities, prices and the exact bound from the certificate."""
    w = prof.w.astype(np.int64)
    m = prof.m
    const = max(0, int(w.sum()))
    H = int(w[w > 0].sum())
    strats, weights = [], []
    for s in cert["estrategias"]:
        p, n, f = np.array(s["p"], dtype=np.int64), np.array(s["n"], dtype=np.int64), np.array(s["f"], dtype=np.int64)
        if len(f) and ((f <= 0).any() or (w[p] <= 0).any() or (w[n] >= 0).any()):
            return {"valido": False, "motivo": "pair signs or flows"}
        if len(f):
            outp = np.bincount(p, weights=f, minlength=len(w))
            outn = np.bincount(n, weights=f, minlength=len(w))
            if (outp > np.maximum(w, 0)).any() or (outn > np.maximum(-w, 0)).any():
                return {"valido": False, "motivo": "capacity"}
        D = int(s["D"])
        if D <= 0 or D & (D - 1):
            return {"valido": False, "motivo": "D"}
        A = prof.A.astype(np.int64)
        C = (np.maximum(D + A[p] - A[n], 0) * f[:, None]).sum(axis=0) if len(f) else np.zeros(m, dtype=np.int64)
        strats.append({"D": D, "unm": H - int(f.sum()), "C": C})
        weights.append(int(s["peso"]))
    if min(weights) < 0 or sum(weights) <= 0:
        return {"valido": False, "motivo": "weights"}
    u1, u3 = exact_bound(strats, weights, m)
    U = max(const, u1)
    if cert.get("cabeca") is not None and m >= 3:
        from .slab import head
        hv = head(prof)["valor"]
        if hv != cert["cabeca"]:
            return {"valido": False, "motivo": "head"}
        U = min(U, max(const, hv, u3))
    if U > cert["U"]:
        return {"valido": False, "motivo": f"recomputed {U} > claimed {cert['U']}"}
    return {"valido": True, "U": int(U)}


def warm_up() -> None:
    """Compile the kernels on a tiny instance, outside any timed run."""
    from .instance import profiles_from_weights
    rng = np.random.default_rng(0)
    prof = profiles_from_weights(rng.integers(0, 5, size=(12, 4)), rng.choice([-2, -1, 1, 2], size=12))
    r = bound(prof, K=-10 ** 9, time_limit=0.3, max_rounds=2)
    if r["certificado"]:
        verify(prof, r["certificado"])


# ------------------------------------------------------------------ method 4: Jensen on the contrasts
# (method 4 of 25/11/2026, "NO-GO with asymmetric costs"; our implementation from its description)
#
# For a matched pair with contrasts d_j = A_pj - A_nj, Jensen over a uniform pair
# (or triple) of columns of S gives 1[s_p > s_n] <= mean over pairs {j, h} in S of
# [1 + (d_j + d_h) / (2D)]_+ (and the same with triples). Summing over the
# mixture, for q >= 3 the bound is unm + max over triangles of the mean of its
# three pair prices, or of its direct triple price; q <= 2 is the exact head.
# Integers: the scale is S = 6 * Dmax * T; a pair term enters as
# 3 [2D + d_j + d_h]_+ (Dmax / D), a triple term as 2 [3D + d_j + d_h + d_l]_+ (Dmax / D).


@nb.njit(cache=True)
def _contrast_pairs(dmat, coef, D2):
    """B[j, h] = sum_r coef_r * 3 * [2 D_r + d_rj + d_rh]_+ (one row r per matched pair)."""
    R, m = dmat.shape
    B = np.zeros((m, m), dtype=np.int64)
    for r in range(R):
        for j in range(m):
            for h in range(j + 1, m):
                v = D2[r] + dmat[r, j] + dmat[r, h]
                if v > 0:
                    B[j, h] += coef[r] * 3 * v
    return B


@nb.njit(cache=True)
def _contrast_triangles(dmat, coef, D3, B, target, cap):
    R, m = dmat.shape
    best = -1
    done = 0
    complete = True
    for j in range(m):
        for h in range(j + 1, m):
            for g in range(h + 1, m):
                p = B[j, h] + B[j, g] + B[h, g]
                if p > target:
                    if cap < 0 or done < cap:
                        v = 0
                        for r in range(R):
                            t = D3[r] + dmat[r, j] + dmat[r, h] + dmat[r, g]
                            if t > 0:
                                v += coef[r] * 2 * t
                        done += 1
                        p = min(p, 3 * v)
                    else:
                        complete = False
                if p > best:
                    best = p
    return best, done, complete


def _contrast_data(prof, cert):
    A = prof.A.astype(np.int64)
    Dmax = max(s["D"] for s in cert["estrategias"])
    rows, coefs, D2, D3 = [], [], [], []
    unm = 0
    H = int(prof.w[prof.w > 0].sum())
    T = sum(int(s["peso"]) for s in cert["estrategias"])
    for s in cert["estrategias"]:
        k, D = int(s["peso"]), int(s["D"])
        f = np.array(s["f"], dtype=np.int64)
        unm += k * (H - int(f.sum()))
        if len(f) == 0 or k == 0:
            continue
        p, n = np.array(s["p"], dtype=np.int64), np.array(s["n"], dtype=np.int64)
        rows.append(A[p] - A[n])
        coefs.append(f * k * (Dmax // D))
        D2.append(np.full(len(f), 2 * D, dtype=np.int64))
        D3.append(np.full(len(f), 3 * D, dtype=np.int64))
    if rows:
        dmat = np.ascontiguousarray(np.vstack(rows))
        coef, D2, D3 = np.concatenate(coefs), np.concatenate(D2), np.concatenate(D3)
    else:
        dmat = np.zeros((0, prof.m), dtype=np.int64)
        coef = D2 = D3 = np.zeros(0, dtype=np.int64)
    return dmat, coef, D2, D3, unm, T, Dmax


def contrast_bound(prof, cert, K, head_value, cap=20_000) -> dict:
    """U for q >= 3 by pairs and triples of columns on the contrasts of the
    mixture in cert, combined with the exact head; scaled integers throughout."""
    dmat, coef, D2, D3, unm, T, Dmax = _contrast_data(prof, cert)
    S = 6 * Dmax * T
    B = _contrast_pairs(dmat, coef, D2)
    target = 3 * ((K + 1) * S - 6 * Dmax * unm) - 1          # pair-sum units: 3 * S * (V - unm)
    best, done, complete = _contrast_triangles(dmat, coef, D3, B, target, cap)
    num = 3 * 6 * Dmax * unm + best
    U3 = num // (3 * S)
    const = max(0, int(prof.w.sum()))
    U = max(const, head_value, U3)
    return {"U_contraste": int(U), "U_q3_contraste": int(U3), "trincas_diretas": int(done),
            "trincas_completas": bool(complete), "limite_trincas": cap}


def verify_contrast(prof, cert, K, head_value, claimed) -> dict:
    v = verify(prof, dict(cert, U=cert.get("U_pareamento", cert["U"])))
    if not v["valido"]:
        return v
    from .slab import head
    if head(prof)["valor"] != head_value:
        return {"valido": False, "motivo": "head"}
    r = contrast_bound(prof, cert, K, head_value, cap=-1)
    U = min(v["U"], r["U_contraste"])
    if U > claimed:
        return {"valido": False, "motivo": f"recomputed {U} > claimed {claimed}"}
    return {"valido": True, "U": int(U)}
