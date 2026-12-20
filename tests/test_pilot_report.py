"""Pilot report: weighted coverage, seeds, proofs, reference rule, conflicts, gates."""

from fractions import Fraction as Fr

from opf import pilot_report as pr


def q(qid, base, rep, peso=1, m=50, cls="aberta"):
    return {"query_id": qid, "base": base, "representacao": rep, "peso": peso, "m": m, "classe_inicial": cls}


def run(method, qid, seed, verdict, T=None, valid=True, rule=False):
    r = {"metodo": method, "query_id": qid, "semente": seed, "veredito": verdict, "T_neg_s": T, "papel": "medida",
         "falha": None, "nos": 10, "t_busca_s": 1.0}
    if method.startswith("D-sub") and verdict == "NO-GO":
        r["status_verificador"] = "VALIDO" if valid else "INVALIDO"
    if verdict == "GO" and rule:
        r["regra_GO"] = {"x": [1], "t": 1, "V": 5}
    return r


def setup():
    queries = [q("a", "german", "P", peso=2), q("b", "german", "P"), q("c", "german", "R"),
               q("d", "taiwan", "P"), q("e", "taiwan", "R"), q("z", "taiwan", "R", cls="GO_imediato")]
    runs = []
    for qid in "abcde":
        runs.append(run("D-sub", qid, 0, "NO-GO", 5.0))
    runs += [run("S1", "a", s, "NO-GO" if s < 2 else "INCONCLUSIVO", 100.0 if s < 2 else None) for s in range(3)]
    for qid in "bcde":
        runs += [run("S1", qid, s, "INCONCLUSIVO") for s in range(3)]
    for qid in "abcde":
        runs += [run("S1-agressivo", qid, s, "INCONCLUSIVO") for s in range(3)]
        runs += [run("CP-SAT", qid, s, "NO-GO", 700.0) for s in range(3)]    # beyond the budget
    return queries, runs


def test_weighted_coverage_and_seed_mean():
    queries, runs = setup()
    byq = pr.per_query(runs)
    qs = {x["query_id"]: x for x in queries}
    # german P: a (weight 2) has 2/3 for S1, b has 0 -> (2 * 2/3) / 3 = 4/9
    assert pr.coverage(byq, qs, "S1", "german", "P") == Fr(4, 9)
    assert pr.coverage(byq, qs, "D-sub", "german", "P") == 1
    assert pr.coverage(byq, qs, "CP-SAT", "german", "P") == 0              # NO-GO after 600 s does not count
    assert pr.coverage(byq, qs, "S1", "german", "B") is None               # empty cell: not applicable


def test_dsub_needs_a_valid_certificate():
    assert not pr.solved(run("D-sub", "a", 0, "NO-GO", 1.0, valid=False), 600)
    assert pr.solved(run("S0", "a", 0, "NO-GO", 1.0), 600)


def test_reference_s1_choice_gates_and_conflicts():
    queries, runs = setup()
    rep = pr.report(queries, runs)
    assert rep["S1_configuracao_escolhida"] == "S1" and rep["referencia"] == "S1"
    g = rep["portoes"]
    assert g["correcao"] and g["relevancia"] and g["viabilidade"] and g["vantagem"]
    runs.append(run("M-max", "a", 0, "GO", rule=True))
    rep = pr.report(queries, runs)
    assert rep["conflitos"] == [{"query_id": "a", "GO": ["M-max"], "NO-GO": ["CP-SAT", "D-sub", "S1"]}]
    assert not rep["portoes"]["correcao"]
    assert "Pilot confrontation report" in pr.markdown(rep)
