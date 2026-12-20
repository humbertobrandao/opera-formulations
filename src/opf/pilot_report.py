"""Analysis of the pilot confrontation (specification Sections 8.5, 9.3, 10.2,
10.3 and 10.6). Everything is computed from the frozen query registry and the
campaign records; nothing is re-run.

Outcome (Section 9.3): Y = 1[T- <= T] (for the D-sub only with a VALIDO
certificate); a query's value for a method is the mean over its seeds; the
coverage of a method in (dataset, representation) is the weighted mean of the
open queries, with the cell weights 'peso'. The reference among the candidates
follows Section 8.5; S1 keeps the better of its two configurations in the
development data (Section 8.2).
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction

DSUB = ("D-sub", "D-sub-BR0", "D-sub-sem-poda")
CANDIDATES_FIXED_ORDER = ("S0", "S1", "M-max", "P3", "P3+", "CP-SAT")
GRID = (1.0, 10.0, 60.0, 300.0, 600.0)
BUDGET = 600.0


def solved(run: dict, T: float) -> bool:
    if run.get("veredito") != "NO-GO" or run.get("T_neg_s") is None:
        return False
    if run["metodo"].startswith("D-sub") and run.get("status_verificador") != "VALIDO":
        return False
    return run["T_neg_s"] <= T


def per_query(runs: list[dict]) -> dict:
    """(method, query_id) -> list of runs (one per seed)."""
    out = defaultdict(list)
    for r in runs:
        if r.get("papel", "medida") == "medida" and r.get("query_id"):
            out[(r["metodo"], r["query_id"])].append(r)
    return out


def coverage(byq: dict, queries: dict, method: str, base: str, rep: str, T: float = BUDGET):
    """Weighted coverage as an exact fraction, or None when the cell has no open query."""
    num, den = Fraction(0), 0
    for qid, q in queries.items():
        if q["classe_inicial"] != "aberta" or q["base"] != base or q["representacao"] != rep:
            continue
        rs = byq.get((method, qid), [])
        if not rs:
            continue
        y = Fraction(sum(solved(r, T) for r in rs), len(rs))
        num += q["peso"] * y
        den += q["peso"]
    return (num / den) if den else None


def area(byq, queries, method, base, rep):
    """600 - integral of C(T) over [0, 600] = weighted mean of min(T-, 600) (Section 9.3)."""
    num, den = 0.0, 0
    for qid, q in queries.items():
        if q["classe_inicial"] != "aberta" or q["base"] != base or q["representacao"] != rep:
            continue
        rs = byq.get((method, qid), [])
        if not rs:
            continue
        v = sum(min(r["T_neg_s"], BUDGET) if solved(r, BUDGET) else BUDGET for r in rs) / len(rs)
        num += q["peso"] * v
        den += q["peso"]
    return (num / den) if den else None


def conflicts(runs: list[dict]) -> list[dict]:
    """Queries with a checked GO and a NO-GO (proved or reported) from any method."""
    go, nogo = defaultdict(list), defaultdict(list)
    for r in runs:
        if r.get("veredito") == "GO" and r.get("regra_GO"):
            go[r["query_id"]].append(r["metodo"])
        elif r.get("veredito") == "NO-GO":
            nogo[r["query_id"]].append(r["metodo"])
    return [{"query_id": q, "GO": sorted(set(go[q])), "NO-GO": sorted(set(nogo[q]))} for q in sorted(go) if q in nogo]


def report(queries_list: list[dict], runs: list[dict]) -> dict:
    queries = {q["query_id"]: q for q in queries_list}
    byq = per_query(runs)
    methods = sorted({m for m, _ in byq})
    bases = sorted({q["base"] for q in queries.values()})
    cells = [(b, r) for b in bases for r in ("B", "P", "R")]
    cov = {m: {f"{b} {r}": coverage(byq, queries, m, b, r) for b, r in cells} for m in methods}
    curves = {m: {f"{b} {r}": {str(int(T)): coverage(byq, queries, m, b, r, T) for T in GRID} for b, r in cells}
              for m in methods}
    areas = {m: {f"{b} {r}": area(byq, queries, m, b, r) for b, r in cells} for m in methods}

    def pr_mean(m, b):
        vals = [cov[m][f"{b} {r}"] for r in ("P", "R")]
        return None if any(v is None for v in vals) else (vals[0] + vals[1]) / 2

    def summary(m):
        vals = [pr_mean(m, b) for b in bases]
        vals = [v for v in vals if v is not None]
        return (sum(vals, Fraction(0)) / len(vals)) if vals else None

    def area_summary(m):
        vals = []
        for b in bases:
            a = [areas[m][f"{b} {r}"] for r in ("P", "R")]
            if all(v is not None for v in a):
                vals.append(sum(a) / 2)
        return sum(vals) / len(vals) if vals else None

    # S1 keeps the better configuration (Section 8.2), by the same summary
    s1_choice = None
    if "S1" in methods and "S1-agressivo" in methods:
        a, b_ = summary("S1"), summary("S1-agressivo")
        s1_choice = "S1-agressivo" if (b_ or 0) > (a or 0) or ((b_ or 0) == (a or 0) and
                                                              (area_summary("S1-agressivo") or 1e9) < (area_summary("S1") or 1e9)) else "S1"
    cand = []
    for c in CANDIDATES_FIXED_ORDER:
        name = s1_choice if (c == "S1" and s1_choice) else c
        if name in methods:
            cand.append(name)
    ranked = sorted(cand, key=lambda m: (-(summary(m) or 0), area_summary(m) or 1e9,
                                         CANDIDATES_FIXED_ORDER.index("S1" if m.startswith("S1") else m)))
    reference = ranked[0] if ranked else None

    # gates (Section 10.6)
    certs_bad = [r for r in runs if r["metodo"].startswith("D-sub") and r.get("veredito") == "NO-GO"
                 and r.get("status_verificador") != "VALIDO"]
    invalid = [r for r in runs if r.get("falha") in ("prova_invalida", "incumbente_rejeitado")]
    conf = conflicts(runs)
    open_pr = [q for q in queries.values() if q["classe_inicial"] == "aberta" and q["representacao"] in ("P", "R")]
    closed_by = defaultdict(set)
    for (m, qid), rs in byq.items():
        if any(solved(r, BUDGET) for r in rs):
            closed_by[qid].add(m)
    relevance = [q["query_id"] for q in open_pr if closed_by.get(q["query_id"])]
    proved = [q for q in relevance if any(m.startswith("D-sub") for m in closed_by[q])]
    viability = [q["query_id"] for q in open_pr if q["m"] >= 50 and "D-sub" in closed_by.get(q["query_id"], ())]
    adv = {}
    for c in cand:
        adv[c] = {}
        for b in bases:
            d = pr_mean("D-sub", b), pr_mean(c, b)
            adv[c][b] = None if None in d else d[0] - d[1]
    advantage = bool(cand) and all(all(v is not None and v > 0 for v in adv[c].values()) for c in cand)

    # cost per node of the D-sub (Section 10.3)
    cost = []
    for r in runs:
        if r["metodo"] == "D-sub" and r.get("nos"):
            busca = r.get("t_busca_s") or 0.0
            cost.append({"query_id": r["query_id"], "veredito": r["veredito"], "nos": r["nos"],
                         "s_por_no": busca / r["nos"], "t_preparo_s": r.get("t_preparo_s"),
                         "t_escrita_s": r.get("t_escrita_s"), "t_verificacao_s": r.get("t_verificacao_s"),
                         "folhas": [r.get("folhas_exato"), r.get("folhas_int"), r.get("folhas_par")],
                         "memoria_pico_mb": r.get("memoria_pico_mb"), "memoria_pares_mb": r.get("memoria_pares_mb"),
                         "bytes_certificado": r.get("bytes_certificado")})
    n_open = defaultdict(int)
    for q in queries.values():
        if q["classe_inicial"] == "aberta":
            n_open[f"{q['base']} {q['representacao']}"] += q["peso"]
    return {"metodos": methods, "celulas_abertas": dict(n_open), "cobertura_600": cov, "curvas": curves,
            "custo_limitado_medio": areas, "resumo_PR": {m: summary(m) for m in methods},
            "S1_configuracao_escolhida": s1_choice, "candidatas": cand, "referencia": reference,
            "ordem_candidatas": ranked, "conflitos": conf, "certificados_nao_validos": len(certs_bad),
            "falhas_de_correcao": len(invalid),
            "portoes": {"correcao": not conf and not certs_bad and not invalid,
                        "relevancia": bool(relevance), "relevancia_consultas": len(relevance),
                        "relevancia_com_prova_conferida": len(proved),
                        "viabilidade": bool(viability), "viabilidade_consultas": len(viability),
                        "vantagem": advantage, "vantagem_por_candidata": adv},
            "custo_por_no_dsub": cost}


def fmt(v) -> str:
    if v is None:
        return "n.a."
    if isinstance(v, Fraction):
        return f"{float(v):.3f}"
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def markdown(rep: dict) -> str:
    cells = sorted(next(iter(rep["cobertura_600"].values())).keys()) if rep["cobertura_600"] else []
    L = ["# Pilot confrontation report", "", "Open cells (weighted): " +
         ", ".join(f"{k}: {v}" for k, v in sorted(rep["celulas_abertas"].items())), "",
         "## Coverage at 600 s (fraction of the open collection closed as NO-GO)", "",
         "| Method | " + " | ".join(cells) + " | P/R summary |", "|---|" + "---|" * (len(cells) + 1)]
    for m in rep["metodos"]:
        L.append(f"| {m} | " + " | ".join(fmt(rep["cobertura_600"][m][c]) for c in cells) +
                 f" | {fmt(rep['resumo_PR'][m])} |")
    L += ["", "## Bounded negative cost (mean of min(T-, 600) s; lower is better)", "",
          "| Method | " + " | ".join(cells) + " |", "|---|" + "---|" * len(cells)]
    for m in rep["metodos"]:
        L.append(f"| {m} | " + " | ".join(fmt(rep["custo_limitado_medio"][m][c]) for c in cells) + " |")
    g = rep["portoes"]
    L += ["", "## Reference (Section 8.5)", "",
          f"S1 configuration kept: {rep['S1_configuracao_escolhida']}; candidates in order: "
          f"{', '.join(rep['ordem_candidatas'])}; **reference: {rep['referencia']}**", "",
          "## Gates (Section 10.6)", "",
          f"- Correctness: {'PASS' if g['correcao'] else 'FAIL'} (conflicts {len(rep['conflitos'])}, "
          f"certificates not VALIDO {rep['certificados_nao_validos']}, correctness failures {rep['falhas_de_correcao']})",
          f"- Relevance: {'PASS' if g['relevancia'] else 'FAIL'} ({g['relevancia_consultas']} open P/R queries closed "
          f"by some method; {g['relevancia_com_prova_conferida']} of them with a checked proof)",
          f"- Viability: {'PASS' if g['viabilidade'] else 'FAIL'} ({g['viabilidade_consultas']} open P/R queries "
          f"with m >= 50 closed by the D-sub with a checked proof in 600 s)",
          f"- Advantage: {'PASS' if g['vantagem'] else 'FAIL'}", "",
          "| Candidate | " + " | ".join(sorted(next(iter(g['vantagem_por_candidata'].values()), {}).keys())) +
          " |", "|---|" + "---|" * len(next(iter(g['vantagem_por_candidata'].values()), {}))]
    for c, d in g["vantagem_por_candidata"].items():
        L.append(f"| {c} | " + " | ".join(fmt(d[b]) for b in sorted(d)) + " |")
    cost = rep["custo_por_no_dsub"]
    if cost:
        spn = sorted(c["s_por_no"] for c in cost)
        L += ["", "## D-sub cost per node (Section 10.3)", "",
              f"{len(cost)} runs; seconds per node: median {spn[len(spn) // 2]:.4f}, max {spn[-1]:.4f}; "
              f"largest pair memory {max((c['memoria_pares_mb'] or 0) for c in cost):.1f} MB; "
              f"largest certificate {max((c['bytes_certificado'] or 0) for c in cost)} bytes"]
    return "\n".join(L) + "\n"
