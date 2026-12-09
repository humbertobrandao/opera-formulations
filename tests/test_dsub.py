"""D-sub, certificates and the independent verifier (tests 6, 7, 8, 9, 16 and 23)."""

import json
import os
import subprocess
import sys

import numpy as np
import pytest

from opf import canonical, dsub
from opf.evaluate import enumerate_all, utility
from opf.instance import Payoffs, build_instance, profiles_from_weights
from opf.pairs import PairState
from opf.bounds import h_par
from opfverify.check import verify

HERE = os.path.dirname(__file__)


def random_profiles(rng, max_m=6, max_n=8, top=4, max_w=3):
    while True:
        m = int(rng.integers(1, max_m + 1))
        N = int(rng.integers(1, max_n + 1))
        A = rng.integers(0, top + 1, size=(N, m))
        w = rng.integers(1, max_w + 1, size=N) * rng.choice([-1, 1], size=N)
        prof = profiles_from_weights(A, w)
        if prof.N:
            return prof


def prove(prof, K, tmp, config=dsub.DsubConfig(), name="c"):
    """Run the pipeline with a certificate and the verifier; returns (result, status, paths)."""
    inst = os.path.join(tmp, f"{name}.bin")
    h = canonical.write(prof, inst)
    qpath = os.path.join(tmp, f"{name}-q.jsonl")
    with open(qpath, "w") as fh:
        fh.write(json.dumps({"query_id": name, "hash_instancia": h, "K": int(K)}) + "\n")
    cert = os.path.join(tmp, f"{name}.cert.jsonl")
    s, r = dsub.decide(prof, K, config=config, certificate=cert, query_id=name, hash_instancia=h)
    status = verify(inst, qpath, cert)["status"] if r.verdict == "NO-GO" else None
    return r, status, (inst, qpath, cert)


def check_answers(prof, tmp, config=dsub.DsubConfig()):
    u = enumerate_all(prof).optimum.value
    for K in sorted({u - 2, u - 1, u, u + 1, prof.h_free}):
        r, status, _ = prove(prof, K, tmp, config)
        if K >= u:
            assert r.verdict == "NO-GO" and status == "VALIDO", (K, u, r.verdict, status)
        else:
            assert r.verdict == "GO" and r.rule.value >= K + 1
            assert utility(prof, np.array(r.rule.x), r.rule.t) == r.rule.value


def test_6_and_7_pipeline_answers_and_certificates_on_small_instances(tmp_path):
    rng = np.random.default_rng(61)
    for _ in range(200):
        check_answers(random_profiles(rng), str(tmp_path))


def test_6_and_7_twenty_instances_with_m_12(tmp_path):
    rng = np.random.default_rng(62)
    for _ in range(20):
        A = rng.integers(0, 6, size=(int(rng.integers(10, 30)), 12))
        w = rng.integers(1, 4, size=A.shape[0]) * rng.choice([-1, 1], size=A.shape[0])
        check_answers(profiles_from_weights(A, w), str(tmp_path))


def test_6_and_7_r_instances_built_from_registers(tmp_path):
    rng = np.random.default_rng(63)
    for _ in range(25):
        n, m = int(rng.integers(15, 60)), int(rng.integers(2, 7))
        prob = rng.random((n, m))
        y = (rng.random(n) < 0.4).astype(np.int64)
        prof = build_instance(prob, y, "R", 100, Payoffs(int(rng.integers(1, 4)), 1)).profiles
        check_answers(prof, str(tmp_path))


def test_7_trees_that_visit_the_child_one_first_are_valid(tmp_path):
    rng = np.random.default_rng(64)
    seen = 0
    for _ in range(300):
        prof = random_profiles(rng)
        K = enumerate_all(prof).optimum.value
        r, status, (_, _, cert) = prove(prof, K, str(tmp_path))
        assert status == "VALIDO"
        lines = [json.loads(l) for l in open(cert)][1:]
        if any(n.get("no") == "ramo" and n["primeiro"] == 1 for n in lines):
            seen += 1
    assert seen > 0


