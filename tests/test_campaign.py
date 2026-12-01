"""Campaign plan, long-lived workers, resume, and the noise measurement helpers."""

import json
import os
import py_compile
import subprocess
import sys

from opf import campaign
from test_artifacts import make_archive


def registry(tmp_path):
    make_archive(str(tmp_path / "arc"))
    q = tmp_path / "queries.jsonl"
    out = subprocess.run([sys.executable, "-m", "opf", "screen-archive", "--root", str(tmp_path / "arc"),
                          "--out", str(q), "--D", "100", "--margin", "1/20", "--w2-budget", "500"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    return str(q), str(tmp_path / "arc")


def worker_cmd(camp, name, launch, cls="cronometrada", extra=()):
    return [sys.executable, "-m", "opf", "worker", "--campaign", camp, "--name", name, "--class", cls,
            "--launch", launch, *extra]


def test_two_workers_share_a_plan_without_running_a_job_twice(tmp_path):
    q, root = registry(tmp_path)
    camp = str(tmp_path / "c1")
    jobs = campaign.open_query_jobs(q, ["D-sub", "CP-SAT"], [0, 1], 60) + \
        campaign.open_query_jobs(q, ["E0"], [0], 60)
    assert len(jobs) >= 6
    campaign.write_plan(camp, q, root, jobs, order_seed=11)
    procs = [subprocess.Popen(worker_cmd(camp, f"t{k}", "L1"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True) for k in range(2)]
    procs.append(subprocess.Popen(worker_cmd(camp, "u0", "L1", "nao_cronometrada"), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True))
    outs = [p.communicate(timeout=600)[0] for p in procs]
    assert all(p.returncode == 0 for p in procs), "\n".join(outs)
    c = campaign.Campaign(camp)
    runs = c.collect()
    assert len(runs) == len(c.plan) and len({r["job_id"] for r in runs}) == len(runs)
    claims = os.listdir(os.path.join(camp, "claims"))
    assert len(claims) == len(c.plan)
    for r in runs:
        j = c.plan[r["ordem_plano"]]
        assert r["metodo"] == j["metodo"] and r["query_id"] == j["query_id"]
        if j["classe"] == "nao_cronometrada":
            assert r["trabalhador"] == "u0" and r["U_estrela"] is not None
        else:
            assert r["trabalhador"] in ("t0", "t1")
            assert r["veredito"] in ("GO", "NO-GO", "INCONCLUSIVO") and r["falha"] != "prova_invalida"


def test_resume_orphans_and_load_jobs(tmp_path):
    q, root = registry(tmp_path)
    camp = str(tmp_path / "c2")
    measured = campaign.open_query_jobs(q, ["CP-SAT"], [0], 30)[:2]
    load = [campaign.job("CP-SAT", measured[0]["query_id"], 5, 30, papel="carga")]
    campaign.write_plan(camp, q, root, measured, order_seed=3, load=load)
    c = campaign.Campaign(camp)
    first = c.plan[0]["job_id"]
    # A container of worker t0 died in launch L1 while running the first job.
    assert c.claim(first, "L1", "t0")
    out = subprocess.run(worker_cmd(camp, "t0", "L1", extra=("--last-exit", "137")), capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    rec = json.load(open(c.result_path(first)))
    assert rec["veredito"] == "INCONCLUSIVO" and rec["falha"] == "estouro_memoria"
    runs = c.collect()
    # the other measured job ran; the load job did not, because no measured job was left open
    assert [r["papel"] for r in runs] == ["medida", "medida"]
    # a new launch repeats nothing that has a record
    before = len(c.collect())
    out = subprocess.run(worker_cmd(camp, "t1", "L2"), capture_output=True, text=True)
    assert out.returncode == 0 and "done: 0 job(s)" in out.stdout, out.stdout + out.stderr
    assert len(c.collect()) == before


def test_load_jobs_are_skipped_once_every_measured_job_has_a_record(tmp_path):
    q, root = registry(tmp_path)
    camp = str(tmp_path / "c3")
    measured = campaign.open_query_jobs(q, ["CP-SAT"], [0], 30)[:1]
    load = [campaign.job("CP-SAT", measured[0]["query_id"], k, 30, papel="carga") for k in range(3)]
    campaign.write_plan(camp, q, root, measured, order_seed=1, load=load)
    out = subprocess.run(worker_cmd(camp, "t0", "L1"), capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    runs = campaign.Campaign(camp).collect()
    assert [r["papel"] for r in runs] == ["medida"]       # one worker: the measured job first, then no load


def test_plan_is_written_once_and_order_follows_the_seed(tmp_path):
    q, root = registry(tmp_path)
    jobs = campaign.open_query_jobs(q, ["D-sub", "CP-SAT"], [0, 1, 2], 60)
    campaign.write_plan(str(tmp_path / "a"), q, root, jobs, order_seed=5)
    campaign.write_plan(str(tmp_path / "b"), q, root, jobs, order_seed=5)
    a, b = campaign.Campaign(str(tmp_path / "a")).plan, campaign.Campaign(str(tmp_path / "b")).plan
    assert a == b and [j["ordem"] for j in a] == list(range(len(a)))
    try:
        campaign.write_plan(str(tmp_path / "a"), q, root, jobs, order_seed=6)
        raise AssertionError("a plan was rewritten")
    except FileExistsError:
        pass


def fake(job_id, method, qid, t, verdict="NO-GO", papel="medida"):
    return {"job_id": job_id, "metodo": method, "query_id": qid, "semente": 0, "papel": papel,
            "veredito": verdict, "t_preparo_s": 0.0, "t_busca_s": t, "t_escrita_s": None, "t_verificacao_s": None}


def test_noise_sample_and_report():
    probe = [fake(f"j{k:03d}", "D-sub" if k % 2 else "S1", f"q{k}", 5.0 + 4 * k) for k in range(60)]
    chosen, info = campaign.noise_sample(probe, seed=4)
    assert info["amostra"] == 30 and all(10 <= campaign.run_seconds(r) <= 300 for r in chosen)
    assert info["por_metodo"] == {"D-sub": 15, "S1": 15}
    again, _ = campaign.noise_sample(probe, seed=4)
    assert [r["job_id"] for r in again] == [r["job_id"] for r in chosen]
    few = [r for r in probe if r["metodo"] == "S1"][:20] + [r for r in probe if r["metodo"] == "D-sub"][:6] + \
        [fake("x1", "M-max", "qa", 50.0), fake("x2", "M-max", "qb", 60.0)]
    c2, i2 = campaign.noise_sample(few, seed=1)
    assert i2["por_metodo"].get("M-max", 0) >= 1          # completed with another candidate
    loaded = [dict(r, t_busca_s=r["t_busca_s"] * 1.02) for r in chosen]
    rep = campaign.noise_report(probe, loaded)
    assert rep["execucoes"] == 30 and abs(rep["razao_mediana"] - 1.02) < 1e-9 and rep["aprovado"]
    loaded[0]["veredito"] = "INCONCLUSIVO"
    assert not campaign.noise_report(probe, loaded)["aprovado"]


def test_host_supervisor_compiles():
    here = os.path.dirname(__file__)
    py_compile.compile(os.path.join(here, "..", "tools", "campaign.py"), doraise=True)


def test_host_supervisor_restarts_a_dead_worker_and_finishes(tmp_path):
    """tools/campaign.py with a stand-in for tools/run.sh that runs the package
    directly; the first container of worker t0 dies with code 137."""
    import shutil
    q, root = registry(tmp_path)
    repo = tmp_path / "repo"
    (repo / "tools").mkdir(parents=True)
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "tools", "campaign.py"), repo / "tools")
    marker = tmp_path / "died"
    (repo / "tools" / "run.sh").write_text(
        "#!/usr/bin/env bash\n"
        "cd \"$(dirname \"$0\")/..\"\n"
        f"if [ \"$PINNED_CORES\" = \"0,1\" ] && [ ! -e {marker} ]; then touch {marker}; "
        f"exit 137; fi\n"
        f"exec {sys.executable} -m opf \"$@\"\n")
    os.chmod(repo / "tools" / "run.sh", 0o755)
    camp = repo / "results" / "campaigns" / "sup"
    (repo / "results" / "logs").mkdir(parents=True)
    jobs = campaign.open_query_jobs(q, ["CP-SAT"], [0, 1], 30) + campaign.open_query_jobs(q, ["E0"], [0], 30)
    campaign.write_plan(str(camp), q, root, jobs, order_seed=2)
    out = subprocess.run([sys.executable, str(repo / "tools" / "campaign.py"), "launch", "sup", "--timed", "2",
                          "--untimed", "1", "--licenses", ""], capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "t0: ended with code 137 (memory limit)" in out.stdout and "campaign sup finished" in out.stdout
    c = campaign.Campaign(str(camp))
    assert len(c.collect()) == len(c.plan)
    assert os.path.exists(camp / "runs_coletados.jsonl")
    prog = subprocess.run([sys.executable, str(repo / "tools" / "campaign.py"), "progress"],
                          capture_output=True, text=True)
    assert f"sup: measured {len(c.plan)}/{len(c.plan)}" in prog.stdout


def test_gurobi_worker_reuses_one_session(tmp_path):
    import pytest
    pytest.importorskip("gurobipy")
    q, root = registry(tmp_path)
    camp = str(tmp_path / "g")
    jobs = campaign.open_query_jobs(q, ["S1", "M-max", "D-sub"], [0], 30)
    campaign.write_plan(camp, q, root, jobs, order_seed=9)
    out = subprocess.run(worker_cmd(camp, "t0", "L1", extra=("--gurobi",)), capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.count("session open") == 1
    runs = campaign.Campaign(camp).collect()
    assert len(runs) == len(jobs)
    for r in runs:
        if r["metodo"] in ("S1", "M-max"):
            assert r["versao_solver"].startswith("gurobi") and r["falha"] != "incumbente_rejeitado"


def test_a_worker_without_license_leaves_gurobi_jobs(tmp_path):
    q, root = registry(tmp_path)
    camp = str(tmp_path / "n")
    jobs = campaign.open_query_jobs(q, ["S1", "CP-SAT"], [0], 30)
    campaign.write_plan(camp, q, root, jobs, order_seed=9)
    out = subprocess.run(worker_cmd(camp, "t0", "L1"), capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    runs = campaign.Campaign(camp).collect()
    assert runs and all(r["metodo"] == "CP-SAT" for r in runs)


def test_supervisor_waits_for_the_sessions_of_the_previous_campaign(tmp_path):
    import shutil
    import time
    q, root = registry(tmp_path)
    repo = tmp_path / "repo"
    (repo / "tools").mkdir(parents=True)
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "tools", "campaign.py"), repo / "tools")
    (repo / "tools" / "run.sh").write_text("#!/usr/bin/env bash\nexit 0\n")
    os.chmod(repo / "tools" / "run.sh", 0o755)
    (repo / "results" / "logs").mkdir(parents=True)
    campaign.write_plan(str(repo / "results" / "campaigns" / "w"), q, root,
                        campaign.open_query_jobs(q, ["S1"], [0], 30), order_seed=1)
    (repo / "results" / "campaigns" / ".gurobi_sessions_closed").write_text(f"{time.time():.0f}\n")
    lic = tmp_path / "home" / ".gurobi"
    lic.mkdir(parents=True)
    (lic / "x.lic").write_text("dummy\n")
    env = dict(os.environ, HOME=str(tmp_path / "home"), OPF_GUROBI_RESTART_DELAY="3")
    out = subprocess.run([sys.executable, str(repo / "tools" / "campaign.py"), "launch", "w", "--timed", "1",
                          "--licenses", "x.lic"], capture_output=True, text=True, env=env, timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "waiting" in out.stdout and "Gurobi sessions of the previous campaign" in out.stdout


def test_instance_cache_tolerates_a_concurrent_writer(tmp_path, monkeypatch):
    """Two workers rebuilding the same instance (both PID 1 in their
    containers, 28/11/2026): unique temporary names, and a concurrent replace
    of identical bytes is harmless."""
    from types import SimpleNamespace
    from opf import canonical
    from opf.instance import profiles_from_weights
    import numpy as np
    prof = profiles_from_weights(np.array([[0, 1], [1, 0], [1, 1]]), np.array([2, -1, 1]))
    h = canonical.instance_hash(prof)
    (tmp_path / "instances").mkdir()
    camp = SimpleNamespace(dir=str(tmp_path))
    cache = campaign.InstanceCache(camp, {})
    q = {"hash_instancia": h}
    real_replace = os.replace
    calls = {"n": 0}

    def racing_replace(src, dst):
        calls["n"] += 1
        if calls["n"] == 2:                 # the other worker already moved its file into place
            os.remove(src)
            raise FileNotFoundError(src)
        return real_replace(src, dst)
    monkeypatch.setattr(os, "replace", racing_replace)
    cache._store("a", q, prof)
    cache._store("b", q, prof)              # FileNotFoundError tolerated: the file is there, same hash
    assert open(tmp_path / "instances" / (h + ".bin"), "rb").read() == canonical.to_bytes(prof)
    names = set()
    monkeypatch.setattr(os, "replace", lambda s_, d_: names.add(s_) or real_replace(s_, d_))
    cache._store("c", q, prof)
    cache._store("d", q, prof)
    assert len(names) == 2                  # unique temporary names


def test_orphaned_control_stops_the_campaign(tmp_path):
    q, root = registry(tmp_path)
    qs = [json.loads(line) for line in open(q)]
    opened = [x for x in qs if x["classe_inicial"] == "aberta"][:1]
    assert opened
    camp_dir = str(tmp_path / "c")
    first = [campaign.job("E0-G", opened[0]["query_id"], 0, 30.0, extra={"verdade_esperada": "NO-GO",
                                                                         "deve_decidir": True})]
    campaign.write_plan(camp_dir, q, root, [campaign.job("E0-G", opened[0]["query_id"], 0, 30.0)], 3, first=first)
    camp = campaign.Campaign(camp_dir)
    j = camp.plan[0]
    assert j["papel"] == "controle" and camp.claim(j["job_id"], "L1", "t9")
    # the container of t9 ended during the control (exit code 1); the restarted worker closes it
    rc = campaign.run_worker(camp_dir, "t9", "cronometrada", "L1", False, last_exit=1)
    assert rc == 0
    rec = json.load(open(camp.result_path(j["job_id"])))
    assert rec["falha"] == "processo_encerrado" and rec["controle_falhou"]
    assert campaign.Campaign(camp_dir).stopped()
    assert len(campaign.Campaign(camp_dir).collect()) == 1      # nothing else ran


def test_no_temporary_name_is_built_from_the_pid():
    """Every container runs its process as PID 1; temporary names must not use it."""
    import pathlib
    import re
    src = pathlib.Path(campaign.__file__).parent
    bad = [str(p) for p in src.rglob("*.py") if re.search(r"tmp\S*getpid|getpid\(\)\S*tmp", p.read_text())]
    assert not bad, bad
    a, b = campaign.unique_tmp("x"), campaign.unique_tmp("x")
    assert a != b and a.startswith("x.tmp-")
