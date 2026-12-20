"""Smoothed utility search (written in our code from the description of the
external proposal of 24/11/2026, tested earlier with the authors' code).

The selection is relaxed to u in [0, 1]^m, the scores are divided by a common
factor and the indicator 1[s >= t] is replaced by a sigmoid at three decreasing
temperatures; L-BFGS-B adjusts u and the threshold together. Starts: the
incumbent and random vectors of densities 0.2, 0.5, 0.8 (and mixtures with the
incumbent). Each continuous vector proposes binary selections by prefixes of
its largest coordinates and by Bernoulli draws; every proposal is evaluated
exactly (integer scores, best threshold). The last 20% of the time goes to the
exact radius-2 ball around the best rules. The continuous value never enters
a verdict.
"""

from __future__ import annotations

import time

import numpy as np

from .localsearch import Tracker, _ball2, values_of


def run(prof, tr: Tracker, deadline, rng) -> dict:
    from scipy.optimize import minimize
    t0 = time.perf_counter()
    smooth_deadline = t0 + 0.8 * (deadline - t0)
    m = prof.m
    A = prof.A.astype(np.float64)
    scale = max(1.0, float(A.max()))
    M = A / scale
    w = prof.w.astype(np.float64) / max(1.0, float(np.abs(prof.w).sum()))
    x0 = tr.x.astype(np.float64)
    info = {"partidas": 0, "estagios": 0, "candidatas": 0, "bolas": 0}
    seen = set()

    def propose(u):
        order = np.argsort(-u, kind="stable")
        cands = []
        y = np.zeros(m, dtype=np.int64)
        for j in order:
            y[j] = 1
            cands.append(y.copy())
        for _ in range(12):
            cands.append((rng.random(m) < np.clip(u, 0, 1)).astype(np.int64))
        cands = [c for c in cands if c.any() and c.tobytes() not in seen]
        if not cands:
            return
        for c in cands:
            seen.add(c.tobytes())
        X = np.array(cands)
        v, t = values_of(prof.A @ X.T, prof.w, prof.Q)
        info["candidatas"] += len(X)
        k = int(np.argmax(v))
        tr.offer(X[k], v[k], t[k], "smooth")

    k = 0
    while time.perf_counter() < smooth_deadline and not tr.go:
        if k == 0:
            u = x0.copy()
        elif k % 4 == 0:
            u = 0.65 * tr.x + 0.35 * rng.random(m)
        else:
            dens = (0.2, 0.5, 0.8)[(k - 1) % 3]
            u = rng.beta(5 * dens, 5 * (1 - dens), size=m)
        k += 1
        info["partidas"] += 1
        s = M @ u
        sd = max(0.05, float(np.std(s)))
        z = np.r_[u, float(np.median(s))]
        for ratio in (0.12, 0.04, 0.015):
            if time.perf_counter() >= smooth_deadline or tr.go:
                break
            T = max(1e-4, ratio * sd)

            def f(v):
                uu, tau = v[:-1], v[-1]
                e = np.clip((M @ uu - tau) / T, -60, 60)
                sig = 1.0 / (1.0 + np.exp(-e))
                g = sig * (1 - sig) / T
                return -(w * sig).sum(), np.r_[-(M.T @ (w * g)), (w * g).sum()]
            r = minimize(f, z, jac=True, method="L-BFGS-B", bounds=[(0, 1)] * m + [(None, None)],
                         options={"maxiter": 28, "maxls": 12})
            if not np.all(np.isfinite(r.x)):
                break
            z = r.x
            info["estagios"] += 1
            propose(z[:-1])
    while time.perf_counter() < deadline and not tr.go:
        bx, bv, bt, _ = _ball2(prof, tr.x)
        info["bolas"] += 1
        if bv <= tr.best:
            break
        tr.offer(bx, bv, bt, "smooth-ball-2")
    return info
