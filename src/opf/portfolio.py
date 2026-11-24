"""Primal portfolio of method 3 of 24/11/2026 ("joint scale"; our
implementation, written from its description). Every candidate is evaluated
exactly (integer scores, best threshold, ties together); floating point only
ranks proposals.

  residual prices  rows near the current threshold, in score order, split
                   into groups; residual r_i = k_i |w_i| (y_i - ybar_g) with a
                   triangular kernel k_i on the distance to the threshold;
                   price of tree j = sum_i A_ij r_i
  edits            simultaneous inclusions of the best priced unselected trees
                   and removals of the worst priced selected ones, in several
                   sizes (M3-EDITS uses only this phase)
  recombination    intersection, union and symmetric difference of elite
                   selections
  subcube          exact enumeration of 2^11 settings of 11 coordinates chosen
                   by price, the others fixed
  continuous       coefficients in [0, 1] on an active list of trees (others
                   fixed), smoothed utility with a free threshold, L-BFGS-B at
                   three temperatures, deterministic and random rounding
"""

from __future__ import annotations

import time

import numpy as np

from .localsearch import Tracker, values_of


def _eval(prof, X):
    X = np.atleast_2d(np.asarray(X, dtype=np.int64))
    return values_of(prof.A @ X.T, prof.w, prof.Q)


