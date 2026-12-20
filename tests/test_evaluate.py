"""Exact evaluator and enumeration (tests 1 and 2 of the experiment specification)."""

import numpy as np
import pytest

import opf.evaluate as ev
from opf.instance import profiles_from_weights


def random_profiles(rng, max_m=6, max_n=8, top=4, max_w=3):
    m = int(rng.integers(1, max_m + 1))
    N = int(rng.integers(1, max_n + 1))
    A = rng.integers(0, top + 1, size=(N, m))
    w = rng.integers(1, max_w + 1, size=N) * rng.choice([-1, 1], size=N)
    return profiles_from_weights(A, w)


def brute_F(prof, x):
    s = prof.A @ np.asarray(x)
    return max(int(prof.w[s >= t].sum()) for t in range(prof.Q + 2))


def test_evaluator_matches_brute_force_over_thresholds():
    rng = np.random.default_rng(10)
    checked = 0
    while checked < 200:
        prof = random_profiles(rng)
        if prof.N == 0:
            continue
        for code in range(1 << prof.m):
            x = ev.selections(prof.m, code, code + 1)[0]
            rule = ev.evaluate(prof, x)
            assert rule.value == brute_F(prof, x)
            assert ev.utility(prof, x, rule.t) == rule.value
        checked += 1


def test_batched_enumeration_matches_naive_enumeration(monkeypatch):
    rng = np.random.default_rng(11)
    checked = 0
    while checked < 200:
        prof = random_profiles(rng)
        if prof.N == 0:
            continue
        naive = ev.enumerate_naive(prof)
        monkeypatch.setattr(ev, "BATCH_CELLS", int(rng.integers(1, 40)))
        fast = ev.enumerate_all(prof, keep_values=True)
        assert (fast.values == naive.values).all()
        assert fast.optimum == naive.optimum
        assert ev.utility(prof, fast.optimum.x, fast.optimum.t) == fast.optimum.value
        checked += 1


def test_fixed_examples():
    prof = profiles_from_weights(np.array([[6, 6], [10, 2], [2, 10]]), np.array([1, -1, -1]))
    assert ev.enumerate_all(prof).optimum.value == 0
    prof = profiles_from_weights(np.array([[0, 8], [4, 0], [1, 4]]), np.array([4, 4, -3]))
    assert prof.h_free == 8
    assert ev.enumerate_all(prof).optimum.value == 5


def test_enumeration_refuses_large_m():
    prof = profiles_from_weights(np.ones((1, 26), dtype=np.int64), np.array([1]))
    with pytest.raises(ValueError):
        ev.enumerate_all(prof)
