"""Tests 28 (redone), 30 to 33 of specification 011 (PO-D44)."""

import json
import math
import os
from fractions import Fraction

import numpy as np
import pytest

from opf import analysis as A
from opf import canonical, dsub, frontier, primal, runner
from opf.evaluate import enumerate_all, utility
from opf.instance import profiles_from_weights
from test_dsub import prove, random_profiles


# ------------------------------------------------------------------ helpers

def query_files(prof, K, tmp, name="q"):
    inst = os.path.join(tmp, f"{name}.bin")
    h = canonical.write(prof, inst)
    wit = primal.run(prof, budget=None, seed=0).rule
    if wit.value >= K + 1:              # an open query has L0 <= K
        wit = type(wit)(tuple([0] * prof.m), 10 ** 9, 0)
    q = {"query_id": name, "hash_instancia": h, "K": int(K), "L0": int(wit.value),
         "testemunha_W2": {"x": list(map(int, wit.x)), "t": int(wit.t)}}
    qpath = os.path.join(tmp, f"{name}-q.jsonl")
    with open(qpath, "w") as fh:
        fh.write(json.dumps(q) + "\n")
    return q, inst, qpath


@pytest.fixture(scope="module")
def verifier():
    v = runner.VerifierProcess()
    yield v
    v.close()


def run_port(prof, K, tmp, verifier, budget=30.0, injected=None, name="q"):
    q, inst, qpath = query_files(prof, K, str(tmp), name)
    return frontier.port(prof, q, inst, qpath, "h", os.path.join(str(tmp), "cert"), verifier, budget,
                         config=dsub.DsubConfig("BR0", restrict=1.4), injected=injected)


def no_go_sample(seed, m, N=40):
    """An instance whose sample of 4096 selections finds no GO: K = H (NO-GO)."""
    rng = np.random.default_rng(seed)
    A_ = rng.integers(0, 6, size=(N, m))
    w = rng.choice([-3, -2, -1, 1, 2, 3], size=N)
    prof = profiles_from_weights(A_, w)
    return prof, int(prof.h_free)


# ------------------------------------------------------------------ test 28

def test_28a_choice_follows_the_injected_estimates_and_ties_go_to_e0g(tmp_path, verifier):
    prof, K = no_go_sample(1, 10)
    for inj, engine in (({"e0g_s": 1.0, "dsub_s": 2.0}, "E0-G"), ({"e0g_s": 2.0, "dsub_s": 1.0}, "D-sub-R"),
                        ({"e0g_s": 5.0, "dsub_s": 5.0}, "E0-G"),
                        ({"e0g_s": 1e12, "dsub_s": 1e9}, "D-sub-R"),       # neither fits: the smaller still runs
                        ({"e0g_s": 1e9, "dsub_s": 1e12}, "E0-G")):
        r = run_port(prof, K, tmp_path, verifier, budget=20.0, injected=inj)
        assert r["motor"] == engine, (inj, r["motor"])
        assert r["veredito"] == "NO-GO"


def test_28b_probes_are_charged_and_the_engine_gets_only_what_is_left(tmp_path, verifier):
    prof, K = no_go_sample(2, 12)
    budget = 20.0
    r = run_port(prof, K, tmp_path, verifier, budget=budget, injected={"e0g_s": 0.0, "dsub_s": 1.0})
    t_est = r["estimativas"]["t_estimativa_s"]
    assert t_est > 0
    assert r["T_neg_s"] >= t_est + r["motores"][0]["t_s"] - 1e-6
    assert r["T_qualquer_s"] == r["T_neg_s"]
    assert r["motores"][0]["limite_s"] <= budget - t_est + 1e-6


def test_28c_early_return_when_the_sample_finds_a_go(tmp_path, verifier):
    rng = np.random.default_rng(28)
    done = 0
    for _ in range(40):
        prof = random_profiles(rng, max_m=8, max_n=12, top=4, max_w=5)
        u = enumerate_all(prof).optimum.value
        if u <= 0:
            continue
        r = run_port(prof, u - 1, tmp_path, verifier, budget=20.0)
        assert r["veredito"] == "GO" and r["motor"] == "amostra E0-G" and r["motores"] == []
        g = r["regra_GO"]
        assert utility(prof, np.array(g["x"]), g["t"]) == g["V"] >= u
        done += 1
    assert done > 10


