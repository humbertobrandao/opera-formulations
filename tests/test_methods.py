"""Methods 1 and 2 of 24/11 (opf.slab, opf.localsearch, opf.methods), checked by brute force."""

import itertools
import subprocess
import sys
import time
from fractions import Fraction

import numpy as np
import pytest

from opf import localsearch as ls
from opf import methods, slab
from opf.evaluate import evaluate, reference_h0
from opf.instance import Payoffs, build_instance, profiles_from_weights, target_from_margin


def brute(prof):
    return max(evaluate(prof, x).value for x in itertools.product((0, 1), repeat=prof.m))


def random_prof(rng, m, n=14, top=9):
    A = rng.integers(0, top, size=(n, m))
    w = rng.choice([-3, -2, -1, 1, 2, 3], size=n)
    return profiles_from_weights(A, w)


@pytest.mark.parametrize("stages", [("affine",), ("hinge", "pairs", "triples")])
def test_band_bound_covers_every_rule(stages):
    rng = np.random.default_rng(11)
    tail_needed = 0
    for trial in range(25):
        prof = random_prof(rng, int(rng.integers(3, 8)))
        if prof.N == 0:
            continue
        opt = brute(prof)
        r = slab.bound(prof, K=-10 ** 9, stages=stages, time_limit=0.5, T=16, bands0=6)
        assert r["U"] >= opt, (trial, r["U"], opt)
        tail_needed += r["U_cabeca"] < opt
        v = slab.verify(prof, r["certificado"])
        assert v["valido"] and opt <= v["U"] <= r["U"]
    assert tail_needed > 0          # some optimum needs three or more columns: the tail was exercised


def test_pairs_and_triples_never_loosen_the_donor():
    rng = np.random.default_rng(5)
    for _ in range(10):
        prof = random_prof(rng, 7, n=20)
        opt = brute(prof)
        r = slab.bound(prof, K=opt - 1, stages=("hinge", "pairs", "triples"), time_limit=1.0, T=16, bands0=4)
        assert r["U"] >= opt
        for b in r["certificado"]["faixas"]:
            assert b["V"] <= b["V_doador"]
            if "V_pares" in b:
                assert b["V"] <= b["V_pares"]


def test_no_go_is_certified_and_tampering_is_caught():
    rng = np.random.default_rng(2)
    done = 0
    for _ in range(40):
        prof = random_prof(rng, 6, n=18)
        r = slab.bound(prof, K=10 ** 6, stages=("hinge", "pairs", "triples"), time_limit=0.5, T=16, bands0=4)
        K = r["U"]                     # the bound itself as target: certified NO-GO
        cert = r["certificado"]
        assert slab.verify(prof, cert)["valido"]
        bands = cert["faixas"]
        if len(bands) < 2:
            continue
        bad = dict(cert, faixas=bands[1:])
        assert not slab.verify(prof, bad)["valido"] or bands[0]["l"] > slab.prepare(prof)["Smin"]
        j = int(np.argmax([b["V"] for b in bands]))
        if bands[j]["V"] > max(0, int(prof.w.sum())) and bands[j]["V"] > cert["cabeca"]["valor"]:
            fake = [dict(b) for b in bands]
            fake[j]["V"] -= 1
            assert not slab.verify(prof, dict(cert, faixas=fake))["valido"]
            done += 1
        assert K >= brute(prof)
    assert done > 0


def test_ball_of_radius_two_is_exact():
    rng = np.random.default_rng(3)
    for _ in range(20):
        prof = random_prof(rng, 7, n=16)
        x = rng.integers(0, 2, prof.m)
        bx, bv, bt, n = ls._ball2(prof, x)
        best = max(evaluate(prof, y).value for y in itertools.product((0, 1), repeat=prof.m)
                   if np.sum(np.array(y) != x) <= 2)
        assert bv == best == evaluate(prof, bx).value and np.sum(bx != x) <= 2
        assert n == 1 + 7 + 21


