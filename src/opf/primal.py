"""Primal front: the W1 candidates and the W2 local search (specification Section 7).

W1 evaluates a fixed list of selections: x = 0, x = 1, every single column, and
the m prefixes of the columns sorted by F(e_j) in decreasing order (ties by
column index).

W2 starts from the five best distinct W1 selections, in a fixed order, and runs
a first-improvement local search on F. The neighborhood of x is: flip one
coordinate, or swap one selected column for one unselected column. The first
neighbor with a strictly larger F is accepted and the scan starts again from
the beginning; the search stops at a local optimum or when the budget is spent.

The budget is a number of evaluations of F, never a time: the screening that
uses W2 must give the same witness on any machine and under any load
(Section 3.2). Every evaluation counts, W1 included. The seed fixes the order in
which columns are scanned (one permutation drawn once), so the whole search,
and its witness, is a deterministic function of (instance, budget, seed).

Scores are updated incrementally (s -> s +- A_j), so one evaluation costs one
O(N) update plus the O(N log N) threshold sweep of opf.evaluate. The returned
rule is re-checked with the utility computed from its definition.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field

import numpy as np

from .evaluate import Rule, best_threshold, utility
from .instance import Profiles

RESTARTS = 5


class _Budget(Exception):
    """Raised inside the search when the evaluation budget is spent."""


class _Evaluator:
    """F from a score vector, counting evaluations against a fixed budget."""

    def __init__(self, prof: Profiles, budget: int | None, deadline: float | None = None):
        self.prof = prof
        self.budget = budget
        self.deadline = deadline
        self.used = 0

    def F(self, scores: np.ndarray) -> tuple[int, int]:
        if self.budget is not None and self.used >= self.budget:
            raise _Budget()
        if self.deadline is not None and self.used > 0 and time.perf_counter() >= self.deadline:
            raise _Budget()
        self.used += 1
        return best_threshold(scores, self.prof.w, self.prof.Q)


@dataclass(frozen=True)
class PrimalResult:
    """Best rule found, with the effort that produced it."""

    rule: Rule                    # witness (x, t) and its utility L0
    evaluations: int              # evaluations of F actually used
    budget: int | None            # budget given (None: unlimited)
    exhausted: bool               # True when the budget stopped the search
    local_optima: int             # restarts that ended at a local optimum
    seed: int
    seconds: float = 0.0
    trace: list = field(default_factory=list, compare=False)   # (stage, value) improvements

    @property
    def witness_hash(self) -> str:
        """SHA-256 of the witness written as 'bits|t', for the query registry."""
        bits = "".join(str(b) for b in self.rule.x)
        return hashlib.sha256(f"{bits}|{self.rule.t}".encode()).hexdigest()


def w1_selections(prof: Profiles) -> list[tuple[int, ...]]:
    """The W1 list, in its fixed order and without repetitions."""
    m = prof.m
    out, seen = [], set()

    def add(x):
        x = tuple(int(v) for v in x)
        if x not in seen:
            seen.add(x)
            out.append(x)

    add([0] * m)
    add([1] * m)
    singles = []
    for j in range(m):
        e = [0] * m
        e[j] = 1
        add(e)
        singles.append(best_threshold(prof.A[:, j].copy(), prof.w, prof.Q)[0] if prof.N else 0)
    order = sorted(range(m), key=lambda j: (-singles[j], j))
    prefix = [0] * m
    for j in order:
        prefix[j] = 1
        add(prefix)
    return out


def _better(value, x, best_value, best_x) -> bool:
    """Strictly larger value; ties keep the lexicographically smallest selection."""
    return value > best_value or (value == best_value and x < best_x)


def _first_improvement(prof, ev, order, x, scores, value):
    """Scan the neighborhood of x in the fixed order and accept the first strict
    improvement: flips first, then swaps. Returns (scores, value) after the move,
    with x updated in place, or None at a local optimum."""
    for j in order:
        cand = scores - prof.A[:, j] if x[j] else scores + prof.A[:, j]
        v, _ = ev.F(cand)
        if v > value:
            x[j] = 1 - x[j]
            return cand, v
    selected = [j for j in order if x[j]]
    unselected = [j for j in order if not x[j]]
    for i in selected:
        for k in unselected:
            cand = scores - prof.A[:, i] + prof.A[:, k]
            v, _ = ev.F(cand)
            if v > value:
                x[i], x[k] = 0, 1
                return cand, v
    return None


def run(prof: Profiles, budget: int | None, seed: int = 0, level: str = "W2",
        time_limit: float | None = None) -> PrimalResult:
    """W1 (level='W1') or W1 followed by the W2 local search (level='W2').
    time_limit exists only for the calibration of the budget (Section 3.2):
    the screening itself never uses a clock."""
    if level not in ("W1", "W2"):
        raise ValueError("level must be W1 or W2")
    if budget is not None and budget < 1:
        raise ValueError("the budget must allow at least one evaluation of F")
    start_clock = time.perf_counter()
    m = prof.m
    ev = _Evaluator(prof, budget, None if time_limit is None else start_clock + time_limit)
    trace = []
    best = (-1, None, None)          # (value, x, t)
    evaluated = []                   # (value, x) of W1 selections evaluated
    exhausted = False
    local_optima = 0
    try:
        for x in w1_selections(prof):
            scores = prof.A @ np.asarray(x, dtype=np.int64)
            value, t = ev.F(scores)
            evaluated.append((value, x))
            if best[1] is None or _better(value, x, best[0], best[1]):
                best = (value, x, t)
                trace.append(("W1", value))
        if level == "W2" and m > 0:
            order = np.random.default_rng(seed).permutation(m).tolist()
            starts = []
            for value, x in sorted(evaluated, key=lambda vx: (-vx[0], vx[1])):
                if x not in starts:
                    starts.append(x)
                if len(starts) == RESTARTS:
                    break
            for x0 in starts:
                x = list(x0)
                scores = prof.A @ np.asarray(x, dtype=np.int64)
                value = next(v for v, xs in evaluated if xs == x0)
                while True:
                    step = _first_improvement(prof, ev, order, x, scores, value)
                    if step is None:
                        local_optima += 1
                        break
                    scores, value = step          # x was updated in place
                    tx = tuple(x)
                    if _better(value, tx, best[0], best[1]):
                        best = (value, tx, None)
                        trace.append(("W2", value))
    except _Budget:
        exhausted = True
    # The witness is re-evaluated from scratch and checked against the definition.
    value, x = best[0], best[1]
    xs = np.asarray(x, dtype=np.int64)
    F, t = best_threshold(prof.A @ xs, prof.w, prof.Q) if prof.N else (0, prof.Q + 1)
    if F != value or utility(prof, xs, t) != F:
        raise AssertionError("primal witness failed the exact evaluator check")
    return PrimalResult(Rule(tuple(x), int(t), int(F)), ev.used, budget, exhausted, local_optima, seed,
                        time.perf_counter() - start_clock, trace)