def test_28d_validity_against_the_engines(tmp_path, verifier):
    rng = np.random.default_rng(286)
    nogo = 0
    for k in range(60):
        prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=5)
        u = enumerate_all(prof).optimum.value
        for K in (u - 1, u):
            for inj in ({"e0g_s": 0.0, "dsub_s": 1.0}, {"e0g_s": 1.0, "dsub_s": 0.0}, None):
                r = run_port(prof, K, tmp_path, verifier, budget=20.0, injected=inj, name=f"v{k}")
                if K < u:
                    assert r["veredito"] == "GO"
                    g = r["regra_GO"]
                    assert utility(prof, np.array(g["x"]), g["t"]) == g["V"] >= K + 1
                else:
                    assert r["veredito"] == "NO-GO"
                    nogo += 1
                    if r["motor"] == "E0-G":
                        assert r["garantia"] == "enumeracao_completa"
                    else:
                        assert r["motor"] == "D-sub-R" and r["garantia"] == "prova_conferida"
                        assert r["status_verificador"] == "VALIDO"
    assert nogo > 60


@pytest.mark.parametrize("m", [64, 100])
def test_28e_numeric_domain_large_m_never_claims_a_complete_enumeration(m, tmp_path, verifier):
    prof, K = no_go_sample(m, m, N=30)
    assert prof.m == m
    r = run_port(prof, K, tmp_path, verifier, budget=3.0, injected={"e0g_s": 0.0, "dsub_s": 1.0})
    assert math.isfinite(r["estimativas"]["e0g_s"]) or r["estimativas"]["e0g_s"] == 0.0
    assert r["motor"] == "E0-G"
    assert r["veredito"] == "INCONCLUSIVO" and r["garantia"] is None and r["T_neg_s"] is None
    e = frontier.estimates(prof, K, 3.0)
    assert math.isfinite(e["e0g_s"]) and e["e0g_s"] > 1e9


def test_28_constructed_case_the_selector_loses_a_decision(tmp_path, verifier):
    """Section 5.9: a selector that spends time to choose can lose a decision a
    single engine reaches. Here the estimates send the run to the E0-G, which
    cannot finish 2^30 selections in the budget, while the D-sub-R alone closes
    the root at once."""
    prof, K = no_go_sample(30, 30, N=40)
    q, inst, qpath = query_files(prof, K, str(tmp_path), "loss")
    (tmp_path / "c").mkdir()
    alone = runner.timed_dsub(prof, q, inst, qpath, "h", str(tmp_path / "c"), verifier,
                              dsub.DsubConfig("BR0", restrict=1.4), budget=3.0)
    assert alone["veredito"] == "NO-GO" and alone["status_verificador"] == "VALIDO"
    r = run_port(prof, K, tmp_path, verifier, budget=3.0, injected={"e0g_s": 0.0, "dsub_s": 1.0}, name="loss")
    assert r["veredito"] == "INCONCLUSIVO"


# ------------------------------------------------------------------ test 30

def Q(qid, labels, cls="aberta"):
    c = A.cell_of(labels[0])
    return {"query_id": qid, "rotulos": labels, "classe_inicial": cls, "base": c["base"],
            "representacao": c["representacao"], "rho": c["rho"], "m": c["m"], "semente_celula": c["semente_celula"]}


def R(qid, mth, v, T=None, Tq=None, g=None, **kw):
    r = {"query_id": qid, "metodo": mth, "veredito": v, "T_neg_s": T, "T_qualquer_s": Tq if Tq is not None else T,
         "garantia": g, "regra_GO": None}
    r.update(kw)
    return r


def test_30_outcome_by_verified_time_not_by_the_verdict_field():
    late = R("a", "D-sub-R", "NO-GO", T=605.0, T_emissao_s=590.0, status_verificador="VALIDO",
             g="prova_conferida", dentro_do_orcamento=True)
    assert not A.nogo(late)
    go = R("b", "D-sub-R", "GO", Tq=100.0, regra_GO={"x": [1], "t": 1, "V": 3}, dentro_do_orcamento=False)
    assert A.go(go) and A.decided(go)
    invalid = R("c", "D-sub-R", "NO-GO", T=10.0, status_verificador="INVALIDO")
    assert not A.nogo(invalid)
    assert A.nogo(R("d", "P3", "NO-GO", T=10.0, g="reportado"))


