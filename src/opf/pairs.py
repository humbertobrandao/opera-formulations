"""Forced pairs on a subcube (specification Section 4.1).

For a positive profile p and a negative profile n the contrast is
d = A_p - A_n, and s_p - s_n = d . x for every selection x. On the subcube
Q(F1, F0), with the columns of F1 fixed at 1, those of F0 at 0 and the others
free, the largest and smallest contrast are

    M_pn = sum_{j in F1} d_j + sum_{j free} max(d_j, 0)
    m_pn = sum_{j in F1} d_j + sum_{j free} min(d_j, 0)

The pair is forced when M_pn <= 0 (every rule of Q that flags p flags n), dead
when m_pn > 0 (p stays strictly above n on the whole region) and undecided
otherwise. Fixing a column never increases M and never decreases m, so forced
pairs only grow down the tree.

Updates, with d_j the contrast of column j:

    fix x_j = 1:  M += min(d_j, 0)    m += max(d_j, 0)
    fix x_j = 0:  M -= max(d_j, 0)    m -= min(d_j, 0)

Branching score (Section 5.3): sigma_j = sum of |d_j| over the pairs that are
not forced (M > 0), dead pairs included. It is kept as the total over all pairs
minus the part of the forced pairs, and the forced part is updated only when a
pair changes state, so dead pairs never need to be visited.

Both matrices are N+ x N-. They use int32 when m * max A fits, int64 otherwise.
The matrix of minima is kept only when asked for (it belongs to engineering
stage 2, Section 5.4). Every fixation can be undone exactly, in reverse order.
"""

from __future__ import annotations

import numpy as np
from numba import njit

from .instance import Profiles


@njit(cache=True)
def _apply(M, apos, aneg, sign, use_max):
    """M[p, n] += sign * g(apos[p] - aneg[n]), g = max(., 0) or min(., 0)."""
    P, Q = M.shape
    for p in range(P):
        ap = apos[p]
        for n in range(Q):
            d = ap - aneg[n]
            if use_max:
                if d > 0:
                    M[p, n] += sign * d
            else:
                if d < 0:
                    M[p, n] += sign * d


@njit(cache=True)
def _root(M, Apos, Aneg, use_max):
    """M at the root: sum over all columns of max(d_j, 0) (or min)."""
    P, Q = M.shape
    m = Apos.shape[1]
    for p in range(P):
        for n in range(Q):
            s = 0
            for j in range(m):
                d = Apos[p, j] - Aneg[n, j]
                if use_max:
                    if d > 0:
                        s += d
                else:
                    if d < 0:
                        s += d
            M[p, n] = s


@njit(cache=True)
def _apply_tracked(M, Apos, Aneg, j, sign, use_max, forced_abs):
    """Like _apply on column j, and when a pair enters (leaves) the forced set add
    (subtract) its |d| vector to forced_abs."""
    P, Q = M.shape
    m = Apos.shape[1]
    for p in range(P):
        ap = Apos[p, j]
        for n in range(Q):
            d = ap - Aneg[n, j]
            delta = 0
            if use_max:
                if d > 0:
                    delta = sign * d
            else:
                if d < 0:
                    delta = sign * d
            if delta != 0:
                before = M[p, n] <= 0
                M[p, n] += delta
                after = M[p, n] <= 0
                if before != after:
                    s = 1 if after else -1
                    for k in range(m):
                        x = Apos[p, k] - Aneg[n, k]
                        if x < 0:
                            x = -x
                        forced_abs[k] += s * x


@njit(cache=True)
def _forced_abs_root(M, Apos, Aneg, forced_abs):
    P, Q = M.shape
    m = Apos.shape[1]
    for p in range(P):
        for n in range(Q):
            if M[p, n] <= 0:
                for k in range(m):
                    x = Apos[p, k] - Aneg[n, k]
                    if x < 0:
                        x = -x
                    forced_abs[k] += x


@njit(cache=True)
def _newly_forced(M, apos, aneg, b):
    """Keys p * Q + n of the pairs that fixing a column at b would force, without
    changing M: x_j = 1 adds min(d, 0), x_j = 0 subtracts max(d, 0)."""
    P, Q = M.shape
    count = 0
    for p in range(P):
        for n in range(Q):
            if M[p, n] > 0:
                d = apos[p] - aneg[n]
                if b == 1:
                    if d < 0 and M[p, n] + d <= 0:
                        count += 1
                else:
                    if d > 0 and M[p, n] - d <= 0:
                        count += 1
    out = np.empty(count, np.int64)
    k = 0
    for p in range(P):
        for n in range(Q):
            if M[p, n] > 0:
                d = apos[p] - aneg[n]
                hit = False
                if b == 1:
                    hit = d < 0 and M[p, n] + d <= 0
                else:
                    hit = d > 0 and M[p, n] - d <= 0
                if hit:
                    out[k] = p * Q + n
                    k += 1
    return out


def total_abs_contrast(Apos: np.ndarray, Aneg: np.ndarray) -> np.ndarray:
    """sum_{p, n} |A_pj - A_nj| for every column j, by sorting (O((P + Q) log Q))."""
    m = Apos.shape[1]
    out = np.zeros(m, dtype=np.int64)
    for j in range(m):
        b = np.sort(Aneg[:, j])
        cum = np.concatenate([[0], np.cumsum(b)])
        a = Apos[:, j]
        k = np.searchsorted(b, a, side="right")          # negatives with value <= a
        below = a * k - cum[k]
        above = (cum[-1] - cum[k]) - a * (b.size - k)
        out[j] = int((below + above).sum())
    return out


