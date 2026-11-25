"""Primal searches of the study of 24/11/2026 (our implementation of two
external proposals, written from their descriptions). Every candidate is
evaluated exactly: integer scores, best threshold over the distinct scores,
tied profiles together.

  start          best of the frozen W2 witness and an archive of selections of
                 the same pool (W2 witnesses of the other pilot queries of the
                 same register, padded with zeros), re-evaluated on the target
  block_search   (method 1) tabu search restricted to a block J of columns, the
                 contribution of the columns outside J kept exactly; blocks
                 drawn at random or guided (best single flips, least used
                 columns, random ones); restarts from the best rule
  margin_starts  (method 1) LP of margin on the shifted and scaled scores,
                 rounded by fixed cuts and Bernoulli draws
  relink_search  (method 2) path relinking from the incumbent towards each
                 archived guide and back, then the exact best rule of the
                 Hamming ball of radius 2 around the incumbent, repeated while
                 it improves
"""

from __future__ import annotations

import time

import numpy as np


def values_of(S: np.ndarray, w: np.ndarray, Q: int) -> tuple[np.ndarray, np.ndarray]:
    """F and a best threshold for every column of the score matrix S (N, B)."""
    order = np.argsort(-S, axis=0, kind="stable")
    Ss = np.take_along_axis(S, order, axis=0)
    cum = np.cumsum(w[order], axis=0)
    last = np.ones_like(Ss, dtype=bool)
    last[:-1] = Ss[1:] != Ss[:-1]
    W = np.where(last, cum, np.iinfo(np.int64).min)
    k = np.argmax(W, axis=0)
    cols = np.arange(S.shape[1])
    best = W[k, cols]
    return np.maximum(best, 0).astype(np.int64), np.where(best > 0, Ss[k, cols], Q + 1).astype(np.int64)


def value(prof, x) -> tuple[int, int]:
    v, t = values_of((prof.A @ np.asarray(x, dtype=np.int64))[:, None], prof.w, prof.Q)
    return int(v[0]), int(t[0])


def archive(q: dict, queries: dict, m: int) -> list[np.ndarray]:
    """W2 witnesses of the other queries built from the same register and with
    at most m columns, padded with zeros to m."""
    out, seen = [], set()
    key = (q.get("base"), q.get("semente_celula"), q.get("tipo_pool"), q.get("registro"))
    for o in queries.values():
        if o["query_id"] == q["query_id"] or (o.get("base"), o.get("semente_celula"), o.get("tipo_pool"),
                                               o.get("registro")) != key:
            continue
        x = list(o["testemunha_W2"]["x"])
        if len(x) > m:
            continue
        x = np.array(x + [0] * (m - len(x)), dtype=np.int64)
        b = x.tobytes()
        if b not in seen and x.any():
            seen.add(b)
            out.append(x)
    return out


class Tracker:
    """Best rule found, time to the first GO, and the stage that produced it."""

    def __init__(self, prof, K, t0):
        self.prof, self.K, self.t0 = prof, K, t0
        self.best, self.x, self.t, self.stage = -1, None, None, None
        self.t_go, self.trace = None, []

    def offer(self, x, v, t, stage):
        if v > self.best:
            self.best, self.x, self.t, self.stage = int(v), np.array(x, dtype=np.int64), int(t), stage
            self.trace.append((round(time.perf_counter() - self.t0, 3), stage, int(v)))
            if v >= self.K + 1 and self.t_go is None:
                self.t_go = time.perf_counter() - self.t0
        return self.go

    @property
    def go(self):
        return self.best >= self.K + 1


def start(prof, q, queries, tr: Tracker) -> dict:
    x0 = np.asarray(q["testemunha_W2"]["x"], dtype=np.int64)
    v0, t0 = value(prof, x0)
    tr.offer(x0, v0, t0, "W2")
    arch = archive(q, queries, prof.m)
    best_arch = None
    if arch:
        X = np.array(arch)
        v, t = values_of(prof.A @ X.T, prof.w, prof.Q)
        k = int(np.argmax(v))
        best_arch = int(v[k])
        tr.offer(X[k], v[k], t[k], "archive")
    return {"L_W2": v0, "L_arquivo": best_arch, "tamanho_arquivo": len(arch), "guias": arch}


def _flip_values(prof, s, x, cols):
    """Values of flipping each column of cols from the selection with scores s."""
    sign = 1 - 2 * x[cols]
    S = s[:, None] + prof.A[:, cols] * sign[None, :]
    return values_of(S, prof.w, prof.Q)


