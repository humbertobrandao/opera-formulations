"""Delivery 1b: bootstrap trees, parsers of the new datasets, pool cells and the gate."""

import json
import os
import subprocess
import sys

import numpy as np
import pytest

pytest.importorskip("sklearn")

from opf import campaign
from opf.instance import quantize
from opf.pools import cells, gate, oaml_partition, oaml_train, sources, trees
from opf.pools.oaml_parse import Table


def toy_table(n=240, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, 4))
    X[rng.random((n, 4)) < 0.05] = np.nan
    y = (X[:, 0] + rng.normal(scale=0.8, size=n) > 0.4).astype(np.int64)
    cat = rng.integers(0, 3, (n, 1))
    return Table("toy", X, cat, y, ["a", "b", "c", "d"], ["k"], [["x", "y", "z"]], "pos")


def test_tree_seeds_are_fixed_and_nested():
    assert trees.tree_seeds(0) == trees.tree_seeds(0) and len(trees.tree_seeds(2)) == 100
    assert trees.tree_seeds(1)[:20] == trees.tree_seeds(1, 20)
    assert trees.tree_seeds(0) != trees.tree_seeds(1)


def test_bootstrap_is_drawn_in_every_fit_and_recorded():
    table = toy_table()
    part = oaml_partition.stratified_binary(table.y, 0)
    reg, boot = cells.train_trees(table, part, 0, n=3)
    assert reg.model_ids == ["T001", "T002", "T003"] and reg.prob_audit.shape == (part.audit.size, 3)
    n_dev = part.development.size
    for k, s in enumerate(trees.tree_seeds(0, 3)):
        expected = np.random.default_rng(s).integers(0, n_dev, size=n_dev)
        assert np.array_equal(boot[k], expected)       # the final fit used the tree's own draw
    # the calibrator refits a clone in each fold: the wrapper draws there too
    BT = trees._bootstrap_tree_class()
    est = BT(random_state=5)
    Xs = np.arange(40, dtype=float).reshape(-1, 1)
    est.fit(Xs[:30], np.r_[np.zeros(15), np.ones(15)].astype(int))
    assert est.bootstrap_indices_.size == 30 and est.bootstrap_indices_.max() < 30
    assert np.all((reg.prob_audit >= 0) & (reg.prob_audit <= 1))


def test_bootstrap_missing_a_class_still_gives_two_columns():
    BT = trees._bootstrap_tree_class()
    y = np.zeros(50, dtype=int)
    y[0] = 1
    for s in range(30):          # some draws miss the single positive
        est = BT(random_state=s, min_samples_leaf=1).fit(np.arange(50.0).reshape(-1, 1), y)
        p = est.predict_proba(np.arange(5.0).reshape(-1, 1))
        assert p.shape == (5, 2) and np.allclose(p.sum(axis=1), 1)


def write(path, text, newline=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline=newline) as fh:
        fh.write(text)


def test_parsers_of_the_new_datasets(tmp_path):
    r = str(tmp_path)
    lic = "".join(f"license line {k}\n" for k in range(20))
    write(f"{r}/data/raw/aps/aps_failure_training_set.csv", lic + "class,aa_000,ab_000\nneg,1,na\npos,2,3\n")
    write(f"{r}/data/raw/aps/aps_failure_test_set.csv", lic + "class,aa_000,ab_000\nneg,na,4\n")
    t = sources.load(r, "aps")
    assert t.n == 3 and list(t.y) == [0, 1, 0] and np.isnan(t.X_num[0, 1]) and np.isnan(t.X_num[2, 0])
    write(f"{r}/data/raw/shoppers/online_shoppers_intention.csv",
          "Administrative,PageValues,Month,VisitorType,Weekend,Revenue\n0,1.5,Feb,New,FALSE,TRUE\n2,0,Mar,Old,TRUE,FALSE\n")
    t = sources.load(r, "shoppers")
    assert list(t.y) == [1, 0] and t.X_num.shape[1] == 2 and t.cat_names == ["Month", "VisitorType", "Weekend"]
    write(f"{r}/data/raw/htru2/HTRU_2.csv", "1,2,3,4,5,6,7,8,0\r9,8,7,6,5,4,3,2,1\r", newline="")
    t = sources.load(r, "htru2")
    assert t.n == 2 and list(t.y) == [0, 1] and t.X_num.shape == (2, 8)
    arff = ("@relation phishing\n@attribute having_IP_Address {-1,1}\n@attribute SSLfinal_State {-1,0,1}\n"
            "@attribute Result {-1,1}\n@data\n-1,-1,-1\n1,1,1\n1,0,-1\n")
    write(f"{r}/data/raw/phishing/Training Dataset.arff", arff)
    t = sources.load(r, "phishing")
    assert list(t.y) == [1, 0, 1] and t.X_num.shape == (3, 2) and t.X_cat.shape[1] == 0
    assert sources.phishing_check(sources.raw_files(r, "phishing")[0])["having_IP_Address=-1"] == 1.0
    write(f"{r}/data/raw/churn/churn.arff",
          "@relation churn\n@attribute state {AK,AL}\n@attribute calls NUMERIC\n@attribute class {0,1}\n@data\nAK,3,1\nAL,1,0\n")
    t = sources.load(r, "churn")
    assert list(t.y) == [1, 0] and t.cat_names == ["state"] and t.num_names == ["calls"]
    write(f"{r}/data/raw/nomao/nomao.arff",
          "@relation nomao\n@attribute V1 numeric\n@attribute V7 {n,s,m}\n@attribute Class {1,2}\n@data\n0.5,n,2\n?,s,1\n")
    t = sources.load(r, "nomao")
    assert list(t.y) == [1, 0] and np.isnan(t.X_num[1, 0]) and t.cat_names == ["V7"]