def test_30_counts_by_distinct_query_and_stratum_weights(tmp_path):
    lab = lambda m, rep="P", s=0, rho=20: f"german s{s} m={m} {rep} D=1000 rho={rho} FN"
    queries = {"q1": Q("q1", [lab(20), lab(20, s=1), lab(20, rho=5)]),       # three cells, two at rho = 20
               "q2": Q("q2", [lab(22)])}
    runs = [R("q1", "D-sub-R", "NO-GO", T=5.0, status_verificador="VALIDO", g="prova_conferida"),
            R("q1", "D-sub-BR0", "NO-GO", T=6.0, status_verificador="VALIDO", g="prova_conferida"),
            R("q2", "D-sub-R", "INCONCLUSIVO"), R("q2", "D-sub-BR0", "INCONCLUSIVO")]
    byq = A.by_query(runs)
    rho20 = lambda c: c["rho"] == 20
    assert A.coverage(byq, queries, "D-sub-R", rho20) == Fraction(2, 3)       # 2 / (2 + 1)
    assert A.coverage(byq, queries, "D-sub-R") == Fraction(3, 4)              # 3 / (3 + 1)
    ov = A.overlap(byq, queries, "D-sub-R", "D-sub-BR0")
    assert ov["comuns"] == 1 and ov["uniao"] == 1 and ov["so_D-sub-R"] == 0   # one query, counted once
    # a NO-GO only reported gives no truth event; the hashes are written
    ev = A.truth_events(runs + [R("q2", "P3", "NO-GO", T=1.0, g="reportado")])
    assert {e["query_id"] for e in ev} == {"q1"}
    h = A.write_jsonl(str(tmp_path / "t.jsonl"), ev)
    import hashlib
    assert h == hashlib.sha256((tmp_path / "t.jsonl").read_bytes()).hexdigest()


def test_30_final_report_records_the_hashes_and_counts_distinct_queries(tmp_path):
    from opf import final_report
    lab = lambda m, rep: f"adult s0 m={m} {rep} D=1000 rho=20 FN"
    qs = [Q(f"q{rep}{m}", [lab(m, rep)]) for rep in ("P", "R") for m in (20, 22)]
    qp = tmp_path / "queries.jsonl"
    qp.write_text("".join(json.dumps(q) + "\n" for q in qs))
    runs = []
    for q in qs:
        runs.append(R(q["query_id"], "D-sub-R", "NO-GO", T=5.0, status_verificador="VALIDO", g="prova_conferida",
                      bloco="principal"))
        runs.append(R(q["query_id"], "P3", "INCONCLUSIVO", bloco="principal"))
    runs.append(dict(runs[0], bloco="repeticao"))
    text = final_report.report(str(qp), runs, str(tmp_path / "out"), "2027-01-01", bases=("adult",), reps=10)
    import hashlib
    assert hashlib.sha256(qp.read_bytes()).hexdigest() in text
    assert hashlib.sha256((tmp_path / "out" / "truth_events.jsonl").read_bytes()).hexdigest() in text
    assert "| adult | 100.0% | 0.0% | 100.0% | 0.0% | 1.000 | eligible |" in text
    assert "| D-sub-R vs M-max | not programmed |" in text               # a run not programmed has no result


# ------------------------------------------------------------------ test 31

def synthetic(beta=0.5, seed=0, blocks=8):
    rng = np.random.default_rng(seed)
    pts = []
    for b in range(blocks):
        for rep in ("P", "R"):
            a = rng.normal(0, 0.5) + (2.0 if b % 2 else -2.0)     # two groups of intercepts
            for m in range(20, 34, 2):
                y = 3.0 + a + beta * (m - 20) + rng.normal(0, 0.15)
                T = 2.0 ** y
                pts.append((("x", rep, 20, b), m, T if T <= 600 else None))
    return pts


def test_31_slope_recovers_the_truth_and_the_pooled_fit_does_not():
    pts = synthetic()
    s = A.slope(pts)
    assert s["censuradas"] > 0 and abs(s["inclinacao"] - 0.5) < 0.05
    dec = [(m, t) for _, m, t in pts if t is not None]
    xs = np.array([m for m, _ in dec], float)
    ys = np.log2([t for _, t in dec])
    pooled = np.polyfit(xs, ys, 1)[0]
    assert abs(pooled - 0.5) > 0.05
    bt = A.bootstrap(pts, A.block_of, reps=200)
    assert bt["blocos"] == 8 and bt["intervalo"][0] <= 0.5 <= bt["intervalo"][1]


