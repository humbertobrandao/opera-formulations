"""Specification 010: E0-G, D-sub-R, tree-size probe, PORT and the control gate (tests 25 to 29)."""

import itertools
import json
import os
import subprocess
import sys

import numpy as np

from opf import dsub, frontier, gray, pilot
from opf.evaluate import enumerate_all, evaluate, utility
from opf.instance import profiles_from_weights
from test_dsub import prove, random_profiles


def test_25_e0g_matches_the_enumeration_and_visits_every_selection():
    rng = np.random.default_rng(25)
    for _ in range(200):
        prof = random_profiles(rng, max_m=8, max_n=12, top=5)
        e = enumerate_all(prof).optimum.value
        g = gray.enumerate_gray(prof)
        assert g.completed and g.selections == 2 ** prof.m and g.optimum.value == e
        assert utility(prof, np.array(g.optimum.x), g.optimum.t) == g.optimum.value
        early = gray.enumerate_gray(prof, K=e - 1)
        assert early.go and early.optimum.value >= e
        assert not gray.enumerate_gray(prof, K=e).go
    for _ in range(20):
        A = rng.integers(0, 50, size=(30, 12))
        w = rng.choice([-5, -2, -1, 1, 3, 20], size=30)
        prof = profiles_from_weights(A, w)
        assert gray.enumerate_gray(prof).optimum.value == enumerate_all(prof).optimum.value


def test_25_gray_order_visits_distinct_selections():
    seen = {tuple(gray._selection(i, 6)) for i in range(64)}
    assert len(seen) == 64
    for i in range(1, 64):
        assert sum(a != b for a, b in zip(gray._selection(i, 6), gray._selection(i - 1, 6))) == 1


def test_26_restricted_positives_rule():
    prof = profiles_from_weights(np.array([[1, 1], [5, 5], [2, 0], [0, 0], [9, 9]]), np.array([4, 4, 4, -3, -1]))
    K = prof.h_free - 5                      # tau = 5
    keep = dsub.restricted_positives(prof, K, 1.4)
    means = {int(g): prof.A[g].sum() for g in prof.positive}
    order = sorted(prof.positive, key=lambda g: (means[int(g)], int(g)))
    assert list(keep) == sorted(order[:2])   # 4 + 4 = 8 >= 1.4 * 5 = 7
    assert list(dsub.restricted_positives(prof, K, 1e9)) == list(prof.positive)


def test_26_dsub_r_same_verdicts_and_valid_certificates(tmp_path):
    rng = np.random.default_rng(26)
    cfg = dsub.DsubConfig("BR0", restrict=1.4)
    checked = 0
    for _ in range(150):
        prof = random_profiles(rng, max_m=6, max_n=10, top=5, max_w=20)
        u = enumerate_all(prof).optimum.value
        for K in sorted({u - 1, u, u + 1}):
            r, status, _ = prove(prof, K, str(tmp_path), cfg, name="r")
            if K >= u:
                assert r.verdict == "NO-GO" and status == "VALIDO"
                checked += 1
            else:
                assert r.verdict == "GO" and r.rule.value >= K + 1
    assert checked > 100


def test_26_dsub_r_with_every_positive_is_the_dsub(tmp_path):
    rng = np.random.default_rng(7)
    same = 0
    for _ in range(60):
        prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=5)
        u = enumerate_all(prof).optimum.value
        a, _, (_, _, ca) = prove(prof, u, str(tmp_path), dsub.DsubConfig("BR0"), name="a")
        b, _, (_, _, cb) = prove(prof, u, str(tmp_path), dsub.DsubConfig("BR0", restrict=1e9), name="b")
        assert a.verdict == b.verdict and a.nodes == b.nodes
        if a.verdict == "NO-GO":
            ta = [l for l in open(ca)][1:]
            tb = [l for l in open(cb)][1:]
            assert ta == tb
            same += 1
    assert same > 20


