"""Delivery 14, second part: mechanism sample, synthetic pools, support-block
cells and plans (specification 011, Sections 11.3, 11.4, 11.6 to 11.8)."""

import json
import math

import numpy as np
import pytest

from opf import analysis as A
from opf import final_plan, mechanism, pilot, synthetic
from opf.bounds import h_int
from opf.evaluate import enumerate_all
from test_dsub import random_profiles
from test_final import Q, R


def test_regions_are_the_same_in_p_and_r_and_have_the_planned_depths():
    r1, r2 = mechanism.regions("adult", 26), mechanism.regions("adult", 26)
    assert r1 == r2 and len(r1) == 10
    assert [r["profundidade"] for r in r1] == [0] + [math.ceil(f * 26) for f in mechanism.DEPTHS for _ in range(3)]
    for r in r1:
        cols = [j for j, _ in r["caminho"]]
        assert len(set(cols)) == len(cols) and all(0 <= j < 26 for j in cols)
    assert mechanism.regions("bank", 26) != r1


def test_mechanism_region_limit_marks_the_region_not_concluded():
    """PO-D64: with no time left, the region stops at the first step that has a
    limit and is not concluded; with the limit, the same region is concluded and
    its measures equal those without a limit. Old records (no t_regiao_s) are
    judged by the sum of their times."""
    rng = np.random.default_rng(64)
    prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=4)
    while prof.m < 3:
        prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=4)
    K = enumerate_all(prof).optimum.value
    path = [[0, 1], [1, 0]]
    cut = mechanism.measure(prof, K, path, region_limit=0.0)
    assert cut["concluida"] is False and cut["etapa_interrompida"] == "rede_restrita"
    assert "rede_completa" not in cut and not mechanism.concluded(cut)
    full = mechanism.measure(prof, K, path)
    free = mechanism.measure(prof, K, path, region_limit=None)
    assert full["concluida"] and mechanism.concluded(full) and full["etapa_interrompida"] is None
    for key in ("rede_restrita", "rede_completa"):
        assert {k: v for k, v in full[key].items() if not k.startswith("t_")} == \
               {k: v for k, v in free[key].items() if not k.startswith("t_")}
    old = {"t_H_int_s": 1.0, "rede_restrita": {"t_rede_s": 1.0, "t_fluxo_alvo_s": 1.0, "t_fluxo_max_s": 1.0},
           "rede_completa": {"t_rede_s": 1.0, "t_fluxo_alvo_s": 1.0, "t_fluxo_max_s": 7000.0},
           "caminho_herdado": {"t_caminho_herdado_s": 1.0}, "LP": {"t_total_s": 600.0}, "t_max_regiao_s": 60.0}
    assert mechanism.region_seconds(old) == 7667.0 and not mechanism.concluded(old)
    old["rede_completa"]["t_fluxo_max_s"] = 1.0
    assert mechanism.concluded(old)


def test_mechanism_bounds_are_valid_and_ordered():
    """In every region: the complete network bound <= the restricted one; both
    and H_int are >= the true maximum of the region; 'fechou' only when the
    bound is <= K; the inherited path closes no later than the region."""
    rng = np.random.default_rng(311)
    seen = 0
    for _ in range(200):
        prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=4)
        if prof.m < 3:
            continue
        u = enumerate_all(prof).optimum.value
        K = u
        path = [[0, 1], [1, 0]]
        out = mechanism.measure(prof, K, path)
        # true maximum of the region by brute force
        best = -1
        for code in range(2 ** prof.m):
            x = [(code >> j) & 1 for j in range(prof.m)]
            if x[0] != 1 or x[1] != 0:
                continue
            from opf.evaluate import evaluate
            best = max(best, evaluate(prof, np.array(x)).value)
        rr, rc = out["rede_restrita"], out["rede_completa"]
        assert rc["H"] <= rr["H"] or rr["positivos"] < rc["positivos"]
        assert rc["H"] >= best and out["H_int"] >= best
        if out["tau"] > 0:
            assert rr["H"] >= best
        assert rc["fechou"] == (rc["H"] <= K) or not rc["fechou"]
        if rc["fechou"]:
            assert rc["H"] <= K
        assert out["fechou_int"] == (out["H_int"] <= K)
        seen += 1
    assert seen >= 50