def test_31_paired_blocks_move_together_and_no_interval_below_six():
    pts = synthetic(blocks=8)
    other = [(f, m, None if t is None else t * 1.5) for f, m, t in pts]
    draws = []
    out = A.bootstrap({"D-sub-R": pts, "E0-G": other}, A.block_of, reps=20, draws=draws)
    assert set(out) == {"D-sub-R", "E0-G"} and all(v["intervalo"] for v in out.values())
    keys = {A.block_of(f) for f, _, _ in pts}
    assert all(set(d) <= keys and len(d) == 8 for d in draws)
    # a block is (base, rho, seed): both representations go with it
    assert all(A.block_of(("x", "P", 20, b)) == A.block_of(("x", "R", 20, b)) for b in range(8))
    few = A.bootstrap(synthetic(blocks=5), A.block_of, reps=20)
    assert few["blocos"] == 5 and few["intervalo"] is None


PILOT = os.environ.get("OPF_FRONTIER_RECORDS", os.path.expanduser("~/mnt/artigo_1/_transfer"))


@pytest.mark.skipif(not os.path.exists(os.path.join(PILOT, "runs_coletados.jsonl")),
                    reason="records of the complementary pilot not available here")
def test_31_values_on_the_pilot_records():
    rs = [json.loads(l) for l in open(os.path.join(PILOT, "runs_coletados.jsonl"))]
    rs = [r for r in rs if r.get("papel") != "controle"]
    qs = {q["query_id"]: q for q in map(json.loads, open(os.path.join(PILOT, "queries_medidas.jsonl")))}
    truth = A.truth_of(A.truth_events(rs))
    byq = A.by_query(rs)
    pred = lambda q: q["base"] == "taiwan" and int(q["rho"]) == 20 and q["representacao"] in ("P", "R")
    want = {"D-sub-R": (0.55, 0.56), "D-sub-BR0": (0.59, 0.59), "E0-G": (1.03, 1.03)}
    for mth, (c, s) in want.items():
        pc = A.slope_points(byq, qs, mth, truth, pred=pred)
        ps = A.slope_points(byq, qs, mth, truth, unknown=True, pred=pred)
        assert len(pc) == 26 and len(ps) == 42
        assert abs(A.slope(pc)["inclinacao"] - c) <= 0.02, mth
        assert abs(A.slope(ps)["inclinacao"] - s) <= 0.02, mth


def test_31_frontier_situations():
    lab = lambda base, m: f"{base} s0 m={m} P D=1000 rho=20 FN"
    qs, runs = {}, []
    plan = {"first": {20: False, 22: True},                  # failure at the first eligible level
            "full": {20: True, 22: True, 26: True},          # no failure up to the last level
            "mid": {20: True, 26: True, 28: False}}          # 22 and 24 have no open queries
    for base, lv in plan.items():
        for m, ok in lv.items():
            qid = f"{base}{m}"
            qs[qid] = Q(qid, [lab(base, m)])
            runs.append(R(qid, "D-sub-R", "NO-GO" if ok else "INCONCLUSIVO", T=1.0 if ok else None,
                          status_verificador="VALIDO" if ok else None))
    qs["closed"] = Q("closed", [lab("closed", 20)], cls="NO-GO_imediato")
    f = A.frontier(A.by_query(runs), qs, "D-sub-R")
    assert f[("first", "P", 20)]["fronteira"] == "below 20"
    assert f[("full", "P", 20)]["primeira_falha"] is None and f[("full", "P", 20)]["ultimo_nivel"] == 26
    assert f[("mid", "P", 20)]["fronteira"] == 26 and f[("mid", "P", 20)]["niveis_com_abertas"] == [20, 26, 28]
    assert ("closed", "P", 20) not in f                      # group without open queries


# ------------------------------------------------------------------ test 32

def test_32_guarantees(tmp_path, verifier):
    (tmp_path / "c").mkdir()
    rng = np.random.default_rng(32)
    for k in range(25):
        prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=5)
        u = enumerate_all(prof).optimum.value
        q, inst, qpath = query_files(prof, u, str(tmp_path), f"g{k}")
        e = frontier.timed_e0g(prof, q, 20.0)
        assert e["veredito"] == "NO-GO" and e["garantia"] == "enumeracao_completa"
        d = runner.timed_dsub(prof, q, inst, qpath, "h", str(tmp_path / "c"), verifier,
                              dsub.DsubConfig("BR0", restrict=1.4), budget=20.0)
        if d["veredito"] == "NO-GO":
            assert d["garantia"] == "prova_conferida" and d["status_verificador"] == "VALIDO"


