"""Limit cases of Section 1.3 and the integer bound refusal (test 22)."""

from fractions import Fraction

import numpy as np
import pytest

from opf import canonical
from opf.evaluate import enumerate_all, enumerate_naive, evaluate, reference_h0
from opf.instance import IntegerBoundError, Payoffs, aggregate, profiles_from_weights, target_from_margin


def test_no_profiles_left_after_dropping_zero_weights():
    A = np.array([[1, 2], [1, 2], [3, 0], [3, 0]])
    y = np.array([1, 0, 1, 0])
    prof = aggregate(A, y, Payoffs(1, 1))
    assert prof.N == 0 and prof.h_free == 0 and prof.Q == 0
    assert evaluate(prof, [1, 1]).value == 0
    assert enumerate_all(prof).optimum.value == 0
    assert reference_h0(prof) == 0
    back = canonical.from_bytes(canonical.to_bytes(prof))
    assert back.N == 0 and back.m == 2


def test_no_positive_profile():
    prof = profiles_from_weights(np.array([[1, 0], [0, 2], [3, 3]]), np.array([-1, -2, -1]))
    assert prof.h_free == 0
    res = enumerate_all(prof)
    assert res.optimum.value == 0 and res.optimum.t == prof.Q + 1   # the rule that flags nobody


def test_no_negative_profile():
    prof = profiles_from_weights(np.array([[1, 0], [0, 2], [3, 3]]), np.array([2, 1, 4]))
    res = enumerate_all(prof)
    assert res.optimum.value == prof.h_free == 7
    assert evaluate(prof, [0, 0]).value == 7                          # x = 0 and t = 0 flag everybody


def test_constant_column_changes_nothing_but_the_threshold():
    rng = np.random.default_rng(9)
    for _ in range(50):
        A = rng.integers(0, 4, size=(6, 3))
        w = rng.integers(1, 4, size=6) * rng.choice([-1, 1], size=6)
        base = profiles_from_weights(A, w)
        with_const = profiles_from_weights(np.hstack([A, np.full((6, 1), 2)]), w)
        assert enumerate_all(with_const).optimum.value == enumerate_all(base).optimum.value
        naive = enumerate_naive(with_const)
        assert (enumerate_all(with_const, keep_values=True).values == naive.values).all()


def test_scores_reaching_two_to_the_62_are_refused():
    A = np.array([[2 ** 61, 0, 0, 0], [0, 2 ** 61, 2 ** 61, 2 ** 61]], dtype=np.int64)
    with pytest.raises(IntegerBoundError) as exc:
        aggregate(A, np.array([1, 0]), Payoffs(1, 1))
    assert exc.value.code == "estouro_inteiro"
    with pytest.raises(IntegerBoundError):
        target_from_margin(2 ** 62, 10, Payoffs(1, 1), Fraction(0))


def test_enumeration_stopped_by_time_gives_no_truth():
    prof = profiles_from_weights(np.random.default_rng(1).integers(0, 5, size=(8, 12)),
                                 np.array([3, -1, 2, -2, 1, -3, 2, -1]))
    res = enumerate_all(prof, time_limit=0.0)
    assert not res.completed and res.optimum is None
    assert enumerate_all(prof, time_limit=3600.0).completed
