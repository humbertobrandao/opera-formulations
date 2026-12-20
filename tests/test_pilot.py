"""Pilot: instances from the tree pools, W2 calibration, screening campaign,
pilot registry and a timed campaign on the pilot queries."""

import json
import os
import subprocess
import sys

import numpy as np

from opf import campaign, pilot, primal


def fake_pools(root, n=300, noise=0.9):
    """Weak, noisy classifiers: with seed 0 and m = 20 most Taiwan cells are open."""
    rng = np.random.default_rng(3)
    for ds in pilot.DATASETS:
        for seed in pilot.SEEDS:
            d = os.path.join(root, "data", "pools", "arvores", ds, f"seed{seed}")
            os.makedirs(d)
            y = (rng.random(n) < 0.3).astype(np.int64)
            prob = np.clip((1 - noise) * (0.3 + 0.4 * y[:, None]) + noise * rng.random((n, 100)), 0, 1)
            np.savez_compressed(os.path.join(d, "register.npz"), prob_audit=prob, y_audit=y,
                                model_ids=np.array(["T%03d" % (k + 1) for k in range(100)]))


def test_grid_has_162_cells():
    cs = list(pilot.cells())
    assert len(cs) == 162 and len({pilot.label(c) for c in cs}) == 162


def test_primal_time_limit_only_stops_the_calibration(tmp_path):
    fake_pools(str(tmp_path))
    pool = pilot.load_pool(str(tmp_path / "data" / "pools"), "taiwan", 0)
    inst, _ = pilot.cell_instance(pool, "P", 50, 5)
    a = primal.run(inst.profiles, budget=200, seed=0)
    b = primal.run(inst.profiles, budget=200, seed=0, time_limit=None)
    assert a.rule == b.rule and a.evaluations == b.evaluations
    c = primal.run(inst.profiles, budget=None, seed=0, time_limit=0.0)
    assert c.exhausted and c.evaluations == 1          # the clock stops it right after the first evaluation


def test_calibration_returns_a_median_budget(tmp_path):
    fake_pools(str(tmp_path))
    r = pilot.calibrate(str(tmp_path / "data" / "pools"), 20, seconds=0.05, log=lambda s: None)
    assert len(r["instancias"]) == 27 and r["orcamento_W2"] > 0


def test_screening_campaign_registry_and_a_timed_campaign(tmp_path):
    fake_pools(str(tmp_path))
    camp = str(tmp_path / "results" / "campaigns" / "tri")
    os.makedirs(os.path.dirname(camp))
    cells = [c for c in pilot.cells(("taiwan",)) if c["semente_celula"] == 0 and c["m"] == 20]
    jobs = [campaign.job("SCREEN", pilot.label(c), 0, 0.0, extra={"celula": c, "orcamento_W2": 300}) for c in cells]
    campaign.write_plan(camp, None, ".", jobs, order_seed=1)
    run = lambda *a: subprocess.run([sys.executable, "-m", "opf", *a], capture_output=True, text=True,
                                    cwd=str(tmp_path), timeout=900)
    out = run("worker", "--campaign", camp, "--name", "u0", "--class", "nao_cronometrada", "--launch", "L1")
    assert out.returncode == 0, out.stdout + out.stderr
    q = str(tmp_path / "results" / "pilot" / "queries.jsonl")
    os.makedirs(os.path.dirname(q))
    out = run("pilot-registry", "--campaign", camp, "--out", q)
    assert out.returncode == 0, out.stdout + out.stderr
    recs = [json.loads(l) for l in open(q)]
    assert sum(r["peso"] for r in recs) == len(cells)
    assert all(r["tipo_pool"] == "arvores" and r["m"] == 20 for r in recs)
    again = run("pilot-registry", "--campaign", camp, "--out", q)
    assert again.returncode != 0                                   # the registry is written once
    assert sum(r["classe_inicial"] == "aberta" for r in recs) >= 2
    if True:
        tc = str(tmp_path / "results" / "campaigns" / "conf")
        campaign.write_plan(tc, q, ".", campaign.open_query_jobs(q, ["D-sub", "CP-SAT"], [0], 5), order_seed=2)
        out = run("worker", "--campaign", tc, "--name", "t0", "--class", "cronometrada", "--launch", "L1")
        assert out.returncode == 0, out.stdout + out.stderr
        runs = campaign.Campaign(tc).collect()
        opened = sum(r["classe_inicial"] == "aberta" for r in recs)
        assert len(runs) == 2 * opened and all(r["falha"] != "prova_invalida" for r in runs)
        for r in runs:
            if r["metodo"] == "D-sub" and r["veredito"] == "NO-GO":
                assert r["status_verificador"] == "VALIDO"