# ------------------------------------------------------------------ test 33

def test_33a_total_rule_keeps_every_positive_and_the_tree_of_the_dsub(tmp_path):
    rng = np.random.default_rng(33)
    checked = 0
    for k in range(80):
        prof = random_profiles(rng, max_m=7, max_n=12, top=5, max_w=5)
        u = enumerate_all(prof).optimum.value
        tau = prof.h_free - u
        if tau <= 0 or 5 * int(prof.w[prof.positive].sum()) >= 7 * tau:
            continue
        keep = dsub.restricted_positives(prof, u, 1.4)
        assert list(keep) == list(prof.positive)
        a, _, (_, _, ca) = prove(prof, u, str(tmp_path), dsub.DsubConfig("BR0"), name=f"a{k}")
        b, _, (_, _, cb) = prove(prof, u, str(tmp_path), dsub.DsubConfig("BR0", restrict=1.4), name=f"b{k}")
        if b.positives_kept == -1:                # closed by the screening, no D-sub run
            continue
        assert b.positives_kept == prof.positive.size and a.nodes == b.nodes
        assert open(ca).readlines()[1:] == open(cb).readlines()[1:]
        checked += 1
    # a constructed case, in case the draw has none: capacity 3 + 3 = 6 < 1.4 * 5
    prof = profiles_from_weights(np.array([[1, 0], [0, 1], [1, 1]]), np.array([3, 3, -4]))
    K = prof.h_free - 5
    assert list(dsub.restricted_positives(prof, K, 1.4)) == list(prof.positive)
    assert checked >= 3


def test_33b_integer_boundary_with_large_weights():
    big = 5 * 10 ** 15 + 1                    # tau with 7 tau / 5 not exact in floating point
    # positives of mean score 0, 1, 2 (kept in this order); capacities chosen around 5c = 7 tau
    tau = big
    need = 7 * tau                            # 5 c >= 7 tau
    c1 = need // 5 + (1 if need % 5 else 0)   # smallest c with 5 c >= 7 tau
    for first, expect in ((c1, 1), (c1 - 1, 2)):
        from types import SimpleNamespace     # weights this large cannot be expanded into cases
        w = np.array([first, 10, 10, -1], dtype=np.int64)
        A_ = np.array([[0, 0], [0, 1], [1, 1], [2, 2]])
        prof = SimpleNamespace(A=A_, w=w, positive=np.array([0, 1, 2]), h_free=int(w[:3].sum()))
        K = int(prof.h_free) - tau
        keep = dsub.restricted_positives(prof, K, 1.4)
        assert len(keep) == expect, (first, expect, len(keep))
    # the floating-point comparison errs on this boundary: c1 - 1 would pass
    assert float(c1 - 1) >= 1.4 * float(tau) and 5 * (c1 - 1) < 7 * tau


def test_33c_kept_positives_not_a_prefix_use_the_indices_of_the_whole_problem(tmp_path):
    """Positives of low mean score that sit late in the canonical order: the
    certificate carries the indices of the whole problem; the verifier, on the
    whole instance, says VALIDO; swapping one for its index in the restricted
    instance is rejected."""
    from opfverify.check import verify
    rng = np.random.default_rng(331)
    done = 0
    for k in range(200):
        prof = random_profiles(rng, max_m=6, max_n=14, top=6, max_w=6)
        u = enumerate_all(prof).optimum.value
        if prof.h_free - u <= 0:
            continue
        keep = dsub.restricted_positives(prof, u, 1.4)
        if len(keep) == prof.positive.size or list(keep) == list(prof.positive[:len(keep)]):
            continue
        r, status, (inst, qpath, cert) = prove(prof, u, str(tmp_path), dsub.DsubConfig("BR0", restrict=1.4),
                                               name=f"np{k}")
        assert r.verdict == "NO-GO" and status == "VALIDO"
        lines = open(cert).readlines()
        flows = [(i, json.loads(l)) for i, l in enumerate(lines[1:], 1) if '"fluxo"' in l]
        used = {e[0] for _, d in flows for e in d.get("fluxo", [])}
        if not used or not used - set(range(len(keep))):
            continue
        assert used <= set(int(g) for g in keep)          # indices of the whole problem
        local = {int(g): i for i, g in enumerate(keep)}
        i, d = next((i, d) for i, d in flows if any(local[e[0]] != e[0] for e in d["fluxo"]))
        d["fluxo"] = [[local[e[0]], e[1], e[2]] for e in d["fluxo"]]
        lines[i] = json.dumps(d) + "\n"
        bad = str(tmp_path / f"bad{k}.jsonl")
        open(bad, "w").writelines(lines)
        assert verify(inst, qpath, bad)["status"].startswith("INVALIDO")
        done += 1
        if done >= 3:
            break
    assert done >= 1


