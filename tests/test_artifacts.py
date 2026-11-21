"""Reading archived runs: rebuilt matrices (test 18) and the record reference (test 19),
on a synthetic archive.

The real checks run on the archived registers with
`tools/run.sh check-matrices --root data/raw/...` and `tools/run.sh check-reference --root ...`.
"""

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile

import numpy as np
import zstandard

from opf.artifacts import check_matrices, check_reference, find_register, load_register, read_member
from opf.instance import Payoffs, quantize, score_matrix


def write_run(root, run_id, config, members, part_size=200):
    run_dir = os.path.join(root, run_id)
    os.makedirs(run_dir)
    with open(os.path.join(run_dir, "manifest.json"), "w") as fh:
        json.dump({"run_id": run_id, "config": config}, fh)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, arrays in members.items():
            data = io.BytesIO()
            np.savez_compressed(data, **arrays)
            info = tarfile.TarInfo(name=f"stage/{name}")
            info.size = data.getbuffer().nbytes
            data.seek(0)
            tar.addfile(info, data)
    blob = zstandard.ZstdCompressor().compress(buf.getvalue())
    for k in range(0, len(blob), part_size):
        with open(os.path.join(run_dir, f"artifacts.tar.zst.part{k // part_size:03d}"), "wb") as fh:
            fh.write(blob[k:k + part_size])
    return run_dir


def kappa_ind_brute(P, y, pay):
    """Archived convention: best of the constants and of every single column cut,
    case by case, on the absolute scale U = U0 + sum of increments, U0 = -a * n_pos."""
    delta = np.where(y == 1, pay.a, -pay.b)
    u0 = -pay.a * int(y.sum())
    best = max(u0, u0 + int(delta.sum()))
    for j in range(P.shape[1]):
        for t in range(int(P[:, j].max()) + 2):
            best = max(best, u0 + int(delta[P[:, j] >= t].sum()))
    return best


def make_archive(root, corrupt=False, wrong_kappa=False):
    rng = np.random.default_rng(3)
    prob = rng.random((30, 4))
    y = (rng.random(30) < 0.4).astype(np.int64)
    write_run(root, "reg0", {"dataset": "toy", "seed": 0},
              {"register.npz": {"prob_audit": prob, "y_audit": y, "model_ids": np.array(["M1", "M2", "M3", "M4"]),
                                "audit_index": np.arange(30), "seed": np.array(0), "dataset": np.array("toy")}})
    k = 0
    for rep in ("B", "P", "R"):
        for D in (10, 1000):
            for rho in (1, 5):
                pay = Payoffs.from_ratio(rho, "FN")
                A = score_matrix(prob, rep, D, pay)
                if corrupt and k == 3:
                    A = A.copy()
                    A[0, 0] += 1
                run_dir = write_run(root, f"aud{k}", {"dataset": "toy", "seed": 0, "representation": rep, "D": D,
                                                      "rho": rho, "expensive": "FN", "register_run_id": "reg0"},
                                    {"matrices.npz": {"A_audit": A, "P_audit": quantize(prob, D), "y_audit": y}})
                kappa = kappa_ind_brute(quantize(prob, D), y, pay) + (1 if wrong_kappa and k == 5 else 0)
                with open(os.path.join(run_dir, "summary.json"), "w") as fh:
                    json.dump({"kappa_ind": kappa}, fh)
                k += 1
    return prob, y


def test_register_is_read_from_split_parts(tmp_path):
    prob, y = make_archive(str(tmp_path))
    reg = load_register(find_register(str(tmp_path), "toy", 0))
    assert np.array_equal(reg.prob, prob) and np.array_equal(reg.y, y)
    assert reg.model_ids == ("M1", "M2", "M3", "M4")
    raw = read_member(find_register(str(tmp_path), "toy", 0), "register.npz")
    assert reg.sha256 == hashlib.sha256(raw).hexdigest()


def test_rebuilt_matrices_match_the_archive(tmp_path):
    make_archive(str(tmp_path))
    rep = check_matrices(str(tmp_path), "toy", 0)
    assert rep.files == 12 and rep.different == 0 and not rep.failures
    assert rep.by_cell[(1000, "R")] == 2


def test_a_changed_element_is_reported(tmp_path):
    make_archive(str(tmp_path), corrupt=True)
    rep = check_matrices(str(tmp_path))
    assert rep.different == 1 and len(rep.failures) == 1


def test_command_line_exit_codes(tmp_path):
    good, bad = tmp_path / "good", tmp_path / "bad"
    make_archive(str(good))
    make_archive(str(bad), corrupt=True)
    run = lambda root: subprocess.run([sys.executable, "-m", "opf", "check-matrices", "--root", str(root)],
                                      capture_output=True, text=True)
    out = run(good)
    assert out.returncode == 0 and "PASS: 12 file(s)" in out.stdout
    assert run(bad).returncode == 1
    inst = subprocess.run([sys.executable, "-m", "opf", "instance", "--root", str(good), "--dataset", "toy",
                           "--rep", "R", "--D", "1000", "--rho", "5", "--enumerate"],
                          capture_output=True, text=True)
    assert inst.returncode == 0, inst.stdout + inst.stderr
    assert "enumeration: U*=" in inst.stdout and "target h0 margin 1/100" in inst.stdout


def test_record_reference_matches_archived_kappa(tmp_path):
    make_archive(str(tmp_path))
    rep = check_reference(str(tmp_path), "toy", 0)
    assert rep.runs == 12 and rep.different == 0 and not rep.failures