def test_synthetic_pools_follow_the_generator():
    p = synthetic.synthetic_pool("sint_n4000_c08", 1)
    assert p["prob"].shape == (4000, synthetic.MAX_M) and abs(p["y"].mean() - 0.3) < 0.03
    assert p["sha256"] == synthetic.synthetic_pool("sint_n4000_c08", 1)["sha256"]
    assert p["sha256"] != synthetic.synthetic_pool("sint_n4000_c08", 2)["sha256"]
    lo = synthetic.synthetic_pool("sint_n4000_c02", 1)["prob"]
    corr = lambda P: np.corrcoef(P[:, :20].T)[np.triu_indices(20, 1)].mean()
    assert corr(p["prob"]) > corr(lo) + 0.2                          # c controls the correlation
    assert synthetic.parse(synthetic.name(16000, "0.2")) == (16000, 0.2)
    inst, _ = pilot.cell_instance(p, "P", 200, 5)
    assert inst.profiles.m == 200


def test_support_cells_and_plans():
    lab = lambda b, m, rep, rho=20: f"{b} s0 m={m} {rep} D=1000 rho={rho} FN"
    qs = {}
    for b in final_plan.EVALUATION:
        for m in mechanism.MS:
            for rep in ("P", "R"):
                q = Q(f"{b}{m}{rep}", [lab(b, m, rep)], cls="GO_imediato" if m == 20 else "aberta")
                qs[q["query_id"]] = q
    jobs, missing = final_plan.mechanism_jobs(qs)
    assert not missing and len(jobs) == 720
    assert all(j["gurobi"] and j["classe"] == "cronometrada" for j in jobs)
    p_paths = [j["caminho"] for j in jobs if j["query_id"] == "adult26P"]
    r_paths = [j["caminho"] for j in jobs if j["query_id"] == "adult26R"]
    assert p_paths == r_paths and len(p_paths) == 10
    _, missing = final_plan.mechanism_jobs({k: v for k, v in qs.items() if k != "adult26R"})
    assert missing == [("adult", 26, "R")]
    q20 = Q("u1", [lab("adult", 20, "P", 5)])
    runs = [R("u1", "E0-G", "NO-GO", T=5.0, completa=True, U_estrela=1234, bloco="principal"),
            R("u1", "E0-G", "NO-GO", T=5.0, completa=True, U_estrela=1234, bloco="repeticao")]
    cells = final_plan.support_cells({"u1": q20}, runs, exists=lambda p: "adult" in p)
    assert len(cells["sensibilidade"]) == 12 * 9 * 5 and len(cells["escala"]) == 144
    assert len(cells["pool_heterogeneo"]) == 9 and cells["pool_heterogeneo"][0]["m"] == 20
    assert [c["K_fixo"] for c in cells["suplemento"]] == [1234]
    labels = {pilot.label(c) for c in cells["sensibilidade"]}
    assert len(labels) == len(cells["sensibilidade"])                 # the variants never collide
    sup = {"s1": dict(Q("s1", [lab("adult", 26, "P")]), bloco_apoio="sensibilidade"),
           "s2": dict(Q("s2", [lab("adult", 26, "R")], cls="NO-GO_imediato"), bloco_apoio="sensibilidade")}
    ctrl = Q("c1", [lab("taiwan", 20, "P")])
    first, jobs = final_plan.support_jobs(sup, [ctrl], {"c1": "NO-GO"})
    assert [(j["query_id"], j["metodo"]) for j in jobs] == [("s1", "D-sub-R"), ("s1", "P3")]
    assert [j["deve_decidir"] for j in first] == [True, False]


@pytest.fixture(scope="module")
def session():
    try:
        import gurobipy  # noqa: F401
    except ImportError:
        pytest.skip("gurobipy not available")
    from opf import baselines
    s = baselines.GurobiSession()
    yield s
    s.close()


