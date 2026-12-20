"""Forced pairs, flow and region bounds (tests 3, 4 and 5 of the specification)."""

import itertools

import numpy as np
import pytest
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

from opf import flow
from opf.bounds import h_int, h_par
from opf.evaluate import evaluate
from opf.instance import Payoffs, Profiles, profiles_from_weights
from opf.pairs import PairState


def random_profiles(rng, max_m=5, max_n=8, top=4, max_w=5):
    while True:
        m = int(rng.integers(1, max_m + 1))
        N = int(rng.integers(2, max_n + 1))
        A = rng.integers(0, top + 1, size=(N, m))
        w = rng.integers(1, max_w + 1, size=N) * rng.choice([-1, 1], size=N)
        prof = profiles_from_weights(A, w)
        if prof.positive.size and prof.negative.size:
            return prof


def region_points(m, F1, F0):
    free = [j for j in range(m) if j not in F1 and j not in F0]
    for bits in itertools.product((0, 1), repeat=len(free)):
        x = np.zeros(m, dtype=np.int64)
        x[list(F1)] = 1
        x[free] = bits
        yield x


def random_region(rng, m):
    cols = rng.permutation(m)[: int(rng.integers(0, m + 1))]
    vals = rng.integers(0, 2, size=cols.size)
    return [int(j) for j, b in zip(cols, vals) if b == 1], [int(j) for j, b in zip(cols, vals) if b == 0]


def brute_closure(wp, cn, forced):
    P, Q = forced.shape
    best = None
    for zp in itertools.product((0, 1), repeat=P):
        for zn in itertools.product((0, 1), repeat=Q):
            if any(forced[p, n] and zp[p] and not zn[n] for p in range(P) for n in range(Q)):
                continue
            v = int(np.dot(zp, wp)) - int(np.dot(zn, cn))
            best = v if best is None else max(best, v)
    return best


def test_3_incremental_contrasts_match_brute_force_after_fix_and_undo():
    rng = np.random.default_rng(31)
    for _ in range(200):
        prof = random_profiles(rng)
        st = PairState(prof, track_min=True)
        for _step in range(12):
            free = st.free
            if free and (not st.stack or rng.random() < 0.6):
                st.fix(int(rng.choice(free)), int(rng.integers(0, 2)))
            elif st.stack:
                st.undo()
            pts = list(region_points(prof.m, st.F1, st.F0))
            for a, p in enumerate(st.pos_index):
                for b, n in enumerate(st.neg_index):
                    d = prof.A[p] - prof.A[n]
                    vals = [int(d @ x) for x in pts]
                    assert st.Mmax[a, b] == max(vals) and st.Mmin[a, b] == min(vals)
        while st.stack:
            st.undo()
        fresh = PairState(prof, track_min=True)
        assert (st.Mmax == fresh.Mmax).all() and (st.Mmin == fresh.Mmin).all()


def test_3_a_dead_pair_is_never_forced_in_any_subface():
    rng = np.random.default_rng(32)
    for _ in range(80):
        prof = random_profiles(rng, max_m=4)
        st = PairState(prof, track_min=True)
        F1, F0 = random_region(rng, prof.m)
        for j in F1:
            st.fix(j, 1)
        for j in F0:
            st.fix(j, 0)
        dead = st.dead()
        free = st.free
        for k in range(len(free) + 1):
            for cols in itertools.combinations(free, k):
                for vals in itertools.product((0, 1), repeat=k):
                    for j, b in zip(cols, vals):
                        st.fix(j, b)
                    assert not (dead & st.forced()).any()
                    for _j in cols:
                        st.undo()


def test_flow_equals_brute_force_closure_and_respects_targets():
    rng = np.random.default_rng(33)
    for _ in range(300):
        prof = random_profiles(rng)
        st = PairState(prof)
        F1, F0 = random_region(rng, prof.m)
        for j in F1:
            st.fix(j, 1)
        for j in F0:
            st.fix(j, 0)
        forced = st.forced()
        f = np.zeros(forced.shape, dtype=np.int64)
        res = flow.augment(st.Mmax, st.w_pos, st.c_neg, f)
        assert res.maximal and flow.check_feasible(f, forced, st.w_pos, st.c_neg)
        assert int(st.w_pos.sum()) - res.value == brute_closure(st.w_pos, st.c_neg, forced)
        if res.value >= 1:
            g = np.zeros_like(f)
            part = flow.augment(st.Mmax, st.w_pos, st.c_neg, g, target=res.value - 1)
            assert part.reached and part.value == res.value - 1     # last augmentation truncated
            assert flow.check_feasible(g, forced, st.w_pos, st.c_neg)
            rest = flow.augment(st.Mmax, st.w_pos, st.c_neg, g)     # inherited flow, resumed
            assert rest.value == res.value