def test_a_wrong_archived_kappa_is_reported(tmp_path):
    make_archive(str(tmp_path), wrong_kappa=True)
    rep = check_reference(str(tmp_path))
    assert rep.different == 1 and len(rep.failures) == 1


def test_reference_command_and_canonical_file(tmp_path):
    good, bad = tmp_path / "good", tmp_path / "bad"
    make_archive(str(good))
    make_archive(str(bad), wrong_kappa=True)
    run = lambda root: subprocess.run([sys.executable, "-m", "opf", "check-reference", "--root", str(root)],
                                      capture_output=True, text=True)
    out = run(good)
    assert out.returncode == 0 and "PASS: 12 run(s)" in out.stdout, out.stdout + out.stderr
    assert run(bad).returncode == 1
    target = tmp_path / "toy-P.bin"
    inst = subprocess.run([sys.executable, "-m", "opf", "instance", "--root", str(good), "--dataset", "toy",
                           "--rep", "P", "--D", "100", "--write-canonical", str(target)],
                          capture_output=True, text=True)
    assert inst.returncode == 0, inst.stdout + inst.stderr
    assert "read back identical" in inst.stdout and "hash_instancia=" in inst.stdout
    assert target.exists()


def test_primal_command(tmp_path):
    make_archive(str(tmp_path))
    out = subprocess.run([sys.executable, "-m", "opf", "primal", "--root", str(tmp_path), "--dataset", "toy",
                          "--rep", "P", "--D", "100", "--budget", "40"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "L0=" in out.stdout and "evaluations=" in out.stdout and "the target" in out.stdout


def test_screen_archive_command_writes_a_registry_once(tmp_path):
    make_archive(str(tmp_path / "arc"))
    out = tmp_path / "queries.jsonl"
    def cmd(target):
        return [sys.executable, "-m", "opf", "screen-archive", "--root", str(tmp_path / "arc"), "--out", str(target),
                "--D", "100", "--w2-budget", "500"]
    first = subprocess.run(cmd(out), capture_output=True, text=True)
    assert first.returncode == 0, first.stdout + first.stderr
    lines = [json.loads(l) for l in out.read_text().splitlines()]
    assert sum(q["peso"] for q in lines) == 2 * 3       # rho 1 and 5, three representations
    assert {q["classe_inicial"] for q in lines} <= {"GO_imediato", "NO-GO_imediato", "aberta", "triagem_incompleta"}
    assert subprocess.run(cmd(out), capture_output=True, text=True).returncode != 0   # never overwritten
    again = subprocess.run(cmd(tmp_path / "q2.jsonl"), capture_output=True, text=True)
    sig = lambda o: [l for l in o.stdout.splitlines() if "signature" in l][0].split("= ")[1]
    assert sig(first) == sig(again)


def test_dsub_archive_command_records_verified_runs(tmp_path):
    make_archive(str(tmp_path / "arc"))
    q = tmp_path / "queries.jsonl"
    out = subprocess.run([sys.executable, "-m", "opf", "screen-archive", "--root", str(tmp_path / "arc"),
                          "--out", str(q), "--D", "100", "--margin", "1/20", "--w2-budget", "500"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    run = subprocess.run([sys.executable, "-m", "opf", "dsub-archive", "--root", str(tmp_path / "arc"),
                          "--queries", str(q), "--out", str(tmp_path / "out"), "--time-limit", "60"],
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    opened = [json.loads(l) for l in q.read_text().splitlines() if json.loads(l)["classe_inicial"] == "aberta"]
    runs_file = tmp_path / "out" / "runs.jsonl"
    runs = [json.loads(l) for l in runs_file.read_text().splitlines()] if runs_file.exists() else []
    assert len(opened) >= 2 and len(runs) == len(opened)    # this archive has open queries at margin 1/20
    for r in runs:
        assert r["veredito"] in ("GO", "NO-GO", "INCONCLUSIVO") and r["falha"] != "prova_invalida"
        if r["veredito"] == "NO-GO":
            assert r["status_verificador"] == "VALIDO" and r["garantia"] == "prova_conferida"
            assert os.path.exists(tmp_path / "out" / "certificates" / (r["run_id"] + ".jsonl.zst"))


def test_solvers_archive_command_runs_cpsat(tmp_path):
    make_archive(str(tmp_path / "arc"))
    q = tmp_path / "queries.jsonl"
    out = subprocess.run([sys.executable, "-m", "opf", "screen-archive", "--root", str(tmp_path / "arc"),
                          "--out", str(q), "--D", "100", "--margin", "1/20", "--w2-budget", "500"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    run = subprocess.run([sys.executable, "-m", "opf", "solvers-archive", "--root", str(tmp_path / "arc"),
                          "--queries", str(q), "--out", str(tmp_path / "out"), "--methods", "CP-SAT",
                          "--seeds", "0,1", "--time-limit", "60"], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    runs = [json.loads(l) for l in (tmp_path / "out" / "runs.jsonl").read_text().splitlines()]
    opened = [json.loads(l) for l in q.read_text().splitlines() if json.loads(l)["classe_inicial"] == "aberta"]
    assert len(runs) == 2 * len(opened) and len(opened) >= 2
    for r in runs:
        assert r["metodo"] == "CP-SAT" and r["veredito"] in ("GO", "NO-GO", "INCONCLUSIVO")
        if r["veredito"] == "NO-GO":
            assert r["garantia"] == "reportado"
