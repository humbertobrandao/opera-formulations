"""Test 21: the confirmatory test of Section 9.4 on hand-made cases."""

import itertools
from fractions import Fraction as Fr

from opf.stats import average_ranks, sign_rank_test


def brute_p(effects):
    """Independent check: enumerate the 2^n sign vectors directly."""
    nz = [Fr(e) for e in effects if e is not None and Fr(e) != 0]
    absv = [abs(e) for e in nz]
    ranks = []
    for a in absv:      # average rank by counting, not by sorting
        below = sum(b < a for b in absv)
        equal = sum(b == a for b in absv)
        ranks.append(Fr(2 * below + equal + 1, 2))
    z = sum(r if e > 0 else -r for e, r in zip(nz, ranks))
    hits = sum(1 for signs in itertools.product((1, -1), repeat=len(nz))
               if abs(sum(s * r for s, r in zip(signs, ranks))) >= abs(z))
    return z, Fr(hits, 2 ** len(nz))


def test_21_six_distinct_effects_of_the_same_sign():
    r = sign_rank_test([Fr(k, 81) for k in range(1, 7)])
    assert r["p"] == Fr(2, 64) and r["Z_obs"] == 21
    assert r["estado"] == "informative" and r["leitura"].startswith("inferential evidence in favour")


def test_21_all_effects_zero_give_p_one():
    r = sign_rank_test([0, Fr(0), 0, 0, 0, 0, 0])
    assert r["p"] == 1 and r["n_nulos"] == 7 and r["n_nao_nulos"] == 0


def test_21_ties_checked_by_independent_enumeration():
    effects = [Fr(1, 81), Fr(-1, 81), Fr(2, 81), Fr(2, 81), Fr(-2, 81), Fr(3, 81), Fr(1, 81), 0, None]
    r = sign_rank_test(effects)
    z, p = brute_p(effects)
    assert r["Z_obs"] == z and r["p"] == p
    assert r["n_planejado"] == 9 and r["n_elegivel"] == 8 and r["n_nao_nulos"] == 7
    assert average_ranks([Fr(1), Fr(1), Fr(2)]) == [Fr(3, 2), Fr(3, 2), Fr(3)]


def test_21_five_nonzero_effects_are_not_informative():
    r = sign_rank_test([Fr(k, 81) for k in range(1, 6)] + [0, 0])
    assert r["estado"] == "not_informative" and r["p"] == Fr(2, 32)
    assert "not informative" in r["leitura"]


def test_21_eleven_small_negative_and_one_large_positive():
    r = sign_rank_test([Fr(-1, 81)] * 11 + [Fr(1)])
    assert r["media"] == Fr(35, 486) and r["media"] > 0
    assert r["Z_obs"] == -54 and r["p"] == Fr(136, 4096)
    assert r["leitura"].startswith("result in the opposite direction") and r["discordancia_media_Z"]


def test_no_eligible_base_is_not_applicable():
    r = sign_rank_test([None, None])
    assert r["estado"] == "not_applicable" and r["p"] is None


def test_random_cases_match_brute_force():
    import random
    rng = random.Random(7)
    for _ in range(40):
        n = rng.randint(1, 10)
        eff = [Fr(rng.randint(-3, 3), 81) for _ in range(n)]
        r = sign_rank_test(eff)
        if r["n_nao_nulos"]:
            z, p = brute_p(eff)
            assert (r["Z_obs"], r["p"]) == (z, p)