@pytest.mark.parametrize("method", methods.PRIMAL)
def test_primal_methods_reach_the_optimum_of_small_instances(method):
    rng = np.random.default_rng(7)
    hits = 0
    for trial in range(8):
        prof = random_prof(rng, 8, n=30)
        opt = brute(prof)
        x0 = np.zeros(8, dtype=int)
        x0[0] = 1
        v0 = evaluate(prof, x0).value
        if v0 >= opt:
            continue
        q = {"query_id": f"q{trial}", "K": opt - 1, "L0": v0, "testemunha_W2": {"x": list(x0)}}
        other = {"query_id": "o", "testemunha_W2": {"x": list(rng.integers(0, 2, 8))}}
        r = methods.run(method, prof, q, {"q": q, "o": other}, 3.0, 0, ".", "j")
        assert r["falha"] is None
        assert r["L"] <= opt
        if r["veredito"] == "GO":
            g = r["regra_GO"]
            assert int(prof.w[(prof.A @ np.array(g["x"])) >= g["t"]].sum()) == g["valor"] == opt
            hits += 1
    assert hits >= 3


def test_cost_extension_implies_no_go_for_every_larger_cost():
    rng = np.random.default_rng(4)
    checked = 0
    for _ in range(12):
        n, m = 60, 5
        y = rng.integers(0, 2, n)
        prob = np.clip(rng.normal(0.35 + 0.3 * y[:, None], 0.25, size=(n, m)), 0, 1)
        h = 3
        inst = build_instance(prob, y, "P", 20, Payoffs(h, 1))
        U = brute(inst.profiles)                   # the tightest global bound at cost h
        a_min = methods.cost_extension(inst.profiles, U)
        for a in range(a_min, a_min + 6):
            ia = build_instance(prob, y, "P", 20, Payoffs(a, 1))
            K = target_from_margin(reference_h0(ia.P_profiles), n, Payoffs(a, 1), Fraction(1, 100))
            assert brute(ia.profiles) <= K, (a, a_min)
            checked += 1
    assert checked > 0