def test_33d_go_is_recalculated_on_every_profile(tmp_path):
    rng = np.random.default_rng(334)
    found = 0
    for k in range(300):
        prof = random_profiles(rng, max_m=6, max_n=14, top=6, max_w=6)
        u = enumerate_all(prof).optimum.value
        for K in range(max(0, u - 3), u):
            r, _, _ = prove(prof, K, str(tmp_path), dsub.DsubConfig("BR0", restrict=1.4), name=f"go{k}")
            assert r.verdict == "GO"
            assert utility(prof, np.array(r.rule.x), r.rule.t) == r.rule.value >= K + 1
            keep = dsub.restricted_positives(prof, K, 1.4)
            if len(keep) < prof.positive.size:
                found += 1
    assert found > 0


@pytest.mark.skipif(not os.path.exists(os.path.expanduser("~/bench/check33e.py")), reason="local bench only")
def test_33e_bench_note():
    """Test 33 (e) runs as `opf restriction-check` on the development records
    (work-01) and as ~/bench/check33e.py on Taiwan in the local bench."""
    assert True


def test_go_by_representation_paired_by_cell():
    lab = lambda rep, s=0, m=20: f"adult s{s} m={m} {rep} D=1000 rho=20 FN"
    qs = {}
    def add(qid, rep, cls, K=10, s=0):
        qs[qid] = dict(Q(qid, [lab(rep, s)], cls=cls), K=K)
    add("b0", "B", "aberta"); add("p0", "P", "GO_imediato"); add("r0", "R", "aberta")         # cell 0
    add("b1", "B", "NO-GO_imediato", s=1); add("p1", "P", "aberta", s=1); add("r1", "R", "aberta", s=1)
    add("b2", "B", "GO_imediato", s=2); add("p2", "P", "GO_imediato", s=2); add("r2", "R", "GO_imediato", K=11, s=2)
    runs = [R("b0", "D-sub-R", "NO-GO", T=5.0, status_verificador="VALIDO", g="prova_conferida"),
            R("r0", "E0-G", "GO", Tq=700.0, regra_GO={"x": [1], "t": 1, "V": 11}),          # GO after 600 s
            R("p1", "D-sub-R", "GO", Tq=50.0, regra_GO={"x": [1], "t": 1, "V": 11}),
            R("r1", "D-sub-R", "INCONCLUSIVO")]
    byq = A.by_query(runs)
    truth = A.truth_of(A.truth_events(runs))
    g = A.go_by_representation(qs, truth, byq)
    assert g["celulas"] == 2 and g["celulas_K_diferente"] == 1        # cell 2 has a different K in R
    assert g["por_representacao"]["B"] == {"GO": 0, "NO-GO": 2, "desconhecida": 0, "fracao_GO_intervalo": [0.0, 0.0]}
    assert g["por_representacao"]["R"]["GO"] == 1 and g["por_representacao"]["R"]["desconhecida"] == 1
    assert g["pares"]["BxP"] == {"so_P": 2}
    assert g["pares"]["BxR"] == {"so_R": 1, "alguma_desconhecida": 1}
    assert g["uniao"]["GO_so_fora_de_B"] == 2
    op = A.go_by_representation(qs, truth, byq, operational=True)
    assert op["por_representacao"]["R"]["GO"] == 0                    # the E0-G GO came after 600 s


