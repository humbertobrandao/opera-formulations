"""Comparators S0, S1 (two configurations), M-max and CP-SAT give the verdict of
the enumeration (test 17).

Gurobi tests run in the gurobi image with the size-limited license, which these
sizes respect; CP-SAT tests run in both images.
"""

import os

import numpy as np
import pytest

from opf import baselines, primal
from opf.evaluate import enumerate_all, utility
from opf.instance import Payoffs, build_instance

try:
    import gurobipy  # noqa: F401
    HAS_GUROBI = True
except ImportError:
    HAS_GUROBI = False


@pytest.fixture(scope="module")
def session():
    if not HAS_GUROBI:
        pytest.skip("gurobipy not available")
    s = baselines.GurobiSession()
    yield s
    s.close()


def instances(seed, count=50):
    """50 registers with m <= 12 in B, P and R (one representation each, cycling)."""
    rng = np.random.default_rng(seed)
    out = []
    for k in range(count):
        n, m = int(rng.integers(20, 60)), int(rng.integers(2, 13))
        prob = rng.random((n, m))
        y = (rng.random(n) < 0.35).astype(np.int64)
        rep = ("B", "P", "R")[k % 3]
        prof = build_instance(prob, y, rep, 100, Payoffs(int(rng.integers(1, 6)), 1)).profiles
        if prof.N:
            out.append(prof)
    return out


def check(method, prof, K, expected, session=None, seed=0):
    wit = primal.run(prof, budget=None, seed=0).rule
    r = baselines.solve(method, prof, K, wit if wit.value < K + 1 else None, seed=seed, session=session)
    assert r.verdict == expected, (method, K, r.verdict, r.status, r.failure)
    if r.verdict == "GO":
        assert r.rule.value >= K + 1 and utility(prof, np.array(r.rule.x), r.rule.t) == r.rule.value
    return r


@pytest.mark.parametrize("method", ["S0", "S1", "S1-agressivo", "M-max", "P3", "P3+"])
def test_17_gurobi_comparators_match_enumeration(method, session):
    for prof in instances(171):
        u = enumerate_all(prof).optimum.value
        check(method, prof, u - 1, "GO", session)
        check(method, prof, u, "NO-GO", session)


def test_17_cpsat_matches_enumeration():
    for prof in instances(172):
        u = enumerate_all(prof).optimum.value
        check("CP-SAT", prof, u - 1, "GO")
        check("CP-SAT", prof, u, "NO-GO")


def test_m_max_receives_a_feasible_start_and_reports_it(session):
    prof = instances(173, 3)[0]
    u = enumerate_all(prof).optimum.value
    wit = primal.run(prof, budget=None).rule
    r = baselines.solve("M-max", prof, u, wit, session=session)
    assert r.start_passed == "inicial" and r.start_accepted in (True, False, None)
    assert r.verdict == "NO-GO" and r.bound is not None and r.bound <= u + 0.5


def test_seeds_do_not_change_verdicts(session):
    prof = instances(174, 3)[1]
    u = enumerate_all(prof).optimum.value
    for seed in (0, 1, 2):
        check("S1", prof, u, "NO-GO", session, seed)
        check("CP-SAT", prof, u, "NO-GO", seed=seed)


def test_session_waits_while_the_license_is_busy(monkeypatch):
    """A refused session is retried until the license frees one; other errors are not retried."""
    if not HAS_GUROBI:
        pytest.skip("gurobipy not available")
    import gurobipy as gp
    calls = {"n": 0}
    real_start = gp.Env.start

    class FakeEnv:
        def __init__(self, empty=True):
            pass

        def setParam(self, *a):
            pass

        def start(self):
            calls["n"] += 1
            if calls["n"] < 3:
                raise gp.GurobiError(10009, "Too many sessions, 5 active sessions for a baseline of 2")

        def dispose(self):
            pass

    monkeypatch.setattr(gp, "Env", FakeEnv)
    monkeypatch.setattr(baselines.time, "sleep", lambda s: None)
    messages = []
    s = baselines.GurobiSession(wait_s=600, retry_s=60, log=messages.append)
    assert calls["n"] == 3 and s.license_waits == 2
    assert any("license busy" in m for m in messages)
    calls["n"] = -100
    with pytest.raises(baselines.LicenseUnavailable):
        baselines.GurobiSession(wait_s=0, retry_s=60)


def test_17_m_max_stop_reason_matches_the_verdict(session):
    """PO-D44: the M-max stops by BestObjStop exactly on the GO and by
    BestBdStop exactly on the NO-GO."""
    for prof in instances(175, 20):
        u = enumerate_all(prof).optimum.value
        for K, expected, stop in ((u - 1, "GO", "BestObjStop"), (u, "NO-GO", "BestBdStop")):
            r = check("M-max", prof, K, expected, session)
            assert r.extra["diagnostico"]["motivo_parada"] == stop, (K, r.extra["diagnostico"])


@pytest.mark.parametrize("method", ["P3", "P3+", "M-max"])
def test_17_diagnostic_capture_changes_neither_verdict_nor_nodes(method, session, tmp_path):
    for prof in instances(176, 8):
        u = enumerate_all(prof).optimum.value
        for K in (u - 1, u):
            baselines.DIAG_DIR = None
            a = baselines.solve(method, prof, K, None, seed=0, session=session)
            baselines.DIAG_DIR = str(tmp_path)
            try:
                b = baselines.solve(method, prof, K, None, seed=0, session=session)
            finally:
                baselines.DIAG_DIR = None
            assert (a.verdict, a.nodes) == (b.verdict, b.nodes), (method, K)
            d = b.extra["diagnostico"]
            assert d["log"] and os.path.exists(d["log"]) and "motivo_parada" in d and "linhas" in d


def test_p3plus_separates_at_the_root_always(session):
    """Section 8.4 ("at the root always"; PO-D47): the root round runs in every
    P3+ run, finds covers on some instances, stops by itself, and the verdict
    stays that of the enumeration."""
    with_cuts = 0
    for prof in instances(177, 30):
        u = enumerate_all(prof).optimum.value
        for K, expected in ((u - 1, "GO"), (u, "NO-GO")):
            r = check("P3+", prof, K, expected, session)
            e = r.extra
            assert e["rodadas_raiz"] >= 1 and e["parada_raiz"] in ("sem_cortes", "relaxacao_inviavel")
            with_cuts += e["cortes_raiz"] > 0
            p3 = baselines.solve("P3", prof, K, None, seed=0, session=session)
            assert p3.extra["rodadas_raiz"] == 0
    assert with_cuts > 0


def test_p3plus_root_round_respects_its_share_of_the_budget(session):
    prof = instances(178, 3)[0]
    u = enumerate_all(prof).optimum.value
    r = baselines.solve("P3+", prof, u, None, seed=0, session=session, budget=30.0)
    assert r.verdict == "NO-GO" and r.extra["t_raiz_p3plus_s"] <= 0.1 * 30.0 + 1.0