def pair_dtype(prof: Profiles):
    """int32 when every contrast sum fits, int64 otherwise (Section 4.1)."""
    top = int(prof.A.max()) if prof.A.size else 0
    return np.int32 if prof.m * top < 2 ** 31 - 1 else np.int64


def predicted_bytes(n_pos: int, n_neg: int, itemsize: int = 4, with_min: bool = False) -> int:
    """Memory of the pair structures and of the flow, computed before allocating:
    matrix of maxima, optional matrix of minima, forced mask (1 byte per pair)
    and the flow (int64 per pair)."""
    pairs = n_pos * n_neg
    return pairs * (itemsize * (2 if with_min else 1) + 1 + 8)


class PairState:
    """M (and optionally m) for the current subcube, with exact undo."""

    def __init__(self, prof: Profiles, track_min: bool = False, track_sigma: bool = False,
                 positives: np.ndarray | None = None):
        # positives: canonical indices of the positive profiles kept (D-sub-R,
        # specification 010, Section 5.7); None keeps every positive profile.
        pos, neg = prof.positive, prof.negative
        if positives is not None:
            pos = np.asarray(positives, dtype=np.int64)
            if pos.size and (prof.w[pos] <= 0).any():
                raise ValueError("the restriction must list positive profiles only")
        self.pos_index, self.neg_index = pos, neg
        self.Apos = np.ascontiguousarray(prof.A[pos], dtype=np.int64)
        self.Aneg = np.ascontiguousarray(prof.A[neg], dtype=np.int64)
        self.w_pos = prof.w[pos].astype(np.int64)
        self.c_neg = (-prof.w[neg]).astype(np.int64)
        self.m = prof.m
        dt = pair_dtype(prof)
        self.Mmax = np.zeros((pos.size, neg.size), dtype=dt)
        _root(self.Mmax, self.Apos, self.Aneg, True)
        self.Mmin = None
        if track_min:
            self.Mmin = np.zeros((pos.size, neg.size), dtype=dt)
            _root(self.Mmin, self.Apos, self.Aneg, False)
        self.forced_abs = None
        if track_sigma:
            self.total_abs = total_abs_contrast(self.Apos, self.Aneg)
            self.forced_abs = np.zeros(self.m, dtype=np.int64)
            _forced_abs_root(self.Mmax, self.Apos, self.Aneg, self.forced_abs)
        self.value = np.full(self.m, -1, dtype=np.int64)    # -1 free, 0 or 1 fixed
        self.stack: list[tuple[int, int]] = []

    @property
    def F1(self):
        return [j for j in range(self.m) if self.value[j] == 1]

    @property
    def F0(self):
        return [j for j in range(self.m) if self.value[j] == 0]

    @property
    def free(self):
        return [j for j in range(self.m) if self.value[j] == -1]

    def _update(self, j: int, b: int, sign: int):
        apos = np.ascontiguousarray(self.Apos[:, j])
        aneg = np.ascontiguousarray(self.Aneg[:, j])
        # x_j = 1: M += min(d, 0), m += max(d, 0); x_j = 0: M -= max(d, 0), m -= min(d, 0).
        if b == 1:
            if self.forced_abs is not None:
                _apply_tracked(self.Mmax, self.Apos, self.Aneg, j, sign, False, self.forced_abs)
            else:
                _apply(self.Mmax, apos, aneg, sign, False)
            if self.Mmin is not None:
                _apply(self.Mmin, apos, aneg, sign, True)
        else:
            if self.forced_abs is not None:
                _apply_tracked(self.Mmax, self.Apos, self.Aneg, j, -sign, True, self.forced_abs)
            else:
                _apply(self.Mmax, apos, aneg, -sign, True)
            if self.Mmin is not None:
                _apply(self.Mmin, apos, aneg, -sign, False)

    def fix(self, j: int, b: int) -> None:
        if self.value[j] != -1:
            raise ValueError(f"column {j} is already fixed")
        if b not in (0, 1):
            raise ValueError("a column is fixed at 0 or 1")
        self._update(j, b, +1)
        self.value[j] = b
        self.stack.append((j, b))

    def undo(self) -> tuple[int, int]:
        j, b = self.stack.pop()
        self._update(j, b, -1)
        self.value[j] = -1
        return j, b

    def sigma(self) -> np.ndarray:
        """Branching score of every column: |d_j| summed over the pairs not forced."""
        if self.forced_abs is None:
            raise ValueError("the branching score is not tracked")
        return self.total_abs - self.forced_abs

    def forced_keys(self) -> np.ndarray:
        """Sorted keys p * Q + n of the forced pairs of the current subcube."""
        return np.flatnonzero(self.Mmax.ravel() <= 0).astype(np.int64)

    def newly_forced(self, j: int, b: int) -> np.ndarray:
        """Keys of the pairs that become forced if column j is fixed at b (M unchanged)."""
        return _newly_forced(self.Mmax, np.ascontiguousarray(self.Apos[:, j]),
                             np.ascontiguousarray(self.Aneg[:, j]), int(b))

    def forced(self) -> np.ndarray:
        """Boolean N+ x N- mask of the forced pairs (M <= 0)."""
        return self.Mmax <= 0

    def dead(self) -> np.ndarray:
        if self.Mmin is None:
            raise ValueError("the matrix of minima is not tracked")
        return self.Mmin > 0