def test_repetitions_never_replace_the_original(tmp_path):
    """Section 9.5: a repetition never replaces the original run. The records of
    the main block launched on 28/11/2026 do not carry 'bloco'; the plan does."""
    from opf import campaign
    from test_campaign import registry
    q, root = registry(tmp_path)
    qs = [json.loads(line) for line in open(q)]
    qid = next(x for x in qs if x["classe_inicial"] == "aberta")["query_id"]
    jobs = [campaign.job("E0-G", qid, 0, 30.0, extra={"bloco": "principal", "fase": 2}),
            campaign.job("E0-G", qid, 0, 30.0, extra={"bloco": "repeticao", "fase": 2})]
    camp_dir = str(tmp_path / "c")
    campaign.write_plan(camp_dir, q, root, jobs, 4)
    camp = campaign.Campaign(camp_dir)
    for j in camp.plan:                         # records as written before the fix: no bloco
        v = "NO-GO" if j["bloco"] == "principal" else "INCONCLUSIVO"
        rec = {"job_id": j["job_id"], "query_id": qid, "metodo": "E0-G", "veredito": v, "T_neg_s": 1.0,
               "T_qualquer_s": 1.0, "garantia": "enumeracao_completa" if v == "NO-GO" else None,
               "papel": "medida"}
        campaign._atomic_json(camp.result_path(j["job_id"]), rec)
    runs = camp.collect_with_plan()
    assert {r["bloco"] for r in runs} == {"principal", "repeticao"}
    byq = A.by_query(runs)
    assert byq[qid]["E0-G"]["veredito"] == "NO-GO"           # the original, whatever the plan order
    with pytest.raises(RuntimeError):
        A.by_query(runs + [dict(runs[0], bloco="principal") if runs[0]["bloco"] == "principal"
                           else dict(runs[1], bloco="principal")])


def test_development_registry_and_truth_pass_selection():
    from opf import final_plan
    lab = lambda m, rep: f"german s0 m={m} {rep} D=1000 rho=20 FN"
    front = [Q("f20", [lab(20, "P")]), Q("f28", [lab(28, "R")]), Q("f30", [lab(30, "P")]),
             Q("fgo", [lab(22, "P")], cls="GO_imediato")]
    pilot = [Q("p50", [lab(50, "P")]), Q("p20", [lab(20, "R")]), Q("p100", [lab(100, "B")])]
    reg = final_plan.development_registry(front, pilot)
    assert [q["query_id"] for q in reg] == ["f20", "f28", "f30", "p100", "p50"]
    queries = {q["query_id"]: q for q in front + [Q("f24", [lab(24, "R")]), Q("b20", [lab(20, "B")])]}
    runs = [R("f20", "D-sub-R", "NO-GO", T=5.0, status_verificador="VALIDO", g="prova_conferida", bloco="principal"),
            R("f28", "D-sub-R", "INCONCLUSIVO", bloco="principal"),
            R("f24", "P3", "NO-GO", T=3.0, g="reportado", bloco="principal")]     # a solver report is no truth
    jobs = final_plan.truth_pass_jobs(queries, runs, bases=("german",))
    assert [j["query_id"] for j in jobs] == ["f24", "f28"]                      # m <= 28, P/R, unknown, by m
    assert all(j["metodo"] == "E0-G-V" and j["classe"] == "nao_cronometrada" for j in jobs)


