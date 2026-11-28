"""E0-G: complete enumeration in Gray code with a weight histogram
(specification 010, Section 2.2).

Consecutive selections of the Gray code differ in one column. The state keeps
the integer score s_g of every profile and the histogram h[v] = sum of w_g over
the profiles with s_g = v. Flipping column j moves w_g from cell s_g to
s_g +- A_gj; the value of the selection is the best suffix sum of the
histogram, read downwards between the lowest and the highest current score:
F(x) = max(0, max_t sum_{v >= t} h[v]). No sort is needed.

With a target K the enumeration stops at the first selection with F >= K + 1;
that rule is checked again by the exact evaluator before it is returned.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from numba import njit

from .evaluate import Rule, evaluate, utility
from .instance import Profiles

CHUNK = 1 << 15
MAX_M = 62                      # projections of 2^m are made in floating point; see enumerate_gray


@dataclass
class GrayResult:
    optimum: Rule | None          # best rule found (exact when completed)
    completed: bool               # every selection visited
    go: bool                      # stopped at F >= K + 1
    selections: int
    seconds: float
    per_selection_us: float


@njit(cache=True)
def _value(h, lo, hi):
    acc = 0
    best = 0
    for v in range(hi, lo - 1, -1):
        acc += h[v]
        if acc > best:
            best = acc
    return best


@njit(cache=True)
def _flip(AT, w, s, h, j, sign):
    lo = s[0] + sign * AT[j, 0] if s.size else 0
    hi = lo
    for g in range(s.size):
        a = AT[j, g]
        if a != 0:
            h[s[g]] -= w[g]
            s[g] += sign * a
            h[s[g]] += w[g]
        v = s[g]
        if v < lo:
            lo = v
        if v > hi:
            hi = v
    return lo, hi


@njit(cache=True)
def _ctz(i):
    k = 0
    while (i & 1) == 0:
        i >>= 1
        k += 1
    return k


@njit(cache=True)
def _run(AT, w, s, h, x, lo_hi, start, stop, target, best):
    """Visit the Gray indices start..stop-1 (start >= 1). best = [value, index].
    Returns the index of the first selection with value >= target, or -1."""
    lo, hi = lo_hi[0], lo_hi[1]
    for i in range(start, stop):
        j = _ctz(i)
        sign = 1 if x[j] == 0 else -1
        x[j] = 1 - x[j]
        lo, hi = _flip(AT, w, s, h, j, sign)
        v = _value(h, lo, hi)
        if v > best[0]:
            best[0] = v
            best[1] = i
        if v >= target:
            lo_hi[0], lo_hi[1] = lo, hi
            return i
    lo_hi[0], lo_hi[1] = lo, hi
    return -1


def _selection(i: int, m: int) -> np.ndarray:
    g = i ^ (i >> 1)
    return np.array([(g >> j) & 1 for j in range(m)], dtype=np.int64)


def enumerate_gray(prof: Profiles, K: int | None = None, time_limit: float | None = None,
                   max_selections: int | None = None) -> GrayResult:
    """Enumerate the 2^m selections (or until F >= K + 1, the time limit or
    max_selections). The rule returned is re-evaluated by opf.evaluate."""
    m = prof.m
    # Gray indices run in 64-bit integers inside the compiled loop. For m > 62
    # only the first 62 columns are ever flipped and the count of visited
    # selections stays below 2^m (a Python integer), so the enumeration can
    # never be declared complete: it ends by time, never with a false NO-GO.
    t0 = time.perf_counter()
    A = np.ascontiguousarray(prof.A, dtype=np.int64)
    AT = np.ascontiguousarray(A.T)
    w = prof.w.astype(np.int64)
    size = int(A.max(axis=0).sum()) + 2 if prof.N else 2
    h = np.zeros(size, dtype=np.int64)
    s = np.zeros(prof.N, dtype=np.int64)
    h[0] = int(w.sum())
    x = np.zeros(m, dtype=np.int64)
    best = np.array([max(0, int(w.sum())), 0], dtype=np.int64)      # the empty selection (index 0)
    lo_hi = np.array([0, 0], dtype=np.int64)
    target = np.int64(K + 1) if K is not None else np.int64(np.iinfo(np.int64).max)
    total = 1 << m                                    # Python integer: exact for any m
    limit = min(total, 1 << 62) if max_selections is None else min(total, max_selections, 1 << 62)
    hit = 0 if best[0] >= target else -1
    done = 1
    while hit < 0 and done < limit:
        if time_limit is not None and time.perf_counter() - t0 > time_limit:
            break
        stop = min(limit, done + CHUNK)
        hit = int(_run(AT, w, s, h, x, lo_hi, done, stop, target, best))
        done = stop if hit < 0 else hit + 1
    sec = time.perf_counter() - t0
    code = hit if hit >= 0 else int(best[1])
    r = evaluate(prof, _selection(code, m))
    if r.value != int(best[0]) and hit < 0 or utility(prof, np.array(r.x), r.t) != r.value:
        raise RuntimeError(f"E0-G value {int(best[0])} differs from the evaluator ({r.value})")
    go = K is not None and r.value >= K + 1
    return GrayResult(r, completed=hit < 0 and done >= total, go=go, selections=done, seconds=sec,
                      per_selection_us=1e6 * sec / max(1, done))


def warm_up() -> None:
    from .instance import profiles_from_weights
    enumerate_gray(profiles_from_weights(np.array([[1, 0], [0, 2], [2, 1]]), np.array([1, -1, 2])))