def residual_prices(prof, x, t, window=None, groups=8):
    s = prof.A @ x
    order = np.argsort(-s, kind="stable")
    N = len(s)
    pos_t = int(np.searchsorted(-s[order], -t, side="right"))     # rows with s >= t come first
    W = window or min(N, max(100, N // 5))
    lo, hi = max(0, pos_t - W // 2), min(N, pos_t + W // 2)
    rows = order[lo:hi]
    if len(rows) == 0:
        return np.zeros(prof.m)
    dist = np.abs(np.arange(lo, hi) - pos_t)
    k = 1.0 - dist / (W / 2 + 1)
    aw = np.abs(prof.w[rows]).astype(np.float64)
    y = (prof.w[rows] > 0).astype(np.float64)
    r = np.zeros(len(rows))
    for g in np.array_split(np.arange(len(rows)), groups):
        if len(g) == 0:
            continue
        yb = (aw[g] * y[g]).sum() / max(1e-12, aw[g].sum())
        r[g] = k[g] * aw[g] * (y[g] - yb)
    return prof.A[rows].astype(np.float64).T @ r


def edits(prof, tr: Tracker, deadline, sizes=(1, 2, 3, 4, 6, 8)):
    """Improve by simultaneous edits until no proposal improves."""
    n_acc = 0
    while time.perf_counter() < deadline and not tr.go:
        x = tr.x
        price = residual_prices(prof, x, tr.t)
        sel = np.flatnonzero(x == 1)
        uns = np.flatnonzero(x == 0)
        add = uns[np.argsort(-price[uns], kind="stable")]
        rem = sel[np.argsort(price[sel], kind="stable")]
        cands = []
        for s in sizes:
            for a, r in ((s, 0), (0, s), (s, s), (s, max(1, s // 2)), (max(1, s // 2), s)):
                if a > len(add) or r > len(rem):
                    continue
                y = x.copy()
                y[add[:a]] = 1
                y[rem[:r]] = 0
                if y.any():
                    cands.append(y)
        if not cands:
            return n_acc
        X = np.unique(np.array(cands), axis=0)
        v, t = _eval(prof, X)
        k = int(np.argmax(v))
        if v[k] <= tr.best:
            return n_acc
        tr.offer(X[k], v[k], t[k], "edits")
        n_acc += 1
    return n_acc


def recombine(prof, elite, tr: Tracker):
    cands = []
    for i in range(len(elite)):
        for j in range(i + 1, len(elite)):
            a, b = elite[i], elite[j]
            for y in (a & b, a | b, a ^ b):
                if y.any():
                    cands.append(y)
    if not cands:
        return False
    X = np.unique(np.array(cands), axis=0)
    v, t = _eval(prof, X)
    k = int(np.argmax(v))
    if v[k] > tr.best:
        tr.offer(X[k], v[k], t[k], "recombination")
        return True
    return False


def subcube(prof, tr: Tracker, size=11):
    x = tr.x
    price = residual_prices(prof, x, tr.t)
    sel = np.flatnonzero(x == 1)
    uns = np.flatnonzero(x == 0)
    a = list(uns[np.argsort(-price[uns], kind="stable")][: (size + 1) // 2])
    r = list(sel[np.argsort(price[sel], kind="stable")][: size - len(a)])
    J = np.array((a + r + [j for j in np.argsort(-np.abs(price)) if j not in a and j not in r])[:min(size, prof.m)])
    nJ = len(J)
    bits = ((np.arange(2 ** nJ)[:, None] >> np.arange(nJ)[None, :]) & 1).astype(np.int64)
    base = prof.A @ x - prof.A[:, J] @ x[J]
    best_v, best = tr.best, None
    for c in range(0, len(bits), 256):
        B = bits[c:c + 256]
        v, t = values_of(base[:, None] + prof.A[:, J] @ B.T, prof.w, prof.Q)
        k = int(np.argmax(v))
        if v[k] > best_v:
            best_v, best = int(v[k]), (B[k], int(t[k]))
    if best is not None:
        y = x.copy()
        y[J] = best[0]
        if y.any():
            tr.offer(y, best_v, best[1], "subcube")
            return True
    return False


def continuous(prof, tr: Tracker, rng, deadline, active=24, draws=20):
    from scipy.optimize import minimize
    x = tr.x
    price = residual_prices(prof, x, tr.t)
    J = np.argsort(-np.abs(price), kind="stable")[:min(active, prof.m)]
    A = prof.A.astype(np.float64)
    scale = max(1.0, float(A.max()) * max(1, x.sum()))
    base = (A @ x - A[:, J] @ x[J]) / scale
    AJ = A[:, J] / scale
    w = prof.w.astype(np.float64) / max(1.0, float(np.abs(prof.w).sum()))
    s0 = A @ x / scale
    tau0 = float(tr.t) / scale
    z = np.r_[x[J].astype(np.float64), tau0]
    sd = max(1e-6, float(np.std(s0)))
    cands = []
    for ratio in (0.1, 0.03, 0.01):
        if time.perf_counter() >= deadline:
            break
        T = ratio * sd

        def f(v):
            c, tau = v[:-1], v[-1]
            s = base + AJ @ c
            e = np.clip((s - tau) / T, -60, 60)
            sig = 1.0 / (1.0 + np.exp(-e))
            g = sig * (1 - sig) / T
            val = -(w * sig).sum()
            gc = -(AJ.T @ (w * g))
            gt = (w * g).sum()
            return val, np.r_[gc, gt]
        r = minimize(f, z, jac=True, method="L-BFGS-B", bounds=[(0, 1)] * len(J) + [(None, None)],
                     options={"maxiter": 60})
        z = r.x
        c = np.clip(z[:-1], 0, 1)
        for cut in (0.25, 0.5, 0.75):
            y = x.copy()
            y[J] = (c >= cut).astype(np.int64)
            cands.append(y)
        for _ in range(draws):
            y = x.copy()
            y[J] = (rng.random(len(J)) < c).astype(np.int64)
            cands.append(y)
    cands = [y for y in cands if y.any()]
    if not cands:
        return False
    X = np.unique(np.array(cands), axis=0)
    v, t = _eval(prof, X)
    k = int(np.argmax(v))
    if v[k] > tr.best:
        tr.offer(X[k], v[k], t[k], "continuous")
        return True
    return False


def run(prof, tr: Tracker, guides, deadline, rng, full=True) -> dict:
    elite = [tr.x.copy()] + [g.copy() for g in guides[:7]]
    info = {"ciclos": 0, "edicoes": 0, "recombinacoes": 0, "subcubos": 0, "continuas": 0, "perturbacoes": 0}
    while time.perf_counter() < deadline and not tr.go:
        before = tr.best
        info["edicoes"] += edits(prof, tr, deadline)
        if full and not tr.go and time.perf_counter() < deadline:
            info["recombinacoes"] += recombine(prof, elite, tr)
        if full and not tr.go and time.perf_counter() < deadline:
            info["subcubos"] += subcube(prof, tr)
        if full and not tr.go and time.perf_counter() < deadline:
            info["continuas"] += continuous(prof, tr, rng, deadline)
        info["ciclos"] += 1
        if not any((tr.x == e).all() for e in elite):
            elite.append(tr.x.copy())
            elite = elite[-8:]
        if tr.best <= before and time.perf_counter() < deadline:
            # perturb the incumbent and walk on from there with edits only
            y = tr.x.copy()
            for j in rng.choice(prof.m, size=min(3, prof.m), replace=False):
                y[j] = 1 - y[j]
            if not y.any():
                continue
            info["perturbacoes"] += 1
            v, t = _eval(prof, y)
            sub = Tracker(prof, tr.K, tr.t0)
            sub.offer(y, v[0], t[0], "perturbation")
            edits(prof, sub, deadline)
            tr.offer(sub.x, sub.best, sub.t, "edits")
            elite.append(sub.x.copy())
            elite = elite[-8:]
    return info