def adulterations(lines):
    """Yield (name, lines) for each tampering of test 7 that applies to this certificate."""
    head, body = lines[0], lines[1:]
    def with_body(b):
        return [head] + b
    pars = [i for i, n in enumerate(body) if n.get("tipo") == "par" and n["fluxo"]]
    branches = [i for i, n in enumerate(body) if n.get("no") == "ramo"]
    if pars:
        i = pars[0]
        b = json.loads(json.dumps(body)); b[i]["fluxo"][0][2] += 10 ** 6
        yield "capacity", with_body(b)
        b = json.loads(json.dumps(body)); b[i]["fluxo"][0][2] = -1
        yield "negative flow", with_body(b)
        b = json.loads(json.dumps(body)); e = b[i]["fluxo"][0]; b[i]["fluxo"].append(list(e)); e[2] = e[2]
        b[i]["fluxo"][-1][2] = 10 ** 6
        yield "duplicated arc", with_body(b)
    if branches:
        b = json.loads(json.dumps(body)); b[branches[0]]["primeiro"] = 1 - b[branches[0]]["primeiro"]
        yield "primeiro swapped", with_body(b)
        b = json.loads(json.dumps(body)); b[branches[0]]["primeiro"] = 2
        yield "primeiro out of range", with_body(b)
        b = json.loads(json.dumps(body)); del b[-1]
        yield "subtree removed", with_body(b)
        b = json.loads(json.dumps(body)); b.insert(branches[0] + 1, dict(b[branches[0]]))
        yield "column repeated", with_body(b)
    b = json.loads(json.dumps(body)); b.append({"no": "folha", "tipo": "int"})
    yield "line after the root", with_body(b)
    h = dict(head); h["hash_instancia"] = "0" * 64
    yield "instance hash", [h] + body
    yield "exato leaf with a free column", [head, {"no": "folha", "tipo": "exato"}]


def test_7_tampered_certificates_are_rejected(tmp_path):
    rng = np.random.default_rng(65)
    kinds = set()
    for k in range(120):
        prof = random_profiles(rng)
        K = enumerate_all(prof).optimum.value
        r, status, (inst, qpath, cert) = prove(prof, K, str(tmp_path), name=f"t{k}")
        lines = [json.loads(l) for l in open(cert)]
        for name, bad in adulterations(lines):
            path = os.path.join(str(tmp_path), "bad.jsonl")
            with open(path, "w") as fh:
                fh.write("".join(json.dumps(n) + "\n" for n in bad))
            out = verify(inst, qpath, path)["status"]
            if name == "primeiro swapped" and out == "VALIDO":
                continue      # symmetric subtrees can remain valid when the two children are swapped
            assert out.startswith("INVALIDO"), (name, out)
            kinds.add(name)
    # A non-forced arc: the global positive-negative pair with M > 0 at the root.
    prof = profiles_from_weights(np.array([[1, 1], [2, 0], [0, 2]]), np.array([1, -1, -1]))
    r, status, (inst, qpath, cert) = prove(prof, 0, str(tmp_path), name="nf")
    head = json.loads(open(cert).readline())
    path = os.path.join(str(tmp_path), "nf-bad.jsonl")
    with open(path, "w") as fh:
        fh.write(json.dumps(head) + "\n" + json.dumps({"no": "folha", "tipo": "par", "fluxo": [[1, 0, 1]]}) + "\n")
    assert verify(inst, qpath, path)["status"].startswith("INVALIDO")
    kinds.add("non-forced arc")
    assert kinds >= {"capacity", "negative flow", "duplicated arc", "primeiro out of range", "subtree removed",
                     "column repeated", "line after the root", "instance hash", "exato leaf with a free column",
                     "non-forced arc", "primeiro swapped"}


def test_8_five_profile_example_d_sub_part(tmp_path):
    A = np.array([[1, 0, 0], [0, 1, 1], [0, 1, 0], [0, 0, 1], [1, 1, 1]])
    w = np.array([1, 1, -1, -1, -1])
    prof = profiles_from_weights(A, w)
    assert enumerate_all(prof).optimum.value == 0
    st = PairState(prof)
    forced = [(int(st.pos_index[a]), int(st.neg_index[b])) for a, b in zip(*np.nonzero(st.forced()))]
    rows = [tuple(prof.A[g]) for g in range(prof.N)]
    n3 = rows.index((1, 1, 1))
    assert sorted(forced) == sorted([(rows.index((1, 0, 0)), n3), (rows.index((0, 1, 1)), n3)])
    assert h_par(st)[0] == 1                       # the pair bound does not close at the root
    r, status, _ = prove(prof, 0, str(tmp_path))
    assert r.verdict == "NO-GO" and r.nodes >= 1 and status == "VALIDO"


