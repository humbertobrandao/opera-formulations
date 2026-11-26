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
    # decisions by base, representation, m
    cell = defaultdict(lambda: defaultdict(list))
    nopen = defaultdict(set)
    for r in meas:
        q = queries[r["query_id"]]
        key = (q["base"], q["representacao"], int(q["m"]))
        nopen[key].add(r["query_id"])
        cell[key][r["metodo"]].append(r)
    out += ["", "## Decisions within 600 s by base, representation and m", "",
            "Cell: decided / open, median time of the decided runs.", "",
            "| Base | Rep | m | Open | " + " | ".join(TIMED) + " |", "|---|---|---|---|" + "---|" * len(TIMED)]
    for key in sorted(cell):
        row = []
        for mth in TIMED:
            rs = cell[key].get(mth, [])
            dec = [r for r in rs if r["veredito"] in ("GO", "NO-GO")]
            med = statistics.median(_t(r) for r in dec) if dec else None
            row.append(f"{len(dec)}/{len(rs)}" + (f" ({med:.0f} s)" if med is not None else ""))
        out.append(f"| {key[0]} | {key[1]} | {key[2]} | {len(nopen[key])} | " + " | ".join(row) + " |")
    # frontier: largest m with every open query decided
    out += ["", "## Frontier: largest m with every open query decided", "",
            "| Base | Rep | " + " | ".join(TIMED) + " |", "|---|---|" + "---|" * len(TIMED)]
    for br in sorted({(k[0], k[1]) for k in cell}):
        row = []
        for mth in TIMED:
            best = None
            for m in MS:
                rs = cell.get((br[0], br[1], m), {}).get(mth, [])
                if rs and all(r["veredito"] in ("GO", "NO-GO") for r in rs):
                    best = m
                elif rs:
                    break
            row.append("-" if best is None else str(best))
        out.append(f"| {br[0]} | {br[1]} | " + " | ".join(row) + " |")
    # slope on Taiwan P/R rho = 20
    out += ["", "## Growth of the decision time with m (Taiwan P/R, rho = 20)", "",
            "Least-squares slope of log2(T) against m over the decided runs (bits per column).", "",
            "| Method | Decided runs | m values | Slope |", "|---|---|---|---|"]
    for mth in TIMED:
        pts = []
        for r in meas:
            q = queries[r["query_id"]]
            if (r["metodo"] == mth and q["base"] == "taiwan" and q["representacao"] in ("P", "R") and int(q["rho"]) == 20
                    and r["veredito"] in ("GO", "NO-GO") and _t(r)):
                pts.append((int(q["m"]), _t(r)))
        sl = _slope(pts)
        out.append(f"| {mth} | {len(pts)} | {sorted({m for m, _ in pts})} | {'-' if sl is None else f'{sl:.2f}'} |")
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
    e0 = {r["query_id"]: r for r in meas if r["metodo"] == "E0-G"}
    viable = [r for r in meas if r["metodo"] in ("D-sub-BR0", "D-sub-R") and r["veredito"] == "NO-GO"
              and queries[r["query_id"]]["representacao"] in ("P", "R")
              and r["query_id"] in e0 and e0[r["query_id"]]["veredito"] not in ("GO", "NO-GO")]
    out += ["", "## Viability gate (specification 010, Section 10.6)", "",
            f"{'PASS' if viable else 'FAIL'}: {len(viable)} P/R open quer(ies) closed by the D-sub with a verified proof "
            "where E0-G did not finish in 600 s."]
    for r in viable[:12]:
        out.append(f"- {queries[r['query_id']]['rotulos'][0]} ({r['metodo']}, {_t(r):.0f} s)")
    return "\n".join(out) + "\n"
