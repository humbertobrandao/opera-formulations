"""Plan and report of the complementary pilot `fronteira` (specification 010, Section 10.7)."""

from __future__ import annotations

import json
import math
import os
import statistics
from collections import defaultdict

TIMED = ("D-sub-BR0", "D-sub-R", "E0-G", "PORT", "P3", "CP-SAT")
NEW = ("E0-G", "D-sub-R", "PORT")
MS = (20, 22, 24, 26, 28, 30, 32)


def combined_registry(pilot_queries: list[dict], frontier_queries: list[dict]) -> list[dict]:
    """The pilot queries with m = 20 and every query of the new screening."""
    out = {q["query_id"]: q for q in pilot_queries if int(q["m"]) == 20}
    for q in frontier_queries:
        out.setdefault(q["query_id"], q)
    return [out[k] for k in sorted(out)]


def controls(queries: list[dict], truth: dict, pilot_runs: list[dict]) -> list[dict]:
    """Two NO-GO (Taiwan P/R, rho = 20, m = 20) decided in the pilot by
    D-sub-BR0 within 120 s, and up to two GO (m = 20, any base, smallest query
    ids; the pilot registry has a single open GO query with m = 20)."""
    fast = {r["query_id"] for r in pilot_runs if r.get("metodo") == "D-sub-BR0"
            and r.get("veredito") in ("GO", "NO-GO") and (r.get("T_qualquer_s") or 1e9) <= 120}
    m20 = [q for q in queries if int(q["m"]) == 20 and q["classe_inicial"] == "aberta"]
    nogo = [q for q in m20 if truth.get(q["query_id"]) == "NO-GO" and q["base"] == "taiwan" and q["query_id"] in fast
            and q["representacao"] in ("P", "R") and int(q["rho"]) == 20][:2]
    go = [q for q in m20 if truth.get(q["query_id"]) == "GO"][:2]
    return nogo + go


def jobs(queries: list[dict], ctrl: list[dict], truth: dict, budget: float, dives: int = 40):
    from . import campaign
    # Every control must be decided by E0-G and PORT (m = 20); the D-sub-R must
    # decide the NO-GO controls (the pilot D-sub did, within 120 s) and must
    # not contradict the GO controls (it finds GO only through its probes).
    first = [campaign.job(mth, q["query_id"], 0, budget,
                          extra={"verdade_esperada": truth[q["query_id"]],
                                 "deve_decidir": mth != "D-sub-R" or truth[q["query_id"]] == "NO-GO"})
             for q in ctrl for mth in NEW]
    measured, untimed = [], []
    for q in queries:
        if q["classe_inicial"] != "aberta":
            continue
        for mth in TIMED:
            measured.append(campaign.job(mth, q["query_id"], 0, budget))
        untimed.append(campaign.job("SONDA", q["query_id"], 0, budget, extra={"mergulhos": dives}))
    return first, measured, untimed


def _t(r):
    return r.get("T_neg_s") if r.get("veredito") == "NO-GO" else r.get("T_qualquer_s")


def _slope(points):
    """Least-squares slope of log2(T) against m."""
    if len({m for m, _ in points}) < 2:
        return None
    xs = [m for m, _ in points]
    ys = [math.log2(max(t, 1e-3)) for _, t in points]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else None


