"""Pair bound by maximum weight closure, computed by flow (specification Section 4.2).

Network: source -> p with capacity w_p, p -> n without limit for every forced
pair, n -> sink with capacity c_n = |w_n|. Then

    H_par(Q) = H_free - (maximum flow),

and every feasible flow of value v proves max_{x in Q} F(x) <= H_free - v.

A feasible flow is an integer matrix f >= 0 over forced pairs with row sums at
most w_p and column sums at most c_n. Only the flow is kept, never the cut.

The algorithm is Dinic's (shortest augmenting paths by phases). It always holds
a feasible flow, so it can stop anywhere: at the target tau = H_free - K (the
last augmentation is truncated so that the value is exactly tau), at a phase
boundary when a deadline passes, or at the maximum. Preflow algorithms are
excluded on purpose: an interrupted preflow is not a proof.

The flow passed in is used as the starting point (inherited flow): since forced
pairs only grow when columns are fixed, the flow of a parent is feasible in
every child.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from numba import njit


@njit(cache=True)
def _phase(forced, w, c, f, out_p, in_n, limit):
    """One Dinic phase: BFS levels, then a blocking flow by DFS with current-arc
    pointers. Returns (gain, sink_reachable). The gain never exceeds limit."""
    P, Q = forced.shape
    lvp = np.full(P, -1, np.int64)
    lvn = np.full(Q, -1, np.int64)
    qtype = np.empty(P + Q, np.int64)
    qidx = np.empty(P + Q, np.int64)
    head = 0
    tail = 0
    for p in range(P):
        if w[p] - out_p[p] > 0:
            lvp[p] = 1
            qtype[tail] = 0
            qidx[tail] = p
            tail += 1
    tlevel = -1
    while head < tail:
        t = qtype[head]
        i = qidx[head]
        head += 1
        if t == 0:
            lev = lvp[i]
            if tlevel >= 0 and lev + 1 >= tlevel:
                continue
            for n in range(Q):
                if forced[i, n] and lvn[n] < 0:
                    lvn[n] = lev + 1
                    qtype[tail] = 1
                    qidx[tail] = n
                    tail += 1
        else:
            lev = lvn[i]
            if c[i] - in_n[i] > 0 and tlevel < 0:
                tlevel = lev + 1
            if tlevel >= 0 and lev + 1 >= tlevel:
                continue
            for p in range(P):
                if f[p, i] > 0 and lvp[p] < 0:
                    lvp[p] = lev + 1
                    qtype[tail] = 0
                    qidx[tail] = p
                    tail += 1
    if tlevel < 0:
        return 0, False
    itp = np.zeros(P, np.int64)
    itn = np.zeros(Q, np.int64)
    stype = np.empty(P + Q + 1, np.int64)
    sidx = np.empty(P + Q + 1, np.int64)
    gain = 0
    for start in range(P):
        if lvp[start] != 1:
            continue
        while gain < limit and w[start] - out_p[start] > 0 and lvp[start] == 1:
            depth = 0
            stype[0] = 0
            sidx[0] = start
            found = False
            while depth >= 0:
                t = stype[depth]
                i = sidx[depth]
                advanced = False
                if t == 0:
                    while itp[i] < Q:
                        n = itp[i]
                        if forced[i, n] and lvn[n] == lvp[i] + 1:
                            depth += 1
                            stype[depth] = 1
                            sidx[depth] = n
                            advanced = True
                            break
                        itp[i] += 1
                else:
                    if lvn[i] + 1 == tlevel and c[i] - in_n[i] > 0:
                        found = True
                        break
                    while itn[i] < P:
                        p = itn[i]
                        if f[p, i] > 0 and lvp[p] == lvn[i] + 1:
                            depth += 1
                            stype[depth] = 0
                            sidx[depth] = p
                            advanced = True
                            break
                        itn[i] += 1
                if not advanced:
                    # Dead end: remove the node from the level graph and step back.
                    if t == 0:
                        lvp[i] = -1
                    else:
                        lvn[i] = -1
                    depth -= 1
                    if depth >= 0:
                        if stype[depth] == 0:
                            itp[sidx[depth]] += 1
                        else:
                            itn[sidx[depth]] += 1
            if not found:
                break
            # Path: p0 n0 p1 n1 ... nk (alternating, starts with a positive).
            b = w[start] - out_p[start]
            last = sidx[depth]
            r = c[last] - in_n[last]
            if r < b:
                b = r
            k = 1
            while k + 1 <= depth:
                # reverse arc n_{k} -> p_{k+1}: stored at (p, n) = (sidx[k+1], sidx[k])
                fv = f[sidx[k + 1], sidx[k]]
                if fv < b:
                    b = fv
                k += 2
            if limit - gain < b:
                b = limit - gain
            out_p[start] += b
            in_n[last] += b
            # Arcs join consecutive path nodes: k = 0 .. depth - 1.
            k = 0
            while k < depth:
                if k % 2 == 0:
                    f[sidx[k], sidx[k + 1]] += b          # forward p_k -> n_k
                else:
                    f[sidx[k + 1], sidx[k]] -= b          # reverse n_k -> p_{k+1}
                k += 1
            gain += b
        if gain >= limit:
            break
    return gain, True


@dataclass
class FlowResult:
    value: int          # value of the feasible flow held at the end
    maximal: bool       # True when no augmenting path is left
    reached: bool       # True when the target was reached
    timed_out: bool     # True when the deadline stopped the computation
    phases: int
    seconds: float


def augment(forced: np.ndarray, w: np.ndarray, c: np.ndarray, f: np.ndarray,
            target: int | None = None, deadline: float | None = None) -> FlowResult:
    """Augment the feasible flow f (modified in place) on the network of the
    forced mask until it is maximal or reaches the target value. The deadline,
    a time.perf_counter() value, is checked between phases only."""
    start = time.perf_counter()
    out_p = f.sum(axis=1).astype(np.int64)
    in_n = f.sum(axis=0).astype(np.int64)
    value = int(out_p.sum())
    phases = 0
    big = np.iinfo(np.int64).max
    while True:
        if target is not None and value >= target:
            return FlowResult(value, False, True, False, phases, time.perf_counter() - start)
        if deadline is not None and time.perf_counter() > deadline:
            return FlowResult(value, False, False, True, phases, time.perf_counter() - start)
        limit = big if target is None else target - value
        gain, reachable = _phase(forced, w, c, f, out_p, in_n, limit)
        phases += 1
        value += int(gain)
        if not reachable:
            reached = target is not None and value >= target
            return FlowResult(value, True, reached, False, phases, time.perf_counter() - start)


def check_feasible(f: np.ndarray, forced: np.ndarray, w: np.ndarray, c: np.ndarray) -> bool:
    """f is a feasible flow: nonnegative integers, only on forced pairs, within capacities."""
    return bool((f >= 0).all() and not (f[~forced] != 0).any()
                and (f.sum(axis=1) <= w).all() and (f.sum(axis=0) <= c).all())
