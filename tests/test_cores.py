"""Joint-core test (opf.cores): the wrappers around the external scaling package."""

import itertools
import os

import numpy as np
import pytest

from opf import cores
from opf.instance import profiles_from_weights

PKG = cores.EXTERNAL_DIR
EXAMPLE = os.path.join(PKG, "examples", "correlated_s12_n192_m50_P_a20.npz")
needs_pkg = pytest.mark.skipif(not os.path.isfile(EXAMPLE), reason="external scaling package not installed")


def brute(A, w, x):
    s = A @ x
    return max([0] + [int(w[s >= t].sum()) for t in np.unique(s)])


def test_best_threshold_matches_brute_force():
    rng = np.random.default_rng(3)
    for _ in range(200):
        A = rng.integers(0, 5, size=(9, 4))
        w = rng.choice([-3, -2, -1, 1, 2, 3], size=9)
        for x in itertools.product((0, 1), repeat=4):
            x = np.array(x)
            v, t = cores.best_threshold(A, w, x)
            assert v == brute(A, w, x)
            assert cores.rule_value(A, w, x, t) == v


def _query(prof, K, x, qid="q"):
    v, t = cores.best_threshold(prof.A, prof.w, np.array(x))
    return {"query_id": qid, "K": int(K), "L0": v, "testemunha_W2": {"x": list(map(int, x)), "t": t}}


def _example():
    z = np.load(EXAMPLE, allow_pickle=False)
    prof = profiles_from_weights(z["A"], z["w"])
    return prof, int(z["K"]), z["x0"].astype(int)


@needs_pkg
def test_certified_search_proves_the_published_no_go(tmp_path):
    prof, K, x0 = _example()
    rec = cores.run("CORE-CERT", prof, _query(prof, K, x0), 60.0, 12, str(tmp_path), "j0")
    assert rec["falha"] is None
    assert rec["veredito"] == "NO-GO" and rec["verificacao_valida"] and rec["U"] <= K
    assert os.path.isfile(tmp_path / "j0-error-tree.json")


@needs_pkg
def test_direct_separation_gives_a_verified_bound_and_the_obstruction_test(tmp_path):
    prof, K, x0 = _example()
    rec = cores.run("CORE-DIRECT", prof, _query(prof, K, x0), 15.0, 12, str(tmp_path), "j1")
    assert rec["falha"] is None and rec["verificacao_valida"]
    assert rec["L"] <= rec["U"] <= rec["U_inicial"] <= rec["U_pares"] <= rec["H_livre"]
    ob = rec["obstrucao"]
    assert ob["custo_cobertura_pares"] <= ob["custo_cobertura_com_nucleos"]
    assert ob["inviabilidade_impossivel_no_acervo"] == (ob["custo_cobertura_com_nucleos"] <= ob["B"])
    assert (rec["veredito"] == "NO-GO") == (rec["U"] <= K)


@needs_pkg
def test_smooth_search_go_is_rechecked_on_the_integer_profiles(tmp_path):
    rng = np.random.default_rng(5)
    A = rng.integers(0, 20, size=(40, 8))
    w = rng.choice([-2, -1, 1, 2], size=40)
    prof = profiles_from_weights(A, w)
    opt = max(brute(prof.A, prof.w, np.array(x)) for x in itertools.product((0, 1), repeat=8))
    x0 = np.zeros(8, dtype=int)
    x0[0] = 1
    q = _query(prof, opt - 1, x0)
    if q["L0"] >= opt:
        x0 = 1 - x0
        q = _query(prof, opt - 1, x0)
    rec = cores.run("SMOOTH", prof, q, 5.0, 0, str(tmp_path), "j2")
    assert rec["falha"] is None
    if rec["veredito"] == "GO":
        g = rec["regra_GO"]
        assert cores.rule_value(prof.A, prof.w, g["x"], g["t"]) == g["valor"] >= opt
    assert rec["L"] <= opt and rec["L"] >= q["L0"]


@needs_pkg
def test_a_witness_that_disagrees_with_the_registry_is_refused(tmp_path):
    prof, K, x0 = _example()
    q = _query(prof, K, x0)
    q["L0"] += 1
    rec = cores.run("SMOOTH", prof, q, 5.0, 0, str(tmp_path), "j3")
    assert rec["falha"] and rec["veredito"] == "INCONCLUSIVO"


def test_query_selection():
    qs = [{"query_id": f"q{i}", "classe_inicial": c, "representacao": r, "m": m}
          for i, (c, r, m) in enumerate([("aberta", "P", 20), ("aberta", "B", 20), ("aberta", "R", 100),
                                         ("GO_imediato", "P", 20), ("aberta", "B", 50)])]
    assert [q["query_id"] for q in cores.select_queries(qs)] == ["q0", "q2"]
    assert [q["query_id"] for q in cores.enumeration_queries(qs)] == ["q0", "q1"]


@needs_pkg
def test_campaign_runs_the_core_methods_and_reports(tmp_path):
    import subprocess
    import sys

    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    camp = str(tmp_path / "nuc")
    out = subprocess.run([sys.executable, "-m", "opf", "cores-plan", "--queries", q, "--out", camp, "--order-seed", "3",
                          "--root", root, "--budget", "8", "--smooth-budget", "2"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    c = campaign.Campaign(camp)
    assert len(c.plan) >= 3 and {j["metodo"] for j in c.plan} >= {"SMOOTH", "CORE-DIRECT", "CORE-CERT"}
    p = subprocess.run(worker_cmd(camp, "t0", "L1"), capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, p.stdout + p.stderr
    runs = c.collect()
    assert len(runs) == len([j for j in c.plan if j["classe"] == "cronometrada"])
    for r in runs:
        assert r["falha"] is None, r
        assert r["pacote_sha256"] == cores.package_hash()
        if r["veredito"] == "NO-GO":
            assert r["verificacao_valida"] and r["U"] <= r["K"]
        if r["veredito"] == "GO":
            assert r["regra_GO"]["valor"] >= r["K"] + 1
    rep = subprocess.run([sys.executable, "-m", "opf", "cores-report", "--campaign", camp, "--queries", q,
                          "--pilot-campaign", camp, "--out", str(tmp_path / "sub" / "rel.md")], capture_output=True, text=True)
    assert rep.returncode == 0, rep.stdout + rep.stderr
    assert "| Query |" in (tmp_path / "sub" / "rel.md").read_text()