def test_registry_covers_fourteen_datasets_with_declared_costs():
    assert len(sources.ALL) == 14 and len(set(sources.ALL)) == 14
    sides = {d: sources.expensive_side(d) for d in sources.ALL}
    assert [d for d, s in sides.items() if s == "FP"] == ["spambase", "magic", "nomao"]


def test_gate_compares_quantized_matrices(tmp_path, monkeypatch):
    from test_artifacts import make_archive
    make_archive(str(tmp_path / "arc"))
    from opf.artifacts import find_register, load_register
    arch = load_register(find_register(str(tmp_path / "arc"), "toy", 0))
    d = tmp_path / "pools" / "heterogeneo" / "toy" / "seed0"
    d.mkdir(parents=True)

    def save(prob):
        np.savez_compressed(d / "register.npz", model_ids=np.array(arch.model_ids), prob_audit=prob,
                            y_audit=arch.y, audit_index=arch.audit_index)

    save(arch.prob + 1e-12)
    r = gate.compare(str(tmp_path / "arc"), str(tmp_path / "pools"), "toy", 0)
    assert r["aprovado"] and r["maior_diferenca"] < 1e-11
    moved = arch.prob.copy()
    moved[0, 0] = (np.floor(moved[0, 0] * 10) + 1) / 10 + 1e-3     # crosses a D = 10 boundary
    save(moved)
    r = gate.compare(str(tmp_path / "arc"), str(tmp_path / "pools"), "toy", 0)
    assert not r["aprovado"] and not r["por_D"]["10"]["identicas"]


def test_pool_cells_run_as_an_untimed_campaign(tmp_path):
    rng = np.random.default_rng(1)
    rows = []
    for _ in range(400):
        x = rng.normal(size=8)
        rows.append(",".join("%.4f" % v for v in x) + "," + ("1" if x[0] + rng.normal() > 0.4 else "0"))
    write(str(tmp_path / "data" / "raw" / "htru2" / "HTRU_2.csv"), "\r".join(rows) + "\r", newline="")
    camp = str(tmp_path / "results" / "campaigns" / "pools")
    os.makedirs(os.path.dirname(camp))
    campaign.write_plan(camp, None, ".", campaign.pool_jobs(["htru2"], [0], ["arvores"]), order_seed=1)
    out = subprocess.run([sys.executable, "-m", "opf", "worker", "--campaign", camp, "--name", "u0",
                          "--class", "nao_cronometrada", "--launch", "L1"], capture_output=True, text=True,
                         cwd=str(tmp_path), timeout=900)
    assert out.returncode == 0, out.stdout + out.stderr
    runs = campaign.Campaign(camp).collect()
    assert len(runs) == 1 and runs[0]["elegivel"] and runs[0]["modelos"] == 100
    cell = json.load(open(tmp_path / "data" / "pools" / "arvores" / "htru2" / "seed0" / "cell.json"))
    assert cell["modelos"] == 100 and cell["sha256_registro"] and cell["erro_caro"] == "FN"
    z = np.load(tmp_path / "data" / "pools" / "arvores" / "htru2" / "seed0" / "register.npz", allow_pickle=True)
    assert z["prob_audit"].shape[1] == 100
    b = np.load(tmp_path / "data" / "pools" / "arvores" / "htru2" / "seed0" / "bootstrap.npz")
    assert b["indices"].shape[0] == 100 and b["indices"].shape[1] in (199, 200, 201)
