"""Pair bound by maximum weight closure, computed by flow (specification Section 4.2).

Network: source -> p with capacity w_p, p -> n without limit for every forced
pair, n -> sink with capacity c_n = |w_n|. Then

    H_par(Q) = H_free - (maximum flow),

and every feasible flow of value v proves max_{x in Q} F(x) <= H_free - v.

A feasible flow is an integer matrix f >= 0 over forced pairs with row sums at
most w_p and column sums at most c_n. Only the flow is kept, never the cut.

The network is read straight from the contrast matrix M of opf.pairs: the pair
(p, n) is forced exactly when M[p, n] <= 0, so no mask is built at each node. A
boolean mask can be passed through as_contrast().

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
def _phase(M, w, c, f, out_p, in_n, limit):
    """One Dinic phase: BFS levels, then a blocking flow by DFS with current-arc
    pointers. Returns (gain, sink_reachable, augmenting_paths). The gain never
    exceeds limit. Pair (p, n) is forced when M[p, n] <= 0."""
    P, Q = M.shape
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
                if M[i, n] <= 0 and lvn[n] < 0:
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
        return 0, False, 0
    itp = np.zeros(P, np.int64)
    itn = np.zeros(Q, np.int64)
    stype = np.empty(P + Q + 1, np.int64)
    sidx = np.empty(P + Q + 1, np.int64)
    gain = 0
    paths = 0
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
                        if M[i, n] <= 0 and lvn[n] == lvp[i] + 1:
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
            paths += 1
        if gain >= limit:
            break
    return gain, True, paths


@dataclass
class FlowResult:
    value: int          # value of the feasible flow held at the end
    maximal: bool       # True when no augmenting path is left
    reached: bool       # True when the target was reached
    timed_out: bool     # True when the deadline stopped the computation
    phases: int         # residual searches (one BFS per phase)
    paths: int          # augmenting paths applied
    seconds: float


def as_contrast(forced: np.ndarray) -> np.ndarray:
    """A boolean mask of forced pairs written as a contrast matrix (0 forced, 1 not)."""
    return np.where(forced, 0, 1).astype(np.int8)


def augment(M: np.ndarray, w: np.ndarray, c: np.ndarray, f: np.ndarray,
            target: int | None = None, deadline: float | None = None) -> FlowResult:
    """Augment the feasible flow f (modified in place) on the network of the
    pairs with M <= 0 until it is maximal or reaches the target value. The
    deadline, a time.perf_counter() value, is checked between phases only."""
    start = time.perf_counter()
    out_p = f.sum(axis=1).astype(np.int64)
    in_n = f.sum(axis=0).astype(np.int64)
    value = int(out_p.sum())
    phases = paths = 0
    big = np.iinfo(np.int64).max
    while True:
        if target is not None and value >= target:
            return FlowResult(value, False, True, False, phases, paths, time.perf_counter() - start)
        if deadline is not None and time.perf_counter() > deadline:
            return FlowResult(value, False, False, True, phases, paths, time.perf_counter() - start)
        limit = big if target is None else target - value
        gain, reachable, n_paths = _phase(M, w, c, f, out_p, in_n, limit)
        phases += 1
        paths += int(n_paths)
        value += int(gain)
        if not reachable:
            reached = target is not None and value >= target
            return FlowResult(value, True, reached, False, phases, paths, time.perf_counter() - start)


def check_feasible(f: np.ndarray, forced: np.ndarray, w: np.ndarray, c: np.ndarray) -> bool:
    """f is a feasible flow: nonnegative integers, only on forced pairs, within capacities."""
    return bool((f >= 0).all() and not (f[~forced] != 0).any()
                and (f.sum(axis=1) <= w).all() and (f.sum(axis=0) <= c).all())


# ---------------------------------------------------------------------------
# Sparse version: the network is the list of forced pairs only.
#
# Forced pairs are few compared with N+ x N- (a few thousand out of ten million
# in a register the size of Taiwan), so the D-sub keeps the arcs of the current
# subcube as sorted keys p * Q + n with one flow value per arc. Copies and
# residual searches then cost O(arcs) instead of O(N+ x N-). The augmenting path
# rule, the target and the stop conditions are those of the dense version, so
# every flow value, and therefore every bound and every closing decision, is the
# same; only the flow chosen among maximal ones may differ.
# ---------------------------------------------------------------------------

@njit(cache=True)
def _sparse_phase(P, Q, rowptr, arc_n, colptr, colarc, arc_p, w, c, f, out_p, in_n, limit):
    lvp = np.full(P, -1, np.int64)
    lvn = np.full(Q, -1, np.int64)
    qtype = np.empty(P + Q, np.int64)
    qidx = np.empty(P + Q, np.int64)
    head = 0
    tail = 0
    for p in range(P):
        if w[p] - out_p[p] > 0 and rowptr[p + 1] > rowptr[p]:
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
            for a in range(rowptr[i], rowptr[i + 1]):
                n = arc_n[a]
                if lvn[n] < 0:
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
            for k in range(colptr[i], colptr[i + 1]):
                a = colarc[k]
                p = arc_p[a]
                if f[a] > 0 and lvp[p] < 0:
                    lvp[p] = lev + 1
                    qtype[tail] = 0
                    qidx[tail] = p
                    tail += 1
    if tlevel < 0:
        return 0, False, 0
    itp = rowptr[:-1].copy()
    itn = colptr[:-1].copy()
    snode = np.empty(P + Q + 1, np.int64)
    stype = np.empty(P + Q + 1, np.int64)
    sarc = np.empty(P + Q + 1, np.int64)      # arc used to enter the node at this depth
    gain = 0
    paths = 0
    for start in range(P):
        if lvp[start] != 1:
            continue
        while gain < limit and w[start] - out_p[start] > 0 and lvp[start] == 1:
            depth = 0
            stype[0] = 0
            snode[0] = start
            found = False
            while depth >= 0:
                t = stype[depth]
                i = snode[depth]
                advanced = False
                if t == 0:
                    while itp[i] < rowptr[i + 1]:
                        a = itp[i]
                        n = arc_n[a]
                        if lvn[n] == lvp[i] + 1:
                            depth += 1
                            stype[depth] = 1
                            snode[depth] = n
                            sarc[depth] = a
                            advanced = True
                            break
                        itp[i] += 1
                else:
                    if lvn[i] + 1 == tlevel and c[i] - in_n[i] > 0:
                        found = True
                        break
                    while itn[i] < colptr[i + 1]:
                        a = colarc[itn[i]]
                        p = arc_p[a]
                        if f[a] > 0 and lvp[p] == lvn[i] + 1:
                            depth += 1
                            stype[depth] = 0
                            snode[depth] = p
                            sarc[depth] = a
                            advanced = True
                            break
                        itn[i] += 1
                if not advanced:
                    if t == 0:
                        lvp[i] = -1
                    else:
                        lvn[i] = -1
                    depth -= 1
                    if depth >= 0:
                        if stype[depth] == 0:
                            itp[snode[depth]] += 1
                        else:
                            itn[snode[depth]] += 1
            if not found:
                break
            b = w[start] - out_p[start]
            last = snode[depth]
            r = c[last] - in_n[last]
            if r < b:
                b = r
            k = 2
            while k <= depth:                    # reverse arcs enter positives at even depths
                if f[sarc[k]] < b:
                    b = f[sarc[k]]
                k += 2
            if limit - gain < b:
                b = limit - gain
            out_p[start] += b
            in_n[last] += b
            k = 1
            while k <= depth:
                if k % 2 == 1:
                    f[sarc[k]] += b                  # forward arc p -> n
                else:
                    f[sarc[k]] -= b                  # reverse arc n -> p
                k += 1
            gain += b
            paths += 1
        if gain >= limit:
            break
    return gain, True, paths


@njit(cache=True)
def _sums(arc_p, arc_n, f, P, Q):
    out_p = np.zeros(P, np.int64)
    in_n = np.zeros(Q, np.int64)
    for a in range(f.size):
        out_p[arc_p[a]] += f[a]
        in_n[arc_n[a]] += f[a]
    return out_p, in_n


@njit(cache=True)
def _csr(keys, P, Q):
    """Arc endpoints and both CSR indices by counting (keys sorted, so arcs are
    already grouped by positive; the reverse index is a stable counting sort)."""
    E = keys.size
    arc_p = np.empty(E, np.int64)
    arc_n = np.empty(E, np.int64)
    rowptr = np.zeros(P + 1, np.int64)
    colptr = np.zeros(Q + 1, np.int64)
    for a in range(E):
        p = keys[a] // Q
        n = keys[a] - p * Q
        arc_p[a] = p
        arc_n[a] = n
        rowptr[p + 1] += 1
        colptr[n + 1] += 1
    for i in range(P):
        rowptr[i + 1] += rowptr[i]
    for i in range(Q):
        colptr[i + 1] += colptr[i]
    fill = colptr[:-1].copy()
    colarc = np.empty(E, np.int64)
    for a in range(E):
        n = arc_n[a]
        colarc[fill[n]] = a
        fill[n] += 1
    return arc_p, arc_n, rowptr, colptr, colarc


@njit(cache=True)
def _merge(a, b):
    """Union of two sorted, disjoint key arrays, sorted."""
    out = np.empty(a.size + b.size, np.int64)
    i = j = k = 0
    while i < a.size and j < b.size:
        if a[i] < b[j]:
            out[k] = a[i]
            i += 1
        else:
            out[k] = b[j]
            j += 1
        k += 1
    while i < a.size:
        out[k] = a[i]
        i += 1
        k += 1
    while j < b.size:
        out[k] = b[j]
        j += 1
        k += 1
    return out


class Arcs:
    """Forced pairs of one subcube as sorted keys p * Q + n, with CSR indices by
    positive (forward arcs) and by negative (reverse arcs)."""

    def __init__(self, keys: np.ndarray, P: int, Q: int):
        self.keys = np.ascontiguousarray(keys, dtype=np.int64)
        self.P, self.Q = P, Q
        self.arc_p, self.arc_n, self.rowptr, self.colptr, self.colarc = _csr(self.keys, P, Q)

    def __len__(self):
        return self.keys.size

    def extended(self, new_keys: np.ndarray) -> "Arcs":
        """These arcs plus new, disjoint ones (both sorted)."""
        return Arcs(_merge(self.keys, np.ascontiguousarray(new_keys, dtype=np.int64)), self.P, self.Q)

    def inherit(self, keys: np.ndarray, values: np.ndarray) -> np.ndarray:
        """Flow vector on these arcs from a flow given on a subset of them."""
        f = np.zeros(self.keys.size, dtype=np.int64)
        if keys.size:
            pos = np.searchsorted(self.keys, keys)
            if (pos >= self.keys.size).any() or (self.keys[np.minimum(pos, self.keys.size - 1)] != keys).any():
                raise AssertionError("an inherited arc is not forced in the child")
            f[pos] = values
        return f


def augment_arcs(arcs: Arcs, w: np.ndarray, c: np.ndarray, f: np.ndarray,
                 target: int | None = None, deadline: float | None = None) -> FlowResult:
    """augment() on the sparse network of the arcs; f holds one value per arc."""
    start = time.perf_counter()
    out_p, in_n = _sums(arcs.arc_p, arcs.arc_n, f, arcs.P, arcs.Q)
    value = int(out_p.sum())
    phases = paths = 0
    big = np.iinfo(np.int64).max
    while True:
        if target is not None and value >= target:
            return FlowResult(value, False, True, False, phases, paths, time.perf_counter() - start)
        if deadline is not None and time.perf_counter() > deadline:
            return FlowResult(value, False, False, True, phases, paths, time.perf_counter() - start)
        limit = big if target is None else target - value
        gain, reachable, n_paths = _sparse_phase(arcs.P, arcs.Q, arcs.rowptr, arcs.arc_n, arcs.colptr,
                                                 arcs.colarc, arcs.arc_p, w, c, f, out_p, in_n, limit)
        phases += 1
        paths += int(n_paths)
        value += int(gain)
        if not reachable:
            reached = target is not None and value >= target
            return FlowResult(value, True, reached, False, phases, paths, time.perf_counter() - start)
