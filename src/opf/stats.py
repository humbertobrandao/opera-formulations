"""The single confirmatory test (specification Section 9.4).

Input: one effect Delta_d per evaluation base, as an exact fraction, or None
when the base is not eligible (its P or R cell is empty). The test is the
exact sign-rank test on the non-zero effects, two-sided, level 0.05:

  1. zero effects are set apart and counted;
  2. the non-zero |Delta_d| are ranked, ties get the average rank;
  3. Z_obs = sum of sign(Delta_d) * rank_d;
  4. p = #{sign assignments e : |sum e_d r_d| >= |Z_obs|} / 2^n, by exact
     enumeration of the distribution of the signed rank sum;
  5. eligible bases with every effect zero: p = 1; no eligible base: the test
     is not applicable;
  6. with fewer than 6 non-zero effects the test is declared not informative
     (the smallest possible p would be 2/2^5 = 0.0625); the result is then
     descriptive only.

Everything is exact (fractions); there is no normal approximation.
"""

from __future__ import annotations

from fractions import Fraction

LEVEL = Fraction(5, 100)
MIN_NONZERO = 6


def average_ranks(values: list[Fraction]) -> list[Fraction]:
    """Ranks of the values (1 = smallest), ties sharing their average rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks: list[Fraction] = [Fraction(0)] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        r = Fraction(i + 1 + j + 1, 2)
        for k in range(i, j + 1):
            ranks[order[k]] = r
        i = j + 1
    return ranks


def signed_rank_distribution(ranks: list[Fraction]) -> dict[Fraction, int]:
    """Number of sign assignments giving each value of sum e_d r_d."""
    dist = {Fraction(0): 1}
    for r in ranks:
        nxt: dict[Fraction, int] = {}
        for s, c in dist.items():
            for v in (s + r, s - r):
                nxt[v] = nxt.get(v, 0) + c
        dist = nxt
    return dist


def median(values: list[Fraction]) -> Fraction | None:
    if not values:
        return None
    v = sorted(values)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def sign_rank_test(effects: list) -> dict:
    """Section 9.4 on the list of per-base effects (Fraction, int or None)."""
    eligible = [Fraction(e) for e in effects if e is not None]
    nonzero = [e for e in eligible if e != 0]
    out = {"n_planejado": len(effects), "n_elegivel": len(eligible), "n_nulos": len(eligible) - len(nonzero),
           "n_nao_nulos": len(nonzero), "n_positivos": sum(e > 0 for e in nonzero),
           "n_negativos": sum(e < 0 for e in nonzero),
           "media": (sum(eligible, Fraction(0)) / len(eligible)) if eligible else None,
           "mediana": median(eligible), "postos": None, "Z_obs": None, "p": None,
           "estado": None, "leitura": None, "discordancia_media_Z": False}
    if not eligible:
        out["estado"] = "not_applicable"
        out["leitura"] = "no eligible base: the test is not applicable"
        return out
    if not nonzero:
        out.update(Z_obs=Fraction(0), p=Fraction(1), postos=[])
    else:
        ranks = average_ranks([abs(e) for e in nonzero])
        z = sum((r if e > 0 else -r) for e, r in zip(nonzero, ranks))
        dist = signed_rank_distribution(ranks)
        extreme = sum(c for s, c in dist.items() if abs(s) >= abs(z))
        out.update(postos=ranks, Z_obs=z, p=Fraction(extreme, 2 ** len(nonzero)))
    mean = out["media"]
    out["discordancia_media_Z"] = bool(mean != 0 and out["Z_obs"] != 0 and (mean > 0) != (out["Z_obs"] > 0))
    if len(nonzero) < MIN_NONZERO:
        out["estado"] = "not_informative"
        out["leitura"] = (f"{len(nonzero)} non-zero effect(s), fewer than {MIN_NONZERO}: "
                          "the test is not informative; the result is descriptive only")
    else:
        out["estado"] = "informative"
        if out["p"] <= LEVEL and out["Z_obs"] > 0:
            out["leitura"] = "inferential evidence in favour of the hypothesis"
        elif out["p"] <= LEVEL and out["Z_obs"] < 0:
            out["leitura"] = "result in the opposite direction"
        else:
            out["leitura"] = "insufficient evidence; not equivalence"
    if out["discordancia_media_Z"]:
        out["leitura"] += ("; the mean and Z_obs have different signs: the disagreement is reported "
                           "and no overall superiority is declared")
    return out


def as_json(result: dict) -> dict:
    """The result with fractions written as 'p/q' strings and floats beside them."""
    def conv(v):
        if isinstance(v, Fraction):
            return {"fracao": f"{v.numerator}/{v.denominator}", "valor": float(v)}
        if isinstance(v, list):
            return [conv(x) for x in v]
        return v
    return {k: conv(v) for k, v in result.items()}