def test_27_probe_estimates_the_tree_and_leaves_no_state():
    rng = np.random.default_rng(27)
    good = 0
    for _ in range(40):
        A = rng.integers(0, 30, size=(40, 9))
        w = rng.choice([-3, -2, -1, 1, 2, 3], size=40)
        prof = profiles_from_weights(A, w)
        u = enumerate_all(prof).optimum.value
        cfg = dsub.DsubConfig("BR0")
        r = dsub.run(prof, u, None, cfg)
        if r.verdict != "NO-GO" or r.nodes < 8:
            continue
        real = r.nodes + 1
        p = frontier.probe_tree(prof, u, cfg, dives=2000, seed=1)
        assert p["mergulhos"] == 2000
        good += abs(p["folhas_estimadas"] - real) / real < 0.25
    assert good >= 3


def test_29_w2_budget_rule():
    cal = {20: 126270, 50: 117415, 100: 109050}
    assert pilot.w2_budget(20, cal) == 126270 and pilot.w2_budget(100, cal) == 109050
    assert pilot.w2_budget(26, cal) == 124499
    assert pilot.w2_budget(32, cal) == round(126270 - 12 / 30 * (126270 - 117415))
    assert len(list(pilot.cells(ms=pilot.FRONTIER_MS))) == 2 * 3 * 6 * 3 * 3