def block_search(prof, x, tr: Tracker, deadline, rng, mode="random", block=None, tenure=None,
                 stall_blocks=5) -> dict:
    m = prof.m
    b = block or max(4, min(32, m // 3))
    b = min(b, m)
    ten = tenure or max(2, b // 4)
    x = np.array(x, dtype=np.int64)
    s = prof.A @ x
    cur, _ = value(prof, x)
    tabu = np.zeros(m, dtype=np.int64)
    usage = np.zeros(m, dtype=np.int64)
    it = blocks = stall = restarts = evals = 0
    while time.perf_counter() < deadline and not tr.go:
        if mode == "guided":
            v, _ = _flip_values(prof, s, x, np.arange(m))
            evals += m
            order = np.argsort(-v, kind="stable")
            pick = list(order[: b // 2])
            for j in np.argsort(usage, kind="stable"):
                if len(pick) >= b // 2 + b // 4:
                    break
                if j not in pick:
                    pick.append(int(j))
            rest = [j for j in rng.permutation(m) if j not in pick]
            J = np.array(pick + rest[: b - len(pick)], dtype=np.int64)
        else:
            J = rng.choice(m, size=b, replace=False)
        before = tr.best
        for _ in range(2 * b):
            if time.perf_counter() >= deadline:
                break
            v, t = _flip_values(prof, s, x, J)
            evals += len(J)
            ok = (tabu[J] <= it) | (v > tr.best)
            if not ok.any():
                ok[:] = True
            cand = np.flatnonzero(ok)
            top = cand[v[cand] == v[cand].max()]
            k = int(rng.choice(top))
            j = int(J[k])
            s = s + prof.A[:, j] * (1 - 2 * x[j])
            x[j] = 1 - x[j]
            cur = int(v[k])
            tabu[j] = it + ten
            usage[j] += 1
            it += 1
            if tr.offer(x, cur, t[k], f"block-{mode}"):
                break
        blocks += 1
        stall = 0 if tr.best > before else stall + 1
        if stall >= stall_blocks:
            x = tr.x.copy()
            for j in rng.choice(m, size=min(3, m), replace=False):
                x[j] = 1 - x[j]
            s = prof.A @ x
            stall = 0
            restarts += 1
    return {"blocos": blocks, "movimentos": it, "reinicios": restarts, "avaliacoes": evals, "tamanho_bloco": b}


def margin_starts(prof, tr: Tracker, deadline, rng, margins=(1.0, 0.25, 3.0), draws=40) -> dict:
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix, hstack, identity
    A = prof.A.astype(np.float64)
    Bm = A - A.min(axis=0, keepdims=True)
    scale = max(1.0, float(Bm.max()))
    Bm /= scale
    N, m = Bm.shape
    g = np.where(prof.w > 0, 1.0, -1.0)
    # rows: -g_i (B_i u - tau) - xi_i <= -gamma
    left = coo_matrix(np.hstack([-g[:, None] * Bm, g[:, None]]))
    A_ub = hstack([left, -identity(N, format="coo")]).tocsc()
    c = np.r_[np.zeros(m + 1), np.abs(prof.w).astype(np.float64)]
    bounds = [(0, 1)] * m + [(None, None)] + [(0, None)] * N
    info = {"lps": 0, "candidatas": 0, "t_lp_s": 0.0, "L_margem": None}
    for gamma in margins:
        left_t = deadline - time.perf_counter()
        if left_t <= 0.5 or tr.go:
            break
        t = time.perf_counter()
        r = linprog(c, A_ub=A_ub, b_ub=np.full(N, -gamma), bounds=bounds, method="highs",
                    options={"time_limit": max(0.5, left_t - 0.2)})
        info["t_lp_s"] += time.perf_counter() - t
        info["lps"] += 1
        if r.x is None:
            continue
        u = np.clip(r.x[:m], 0, 1)
        cands = [(u >= cut).astype(np.int64) for cut in (0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99)]
        cands += [(rng.random(m) < u).astype(np.int64) for _ in range(draws)]
        cands = [x for x in cands if x.any()]
        if not cands:
            continue
        X = np.unique(np.array(cands), axis=0)
        v, th = values_of(prof.A @ X.T, prof.w, prof.Q)
        info["candidatas"] += len(X)
        k = int(np.argmax(v))
        info["L_margem"] = max(info["L_margem"] or -1, int(v[k]))
        tr.offer(X[k], v[k], th[k], "margin")
    return info


def _ball2(prof, x):
    """Exact best rule of the Hamming ball of radius 2 around x."""
    m = prof.m
    s = prof.A @ x
    sign = 1 - 2 * x
    D = prof.A * sign[None, :]
    best_v, best_t = value(prof, x)
    best_x = x.copy()
    v, t = values_of(s[:, None] + D, prof.w, prof.Q)
    k = int(np.argmax(v))
    if v[k] > best_v:
        best_v, best_t, best_x = int(v[k]), int(t[k]), x.copy()
        best_x[k] = 1 - best_x[k]
    jj, hh = np.triu_indices(m, 1)
    for a in range(0, len(jj), 256):
        J, Hh = jj[a:a + 256], hh[a:a + 256]
        v, t = values_of(s[:, None] + D[:, J] + D[:, Hh], prof.w, prof.Q)
        k = int(np.argmax(v))
        if v[k] > best_v:
            best_v, best_t = int(v[k]), int(t[k])
            best_x = x.copy()
            best_x[J[k]] = 1 - best_x[J[k]]
            best_x[Hh[k]] = 1 - best_x[Hh[k]]
    return best_x, best_v, best_t, 1 + m + len(jj)


def _relink(prof, a, g, tr, deadline):
    """Walk from a to g flipping, at each step, the differing column with the best value."""
    x = a.copy()
    s = prof.A @ x
    diff = list(np.flatnonzero(x != g))
    best = (-1, None, None)
    evals = 0
    while len(diff) > 1 and time.perf_counter() < deadline:
        cols = np.array(diff)
        v, t = _flip_values(prof, s, x, cols)
        evals += len(cols)
        k = int(np.argmax(v))
        j = int(cols[k])
        s = s + prof.A[:, j] * (1 - 2 * x[j])
        x[j] = 1 - x[j]
        diff.remove(j)
        if v[k] > best[0]:
            best = (int(v[k]), x.copy(), int(t[k]))
        if tr.offer(x, v[k], t[k], "relinking"):
            break
    return best, evals


def relink_search(prof, guides, tr: Tracker, deadline) -> dict:
    info = {"caminhos": 0, "bolas": 0, "avaliacoes": 0, "guias": len(guides)}
    scored = []
    if guides:
        X = np.array(guides)
        v, _ = values_of(prof.A @ X.T, prof.w, prof.Q)
        scored = [X[k] for k in np.argsort(-v, kind="stable")]

    def polish():
        while time.perf_counter() < deadline and not tr.go:
            bx, bv, bt, n = _ball2(prof, tr.x)
            info["bolas"] += 1
            info["avaliacoes"] += n
            if bv <= tr.best:
                info["bola_maxima_final"] = int(bv)
                return
            tr.offer(bx, bv, bt, "ball-2")
    polish()
    for g in scored:
        if time.perf_counter() >= deadline or tr.go:
            break
        if (g == tr.x).all():
            continue
        before = tr.best
        for a, b in ((tr.x.copy(), g), (g, tr.x.copy())):
            _, n = _relink(prof, a, b, tr, deadline)
            info["caminhos"] += 1
            info["avaliacoes"] += n
            if tr.go:
                break
        if tr.best > before:
            polish()
    return info


def ball_search(prof, tr: Tracker, deadline, radius=3, batch=256) -> dict:
    """(method 5) Exact best rule of the Hamming ball of the given radius around
    the incumbent, repeated while it improves; a ball cut by the time limit is
    recorded as incomplete."""
    import itertools
    m = prof.m
    info = {"bolas": 0, "avaliacoes": 0, "bola_completa": True}
    while time.perf_counter() < deadline and not tr.go:
        x = tr.x.copy()
        s = prof.A @ x
        D = prof.A * (1 - 2 * x)[None, :]
        best = (tr.best, None, None)
        complete = True
        for r in range(1, radius + 1):
            combos = itertools.combinations(range(m), r)
            while True:
                chunk = list(itertools.islice(combos, batch))
                if not chunk:
                    break
                if time.perf_counter() >= deadline:
                    complete = False
                    break
                C = np.array(chunk, dtype=np.int64)
                S = s[:, None] + D[:, C].sum(axis=2)
                v, t = values_of(S, prof.w, prof.Q)
                info["avaliacoes"] += len(C)
                k = int(np.argmax(v))
                if v[k] > best[0]:
                    best = (int(v[k]), C[k], int(t[k]))
            if not complete:
                break
        info["bolas"] += 1
        info["bola_completa"] = complete
        if best[1] is None:
            info["bola_maxima_final"] = int(tr.best)
            return info
        y = x.copy()
        y[best[1]] = 1 - y[best[1]]
        tr.offer(y, best[0], best[2], f"ball-{radius}")
    return info
