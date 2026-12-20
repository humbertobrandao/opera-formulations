"""Exact evaluation of a selection and enumeration of all selections.

For a selection x in {0,1}^m the score of profile g is s_g = A_g x, and

    F(x) = max over thresholds t of V(x, t) = sum_g w_g 1[s_g >= t].

Only the distinct score values matter: sorting them in decreasing order, the
utility of the threshold equal to the k-th largest value v_k is the sum of the
weights of the profiles scoring at least v_k (tied profiles enter together).
The rule that flags nobody (t = Q + 1) has utility 0. Hence

    F(x) = max(0, max_k W_k),   W_k = sum_{g: s_g >= v_k} w_g.

All sums are in int64; no verdict depends on floating point.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from .instance import Profiles

# Largest number of int64 cells held at once by the batched enumeration.
BATCH_CELLS = 4_000_000


@dataclass(frozen=True)
class Rule:
    """A selection, its best threshold and its utility V(x, t)."""

    x: tuple
    t: int
    value: int


def best_threshold(scores: np.ndarray, w: np.ndarray, Q: int) -> tuple[int, int]:
    """(F, t*) for one score vector; t* = Q + 1 when no threshold beats flagging nobody."""
    if scores.size == 0:
        return 0, Q + 1
    order = np.argsort(-scores, kind="stable")
    s = scores[order]
    cum = np.cumsum(w[order])
    last_of_value = np.flatnonzero(np.r_[s[1:] != s[:-1], True])
    W = cum[last_of_value]
    k = int(np.argmax(W))
    if W[k] > 0:
        return int(W[k]), int(s[last_of_value[k]])
    return 0, Q + 1


def evaluate(prof: Profiles, x) -> Rule:
    """Exact F(x) and a best threshold, in integer arithmetic."""
    x = np.asarray(x, dtype=np.int64).reshape(-1)
    if x.size != prof.m or not np.isin(x, (0, 1)).all():
        raise ValueError("x must be a 0/1 vector of length m")
    value, t = best_threshold(prof.A @ x, prof.w, prof.Q)
    return Rule(tuple(int(v) for v in x), t, value)


def utility(prof: Profiles, x, t: int) -> int:
    """V(x, t) for one rule, straight from the definition."""
    x = np.asarray(x, dtype=np.int64).reshape(-1)
    return int(prof.w[(prof.A @ x) >= t].sum())


def selections(m: int, start: int, stop: int) -> np.ndarray:
    """Rows are the binary expansions of the integers start..stop-1 (bit j is column j)."""
    k = np.arange(start, stop, dtype=np.int64)
    return ((k[:, None] >> np.arange(m, dtype=np.int64)[None, :]) & 1).astype(np.int64)


def batch_values(prof: Profiles, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """F and a best threshold for every row of X, vectorized over the rows."""
    if prof.N == 0:
        # No profile left: every rule has utility 0, and flagging nobody attains it.
        return np.zeros(X.shape[0], dtype=np.int64), np.full(X.shape[0], prof.Q + 1, dtype=np.int64)
    S = prof.A @ X.T                                   # (N, batch)
    order = np.argsort(-S, axis=0, kind="stable")
    S_sorted = np.take_along_axis(S, order, axis=0)
    cum = np.cumsum(prof.w[order], axis=0)
    last = np.ones_like(S_sorted, dtype=bool)
    last[:-1] = S_sorted[1:] != S_sorted[:-1]
    W = np.where(last, cum, np.iinfo(np.int64).min)
    k = np.argmax(W, axis=0)
    cols = np.arange(X.shape[0])
    best = W[k, cols]
    values = np.maximum(best, 0)
    thresholds = np.where(best > 0, S_sorted[k, cols], prof.Q + 1)
    return values.astype(np.int64), thresholds.astype(np.int64)


@dataclass(frozen=True)
class Enumeration:
    """Result of evaluating every selection. When the time limit stops the
    enumeration first, completed is False and optimum is None: an unfinished
    enumeration never yields a truth value."""

    optimum: Rule | None
    selections: int
    values: np.ndarray | None = None   # F of selection k at position k, when requested
    completed: bool = True
    seconds: float = 0.0


# Default limit of an attempted enumeration (experiment specification, Section 2.2).
ENUMERATION_TIME_LIMIT = 24 * 3600.0


def enumerate_all(prof: Profiles, keep_values: bool = False, max_m: int = 25,
                  time_limit: float | None = None) -> Enumeration:
    """Exact optimum U* by evaluating all 2^m selections in vectorized batches.
    Ties keep the selection with the smallest integer code. With a time limit,
    the enumeration stops between batches once the limit is passed."""
    m = prof.m
    if m > max_m:
        raise ValueError(f"enumeration is limited to m <= {max_m}; got m = {m}")
    start_clock = time.perf_counter()
    total = 1 << m
    batch = max(1, min(total, BATCH_CELLS // max(1, prof.N)))
    values_all = np.empty(total, dtype=np.int64) if keep_values else None
    best_value, best_code, best_t = -1, 0, prof.Q + 1
    done = 0
    for start in range(0, total, batch):
        if time_limit is not None and time.perf_counter() - start_clock > time_limit:
            return Enumeration(None, done, None, completed=False, seconds=time.perf_counter() - start_clock)
        stop = min(total, start + batch)
        X = selections(m, start, stop)
        vals, ts = batch_values(prof, X)
        if keep_values:
            values_all[start:stop] = vals
        i = int(np.argmax(vals))
        if vals[i] > best_value:
            best_value, best_code, best_t = int(vals[i]), start + i, int(ts[i])
        done = stop
    x = tuple(int(b) for b in selections(m, best_code, best_code + 1)[0])
    return Enumeration(Rule(x, best_t, best_value), total, values_all, completed=True,
                       seconds=time.perf_counter() - start_clock)


def enumerate_naive(prof: Profiles) -> Enumeration:
    """Reference for the tests: one call of evaluate per selection, in code order."""
    m = prof.m
    values = np.empty(1 << m, dtype=np.int64)
    best = None
    for code in range(1 << m):
        r = evaluate(prof, selections(m, code, code + 1)[0])
        values[code] = r.value
        if best is None or r.value > best.value:
            best = r
    return Enumeration(best, 1 << m, values)


def reference_h0(P_prof: Profiles) -> int:
    """V of the record reference h0: the best of the two constant rules and of
    every single classifier with its best cut, always computed on P."""
    payoffs = P_prof.payoffs
    n_pos = P_prof.n_cases_pos
    n_neg = P_prof.n_cases - n_pos
    best = max(0, payoffs.a * n_pos - payoffs.b * n_neg)
    for j in range(P_prof.m):
        e = np.zeros(P_prof.m, dtype=np.int64)
        e[j] = 1
        best = max(best, evaluate(P_prof, e).value)
    return int(best)