def report(queries: dict, runs: list[dict], truth: dict) -> str:
    out = ["# Complementary pilot `fronteira` (specification 010, Section 10.7)", ""]
    ctrl = [r for r in runs if r.get("verdade_esperada")]
    out += ["## Controls (run first)", "", "| Query | Method | Expected | Verdict | Time (s) | Failed |",
            "|---|---|---|---|---|---|"]
    for r in ctrl:
        out.append(f"| {queries[r['query_id']]['rotulos'][0]} | {r['metodo']} | {r['verdade_esperada']} | "
                   f"{r['veredito']} | {_t(r) or '-'} | {r.get('controle_falhou') or 'no'} |")
    meas = [r for r in runs if not r.get("verdade_esperada") and r.get("metodo") in TIMED]
    # truth from this campaign: complete E0-G, checked GO, verified NO-GO
    known = dict(truth)
    for r in meas:
        if r["veredito"] == "GO" and r.get("regra_GO"):
            known.setdefault(r["query_id"], "GO")
        elif r["veredito"] == "NO-GO":
            known.setdefault(r["query_id"], "NO-GO")
    conflicts = [r for r in meas if r["veredito"] in ("GO", "NO-GO") and known.get(r["query_id"]) not in (None, r["veredito"])]
    failures = [r for r in meas if r.get("falha") not in (None, "limite_de_busca")]
    out += ["", f"Measured runs: {len(meas)}. Conflicts: {len(conflicts)}. Failures other than the time limit: "
            f"{len(failures)}.", ""]
    for r in conflicts:
        out.append(f"- CONFLICT {queries[r['query_id']]['rotulos'][0]} {r['metodo']} {r['veredito']} vs {known[r['query_id']]}")
    for r in failures[:20]:
        out.append(f"- FAILURE {queries[r['query_id']]['rotulos'][0]} {r['metodo']}: {r['falha']}")
    # decisions by base, representation, m: distinct queries, outcome rule of Section 9.2
    from . import analysis as A
    meas = [r for r in meas if r.get("papel") != "controle"]
    byq = A.by_query(meas, methods=TIMED)
    known = A.truth_of(A.truth_events(meas) + [{"query_id": k, "verdade": v} for k, v in truth.items()]) \
        if not conflicts else known
    cell = defaultdict(set)
    for r in meas:
        q = queries[r["query_id"]]
        f = A.fields(q)
        cell[(f["base"], f["representacao"], f["m"])].add(r["query_id"])
    out += ["", "## Decisions within 600 s by base, representation and m", "",
            "Cell: distinct queries with a counted outcome (NO-GO with T- <= 600 s and, for the D-sub, a valid "
            "verifier; GO with T_any <= 600 s and a checked rule) / open queries, median time of those.", "",
            "| Base | Rep | m | Open | " + " | ".join(TIMED) + " |", "|---|---|---|---|" + "---|" * len(TIMED)]
    for key in sorted(cell):
        row = []
        for mth in TIMED:
            ids = [i for i in cell[key] if mth in byq.get(i, {})]
            dec = [byq[i][mth] for i in ids if A.decided(byq[i][mth])]
            med = statistics.median(_t(r) for r in dec) if dec else None
            row.append(f"{len(dec)}/{len(ids)}" + (f" ({med:.0f} s)" if med is not None else ""))
        out.append(f"| {key[0]} | {key[1]} | {key[2]} | {len(cell[key])} | " + " | ".join(row) + " |")
    out += ["", "## Frontier by group (Section 11.10)", "",
            "| Base | Rep | rho | " + " | ".join(TIMED) + " |", "|---|---|---|" + "---|" * len(TIMED)]
    fr = {mth: A.frontier(byq, {q: queries[q] for q in byq}, mth) for mth in TIMED}
    for g in sorted({g for f in fr.values() for g in f}):
        row = []
        for mth in TIMED:
            f = fr[mth].get(g)
            if f is None:
                row.append("no open queries")
            elif f["primeira_falha"] is None:
                row.append(f"complete coverage up to {f['ultimo_nivel']}")
            else:
                row.append(f"{f['fronteira']} (first failure {f['primeira_falha']})")
        out.append(f"| {g[0]} | {g[1]} | {g[2]} | " + " | ".join(row) + " |")
    out += ["", "## Growth of the decision time with m (Taiwan P/R, rho = 20)", "",
            "Fixed-effect slope of log2(T-) on m (families: base, representation, rho, cell seed), right-censored "
            "at 600 s, on the cohort of queries whose truth is NO-GO; the decided-only slope and the sensitivity "
            "with the queries of unknown truth beside it (Section 11.9).", "",
            "| Method | Cohort queries | Censored | Families | Slope | Decided only | Sensitivity |",
            "|---|---|---|---|---|---|---|"]
    tw = {q: queries[q] for q in byq if (lambda f: f["base"] == "taiwan" and f["rho"] == 20
                                         and f["representacao"] in ("P", "R"))(A.fields(queries[q]))}
    for mth in TIMED:
        s = A.slope_report(byq, tw, mth, known, reps=0)
        c, v = s["coorte"], s["sensibilidade"]
        fmt = lambda x: "-" if x is None else f"{x:.2f}"
        out.append(f"| {mth} | {c['consultas']} | {c['censuradas']} | {c['familias']} | {fmt(c['inclinacao'])} | "
                   f"{fmt(c['inclinacao_decididas'])} | {fmt(v['inclinacao'])} |")
    # probe against the real tree
    sondas = {r["query_id"]: r["sonda"] for r in runs if r.get("metodo") == "SONDA" and r.get("sonda")}
    out += ["", "## Tree-size probe against the real tree", "",
            "| Query | Config | Probe leaves | Real leaves | Ratio |", "|---|---|---|---|---|"]
    for r in meas:
        if r["metodo"] in ("D-sub-BR0", "D-sub-R") and r["veredito"] == "NO-GO" and r["query_id"] in sondas:
            key = "BR0" if r["metodo"] == "D-sub-BR0" else "D-sub-R"
            est = sondas[r["query_id"]][key]["folhas_estimadas"]
            real = (r.get("folhas_par") or 0) + (r.get("folhas_int") or 0) + (r.get("folhas_exato") or 0)
            out.append(f"| {queries[r['query_id']]['rotulos'][0]} | {key} | {est:.0f} | {real} | "
                       f"{est / real if real else float('nan'):.2f} |")
    # viability gate (010)
    viable = sorted({qid for qid, rs in byq.items() if A.fields(queries[qid])["representacao"] in ("P", "R")
                     and any(A.nogo(rs.get(k)) for k in ("D-sub-BR0", "D-sub-R")) and not A.decided(rs.get("E0-G"))})
    out += ["", "## Viability gate (specification 010, Section 10.6)", "",
            f"{'PASS' if viable else 'FAIL'}: {len(viable)} distinct P/R open quer(ies) closed by the D-sub with a "
            "verified proof within 600 s where E0-G did not decide within 600 s."]
    for qid in viable[:12]:
        out.append(f"- {queries[qid]['rotulos'][0]}")
    return "\n".join(out) + "\n"
