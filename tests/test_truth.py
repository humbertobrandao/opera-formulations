"""Truth campaign (opf.truth): damage-bounded search and rejected-weight intervals, checked by brute force."""

import itertools

import numpy as np
import pytest

from opf import truth
from opf.evaluate import evaluate, utility
from opf.instance import profiles_from_weights

gp = pytest.importorskip("gurobipy")


@pytest.fixture(scope="module")
def session():
    from opf.baselines import GurobiSession
    try:
        s = GurobiSession(wait_s=0.0)
    except Exception as exc:                     # no license on this machine
        pytest.skip(str(exc))
    yield s
    s.close()


def random_prof(rng, m, n=16, top=6):
    A = rng.integers(0, top, size=(n, m))
    w = rng.choice([-20, -3, -1, 1, 2, 20], size=n)
    return profiles_from_weights(A, w)


def all_rules(prof):
    Q = int(prof.A.sum(axis=1).max()) + 1
    for x in itertools.product((0, 1), repeat=prof.m):
        x = np.array(x)
        for t in range(Q + 2):
            yield x, t, utility(prof, x, t)


def query(prof, K, x, t):
    return {"query_id": "q", "K": int(K), "L0": int(utility(prof, np.array(x), t)),
            "testemunha_W2": {"x": [int(v) for v in x], "t": int(t)}}


def test_rejected_weight_intervals_match_enumeration(session):
    rng = np.random.default_rng(3)
    seen = {"GO": 0, "NO-GO": 0}
    for trial in range(30):
        prof = random_prof(rng, int(rng.integers(3, 6)))
        if prof.N == 0:
            continue
        opt = max(evaluate(prof, np.array(x)).value for x in itertools.product((0, 1), repeat=prof.m))
        K = opt - 1 if trial % 2 else opt
        if K + 1 - int(prof.w.sum()) <= 0:
            continue
        x0 = np.zeros(prof.m, dtype=int)
        r = truth.fn_intervals(session, prof, query(prof, K, x0, 0), budget=60.0, min_sub=10.0)
        assert r["falha"] is None, r
        want = "GO" if opt >= K + 1 else "NO-GO"
        assert r["veredito"] == want, (trial, r)
        if want == "GO":
            g = r["regra_GO"]
            assert utility(prof, np.array(g["x"]), g["t"]) == g["valor"] >= K + 1
        seen[want] += 1
    assert seen["GO"] > 3 and seen["NO-GO"] > 3


@pytest.mark.parametrize("kind", ["C", "W"])
def test_damage_budget_is_exact(session, kind, monkeypatch):
    rng = np.random.default_rng(7)
    checked = {True: 0, False: 0}
    for trial in range(25):
        prof = random_prof(rng, 4, n=12)
        if prof.N == 0:
            continue
        x0 = rng.integers(0, 2, size=prof.m)
        t0 = evaluate(prof, x0).t
        L = utility(prof, x0, t0)
        K = L + int(rng.integers(0, 3))
        corr = truth.correct_mask(prof, x0, t0)
        k = int(rng.integers(0, 4)) if kind == "C" else int(rng.integers(0, 30))
        cost = np.ones(prof.N) if kind == "C" else np.abs(prof.w)

        def dmg(x, t):
            return cost[corr & ~truth.correct_mask(prof, x, t)].sum()
        want = any(v >= K + 1 and dmg(x, t) <= k for x, t, v in all_rules(prof))
        # the start phase returns exactly (x0, t0)

        class Tr:
            x, t, best, stage = x0, t0, L, "teste"
        monkeypatch.setattr(truth, "start_rule", lambda *a, **kw: (Tr, 0.0))
        r = truth.damage(session, prof, query(prof, K, x0, t0), {}, f"T-DANO-{kind}{k}", budget=60.0)
        assert r["falha"] is None, r
        assert (r["veredito"] == "GO") == want, (trial, r)
        if want:
            g = r["regra_GO"]
            assert utility(prof, np.array(g["x"]), g["t"]) == g["valor"] >= K + 1
        else:
            assert r.get("vizinhanca_excluida")
        checked[want] += 1
    assert checked[True] > 3 and checked[False] > 3


def test_free_damage_gives_no_go(session, monkeypatch):
    rng = np.random.default_rng(1)
    prof = random_prof(rng, 4)
    opt = max(evaluate(prof, np.array(x)).value for x in itertools.product((0, 1), repeat=prof.m))
    x0 = np.zeros(prof.m, dtype=int)

    class Tr:
        x, t, best, stage = x0, 0, utility(prof, x0, 0), "teste"
    monkeypatch.setattr(truth, "start_rule", lambda *a, **kw: (Tr, 0.0))
    r = truth.damage(session, prof, query(prof, opt, x0, 0), {}, "T-DANO-LIVRE", budget=60.0)
    assert r["veredito"] == "NO-GO"


def test_plan_picks_open_queries_without_truth():
    qs = [{"query_id": f"q{i}", "classe_inicial": "aberta", "rho": rho, "m": m, "base": "taiwan",
           "representacao": "P"} for i, (rho, m) in enumerate([(1, 50), (20, 50), (20, 20), (1, 100)])]
    truth_ = {"q2": "NO-GO", "q3": "GO"}
    jobs, hard, ctrl = truth.plan(qs, truth_)
    assert [q["query_id"] for q in hard] == ["q0", "q1"]
    assert {j["metodo"] for j in jobs if j["query_id"] == "q1"} == {"T-FNI", "T-MMAX"}
    assert len([j for j in jobs if j["query_id"] == "q0"]) == 9
    assert all(j["gurobi"] for j in jobs)


def test_truth_campaign_runs_through_a_worker(tmp_path):
    import subprocess
    import sys

    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    camp = str(tmp_path / "v")
    qs = [__import__("json").loads(line) for line in open(q)]
    open_ids = [x["query_id"] for x in qs if x["classe_inicial"] == "aberta"][:3]
    assert open_ids
    jobs = [campaign.job(m, qid, 0, 20.0, extra={"grupo": "teste"})
            for qid in open_ids for m in ("T-FNI", "T-MMAX", "T-DANO-C4", "T-DANO-W16", "T-DANO-LIVRE")]
    campaign.write_plan(camp, q, root, jobs, order_seed=3)
    out = subprocess.run(worker_cmd(camp, "t0", "L1", extra=("--gurobi",)), capture_output=True, text=True,
                         timeout=1200)
    assert out.returncode == 0, out.stdout + out.stderr
    runs = campaign.Campaign(camp).collect()
    assert len(runs) == len(jobs)
    verdicts = {}
    for r in runs:
        assert r.get("falha") in (None, "limite_de_busca"), r
        if r["veredito"] in ("GO", "NO-GO") and r["metodo"] in ("T-FNI", "T-MMAX", "T-DANO-LIVRE"):
            verdicts.setdefault(r["query_id"], set()).add(r["veredito"])
    assert verdicts and all(len(v) == 1 for v in verdicts.values())   # decided, and no conflict between exact arms
    rep = subprocess.run([sys.executable, "-m", "opf", "truth-report", "--campaign", camp, "--queries", q,
                          "--pilot-campaign", camp, "--prior", "--out", str(tmp_path / "rv.md")],
                         capture_output=True, text=True)
    assert rep.returncode == 0, rep.stdout + rep.stderr
