"""Primal front W1 and W2 (specification Section 7; delivery 2 gate: every rule
is checked by the exact evaluator)."""

import numpy as np
import pytest

from opf import primal
from opf.evaluate import enumerate_all, evaluate, utility
from opf.instance import profiles_from_weights


def random_profiles(rng, max_m=6, max_n=8, top=4, max_w=3):
    m = int(rng.integers(1, max_m + 1))
    N = int(rng.integers(1, max_n + 1))
    A = rng.integers(0, top + 1, size=(N, m))
    w = rng.integers(1, max_w + 1, size=N) * rng.choice([-1, 1], size=N)
    return profiles_from_weights(A, w)


def neighbors(x):
    x = list(x)
    m = len(x)
    for j in range(m):
        y = x.copy()
        y[j] = 1 - y[j]
        yield y
    for i in range(m):
        for k in range(m):
            if x[i] == 1 and x[k] == 0:
                y = x.copy()
                y[i], y[k] = 0, 1
                yield y


def test_w1_list_and_order():
    # Single columns: F(e_0) = 2 (flag all), F(e_1) = F(e_2) = 3 -> prefix order 1, 2, 0.
    A = np.array([[1, 1, 1], [0, 2, 0], [0, 0, 2], [1, 0, 0]])
    w = np.array([1, 2, 2, -3])
    prof = profiles_from_weights(A, w)
    sel = primal.w1_selections(prof)
    assert sel[:5] == [(0, 0, 0), (1, 1, 1), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
    assert sel[5:] == [(0, 1, 1)]          # prefixes (0,1,0) and (1,1,1) were already listed
    assert len(sel) == len(set(sel))


def test_w2_witness_is_exact_bounded_and_a_local_optimum():
    rng = np.random.default_rng(21)
    checked = 0
    while checked < 200:
        prof = random_profiles(rng)
        if prof.N == 0:
            continue
        res = primal.run(prof, budget=None, seed=int(rng.integers(0, 1000)))
        x = np.array(res.rule.x)
        assert evaluate(prof, x).value == res.rule.value == utility(prof, x, res.rule.t)
        w1_best = max(evaluate(prof, s).value for s in primal.w1_selections(prof))
        assert w1_best <= res.rule.value <= enumerate_all(prof).optimum.value
        assert not res.exhausted
        for y in neighbors(res.rule.x):
            assert evaluate(prof, y).value <= res.rule.value
        checked += 1


def test_w2_is_deterministic_for_a_seed():
    rng = np.random.default_rng(22)
    prof = profiles_from_weights(rng.integers(0, 6, size=(60, 12)), rng.integers(1, 4, 60) * rng.choice([-1, 1], 60))
    for budget in (None, 50, 400):
        a = primal.run(prof, budget=budget, seed=7)
        b = primal.run(prof, budget=budget, seed=7)
        assert (a.rule, a.evaluations, a.exhausted, a.trace) == (b.rule, b.evaluations, b.exhausted, b.trace)
        assert a.witness_hash == b.witness_hash


def test_budget_is_respected_and_extends_the_same_trajectory():
    rng = np.random.default_rng(23)
    prof = profiles_from_weights(rng.integers(0, 6, size=(80, 14)), rng.integers(1, 4, 80) * rng.choice([-1, 1], 80))
    full = primal.run(prof, budget=None, seed=3)
    previous = -1
    for budget in (1, 5, 20, 60, 150, 400, full.evaluations):
        res = primal.run(prof, budget=budget, seed=3)
        assert res.evaluations <= budget
        assert res.exhausted == (budget < full.evaluations)
        assert res.rule.value >= previous          # a larger budget continues the same search
        previous = res.rule.value
    assert previous == full.rule.value
    big = primal.run(prof, budget=full.evaluations + 10, seed=3)
    assert big.rule == full.rule and big.evaluations == full.evaluations and not big.exhausted


def test_w1_level_and_limit_cases():
    prof = profiles_from_weights(np.array([[1, 2], [3, 0]]), np.array([2, -1]))
    w1 = primal.run(prof, budget=None, level="W1")
    assert w1.evaluations == len(primal.w1_selections(prof))
    empty = profiles_from_weights(np.zeros((0, 3), dtype=np.int64), np.zeros(0, dtype=np.int64))
    res = primal.run(empty, budget=None)
    assert res.rule.value == 0
    with pytest.raises(ValueError):
        primal.run(prof, budget=0)
    with pytest.raises(ValueError):
        primal.run(prof, budget=None, level="W3")


def test_witness_hash_changes_with_the_rule():
    prof = profiles_from_weights(np.array([[1, 2], [3, 0]]), np.array([2, -1]))
    res = primal.run(prof, budget=None)
    assert len(res.witness_hash) == 64
    other = primal.PrimalResult(primal.Rule((1, 1), res.rule.t, res.rule.value), 1, None, False, 0, 0)
    assert other.witness_hash != res.witness_hash or res.rule.x == (1, 1)