def test_9_fixed_examples(tmp_path):
    prof = profiles_from_weights(np.array([[6, 6], [10, 2], [2, 10]]), np.array([1, -1, -1]))
    assert enumerate_all(prof).optimum.value == 0 and h_par(PairState(prof))[0] == 1
    r, status, _ = prove(prof, 0, str(tmp_path), name="i")
    assert r.verdict == "NO-GO" and status == "VALIDO" and r.nodes == 1 and r.leaves["par"] == 2
    prof = profiles_from_weights(np.array([[0, 8], [4, 0], [1, 4]]), np.array([4, 4, -3]))
    assert h_par(PairState(prof))[0] == 8 and enumerate_all(prof).optimum.value == 5
    r, status, (_, _, cert) = prove(prof, 5, str(tmp_path), name="ii")
    assert r.verdict == "NO-GO" and status == "VALIDO" and r.nodes == 1
    assert sum(r.leaves.values()) == 2
    assert json.loads(open(cert).readlines()[1])["col"] == 1          # the second column


def test_16_ablation_without_regional_pair_pruning(tmp_path):
    rng = np.random.default_rng(66)
    cfg = dsub.DsubConfig("BR0", pair_pruning=False)
    for _ in range(80):
        prof = random_profiles(rng)
        u = enumerate_all(prof).optimum.value
        s, r = dsub.decide(prof, u, config=dsub.DsubConfig("BR0", False))
        if s.classe_inicial != "aberta":
            continue
        assert r.verdict == "NO-GO"
        assert r.leaves["par"] == 0 and r.augments_kept == 0 and r.augments_probe == 0
        full = dsub.run(prof, u, None, dsub.DsubConfig("BR0", True))
        assert full.verdict == "NO-GO"
    with pytest.raises(ValueError):
        dsub.DsubConfig("BR1", pair_pruning=False)


def test_go_answers_carry_checked_rules_and_time_limits_give_inconclusive():
    rng = np.random.default_rng(67)
    A = rng.integers(0, 6, size=(40, 14))
    w = rng.integers(1, 4, size=40) * rng.choice([-1, 1], size=40)
    prof = profiles_from_weights(A, w)
    u = enumerate_all(prof).optimum.value
    r = dsub.run(prof, u, None, time_limit=0.0)          # tau > 0: the deadline stops the flow
    assert r.verdict == "INCONCLUSIVO" and r.failure == "limite_de_busca" and r.certificate_bytes == 0
    r = dsub.run(prof, u - 1, None)
    assert r.verdict == "GO" and r.rule.value >= u
    assert utility(prof, np.array(r.rule.x), r.rule.t) == r.rule.value


def test_23_regression_of_verdicts_and_node_counts():
    with open(os.path.join(HERE, "regression_dsub.json")) as fh:
        cases = json.load(fh)
    assert len(cases) == 10
    for case in cases:
        rng = np.random.default_rng(case["seed"])
        A = rng.integers(0, case["top"] + 1, size=(case["N"], case["m"]))
        w = rng.integers(1, 4, size=case["N"]) * rng.choice([-1, 1], size=case["N"])
        prof = profiles_from_weights(A, w)
        assert canonical.instance_hash(prof) == case["hash_instancia"]
        r = dsub.run(prof, case["K"], None, dsub.DsubConfig(case["branching"]))
        assert (r.verdict, r.nodes) == (case["verdict"], case["nodes"]), case