def test_mechanism_lp_and_region_maximum_with_gurobi(session):
    from opf.evaluate import evaluate
    rng = np.random.default_rng(77)
    n = 0
    for _ in range(60):
        prof = random_profiles(rng, max_m=6, max_n=10, top=4, max_w=3)
        if prof.m < 3:
            continue
        u = enumerate_all(prof).optimum.value
        path = [[0, 1], [2, 0]]
        out = mechanism.measure(prof, u, path, session=session, lp_limit=30, mip_limit=30)
        best = max(evaluate(prof, np.array([(c >> j) & 1 for j in range(prof.m)])).value
                   for c in range(2 ** prof.m) if (c >> 0) & 1 == 1 and (c >> 2) & 1 == 0)
        assert out["max_regiao_otimo"] and abs(out["max_regiao_melhor"] - best) < 1e-6
        assert out["LP"]["valor"] >= best - 1e-6
        n += 1
    assert n >= 20


def test_synthetic_cells_screen_and_run_in_campaigns(tmp_path):
    import subprocess
    from opf import campaign
    from opf.registry import QueryRegistry
    from test_campaign import worker_cmd
    cells = [{"base": synthetic.name(1000, c), "semente_celula": 0, "m": 20, "representacao": rep, "rho": 5,
              "erro_caro": "FN", "papel_base": "sintetica", "tipo_pool": "sintetico", "bloco": "escala"}
             for c in synthetic.CS for rep in ("P", "R")]
    jobs = [campaign.job("SCREEN", pilot.label(c), 0, 0.0, extra={"celula": c, "orcamento_W2": 3000}) for c in cells]
    scr = str(tmp_path / "scr")
    campaign.write_plan(scr, None, ".", jobs, 1)
    p = subprocess.run(worker_cmd(scr, "u0", "L1", "nao_cronometrada"), capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stdout + p.stderr
    reg = QueryRegistry()
    for r in campaign.Campaign(scr).collect():
        reg.add(r["consulta"])
    path = str(tmp_path / "q.jsonl")
    reg.write(path)
    qs = list(reg.queries.values())
    assert all(q["tipo_pool"] == "sintetico" and q["bloco_apoio"] == "escala" for q in qs)
    opened = [q for q in qs if q["classe_inicial"] == "aberta"]
    assert opened
    run = str(tmp_path / "run")
    campaign.write_plan(run, path, ".", [campaign.job("D-sub-R", q["query_id"], 0, 30.0, extra={"bloco": "escala"})
                                         for q in opened], 1)
    p = subprocess.run(worker_cmd(run, "t0", "L1"), capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stdout + p.stderr
    recs = campaign.Campaign(run).collect_with_plan()
    assert len(recs) == len(opened) and all(r.get("falha") in (None, "limite_de_busca") for r in recs)
    assert all(r["status_verificador"] == "VALIDO" for r in recs if r["veredito"] == "NO-GO")


def test_test_partition_maps_and_reference():
    """PO-D61: the rank map reproduces the ranks of the audit; the reference
    rule has the value of reference_h0; the GO rule is chosen by utility, then
    by the method order."""
    from opf import test_partition as TP
    from opf.evaluate import reference_h0
    from opf.instance import Payoffs, aggregate, quantize, upper_ranks
    rng = np.random.default_rng(5)
    for _ in range(30):
        n, m = int(rng.integers(20, 200)), int(rng.integers(2, 8))
        prob = rng.random((n, m))
        y = (rng.random(n) < 0.3).astype(np.int64)
        pay = Payoffs(int(rng.choice([1, 5, 20])), 1)
        P = quantize(prob, 1000)
        assert np.array_equal(TP.represent(P, P, "R", 1000, pay), upper_ranks(P))
        h0 = TP.reference_rule(P, y, pay)
        assert h0["valor"] == reference_h0(aggregate(P, y, pay))
        assert TP.apply_reference(h0, P, y, pay) == h0["valor"]
        Pt = quantize(rng.random((50, m)), 1000)
        r = TP.represent(P, Pt, "R", 1000, pay)
        assert (r >= 0).all() and (r <= n - 1).all()
    rules = [("P3", {"x": [1], "t": 1, "V": 10}), ("D-sub-R", {"x": [0], "t": 1, "V": 10}),
             ("M-max", {"x": [1], "t": 2, "V": 12})]
    assert TP.choose_go_rule(rules)[0] == "M-max"
    assert TP.choose_go_rule(rules[:2])[0] == "D-sub-R"


def test_chunked_separation_equals_one_call_and_stops_at_the_deadline(monkeypatch):
    """The LP of the mechanism sample checks its time limit between chunks of
    pairs; without reaching the deadline the cuts are identical to one call."""
    import time
    from opf import p3
    rng = np.random.default_rng(7)
    seen = 0
    for _ in range(60):
        prof = random_profiles(rng, max_m=7, max_n=14, top=6, max_w=4)
        if prof.m < 3 or prof.positive.size == 0 or prof.negative.size == 0:
            continue
        A = np.ascontiguousarray(prof.A, dtype=np.int64)
        pos, neg = prof.positive.astype(np.int64), prof.negative.astype(np.int64)
        zbar = rng.random(prof.N)
        xbar = rng.random(prof.m)
        P, Nn, D = p3._candidate_pairs(pos, neg, zbar, 0, p3.TOL)
        if P.size < 3:
            continue
        ref = p3._fractional_separation(A, P, Nn, D, xbar, 0, p3.LP3_DP_LIMIT, p3.TOL)
        monkeypatch.setattr(p3, "SEPARATION_CHUNK", 2)
        got = p3._fractional_separation_until(A, P, Nn, D, xbar, 0, p3.LP3_DP_LIMIT, p3.TOL,
                                              time.perf_counter() + 3600)
        assert got[5] is False
        for a, b in zip(ref, got[:5]):
            assert np.array_equal(a, b)
        stop = p3._fractional_separation_until(A, P, Nn, D, xbar, 0, p3.LP3_DP_LIMIT, p3.TOL,
                                               time.perf_counter() - 1)
        assert stop[5] is True and stop[0].size == 0
        monkeypatch.setattr(p3, "SEPARATION_CHUNK", 4096)
        one = p3.lp3_reference(prof, (), (), backend="highs", time_limit=600.0)
        monkeypatch.setattr(p3, "SEPARATION_CHUNK", 2)
        two = p3.lp3_reference(prof, (), (), backend="highs", time_limit=600.0)
        assert one["valor"] == two["valor"] and one["estado"] == two["estado"] and one["cortes"] == two["cortes"]
        seen += 1
    assert seen >= 10


def test_lp_finished_requires_the_lp_limit():
    med = {"LP": {"terminou": True, "t_total_s": 650.0}}
    assert not mechanism.lp_finished(med)
    med["LP"]["t_total_s"] = 599.0
    assert mechanism.lp_finished(med)
    assert not mechanism.lp_finished({"LP": {"terminou": False, "t_total_s": 10.0}})
    assert not mechanism.lp_finished({})


def test_instance_cache_keeps_tree_and_heterogeneous_pools_apart(monkeypatch, tmp_path):
    """The same dataset and seed have two pools; the cache must not hand the one
    loaded first to a query of the other kind (18/12/2026, support blocks)."""
    from types import SimpleNamespace
    from opf import campaign
    loads = []

    def fake_load(root, base, seed, kind="arvores"):
        loads.append(kind)
        return {"sha256": f"sha-{kind}"}

    monkeypatch.setattr(pilot, "load_pool", fake_load)
    monkeypatch.setattr(pilot, "cell_instance", lambda pool, *a, **k: (SimpleNamespace(profiles=pool["sha256"]), None))
    monkeypatch.setattr(campaign.InstanceCache, "_store", lambda self, qid, q, prof: (prof, qid))
    qs = {k: {"query_id": k, "tipo_pool": k, "base": "bank", "semente_celula": 0, "registro_sha256": f"sha-{k}",
              "representacao": "P", "m": 20, "rho": 1} for k in ("arvores", "heterogeneo")}
    cache = campaign.InstanceCache(SimpleNamespace(dir=str(tmp_path), info={}), qs)
    assert cache.get("arvores")[0] == "sha-arvores"
    assert cache.get("heterogeneo")[0] == "sha-heterogeneo"
    assert loads == ["arvores", "heterogeneo"]