def test_truth_pass_and_rerun_campaigns(tmp_path):
    import subprocess
    import sys
    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    qs = [json.loads(line) for line in open(q)]
    opened = [x for x in qs if x["classe_inicial"] == "aberta"][:3]
    jobs = [campaign.job("E0-G-V", x["query_id"], 0, 60.0, extra={"bloco": "passada_de_verdade"}) for x in opened]
    camp_dir = str(tmp_path / "v")
    campaign.write_plan(camp_dir, q, root, jobs, 0, keep_order=True)
    assert [j["query_id"] for j in campaign.Campaign(camp_dir).plan] == [x["query_id"] for x in opened]
    p = subprocess.run(worker_cmd(camp_dir, "u0", "L1", "nao_cronometrada"), capture_output=True, text=True,
                       timeout=600)
    assert p.returncode == 0, p.stdout + p.stderr
    recs = campaign.Campaign(camp_dir).collect()
    assert len(recs) == 3 and all(r["metodo"] == "E0-G-V" and r["veredito"] in ("GO", "NO-GO") for r in recs)
    ev = A.truth_events(recs)
    assert {e["query_id"] for e in ev} == {x["query_id"] for x in opened}
    out = subprocess.run([sys.executable, "-m", "opf", "rerun-plan", "--campaign", camp_dir, "--jobs", "j00001",
                          "--out", str(tmp_path / "r")], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    rp = campaign.Campaign(str(tmp_path / "r")).plan
    assert len(rp) == 1 and rp[0]["origem"] == "j00001" and rp[0]["query_id"] == opened[1]["query_id"]


def test_ablation_and_root_certificate_plans_and_truth_pass_bases():
    from opf import campaign, final_plan
    lab = lambda b, m, rep: f"{b} s0 m={m} {rep} D=1000 rho=20 FN"
    qs = [Q("a20P", [lab("adult", 20, "P")]), Q("a26R", [lab("adult", 26, "R")]), Q("a24P", [lab("adult", 24, "P")]),
          Q("a20B", [lab("adult", 20, "B")]), Q("g20P", [lab("german", 20, "P")]),
          Q("n1", [lab("adult", 50, "P")], cls="NO-GO_imediato"), Q("n2", [lab("taiwan", 20, "P")], cls="NO-GO_imediato"),
          Q("go", [lab("adult", 20, "R")], cls="GO_imediato")]
    Qd = {q["query_id"]: q for q in qs}
    first, jobs = final_plan.ablation_jobs(Qd, [Qd["g20P"]], {"g20P": "NO-GO"})
    assert {j["query_id"] for j in jobs} == {"a20P", "a26R"}               # P/R, m in {20,26,32}, evaluation bases
    assert {j["metodo"] for j in jobs} == campaign.ABLATION_METHODS and len(jobs) == 8
    assert all(j["classe"] == "cronometrada" and not j["gurobi"] and j["bloco"] == "ablacoes" for j in jobs)
    assert len(first) == 4 and all(not j["deve_decidir"] and j["verdade_esperada"] == "NO-GO" for j in first)
    roots = final_plan.root_certificate_jobs(Qd)
    assert [j["query_id"] for j in roots] == ["n1"]                         # immediate NO-GO, evaluation bases only
    assert roots[0]["metodo"] == "CERT-RAIZ" and roots[0]["classe"] == "nao_cronometrada"
    # E36: the truth pass takes only the evaluation datasets
    tp = final_plan.truth_pass_jobs(Qd, [])
    assert {j["query_id"] for j in tp} == {"a20P", "a26R", "a24P"}


def test_ablation_and_root_certificate_runs_in_a_campaign(tmp_path):
    import subprocess
    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    qs = [json.loads(line) for line in open(q)]
    opened = [x for x in qs if x["classe_inicial"] == "aberta"][:2]
    imm = [x for x in qs if x["classe_inicial"] == "NO-GO_imediato"][:2]
    assert opened and imm
    jobs = [campaign.job(m, x["query_id"], 0, 60.0, extra={"bloco": "ablacoes"})
            for x in opened for m in sorted(campaign.ABLATION_METHODS)]
    jobs += [campaign.job("CERT-RAIZ", x["query_id"], 0, 120.0, extra={"bloco": "certificados_raiz"}) for x in imm]
    camp_dir = str(tmp_path / "abl")
    campaign.write_plan(camp_dir, q, root, jobs, 3)
    procs = [subprocess.Popen(worker_cmd(camp_dir, "t0", "L1"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True),
             subprocess.Popen(worker_cmd(camp_dir, "u0", "L1", "nao_cronometrada"), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)]
    outs = [p.communicate(timeout=600)[0] for p in procs]
    assert all(p.returncode == 0 for p in procs), "\n".join(outs)
    recs = campaign.Campaign(camp_dir).collect_with_plan()
    assert len(recs) == len(jobs)
    for r in recs:
        if r["veredito"] == "NO-GO":
            assert r["status_verificador"] == "VALIDO" and r["garantia"] == "prova_conferida"
        if r["metodo"] == "CERT-RAIZ":
            assert r["veredito"] == "NO-GO" and r["folhas_par"] == 1 and r["nos"] == 0 and A.nogo(r, limit=1e9)
        if r["metodo"] == "D-sub-R-fluxo-zero":
            assert r["fluxos_herdados"] == 0
    by = {}
    for r in recs:
        by.setdefault(r["query_id"], set()).add(r["veredito"])
    assert all(len(v) == 1 for k, v in by.items() if k in {x["query_id"] for x in opened})   # same answer
