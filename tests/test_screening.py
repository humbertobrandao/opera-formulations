"""Screening, query registry and the P and R invariances (tests 10, 20 and 24)."""

import threading
from fractions import Fraction

import numpy as np
import pytest

from opf import canonical
from opf.bounds import h_par
from opf.evaluate import enumerate_all, reference_h0
from opf.instance import Payoffs, build_instance, profiles_from_weights, upper_ranks
from opf.pairs import PairState
from opf.registry import QueryRegistry, coverage, query_record
from opf.screening import screen


def test_10_open_query_of_the_fixed_example():
    prof = profiles_from_weights(np.array([[1, 1], [2, 0], [0, 2]]), np.array([1, -1, -1]))
    assert enumerate_all(prof).optimum.value == 0
    s = screen(prof, K=0, w2_budget=None)
    assert s.classe_inicial == "aberta" and s.L0 == 0
    assert s.limite_global == 1 and s.limite_global_exato is True


def test_24_the_four_classes():
    prof = profiles_from_weights(np.array([[1, 1], [2, 0], [0, 2]]), np.array([1, -1, -1]))
    assert screen(prof, K=-1, w2_budget=None).classe_inicial == "GO_imediato"
    # A dominated positive: flow 2 at the maximum, stopped at tau = 1 for K = 1.
    dom = profiles_from_weights(np.array([[0, 0], [1, 1]]), np.array([2, -2]))
    s = screen(dom, K=1, w2_budget=None)
    assert s.classe_inicial == "NO-GO_imediato"
    assert s.limite_global == 1 and s.limite_global_exato is False
    s = screen(prof, K=0, w2_budget=None, memory_limit_bytes=1)
    assert s.classe_inicial == "triagem_incompleta" and s.motivo_triagem_incompleta == "memoria_prevista"
    s = screen(prof, K=0, w2_budget=None, safety_cap_s=-1.0)
    assert s.classe_inicial == "triagem_incompleta" and s.motivo_triagem_incompleta == "teto_de_seguranca"


def burn(stop):
    a = np.random.default_rng(0).random((300, 300))
    while not stop.is_set():
        a = a @ a.T
        a /= np.abs(a).max()


def test_24_screening_does_not_depend_on_load():
    rng = np.random.default_rng(41)
    prob = rng.random((400, 8))
    y = (rng.random(400) < 0.3).astype(np.int64)
    prof = build_instance(prob, y, "P", 100, Payoffs(5, 1)).profiles
    K = reference_h0(prof) + 2
    first = screen(prof, K, w2_budget=300, w2_seed=3).as_dict()
    stop = threading.Event()
    threads = [threading.Thread(target=burn, args=(stop,)) for _ in range(2)]
    for t in threads:
        t.start()
    try:
        second = screen(prof, K, w2_budget=300, w2_seed=3).as_dict()
    finally:
        stop.set()
        for t in threads:
            t.join()
    for key in ("t_W2_s", "t_pares_s", "t_fluxo_global_s"):
        first.pop(key), second.pop(key)
    assert first == second


def test_24_coverage_by_cells_equals_coverage_by_weighted_queries():
    prof_a = profiles_from_weights(np.array([[1, 1], [2, 0], [0, 2]]), np.array([1, -1, -1]))
    prof_b = profiles_from_weights(np.array([[1, 1], [2, 0], [0, 2]]), np.array([2, -2, -2]))   # also open
    reg = QueryRegistry()
    cells = []
    for label, prof in (("c1", prof_a), ("c2", prof_a), ("c3", prof_b), ("c4", prof_a)):
        s = screen(prof, K=0, w2_budget=None).as_dict()
        rec = query_record({"base": "toy"}, s, canonical.instance_hash(prof), label)
        reg.add(rec)
        cells.append(rec["query_id"])
    queries = list(reg.queries.values())
    assert sorted(q["peso"] for q in queries) == [1, 3]
    runs = {q["query_id"]: [{"veredito": "NO-GO", "T_neg_s": 5.0}, {"veredito": "INCONCLUSIVO", "T_neg_s": None},
                            {"veredito": "NO-GO", "T_neg_s": 700.0}] if q["peso"] == 3 else
            [{"veredito": "NO-GO", "T_neg_s": 1.0}] * 3 for q in queries}
    by_queries = coverage(queries, runs, 600)
    open_cells = [qid for qid in cells if reg.queries[qid]["classe_inicial"] == "aberta"]
    by_cells = sum(Fraction(sum(r["veredito"] == "NO-GO" and r["T_neg_s"] is not None and r["T_neg_s"] <= 600
                                for r in runs[qid]), 3) for qid in open_cells) / len(open_cells)
    # Query a (3 cells) is solved by 1 of 3 seeds within 600 s; query b (1 cell) by all three.
    assert by_queries == by_cells == Fraction(3 * Fraction(1, 3) + 1, 4)
    assert coverage([], {}, 600) is None


def test_registry_is_written_once_and_signature_ignores_times(tmp_path):
    prof = profiles_from_weights(np.array([[1, 1], [2, 0], [0, 2]]), np.array([1, -1, -1]))
    s = screen(prof, K=0, w2_budget=None).as_dict()
    reg = QueryRegistry()
    reg.add(query_record({"base": "toy"}, s, canonical.instance_hash(prof), "c1"))
    sig = reg.signature()
    path = str(tmp_path / "queries.jsonl")
    h = reg.write(path)
    assert len(h) == 64
    with pytest.raises(FileExistsError):
        reg.write(path)
    other = QueryRegistry()
    s2 = dict(s, t_W2_s=99.0, t_pares_s=9.0, t_fluxo_global_s=9.0)
    other.add(query_record({"base": "toy"}, s2, canonical.instance_hash(prof), "c1"))
    assert other.signature() == sig
    clash = dict(s, classe_inicial="GO_imediato")
    with pytest.raises(ValueError):
        reg.add(query_record({"base": "toy"}, clash, canonical.instance_hash(prof), "c9"))


def test_20_p_and_r_share_profiles_pairs_global_bound_and_reference():
    rng = np.random.default_rng(42)
    for _ in range(100):
        n, m = int(rng.integers(10, 80)), int(rng.integers(1, 6))
        prob = rng.random((n, m))
        y = (rng.random(n) < 0.4).astype(np.int64)
        pay = Payoffs(int(rng.integers(1, 6)), int(rng.integers(1, 6)))
        P = build_instance(prob, y, "P", 100, pay)
        R = build_instance(prob, y, "R", 100, pay)
        pp, rp = P.profiles, R.profiles
        assert (pp.w == rp.w).all() and (pp.n_pos == rp.n_pos).all() and (pp.n_neg == rp.n_neg).all()
        sp, sr = PairState(pp), PairState(rp)
        assert (sp.forced() == sr.forced()).all()
        assert h_par(sp)[0] == h_par(sr)[0]
        assert reference_h0(P.P_profiles) == reference_h0(R.P_profiles)


def test_20_fixed_example_where_p_and_r_differ():
    Pm = np.array([[5, 5], [6, 0], [0, 6]])
    w = np.array([1, -1, -1])
    Rm = upper_ranks(Pm)
    assert Rm.tolist() == [[1, 1], [2, 0], [0, 2]]
    assert enumerate_all(profiles_from_weights(Pm, w)).optimum.value == 1
    assert enumerate_all(profiles_from_weights(Rm, w)).optimum.value == 0