def test_verifier_serve_process_answers_requests(tmp_path):
    prof = profiles_from_weights(np.array([[6, 6], [10, 2], [2, 10]]), np.array([1, -1, -1]))
    r, status, (inst, qpath, cert) = prove(prof, 0, str(tmp_path))
    p = subprocess.Popen([sys.executable, "-m", "opfverify", "serve"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    try:
        assert json.loads(p.stdout.readline()) == {"ready": True}
        p.stdin.write(json.dumps({"instance": inst, "queries": qpath, "certificate": cert}) + "\n")
        p.stdin.flush()
        assert json.loads(p.stdout.readline())["status"] == "VALIDO"
    finally:
        p.stdin.close()
        p.wait(timeout=30)


def test_sparse_engine_gives_the_same_answers_and_valid_certificates(tmp_path):
    rng = np.random.default_rng(71)
    cfg = dsub.DsubConfig("BR0", engine="sparse")
    for _ in range(150):
        check_answers(random_profiles(rng), str(tmp_path), cfg)
    for _ in range(15):
        A = rng.integers(0, 6, size=(int(rng.integers(10, 30)), 12))
        w = rng.integers(1, 4, size=A.shape[0]) * rng.choice([-1, 1], size=A.shape[0])
        check_answers(profiles_from_weights(A, w), str(tmp_path), cfg)


def test_sparse_engine_separates_new_arcs_inside_subcubes():
    rng = np.random.default_rng(5)
    arcs = 0
    for _ in range(10):
        A = rng.integers(0, 6, size=(25, 12))
        w = rng.integers(1, 4, size=25) * rng.choice([-1, 1], size=25)
        prof = profiles_from_weights(A, w)
        u = enumerate_all(prof).optimum.value
        r = dsub.run(prof, u, None, dsub.DsubConfig("BR0", engine="sparse"))
        assert r.verdict == "NO-GO"
        arcs += r.separated_arcs
    assert arcs > 0


def test_8_doubled_example_d_sub_part(tmp_path):
    A = np.array([[1, 0, 0], [0, 1, 1], [0, 1, 0], [0, 0, 1], [1, 1, 1]])
    prof = profiles_from_weights(A, np.array([2, 2, -2, -2, -2]))
    assert enumerate_all(prof).optimum.value == 0 and h_par(PairState(prof))[0] == 2
    r, status, _ = prove(prof, 1, str(tmp_path))
    assert r.verdict == "NO-GO" and status == "VALIDO"


def test_16_four_ablations_of_specification_011(tmp_path):
    """Section 5.6 (011): each ablation changes one thing from D-sub-R and keeps
    the answers; without pruning no 'par' leaf and no regional augment; flow from
    zero never starts from an inherited flow; without the restriction every
    positive is kept; every NO-GO certificate is VALIDO."""
    from opf.campaign import ablation_configs
    cfgs = ablation_configs()
    assert set(cfgs) == {"D-sub-R-sem-poda", "D-sub-R-fluxo-zero", "D-sub-BR0", "D-sub-R-BR1"}
    work = dsub.DsubConfig("BR0", restrict=1.4)
    rng = np.random.default_rng(1611)
    seen_open = inherited = 0
    for k in range(400):
        if seen_open >= 25:
            break
        prof = random_profiles(rng, max_m=8, max_n=14, top=6, max_w=4)
        u = enumerate_all(prof).optimum.value
        for K in (u - 1, u):
            s, ref = dsub.decide(prof, K, config=work)
            if s.classe_inicial != "aberta":
                continue
            seen_open += 1
            inherited += ref.inherited_flows
            for name, cfg in cfgs.items():
                r, status, _ = prove(prof, K, str(tmp_path), cfg, name=f"a{k}{K}{name}")
                assert r.verdict == ref.verdict, (name, K, u)
                if r.verdict == "NO-GO":
                    assert status == "VALIDO", name
                if name == "D-sub-R-sem-poda":
                    assert r.leaves["par"] == 0 and r.augments_kept == 0 and r.augments_probe == 0
                if name == "D-sub-R-fluxo-zero":
                    assert r.inherited_flows == 0
                if name == "D-sub-BR0" and r.positives_kept >= 0:
                    assert r.positives_kept == prof.positive.size
    assert seen_open >= 10 and inherited > 0        # the working configuration does inherit flows
    with pytest.raises(ValueError):
        dsub.DsubConfig("BR1", restrict=1.4, inherit_flow=False)
    with pytest.raises(ValueError):
        dsub.DsubConfig("BR0", pair_pruning=False, inherit_flow=False)


def test_root_certificate_of_an_immediate_no_go_is_valid(tmp_path):
    """Section 11.9: on a query whose global flow reaches the target, the D-sub
    without restriction closes at the root with one 'par' leaf, VALIDO."""
    from opf.screening import screen
    rng = np.random.default_rng(911)
    found = 0
    for k in range(400):
        prof = random_profiles(rng, max_m=7, max_n=10)
        u = enumerate_all(prof).optimum.value
        for K in (u, u + 1, prof.h_free - 1):
            if screen(prof, K, 200, 0).classe_inicial != "NO-GO_imediato":
                continue
            inst = os.path.join(tmp_path, f"r{k}{K}.bin")
            h = canonical.write(prof, inst)
            qpath = os.path.join(tmp_path, f"r{k}{K}-q.jsonl")
            with open(qpath, "w") as fh:
                fh.write(json.dumps({"query_id": f"r{k}", "hash_instancia": h, "K": int(K)}) + "\n")
            cert = os.path.join(tmp_path, f"r{k}{K}.cert.jsonl")
            r = dsub.run(prof, K, None, dsub.DsubConfig("BR0"), certificate=cert, query_id=f"r{k}", hash_instancia=h)
            assert r.verdict == "NO-GO" and r.leaves == {"exato": 0, "int": 0, "par": 1} and r.nodes == 0
            assert verify(inst, qpath, cert)["status"] == "VALIDO"
            found += 1
        if found >= 8:
            break
    assert found >= 8
