"""Report of the final evaluation (specification 011, Sections 9.2 to 9.5,
11.9 and 11.10). Every count is by distinct query_id and every outcome follows
analysis.nogo / analysis.go; the output records the SHA-256 of the query
registry and of the truth events it used, and the cut-off date."""

from __future__ import annotations

import datetime
import hashlib
import os
import statistics
from collections import Counter, defaultdict

from . import analysis as A
from .final_plan import E0G_MAX_M, EVALUATION, MAIN, PHASE_A

DESCRIPTIVE = ("E0-G", "PORT", "P3+", "M-max")


def _f(x, nd=3):
    if x is None:
        return "-"
    return f"{float(x):.{nd}f}"


def _pct(x):
    return "-" if x is None else f"{100 * float(x):.1f}%"


def report(queries_path: str, runs: list[dict], out_dir: str, cutoff: str | None = None,
           bases=EVALUATION, reps: int = 300, truth_runs: list[dict] | None = None) -> str:
    """truth_runs: records of the truth pass (and of reruns), used only for
    the truth events, never for coverage, frontier or comparisons."""
    raw = open(queries_path, "rb").read()
    import json
    Q = {q["query_id"]: q for q in map(json.loads, raw.decode().splitlines()) if q}
    os.makedirs(out_dir, exist_ok=True)
    timed = [r for r in runs if r.get("metodo") != "SONDA"]
    ctrl = [r for r in timed if r.get("papel") == "controle" or r.get("verdade_esperada")]
    main = [r for r in timed if r not in ctrl]
    events = A.truth_events(main + [r for r in (truth_runs or []) if not r.get("verdade_esperada")])
    h_truth = A.write_jsonl(os.path.join(out_dir, "truth_events.jsonl"), events)
    h_q = hashlib.sha256(raw).hexdigest()
    cutoff = cutoff or datetime.date.today().isoformat()
    out = ["# Final evaluation (specification 011)", "",
           f"- queries.jsonl SHA-256: `{h_q}`", f"- truth_events.jsonl SHA-256: `{h_truth}` ({len(events)} events)",
           f"- cut-off date: {cutoff}", ""]
    # conflicts, controls, failures
    try:
        truth = A.truth_of(events)
        conflicts = []
    except RuntimeError as e:
        truth, conflicts = {}, [str(e)]
    out += ["## Controls", "", "| Query | Method | Expected | Verdict | Counted outcome |", "|---|---|---|---|---|"]
    for r in ctrl:
        lab = Q[r["query_id"]]["rotulos"][0] if r["query_id"] in Q else r["query_id"]
        oc = "NO-GO" if A.nogo(r) else ("GO" if A.go(r) else "none")
        out.append(f"| {lab} | {r['metodo']} | {r.get('verdade_esperada')} | {r.get('veredito')} | {oc} |")
    fails = Counter((r["metodo"], r.get("falha")) for r in main if r.get("falha") not in (None, "limite_de_busca"))
    out += ["", f"Conflicts GO against NO-GO: {len(conflicts)}. " + " ".join(conflicts), "",
            "Failures other than the time limit: " + (", ".join(f"{m} {f}: {n}" for (m, f), n in sorted(fails.items()))
                                                      or "none"), ""]
    byq = A.by_query(main, blocks=("principal", None))
    reps_runs = [r for r in main if r.get("bloco") == "repeticao"]
    opened = {k: q for k, q in Q.items() if q["classe_inicial"] == "aberta" and q["base"] in bases}
    # 9.3 coverage by base and representation
    out += ["## NO-GO coverage by dataset and representation (Section 9.3)", "",
            "Weighted by the cells of each query in the stratum; a GO query counts zero for every method.", "",
            "| Dataset | Rep | Open | " + " | ".join(MAIN) + " |", "|---|---|---|" + "---|" * len(MAIN)]
    for b in bases:
        for rep in ("B", "P", "R"):
            pred = (lambda c, b=b, rep=rep: c["base"] == b and c["representacao"] == rep)
            n = sum(1 for q in opened.values() if A.weight(q, pred))
            if not n:
                continue
            row = [_pct(A.coverage(byq, opened, mth, pred)).replace("-", "not programmed") for mth in MAIN]
            out.append(f"| {b} | {rep} | {n} | " + " | ".join(row) + " |")
    out += ["", "## Decisions by m (distinct queries, all datasets)", "",
            "| m | Open | " + " | ".join(f"{m} NO-GO / GO" for m in MAIN) + " |", "|---|---|" + "---|" * len(MAIN)]
    for m in sorted({int(q["m"]) for q in opened.values()}):
        ids = [k for k, q in opened.items() if int(q["m"]) == m]
        row = []
        for mth in MAIN:
            rs = [byq.get(i, {}).get(mth) for i in ids]
            if not any(rs):
                row.append("not programmed")
                continue
            row.append(f"{sum(A.nogo(r) for r in rs)} / {sum(A.go(r) for r in rs)}")
        out.append(f"| {m} | {len(ids)} | " + " | ".join(row) + " |")
    # 9.4 confirmatory test
    from .stats import sign_rank_test
    out += ["", "## Confirmatory test: D-sub-R against P3, per dataset (Section 9.4)", "",
            "Effect = 1/2 sum over P and R of (C_D-sub-R - C_P3), NO-GO coverage within 600 s.", "",
            "| Dataset | C D-sub-R P | C P3 P | C D-sub-R R | C P3 R | Effect | Status |", "|---|---|---|---|---|---|---|"]
    effects = []
    for b in bases:
        eff, t = A.delta(byq, opened, b, *PHASE_A)
        effects.append(eff)
        st = "eligible" if eff is not None else "ineligible: no open query in " + \
            ", ".join(r for r in ("P", "R") if t[r][0] is None)
        out.append(f"| {b} | {_pct(t['P'][0])} | {_pct(t['P'][1])} | {_pct(t['R'][0])} | {_pct(t['R'][1])} | "
                   f"{_f(eff)} | {st} |")
    test = sign_rank_test(effects)
    def show(v):
        if isinstance(v, bool) or isinstance(v, int) or isinstance(v, str) or v is None:
            return str(v)
        return _f(v)
    out += ["", "Signed-rank test: " + ", ".join(f"{k} = {show(v)}" for k, v in test.items() if k != "postos"), ""]
    # 9.4 descriptive table, same visibility
    out += ["## Descriptive comparisons, same visibility (Section 9.4)", "",
            "Each contrast has its own denominator: the open P and R queries on which both methods were programmed "
            "(E0-G: m <= 32).", "",
            "| Dataset | Contrast | Effect | NO-GO common | only first | only second | union |",
            "|---|---|---|---|---|---|---|"]
    small = lambda c: c["m"] <= E0G_MAX_M
    pairs = [("D-sub-R", "E0-G", small), ("PORT", "E0-G", small), ("D-sub-R", "P3+", None), ("D-sub-R", "M-max", None)]
    for b in bases:
        for a, o, pred in pairs:
            eff, _ = A.delta(byq, opened, b, a, o, pred)
            def pr(c, b=b, pred=pred):
                return c["base"] == b and c["representacao"] in ("P", "R") and (pred is None or pred(c))
            ov = A.overlap(byq, opened, a, o, pr)
            if not ov["consultas"]:
                out.append(f"| {b} | {a} vs {o} | not programmed | - | - | - | - |")
                continue
            out.append(f"| {b} | {a} vs {o} | {_f(eff)} | {ov['comuns']} | {ov[f'so_{a}']} | {ov[f'so_{o}']} | "
                       f"{ov['uniao']} |")
    # 9.5 repetitions
    out += ["", "## Repetitions (Section 9.5)", "", "| Method | Repeated | Same counted outcome | Median time ratio | "
            "PORT engine changed |", "|---|---|---|---|---|"]
    for mth in MAIN:
        rr = [r for r in reps_runs if r["metodo"] == mth]
        if not rr:
            continue
        same = ratios = 0
        rat, eng = [], 0
        for r in rr:
            o = byq.get(r["query_id"], {}).get(mth)
            if not o:
                continue
            oc = lambda x: "NO-GO" if A.nogo(x) else ("GO" if A.go(x) else "none")
            same += oc(o) == oc(r)
            if A.decided(o) and A.decided(r):
                to, tr = o.get("T_neg_s") or o.get("T_qualquer_s"), r.get("T_neg_s") or r.get("T_qualquer_s")
                if to and tr:
                    rat.append(tr / to)
            eng += mth == "PORT" and o.get("motor") != r.get("motor")
        out.append(f"| {mth} | {len(rr)} | {same} | {_f(statistics.median(rat) if rat else None, 2)} | "
                   f"{eng if mth == 'PORT' else '-'} |")
    # 11.9 composition
    out += ["", "## Composition of the open queries by guarantee (Section 11.9)", ""]
    comp = Counter()
    for k in opened:
        evs = [e for e in events if e["query_id"] == k]
        if any(e["verdade"] == "GO" for e in evs):
            comp["GO with a checked rule"] += 1
        elif any(e["garantia"] == "prova_conferida" for e in evs):
            comp["NO-GO with a verified proof"] += 1
        elif any(e["garantia"] == "enumeracao_completa" for e in evs):
            comp["NO-GO only by complete enumeration"] += 1
        elif any(r.get("veredito") == "NO-GO" for r in byq.get(k, {}).values()):
            comp["NO-GO only reported by a solver"] += 1
        else:
            comp["unknown"] += 1
    out += [f"- {k}: {v}" for k, v in sorted(comp.items())]
    seven = A.composition(Q, events, byq, bases)
    out += ["", "### Composition of every query of the evaluation datasets (Section 11.9, PO-D44)", "",
            "Each query counts once, by its strongest guarantee; cells weight a query by its planned cells. "
            "An immediate NO-GO without an archived certificate is the limit of the global flow of the screening.", "",
            "| Line | Distinct queries | Cells |", "|---|---|---|"]
    for line in seven["linhas"]:
        out.append(f"| {line} | {seven['consultas'].get(line, 0)} | {seven['celulas'].get(line, 0)} |")
    for unit in ("consultas", "celulas"):
        fr = seven[f"fracao_NOGO_{unit}"]
        if fr:
            out.append(f"\nNO-GO share ({unit}): {100 * fr[0]:.1f}% to {100 * fr[1]:.1f}%")
    # 11.9 inconclusives: distance to the target from both sides
    inc_rows = []
    for k, q in opened.items():
        rs = byq.get(k, {})
        if any(A.decided(r) for r in rs.values()) or k in truth:
            continue
        L = int(q.get("L0") or 0)
        for r in rs.values():
            for v in ((r.get("regra_GO") or {}).get("V"), r.get("incumbente")):
                if v is not None and int(v) > L:
                    L = int(v)
        U, src = q.get("limite_global"), "H_mon (screening)"
        mm = rs.get("M-max")
        if mm and mm.get("limite_final") is not None and U is not None and float(mm["limite_final"]) < U:
            U, src = float(mm["limite_final"]), "M-max final bound (reported)"
        inc_rows.append({"query_id": k, "m": int(q["m"]), "base": q["base"], "representacao": q["representacao"],
                         "K": int(q["K"]), "L": L, "dist_L": int(q["K"]) + 1 - L,
                         "U": U, "dist_U": None if U is None else U - int(q["K"]), "origem_U": src,
                         "n": q.get("N_mais", 0) + q.get("N_menos", 0), "N_mais": q.get("N_mais"),
                         "N_menos": q.get("N_menos")})
    A.write_jsonl(os.path.join(out_dir, "inconclusivas.jsonl"), inc_rows)
    out += ["", "### Open queries without any decision (Section 11.9)", "",
            "Distance below the target, K + 1 - L (best known rule of any run or of the screening), and above it, "
            "U - K (best valid global bound); one line per query in `inconclusivas.jsonl`.", "",
            "| m | Queries | Median K + 1 - L | Median U - K | Median N+ x N- |", "|---|---|---|---|---|"]
    for mv in sorted({r["m"] for r in inc_rows}):
        rr = [r for r in inc_rows if r["m"] == mv]
        med = lambda xs: "-" if not xs else f"{statistics.median(xs):.0f}"
        out.append(f"| {mv} | {len(rr)} | {med([r['dist_L'] for r in rr])} | "
                   f"{med([r['dist_U'] for r in rr if r['dist_U'] is not None])} | "
                   f"{med([(r['N_mais'] or 0) * (r['N_menos'] or 0) for r in rr])} |")
    # 11.10 slope
    pr_q = {k: q for k, q in opened.items() if q["representacao"] in ("P", "R")}
    out += ["", "## Proof time against m (Section 11.10)", "",
            "Fixed-effect slope of log2 T- on m, right-censored at 600 s; cohort: open P and R queries whose truth is "
            "NO-GO at the cut-off; interval from paired blocks (dataset, rho, cell seed), only with six blocks or more.",
            "", "| Method | m range | Families | Queries | Censored | Slope | Decided only | Sensitivity | Interval | "
                "Blocks | Unknown truth / open |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for mth, lim in (("D-sub-R", None), ("P3", None), ("PORT", None), ("P3+", None), ("M-max", None),
                     ("D-sub-R", E0G_MAX_M), ("E0-G", E0G_MAX_M)):
        pred = (lambda q, lim=lim: lim is None or int(q["m"]) <= lim)
        s = A.slope_report(byq, pr_q, mth, truth, pred=pred, reps=reps)
        c, v, bt = s["coorte"], s["sensibilidade"], s["bootstrap"]
        iv = "-" if (bt["intervalo"] is None or s["so_descritiva"]) else f"[{bt['intervalo'][0]:.2f}, {bt['intervalo'][1]:.2f}]"
        tag = " (descriptive only)" if s["so_descritiva"] else ""
        out.append(f"| {mth} | {'all' if lim is None else f'<= {lim}'} | {c['familias']} | {c['consultas']} | "
                   f"{c['censuradas']} | {_f(c['inclinacao'], 2)}{tag} | {_f(c['inclinacao_decididas'], 2)} | "
                   f"{_f(v['inclinacao'], 2)} | {iv} | {bt['blocos']} | {s['consultas_sem_verdade']} / "
                   f"{s['consultas_abertas']} |")
    cs = A.common_support_slope(byq, pr_q, truth, "D-sub-R", "E0-G", pred=lambda q: int(q["m"]) <= E0G_MAX_M,
                                reps=reps)
    e = cs["estimativas"]
    iv = lambda x: "-" if x is None else f"[{x[0]:.2f}, {x[1]:.2f}]"
    out += ["", f"Common support, m <= {E0G_MAX_M} (families where both D-sub-R and E0-G close queries at two or more "
                f"values of m): {cs['familias']} families, {cs['blocos']} blocks; D-sub-R "
                f"{_f(e['D-sub-R']['inclinacao'], 3)} {iv(cs['intervalos']['D-sub-R'])}, E0-G "
                f"{_f(e['E0-G']['inclinacao'], 3)} {iv(cs['intervalos']['E0-G'])}; ratio D-sub-R / E0-G "
                f"{_f(cs['razao'], 3)} {iv(cs['intervalo_razao'])}"
                + (f" ({cs['reamostras']} replicates)" if cs.get("reamostras") else "") + "."]
    # 11.10 frontier
    out += ["", "## Frontier of 600 s by group (Section 11.10)", "",
            "| Dataset | Rep | rho | " + " | ".join(MAIN) + " |", "|---|---|---|" + "---|" * len(MAIN)]
    fr = {mth: A.frontier(byq, opened, mth, E0G_MAX_M if mth == "E0-G" else None) for mth in MAIN}
    groups = {(q["base"], q["representacao"], int(q["rho"])) for q in Q.values() if q["base"] in bases}
    open_groups = {(q["base"], q["representacao"], int(q["rho"])) for q in opened.values()}
    for g in sorted(groups):
        row = []
        for mth in MAIN:
            f = fr[mth].get(g)
            if f is None:
                row.append("not programmed" if g in open_groups else "no open queries")
            elif f["primeira_falha"] is None:
                row.append(f"complete coverage up to {f['ultimo_nivel']}")
            else:
                row.append(f"{f['fronteira']} (first failure {f['primeira_falha']})")
        out.append(f"| {g[0]} | {g[1]} | {g[2]} | " + " | ".join(row) + " |")
    # 11.12 GO by representation, paired by cell (PO-D49; descriptive)
    out += ["", "## GO by representation, paired by grid cell (Section 11.12; descriptive)", "",
            "Unit: grid cell (dataset, cell seed, m, rho) present in B, P and R with the same K. Truth reading: "
            "verdict established at the cut-off by any source (screening, checked GO rule, verified proof, complete "
            "enumeration). Operational reading: counted outcome within 600 s of any programmed method, plus the "
            "immediate classes of the screening. Not part of the confirmatory test; it says nothing about "
            "generalization outside the audit sample, and choosing the representation after seeing which one "
            "gives GO is a different decision rule from fixing one in advance.", ""]
    for reading, op in (("truth", False), ("operational, 600 s", True)):
        g = A.go_by_representation(Q, truth, byq, operational=op, bases=bases)
        out += [f"### Reading: {reading}", "",
                f"Cells: {g['celulas']} (K different across representations: {g['celulas_K_diferente']}; "
                f"cells without the three representations: {g['celulas_incompletas']}).", "",
                "| Representation | GO | NO-GO | Unknown | GO share (bounds) |", "|---|---|---|---|---|"]
        for rep in "BPR":
            r = g["por_representacao"][rep]
            iv = r["fracao_GO_intervalo"]
            out.append(f"| {rep} | {r['GO']} | {r['NO-GO']} | {r['desconhecida']} | "
                       + ("-" if iv is None else f"{100 * iv[0]:.1f}% to {100 * iv[1]:.1f}%") + " |")
        out += ["", "| Pair | only first | only second | both | neither | some unknown |", "|---|---|---|---|---|---|"]
        for pair, c in g["pares"].items():
            a, b = pair.split("x")
            out.append(f"| {a} x {b} | {c.get('so_' + a, 0)} | {c.get('so_' + b, 0)} | {c.get('ambos', 0)} | "
                       f"{c.get('nenhum', 0)} | {c.get('alguma_desconhecida', 0)} |")
        u = g["uniao"]
        out += ["", f"GO in at least one representation: {u.get('GO_em_alguma', 0)}; GO in P or R but not in B: "
                    f"{u.get('GO_so_fora_de_B', 0)}; NO-GO in all three: {u.get('todas_NO-GO', 0)}.", ""]
        if not op:
            out += ["| Dataset | Cells | GO share B | GO share P | GO share R |", "|---|---|---|---|---|"]
            for b in bases:
                gb = A.go_by_representation(Q, truth, byq, operational=False, bases=(b,))
                if not gb["celulas"]:
                    continue
                sh = [gb["por_representacao"][r]["fracao_GO_intervalo"] for r in "BPR"]
                out.append(f"| {b} | {gb['celulas']} | " + " | ".join(f"{100 * x[0]:.0f}-{100 * x[1]:.0f}%" for x in sh) + " |")
            out += [""]
    # 8.4 solver diagnostics
    out += ["", "## Solver diagnostics (Section 8.4)", "",
            "| Method | Runs | Stop reasons | Median presolve (s) | Median root (s) | Median nodes |", "|---|---|---|---|---|---|"]
    for mth in ("P3", "P3+", "M-max"):
        ds = [r.get("diagnostico") for r in main if r["metodo"] == mth and r.get("diagnostico")]
        if not ds:
            continue
        med = lambda k: statistics.median([d[k] for d in ds if isinstance(d.get(k), (int, float))] or [float("nan")])
        stops = Counter(d.get("motivo_parada") for d in ds)
        out.append(f"| {mth} | {len(ds)} | {dict(stops)} | {_f(med('t_presolve_s'), 2)} | {_f(med('t_raiz_s'), 2)} | "
                   f"{_f(med('nos'), 0)} |")
    return "\n".join(out) + "\n"
