"""P3, P3+ and the reference LP3: separation, tests 8 (linear part) and 11."""

import itertools
import math
from fractions import Fraction as Fr

import numpy as np

from opf import p3
from opf.bounds import h_par
from opf.evaluate import evaluate
from opf.instance import profiles_from_weights
from opf.pairs import PairState


def brute_min_cover(d, x):
    J = [j for j in range(d.size) if d[j] != 0]
    qp = int(np.maximum(d, 0).sum())
    return min(sum(x[j] if d[j] > 0 else 1 - x[j] for j in C)
               for r in range(len(J) + 1) for C in itertools.combinations(J, r)
               if sum(abs(int(d[j])) for j in C) >= qp)


def test_exact_separation_matches_brute_force():
    rng = np.random.default_rng(5)
    for _ in range(500):
        m = int(rng.integers(1, 8))
        d = rng.integers(-5, 6, m).astype(np.int64)
        if not np.any(d > 0):
            continue
        x = rng.random(m)
        cols, val, status = p3._min_cover(d, x, 0, 10 ** 6)
        assert status == 0 and abs(val - brute_min_cover(d, x)) <= 1e-9
        assert sum(abs(int(d[j])) for j in cols) >= int(np.maximum(d, 0).sum())
        assert abs(p3.cover_value(d, cols, x) - val) <= 1e-9
        # greedy never claims less than the optimum
        g_cols, g_val, _ = p3._min_cover(d, x, 1, 0)
        assert g_val >= val - 1e-9 and sum(abs(int(d[j])) for j in g_cols) >= int(np.maximum(d, 0).sum())


def test_integer_separation_finds_a_violated_cover_whenever_one_exists():
    rng = np.random.default_rng(6)
    for _ in range(300):
        m, N = int(rng.integers(2, 7)), int(rng.integers(2, 9))
        A = rng.integers(0, 4, (N, m))
        w = rng.choice([-2, -1, 1, 2], N)
        prof = profiles_from_weights(A, w)
        if not prof.positive.size or not prof.negative.size:
            continue
        x = rng.integers(0, 2, prof.m).astype(np.int64)
        z = rng.random(prof.N)
        AA = np.ascontiguousarray(prof.A, dtype=np.int64)
        cp, cn, st, cols = p3._integer_separation(AA, prof.positive.astype(np.int64),
                                                  prof.negative.astype(np.int64), x, z, p3.TOL)
        s = AA @ x
        violated = any(s[p] <= s[n] and z[p] - z[n] > p3.TOL for p in prof.positive for n in prof.negative)
        assert violated == (cp.size > 0)
        for k in range(cp.size):
            d = AA[cp[k]] - AA[cn[k]]
            C = cols[st[k]:st[k + 1]]
            assert sum(abs(int(d[j])) for j in C) >= int(np.maximum(d, 0).sum())    # a cover
            assert p3.cover_value(d, C, x) == 0 and z[cp[k]] - z[cn[k]] > p3.TOL    # violated at x


def five_profiles():
    A = np.array([[1, 0, 0], [0, 1, 1], [0, 1, 0], [0, 0, 1], [1, 1, 1]])
    return profiles_from_weights(A, np.array([1, 1, -1, -1, -1]))


def test_8_five_profile_example_linear_part():
    prof = five_profiles()
    assert abs(p3.all_covers_lp(prof) - 0.5) <= 1e-9
    r = p3.lp3_reference(prof, time_limit=60)
    assert r["estado"] == "completa" and abs(r["valor"] - 0.5) <= 1e-7
    assert h_par(PairState(prof))[0] == 1
    # the point that reaches 1/2, checked in rational arithmetic against every cover
    order = {tuple(prof.A[g]): g for g in range(prof.N)}
    x = [Fr(1), Fr(1, 2), Fr(1, 2)]
    z = [Fr(0)] * prof.N
    for row in ((1, 0, 0), (0, 1, 1), (1, 1, 1)):
        z[order[row]] = Fr(1, 2)
    assert sum(int(prof.w[g]) * z[g] for g in range(prof.N)) == Fr(1, 2)
    for p in prof.positive:
        for n in prof.negative:
            d = prof.A[p] - prof.A[n]
            J = [j for j in range(3) if d[j] != 0]
            qp = int(np.maximum(d, 0).sum())
            for r_ in range(len(J) + 1):
                for C in itertools.combinations(J, r_):
                    if sum(abs(int(d[j])) for j in C) >= qp:
                        rhs = sum((x[j] if d[j] > 0 else 1 - x[j]) for j in C)
                        assert z[p] - z[n] <= rhs
    # K = 0: the rounded linear bound closes the root (1/2 < 1), the pair bound does not
    assert r["valor"] <= 0 + 1 - 1e-6 and h_par(PairState(prof))[0] >= 1


