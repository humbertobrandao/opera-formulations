"""Sorted flow at a fixed selection, aggregated cuts (7) and (9), P3A, MX and the
study diagnostics."""

import itertools

import numpy as np
import pytest

from opf import selection_cuts as sc
from opf import study
from opf.evaluate import enumerate_all, evaluate
from opf.instance import profiles_from_weights
from opf.pairs import PairState
from opf.bounds import h_par


def rand_prof(rng):
    m, N = int(rng.integers(1, 7)), int(rng.integers(2, 10))
    A = rng.integers(0, 10, (N, m))
    w = rng.integers(-5, 6, N)
    w[w == 0] = 1
    return profiles_from_weights(A, w)


def all_x(m):
    return [np.array(b, dtype=np.int64) for b in itertools.product((0, 1), repeat=m)]


def test_sorted_flow_is_maximum_and_uses_forced_pairs():
    rng = np.random.default_rng(9)
    for _ in range(400):
        prof = rand_prof(rng)
        if not (prof.w > 0).any() or not (prof.w < 0).any():
            continue
        x = rng.integers(0, 2, prof.m)
        F, ap, an, af = sc.sorted_flow(prof, x)
        assert F == evaluate(prof, x).value
        s = prof.A @ x
        assert np.all(s[ap] <= s[an]) and np.all(af > 0)
        for p in set(ap.tolist()):
            assert af[ap == p].sum() <= prof.w[p]
        for n in set(an.tolist()):
            assert af[an == n].sum() <= -prof.w[n]
        assert ap.size <= (prof.w > 0).sum() + (prof.w < 0).sum() - 1


def test_aggregated_cuts_are_valid_on_every_selection():
    rng = np.random.default_rng(10)
    checked = 0
    for _ in range(300):
        prof = rand_prof(rng)
        xb = rng.integers(0, 2, prof.m)
        Fb, c = sc.aggregated_cut(prof, xb)
        K = Fb + int(rng.integers(0, 3))
        out = sc.decision_cut(prof, xb, K)
        for x in all_x(prof.m):
            b = sc.b_vector(xb, x)
            Fx = evaluate(prof, x).value
            assert Fx <= Fb + int((c * b).sum())                     # (7)
            if out is not None and Fx >= K + 1:
                coef, delta, _ = out
                assert int((coef * b).sum()) >= delta                # (9)
            checked += 1
        if out is not None:
            coef, delta, _ = out
            assert int((coef * sc.b_vector(xb, xb)).sum()) == 0 < delta   # removes xbar
    assert checked > 2000


def test_study_diagnostics_on_small_instances():
    rng = np.random.default_rng(12)
    for _ in range(30):
        prof = rand_prof(rng)
        if not (prof.w > 0).any() or not (prof.w < 0).any():
            continue
        u = enumerate_all(prof).optimum.value
        hm = h_par(PairState(prof))[0]
        d = study.diag_root(prof, u, hm, time_limit=30, max_pairs=50, witness_x=rng.integers(0, 2, prof.m))
        assert d["LP_coberturas"] >= u - 1e-6 and d["LP_coberturas"] <= hm + 1e-6
        for g in d["regioes"]:
            assert g["LP_coberturas"] <= g["H_par"] + 1e-6 and g["H_par"] <= g["H_int"]
        st = study.diag_structure(prof)
        assert st["m"] == prof.m and st["maior_cadeia"] >= 1


def test_study_select_fixes_hard_and_control_queries():
    def q(i, m, rho, rep):
        return {"query_id": f"q{i}", "classe_inicial": "aberta", "base": "taiwan", "representacao": rep, "m": m,
                "rho": rho, "rotulos": [f"l{i}"]}
    queries = [q(i, m, rho, rep) for i, (m, rho, rep) in enumerate(
        [(20, 1, "P"), (20, 1, "R"), (20, 1, "P"), (20, 1, "R"), (50, 20, "P"), (50, 20, "R"),
         (20, 20, "P"), (20, 20, "R"), (20, 20, "P"), (20, 20, "R")])]
    runs = [{"query_id": f"q{i}", "metodo": "D-sub", "veredito": "NO-GO", "T_neg_s": 10.0,
             "status_verificador": "VALIDO"} for i in range(6, 10)]
    sel = study.select(queries, runs, seed=1)
    groups = [c["grupo"] for c in sel["consultas"]]
    assert groups.count("controle NO-GO") == 4
    assert sum(g.startswith("dificil m=20") for g in groups) == 4 and sum(g.startswith("dificil m=50") for g in groups) == 2


try:
    import gurobipy  # noqa: F401
    HAS_GUROBI = True
except ImportError:
    HAS_GUROBI = False


@pytest.mark.skipif(not HAS_GUROBI, reason="gurobipy not available")
@pytest.mark.parametrize("method", ["P3A", "MX"])
def test_cut_masters_match_enumeration(method):
    from opf import baselines, primal
    from test_baselines import instances
    s = baselines.GurobiSession()
    try:
        for prof in instances(173, count=30):
            u = enumerate_all(prof).optimum.value
            wit = primal.run(prof, budget=None, seed=0).rule
            for K, exp in ((u - 1, "GO"), (u, "NO-GO")):
                r = baselines.solve(method, prof, K, wit if wit.value < K + 1 else None, session=s)
                assert r.verdict == exp, (method, K, r.verdict, r.status)
    finally:
        s.close()