def test_28_frontier_campaign_with_controls(tmp_path):
    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    qs = [json.loads(line) for line in open(q)]
    opened = [x for x in qs if x["classe_inicial"] == "aberta"][:4]
    assert opened
    # the truth of the controls from E0
    from opf.campaign import Campaign, InstanceCache
    measured = [campaign.job(m, x["query_id"], 0, 30.0) for x in opened for m in ("E0-G", "D-sub-R", "PORT")]
    measured += [campaign.job("SONDA", x["query_id"], 0, 20.0, extra={"mergulhos": 8}) for x in opened]

    def run(name, expected):
        camp = str(tmp_path / name)
        first = [campaign.job(m, opened[0]["query_id"], 0, 30.0,
                              extra={"verdade_esperada": expected, "deve_decidir": True}) for m in ("E0-G", "PORT")]
        campaign.write_plan(camp, q, root, measured, 5, first=first)
        procs = [subprocess.Popen(worker_cmd(camp, f"t{k}", "L1"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True) for k in range(2)]
        procs.append(subprocess.Popen(worker_cmd(camp, "u0", "L1", "nao_cronometrada"), stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True))
        outs = [p.communicate(timeout=900)[0] for p in procs]
        assert all(p.returncode == 0 for p in procs), "\n".join(outs)
        return Campaign(camp)

    probe = run("probe", None)                     # no expectation: learn the truth of the first control
    rec = next(r for r in probe.collect() if r["metodo"] == "E0-G" and r["query_id"] == opened[0]["query_id"])
    truth = rec["veredito"]
    assert truth in ("GO", "NO-GO")
    ok = run("ok", truth)
    assert ok.stopped() is None
    runs = ok.collect()
    assert len(runs) == len(ok.plan)
    verdicts = {}
    for r in runs:
        if r["metodo"] == "SONDA":
            assert r["sonda"]["BR0"]["mergulhos"] >= 1
            continue
        assert r.get("falha") in (None, "limite_de_busca"), r
        if r["veredito"] in ("GO", "NO-GO"):
            verdicts.setdefault(r["query_id"], set()).add(r["veredito"])
    assert verdicts and all(len(v) == 1 for v in verdicts.values())
    bad = run("bad", "NO-GO" if truth == "GO" else "GO")
    assert bad.stopped()
    done = bad.collect()
    assert all(r.get("verdade_esperada") for r in done)          # only controls ran
    rep = subprocess.run([sys.executable, "-m", "opf", "frontier-report", "--campaign", str(tmp_path / "ok"),
                          "--pilot-campaign", str(tmp_path / "ok"), "--prior", "--out", str(tmp_path / "f.md")],
                         capture_output=True, text=True)
    assert rep.returncode == 0, rep.stdout + rep.stderr
    assert "Viability gate" in (tmp_path / "f.md").read_text()
    chk = subprocess.run([sys.executable, "-m", "opf", "restriction-check", "--campaign", str(tmp_path / "ok")],
                         capture_output=True, text=True)
    assert chk.returncode == 0 and "PASS" in chk.stdout + chk.stderr, chk.stdout + chk.stderr


def test_final_plan_cells_and_jobs():
    from opf import final_plan
    cells = list(final_plan.cells())
    assert len(cells) == 12 * 243
    assert {c["erro_caro"] for c in cells if c["base"] in ("spambase", "magic", "nomao")} == {"FP"}
    assert {c["erro_caro"] for c in cells if c["base"] == "adult"} == {"FN"}
    assert pilot.label(cells[0]).endswith("FN")
    qs = [{"query_id": f"q{i}", "classe_inicial": "aberta", "m": m} for i, m in enumerate((20, 32, 50, 100))]
    qs.append({"query_id": "qx", "classe_inicial": "GO_imediato", "m": 20})
    ctrl = [{"query_id": "c1"}, {"query_id": "c2"}]
    first, measured = final_plan.main_jobs(qs, ctrl, {"c1": "NO-GO", "c2": "GO"}, 600.0, seed=1)
    assert len(first) == 6 and all(j["verdade_esperada"] for j in first)
    assert not next(j for j in first if j["query_id"] == "c2" and j["metodo"] == "D-sub-R")["deve_decidir"]
    main = [j for j in measured if j["bloco"] == "principal"]
    assert len(main) == 2 * 6 + 2 * 5                      # E0-G only with m <= 32
    assert all(j["semente"] == 0 for j in main)            # one seed per solver (revision of 27/11)
    # PO-D44: two phases, repetitions drawn inside each phase, solvers repeated with seed 1
    fa = [j for j in measured if j["fase"] == 1]
    fb = [j for j in measured if j["fase"] == 2]
    assert {j["metodo"] for j in fa} == set(final_plan.PHASE_A) and {j["metodo"] for j in fb} == set(final_plan.PHASE_B)
    for ph in (fa, fb):
        main_ph = [j for j in ph if j["bloco"] == "principal"]
        rep_ph = [j for j in ph if j["bloco"] == "repeticao"]
        assert len(rep_ph) == round(0.05 * len(main_ph))
    for j in measured:
        if j["bloco"] == "repeticao":
            assert j["semente"] == (1 if j["metodo"] in final_plan.SOLVERS else 0)
    assert all(j["fase"] == 0 for j in first)


def test_final_plan_contingency_projection():
    from opf import final_plan
    ok = final_plan.projection(100, 20, "2026-12-10")
    assert ok["cabe"] and ok["cortes"] == []
    late = final_plan.projection(16848, 3240, "2027-01-20")
    assert late["cortes"][:1] == ["suplemento"]
    assert all(c in final_plan.CUT_ORDER for c in late["cortes"])
    # cuts follow the order and never touch the core
    assert late["cortes"] == list(final_plan.CUT_ORDER[:len(late["cortes"])])
    assert late["horas"]["principal"] > 0


def test_reference_diagnostic_queries():
    from opf import final_plan
    qs = []
    for base in ("german", "taiwan", "adult"):
        for rep in ("B", "P", "R"):
            for m in (20, 22, 26, 32):
                for s in (0, 1):
                    qs.append({"query_id": f"{base}{rep}{m}{s}", "base": base, "representacao": rep, "m": m,
                               "rho": 20, "semente_celula": s, "classe_inicial": "aberta"})
    sel = final_plan.reference_queries(qs)
    assert len(sel) == 12 and {q["m"] for q in sel} == {20, 26, 32}
    assert {q["base"] for q in sel} == {"german", "taiwan"} and {q["representacao"] for q in sel} == {"P", "R"}
