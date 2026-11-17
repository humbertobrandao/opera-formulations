"""Reading archived runs and rebuilding their matrices (test 10, on a synthetic archive).

The real check runs on the archived German register with
`tools/run.sh check-matrices --root data/raw/... --dataset german --seed 0`.
"""

import io
import json
import os
import subprocess
import sys
import tarfile

import numpy as np
import zstandard

from opf.artifacts import check_matrices, find_register, load_register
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


def make_archive(root, corrupt=False):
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
                write_run(root, f"aud{k}", {"dataset": "toy", "seed": 0, "representation": rep, "D": D,
                                            "rho": rho, "expensive": "FN", "register_run_id": "reg0"},
                          {"matrices.npz": {"A_audit": A, "P_audit": quantize(prob, D), "y_audit": y}})
                k += 1
    return prob, y


def test_register_is_read_from_split_parts(tmp_path):
    prob, y = make_archive(str(tmp_path))
    reg = load_register(find_register(str(tmp_path), "toy", 0))
    assert np.array_equal(reg.prob, prob) and np.array_equal(reg.y, y)
    assert reg.model_ids == ("M1", "M2", "M3", "M4")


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