def test_flow_equals_scipy_maximum_flow_on_larger_networks():
    rng = np.random.default_rng(34)
    for _ in range(40):
        P, Q = int(rng.integers(5, 60)), int(rng.integers(5, 60))
        forced = rng.random((P, Q)) < rng.uniform(0.02, 0.4)
        w = rng.integers(1, 30, size=P).astype(np.int64)
        c = rng.integers(1, 30, size=Q).astype(np.int64)
        f = np.zeros((P, Q), dtype=np.int64)
        res = flow.augment(flow.as_contrast(forced), w, c, f)
        pi, ni = np.nonzero(forced)
        big = int(w.sum()) + 1
        rows = np.r_[np.zeros(P, int), 1 + pi, 1 + P + np.arange(Q)]
        cols = np.r_[1 + np.arange(P), 1 + P + ni, np.full(Q, 1 + P + Q)]
        caps = np.r_[w, np.full(pi.size, big), c].astype(np.int32)
        g = csr_matrix((caps, (rows, cols)), shape=(P + Q + 2, P + Q + 2))
        assert res.value == maximum_flow(g, 0, P + Q + 1).flow_value
        assert flow.check_feasible(f, forced, w, c)


def test_4_bounds_are_valid_exact_at_points_and_monotone():
    rng = np.random.default_rng(35)
    for _ in range(300):
        prof = random_profiles(rng)
        st = PairState(prof)
        F1, F0 = random_region(rng, prof.m)
        for j in F1:
            st.fix(j, 1)
        for j in F0:
            st.fix(j, 0)
        best = max(evaluate(prof, x).value for x in region_points(prof.m, F1, F0))
        hp, _, _ = h_par(st)
        hi = h_int(prof, F1, F0)
        assert best <= hp <= hi
        free = st.free
        if free:
            j, b = int(rng.choice(free)), int(rng.integers(0, 2))
            st.fix(j, b)
            assert h_par(st)[0] <= hp
            assert h_int(prof, F1 + [j] * b, F0 + [j] * (1 - b)) <= hi
        # A point: every column fixed.
        x = rng.integers(0, 2, size=prof.m)
        pt = PairState(prof)
        for j in range(prof.m):
            pt.fix(j, int(x[j]))
        assert h_par(pt)[0] == evaluate(prof, x).value


def test_5_isotonic_case_without_columns_fixed_at_one():
    rng = np.random.default_rng(36)
    for _ in range(200):
        prof = random_profiles(rng)
        F0 = [int(j) for j in rng.permutation(prof.m)[: int(rng.integers(0, prof.m))]]
        st = PairState(prof)
        for j in F0:
            st.fix(j, 0)
        free = st.free
        Apos, Aneg = prof.A[st.pos_index][:, free], prof.A[st.neg_index][:, free]
        expected = (Apos[:, None, :] <= Aneg[None, :, :]).all(axis=2)
        assert (st.forced() == expected).all()
        # Global closure on the matrix restricted to the free columns, same profiles and weights.
        sub = Profiles(A=prof.A[:, free], w=prof.w, n_pos=prof.n_pos, n_neg=prof.n_neg,
                       payoffs=prof.payoffs, n_cases=prof.n_cases, n_cases_pos=prof.n_cases_pos)
        assert h_par(st)[0] == h_par(PairState(sub))[0]


def test_h_int_matches_its_definition():
    rng = np.random.default_rng(37)
    for _ in range(200):
        prof = random_profiles(rng)
        F1, F0 = random_region(rng, prof.m)
        free = [j for j in range(prof.m) if j not in F1 and j not in F0]
        lo = prof.A[:, F1].sum(axis=1) if F1 else np.zeros(prof.N, dtype=np.int64)
        hi = lo + (prof.A[:, free].sum(axis=1) if free else 0)
        best = 0
        for t in range(int(hi.max()) + 2):
            v = int(prof.w[(prof.w > 0) & (hi >= t)].sum() + prof.w[(prof.w < 0) & (lo >= t)].sum())
            best = max(best, v)
        assert h_int(prof, F1, F0) == best