def region_states(prof, rng, count):
    out = []
    for _ in range(count):
        st = rng.integers(0, 3, prof.m)
        out.append(([j for j in range(prof.m) if st[j] == 1], [j for j in range(prof.m) if st[j] == 0]))
    out.append((list(range(prof.m)), []))
    out.append(([], []))
    return out


def max_f(prof, F1, F0):
    free = [j for j in range(prof.m) if j not in F1 and j not in F0]
    best = None
    for bits in itertools.product((0, 1), repeat=len(free)):
        x = np.zeros(prof.m, dtype=np.int64)
        x[list(F1)] = 1
        for j, b in zip(free, bits):
            x[j] = b
        v = evaluate(prof, x).value
        best = v if best is None else max(best, v)
    return best


def test_11_sandwich_and_converse_on_random_subcubes():
    rng = np.random.default_rng(11)
    regions = 0
    for _ in range(100):
        m, N = int(rng.integers(2, 9)), int(rng.integers(2, 11))
        A = rng.integers(0, 4, (N, m))
        w = rng.choice([-3, -2, -1, 1, 2, 3], N)
        prof = profiles_from_weights(A, w)
        if prof.N == 0 or not prof.positive.size or not prof.negative.size:
            continue
        for F1, F0 in region_states(prof, rng, 2):
            st = PairState(prof)
            for j in F1:
                st.fix(j, 1)
            for j in F0:
                st.fix(j, 0)
            hp = h_par(st)[0]
            lp = p3.all_covers_lp(prof, F1, F0)
            mf = max_f(prof, F1, F0)
            assert mf <= np.floor(lp + 1e-7) <= hp, (mf, lp, hp)
            if len(F1) + len(F0) == prof.m:
                assert mf == hp and abs(lp - mf) <= 1e-7          # at a leaf the three coincide
            ref = p3.lp3_reference(prof, F1, F0, time_limit=60)
            assert ref["estado"] == "completa" and abs(ref["valor"] - lp) <= 1e-6
            # T4: forced in Q iff some cover has every literal fixed at zero in Q
            forced = st.forced()
            for ip, p in enumerate(st.pos_index):
                for i_n, n in enumerate(st.neg_index):
                    d = prof.A[p] - prof.A[n]
                    zero = lambda j: (j in F0 and d[j] > 0) or (j in F1 and d[j] < 0)
                    J = [j for j in range(prof.m) if d[j] != 0]
                    qp = int(np.maximum(d, 0).sum())
                    has = any(sum(abs(int(d[j])) for j in C) >= qp and all(zero(j) for j in C)
                              for r_ in range(len(J) + 1) for C in itertools.combinations(J, r_))
                    assert has == bool(forced[ip, i_n])
            regions += 1
    assert regions >= 200


def test_8_doubled_five_profile_example():
    """PO-D44: with the multiplicities doubled, 0 < 1 < 2 also after the floor;
    for K = 1 the linear bound closes the root and the pair bound does not."""
    A = np.array([[1, 0, 0], [0, 1, 1], [0, 1, 0], [0, 0, 1], [1, 1, 1]])
    prof = profiles_from_weights(A, np.array([2, 2, -2, -2, -2]))
    assert abs(p3.all_covers_lp(prof) - 1.0) <= 1e-9
    r = p3.lp3_reference(prof, time_limit=60)
    assert r["estado"] == "completa" and abs(r["valor"] - 1.0) <= 1e-7
    assert h_par(PairState(prof))[0] == 2
    from opf.evaluate import enumerate_all
    assert enumerate_all(prof).optimum.value == 0
    # K = 1: floor(H_LP3) = 1 <= K closes the root; H_par = 2 > K does not
    assert math.floor(r["valor"] + 1e-6) <= 1 < h_par(PairState(prof))[0]
