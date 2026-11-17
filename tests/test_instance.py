"""Score matrices, payoffs, profiles and audit targets."""

from fractions import Fraction

import numpy as np
import pytest

from opf.evaluate import reference_h0
from opf.instance import (Payoffs, aggregate, binarize, build_instance, profiles_from_weights,
                          quantize, score_matrix, target_from_margin, upper_ranks, vote_cut)


def test_payoffs_follow_the_expensive_error():
    assert Payoffs.from_ratio(5, "FN") == Payoffs(5, 1)
    assert Payoffs.from_ratio(20, "fp") == Payoffs(1, 20)
    with pytest.raises(ValueError):
        Payoffs.from_ratio(5, "XX")
    with pytest.raises(ValueError):
        Payoffs(0, 1)


def test_quantize_uses_the_float_tolerance_and_caps_at_D():
    p = np.array([0.0, 0.1, 0.19, 0.5, 1.0, 0.4 - 1e-12])
    assert quantize(p, 10).tolist() == [0, 1, 1, 5, 10, 4]
    assert quantize(p, 100).tolist() == [0, 10, 19, 50, 100, 40]
    with pytest.raises(ValueError):
        quantize(np.array([1.5]), 10)
    with pytest.raises(ValueError):
        quantize(np.array([0.5]), 0)


def test_vote_cut_is_an_integer_ceiling():
    assert vote_cut(1000, Payoffs(5, 1)) == 167
    assert vote_cut(1000, Payoffs(1, 1)) == 500
    assert vote_cut(10, Payoffs(1, 20)) == 10
    assert vote_cut(100, Payoffs(20, 1)) == 5


def test_upper_ranks_give_ties_the_largest_rank():
    P = np.array([[5, 0], [5, 3], [7, 1]])
    assert upper_ranks(P).tolist() == [[1, 0], [1, 2], [2, 1]]
    rng = np.random.default_rng(0)
    perm = rng.permutation(50).reshape(-1, 1)
    assert (upper_ranks(perm) == perm).all()


def test_votes_and_ranks_come_from_P():
    rng = np.random.default_rng(1)
    prob = rng.random((40, 5))
    pay = Payoffs(5, 1)
    P = quantize(prob, 100)
    assert (score_matrix(prob, "P", 100, pay) == P).all()
    assert (score_matrix(prob, "B", 100, pay) == binarize(P, 100, pay)).all()
    assert (score_matrix(prob, "R", 100, pay) == upper_ranks(P)).all()


def test_aggregate_merges_rows_drops_zero_weights_and_sorts_rows():
    A = np.array([[2, 0], [0, 1], [2, 0], [0, 1], [1, 1]])
    y = np.array([1, 1, 0, 0, 0])
    prof = aggregate(A, y, Payoffs(1, 1))
    # (2,0) and (0,1) each hold one positive and one negative: weight zero, dropped.
    assert prof.A.tolist() == [[1, 1]]
    assert prof.w.tolist() == [-1]
    assert prof.zero_weight_rows == 2
    assert prof.h_free == 0 and prof.h_obs == 2
    prof5 = aggregate(A, y, Payoffs(5, 1))
    assert prof5.A.tolist() == [[0, 1], [1, 1], [2, 0]]
    assert prof5.w.tolist() == [4, -1, 4]
    assert prof5.h_free == 8 <= prof5.h_obs == 10


def test_profiles_from_weights_round_trip():
    prof = profiles_from_weights(np.array([[0, 8], [4, 0], [1, 4]]), np.array([4, 4, -3]))
    assert prof.A.tolist() == [[0, 8], [1, 4], [4, 0]]
    assert prof.w.tolist() == [4, -3, 4]


def test_target_from_margin():
    pay = Payoffs(5, 1)
    assert target_from_margin(10, 250, pay, Fraction(0)) == 10
    assert target_from_margin(10, 250, pay, Fraction(1, 100)) == 10 + 15
    assert target_from_margin(10, 250, pay, Fraction(5, 100)) == 10 + 75
    assert target_from_margin(-3, 101, Payoffs(1, 1), Fraction(1, 100)) == -3 + 2


def brute_h0(P, y, pay):
    """Best of the constants and of every single column with every threshold, case by case."""
    delta = np.where(y == 1, pay.a, -pay.b)
    best = max(0, int(delta.sum()))
    for j in range(P.shape[1]):
        for t in range(int(P[:, j].max()) + 2):
            best = max(best, int(delta[P[:, j] >= t].sum()))
    return best


def test_reference_h0_matches_case_by_case_brute_force():
    rng = np.random.default_rng(2)
    for trial in range(60):
        n, m = int(rng.integers(5, 40)), int(rng.integers(1, 6))
        prob = rng.random((n, m))
        y = (rng.random(n) < 0.3).astype(np.int64)
        pay = Payoffs(int(rng.integers(1, 6)), int(rng.integers(1, 6)))
        for rep in ("B", "P", "R"):
            inst = build_instance(prob, y, rep, 10, pay)
            assert reference_h0(inst.P_profiles) == brute_h0(quantize(prob, 10), y, pay)