def test_campaign_runs_both_methods_and_reports(tmp_path):
    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    camp = str(tmp_path / "met")
    out = subprocess.run([sys.executable, "-m", "opf", "methods-plan", "--queries", q, "--out", camp,
                          "--order-seed", "3", "--root", root, "--primal-budget", "2", "--bound-budget", "4"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    c = campaign.Campaign(camp)
    assert {j["metodo"] for j in c.plan} == set(methods.ALL)
    p = subprocess.run(worker_cmd(camp, "t0", "L1"), capture_output=True, text=True, timeout=1200)
    assert p.returncode == 0, p.stdout + p.stderr
    runs = c.collect()
    assert len(runs) == len(c.plan)
    for r in runs:
        assert r["falha"] is None, r
        if r["metodo"] in methods.BOUNDS:
            assert r["verificacao"]["valido"] and r["U"] >= r["L"]
    rep = subprocess.run([sys.executable, "-m", "opf", "methods-report", "--campaign", camp, "--queries", q,
                          "--pilot-campaign", camp, "--prior", "--out", str(tmp_path / "r" / "m.md")],
                         capture_output=True, text=True)
    assert rep.returncode == 0, rep.stdout + rep.stderr
    text = (tmp_path / "r" / "m.md").read_text()
    assert "Method 1" in text and "Method 2" in text


def test_pairing_bound_covers_every_rule_and_rejects_tampering():
    from opf import pairing
    rng = np.random.default_rng(13)
    checked = 0
    for _ in range(25):
        prof = random_prof(rng, int(rng.integers(3, 8)), n=18)
        if prof.N == 0 or not (prof.w > 0).any() or not (prof.w < 0).any():
            continue
        opt = brute(prof)
        hv = slab.head(prof)["valor"]
        r = pairing.bound(prof, K=-10 ** 9, time_limit=0.5, head_value=hv, max_rounds=6)
        assert r["U"] >= opt
        cert = r["certificado"]
        if cert is None:
            continue
        v = pairing.verify(prof, cert)
        assert v["valido"] and opt <= v["U"] <= r["U"]
        big = [s for s in cert["estrategias"] if s["f"]]
        if big:
            bad = {**cert, "estrategias": [dict(s) for s in cert["estrategias"]]}
            k = cert["estrategias"].index(big[0])
            bad["estrategias"][k] = dict(big[0], f=[f + 1000 for f in big[0]["f"]])
            assert not pairing.verify(prof, bad)["valido"]
            checked += 1
    assert checked > 0


@pytest.mark.parametrize("method", methods.PRIMAL3)
def test_method3_primal_reaches_the_optimum_of_small_instances(method):
    rng = np.random.default_rng(17)
    hits = 0
    for trial in range(8):
        prof = random_prof(rng, 8, n=30)
        opt = brute(prof)
        x0 = np.zeros(8, dtype=int)
        x0[0] = 1
        v0 = evaluate(prof, x0).value
        if v0 >= opt:
            continue
        q = {"query_id": f"q{trial}", "K": opt - 1, "L0": v0, "testemunha_W2": {"x": list(x0)}}
        other = {"query_id": "o", "testemunha_W2": {"x": list(rng.integers(0, 2, 8))}}
        r = methods.run(method, prof, q, {"q": q, "o": other}, 3.0, 0, ".", "j")
        assert r["falha"] is None and r["L"] <= opt
        if r["veredito"] == "GO":
            g = r["regra_GO"]
            assert int(prof.w[(prof.A @ np.array(g["x"])) >= g["t"]].sum()) == g["valor"] == opt
            hits += 1
    assert hits >= 3


def test_campaign_runs_method3(tmp_path):
    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    camp = str(tmp_path / "m3")
    out = subprocess.run([sys.executable, "-m", "opf", "methods-plan", "--queries", q, "--out", camp, "--family", "3",
                          "--order-seed", "3", "--root", root, "--primal-budget", "2", "--bound-budget", "4"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    c = campaign.Campaign(camp)
    assert {j["metodo"] for j in c.plan} == set(methods.ALL3)
    p = subprocess.run(worker_cmd(camp, "t0", "L1"), capture_output=True, text=True, timeout=1200)
    assert p.returncode == 0, p.stdout + p.stderr
    runs = c.collect()
    assert len(runs) == len(c.plan) and all(r["falha"] is None for r in runs)
    rep = subprocess.run([sys.executable, "-m", "opf", "methods-report", "--campaign", camp, "--queries", q,
                          "--pilot-campaign", camp, "--prior", "--out", str(tmp_path / "r3.md")],
                         capture_output=True, text=True)
    assert rep.returncode == 0, rep.stdout + rep.stderr
    assert "Method 3" in (tmp_path / "r3.md").read_text()


def test_quartet_lifting_stays_above_the_optimum_and_is_verified():
    rng = np.random.default_rng(23)
    lifted = 0
    for _ in range(25):
        prof = random_prof(rng, int(rng.integers(5, 9)), n=24)
        if prof.N == 0:
            continue
        opt = brute(prof)
        r = slab.bound(prof, K=opt - 1, stages=("hinge", "pairs", "triples"), time_limit=2.0, T=16, bands0=4,
                       lift_share=0.5)
        assert r["U"] >= opt
        v = slab.verify(prof, r["certificado"])
        assert v["valido"] and opt <= v["U"] <= r["U"], v
        lifted += r["faixas_elevadas"]
    assert lifted > 0


@pytest.mark.parametrize("method", ("M5-BALL3", "SMOOTH-OPF"))
def test_final_round_primal_methods_reach_the_optimum(method):
    rng = np.random.default_rng(29)
    hits = 0
    for trial in range(8):
        prof = random_prof(rng, 8, n=30)
        opt = brute(prof)
        x0 = np.zeros(8, dtype=int)
        x0[0] = 1
        v0 = evaluate(prof, x0).value
        if v0 >= opt:
            continue
        q = {"query_id": f"q{trial}", "K": opt - 1, "L0": v0, "testemunha_W2": {"x": list(x0)}}
        r = methods.run(method, prof, q, {"q": q}, 3.0, 0, ".", "j")
        assert r["falha"] is None and r["L"] <= opt
        if r["veredito"] == "GO":
            g = r["regra_GO"]
            assert int(prof.w[(prof.A @ np.array(g["x"])) >= g["t"]].sum()) == g["valor"] == opt
            hits += 1
    assert hits >= 3


def test_contrast_bound_of_method_4_covers_every_rule_and_rejects_tampering():
    from opf import pairing
    rng = np.random.default_rng(31)
    checked = 0
    for _ in range(25):
        prof = random_prof(rng, int(rng.integers(3, 8)), n=18)
        if prof.N == 0 or not (prof.w > 0).any() or not (prof.w < 0).any():
            continue
        opt = brute(prof)
        hv = slab.head(prof)["valor"]
        r = pairing.bound(prof, K=-10 ** 9, time_limit=0.5, head_value=hv, max_rounds=5)
        if r["certificado"] is None:
            continue
        c = pairing.contrast_bound(prof, r["certificado"], -10 ** 9, hv)
        assert c["U_contraste"] >= opt
        U = min(r["U"], c["U_contraste"])
        v = pairing.verify_contrast(prof, r["certificado"], -10 ** 9, hv, U)
        assert v["valido"] and v["U"] >= opt
        bad = pairing.verify_contrast(prof, r["certificado"], -10 ** 9, hv, opt - 1)
        assert not bad["valido"]
        checked += 1
    assert checked > 0


def test_final_round_plan_has_every_method(tmp_path):
    from opf import campaign
    from test_campaign import registry
    q, root = registry(tmp_path)
    camp = str(tmp_path / "fin")
    out = subprocess.run([sys.executable, "-m", "opf", "methods-plan", "--queries", q, "--out", camp, "--family",
                          "final", "--order-seed", "3", "--root", root], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    got = {j["metodo"] for j in campaign.Campaign(camp).plan}
    assert set(methods.PRIMAL_FINAL) | set(methods.BOUNDS_FINAL) <= got


def test_final_round_campaign_runs(tmp_path):
    from opf import campaign
    from test_campaign import registry, worker_cmd
    q, root = registry(tmp_path)
    camp = str(tmp_path / "fin2")
    out = subprocess.run([sys.executable, "-m", "opf", "methods-plan", "--queries", q, "--out", camp, "--family",
                          "final", "--order-seed", "4", "--root", root, "--primal-budget", "2",
                          "--bound-budget", "4"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    p = subprocess.run(worker_cmd(camp, "t0", "L1"), capture_output=True, text=True, timeout=1500)
    assert p.returncode == 0, p.stdout + p.stderr
    c = campaign.Campaign(camp)
    runs = c.collect()
    assert len(runs) == len([j for j in c.plan if j["classe"] == "cronometrada"])
    for r in runs:
        assert r.get("falha") in (None, "limite_de_busca"), r
        if r["veredito"] == "NO-GO" and r["metodo"] == "D-sub-SPARSE":
            assert r.get("status_verificador") == "VALIDO"
    rep = subprocess.run([sys.executable, "-m", "opf", "methods-report", "--campaign", camp, "--queries", q,
                          "--pilot-campaign", camp, "--prior", "--out", str(tmp_path / "rf.md")],
                         capture_output=True, text=True)
    assert rep.returncode == 0, rep.stdout + rep.stderr
    assert "Method 5" in (tmp_path / "rf.md").read_text()
