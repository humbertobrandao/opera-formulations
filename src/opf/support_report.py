"""Report of the support blocks of the final evaluation (specification 011,
Sections 11.2 to 11.9 and 11.11): ablations, root certificates, mechanism
sample, synthetic scale, heterogeneous pool, sensitivity, supplement and the
development block. Campaign labels are kept; the equivalence with the names of
the paper (NAMES.md) is printed at the top. Every count is by distinct query and
every outcome follows analysis.nogo / analysis.go."""

from __future__ import annotations

import os
import statistics
from collections import Counter, defaultdict

from . import analysis as A
from .final_plan import ABLATION_MS, EVALUATION, MAIN

ABLATIONS = ("D-sub-R-sem-poda", "D-sub-R-fluxo-zero", "D-sub-BR0", "D-sub-R-BR1")


def _names_table(root: str = ".") -> list[str]:
    path = os.path.join(root, "NAMES.md")
    if not os.path.exists(path):
        return []
    text = open(path, encoding="utf-8").read()
    i = text.find("## Methods of the final evaluation")
    j = text.find("## Labels of the pilots")
    return [text[i:j].strip(), ""] if i >= 0 else []


def _med(xs, nd=2):
    xs = [x for x in xs if x is not None]
    return "-" if not xs else f"{statistics.median(xs):.{nd}f}"


def _progress(camp) -> str:
    p = camp.progress()
    return ", ".join(f"{k} {v['feitos']}/{v['total']}" for k, v in p.items())


def ablations(abl_runs, main_byq, queries) -> list[str]:
    byq = A.by_query([r for r in abl_runs if r.get("papel") != "controle"], blocks=("ablacoes", None))
    ctrl = [r for r in abl_runs if r.get("papel") == "controle"]
    out = ["## Ablations (Section 11.2)", "",
           "Open P and R queries of the evaluation datasets with m in {20, 26, 32}; D-sub-R is the run of the main "
           "block on the same queries. NO-GO within 600 s with a VALIDO proof.", "",
           "| Configuration | " + " | ".join(f"m = {m}" for m in ABLATION_MS) + " | Total | GO | Lost vs D-sub-R | "
           "Gained vs D-sub-R | Median nodes (both NO-GO) | Median T- ratio (both NO-GO) |",
           "|---|" + "---|" * (len(ABLATION_MS) + 6)]
    sel = {k: q for k, q in queries.items() if q["classe_inicial"] == "aberta" and q["base"] in EVALUATION
           and q["representacao"] in ("P", "R") and int(q["m"]) in ABLATION_MS}
    den = {m: sum(1 for q in sel.values() if int(q["m"]) == m) for m in ABLATION_MS}
    ref = {k: main_byq.get(k, {}).get("D-sub-R") for k in sel}
    rows = [("D-sub-R (main block)", ref)] + [(a, {k: byq.get(k, {}).get(a) for k in sel}) for a in ABLATIONS]
    for name, rs in rows:
        cells = [f"{sum(A.nogo(rs[k]) for k in sel if int(sel[k]['m']) == m)}/{den[m]}" for m in ABLATION_MS]
        tot = sum(A.nogo(rs[k]) for k in sel)
        go = sum(A.go(rs[k]) for k in sel)
        missing = sum(rs[k] is None for k in sel)
        if name.startswith("D-sub-R (main"):
            lost = gained = nodes = ratio = "-"
        else:
            lost = sum(A.nogo(ref[k]) and not A.nogo(rs[k]) for k in sel)
            gained = sum(A.nogo(rs[k]) and not A.nogo(ref[k]) for k in sel)
            both = [k for k in sel if A.nogo(rs[k]) and A.nogo(ref[k])]
            nodes = _med([rs[k].get("nos") for k in both], 0)
            ratio = _med([rs[k]["T_neg_s"] / ref[k]["T_neg_s"] for k in both if ref[k]["T_neg_s"]])
        out.append(f"| {name} | " + " | ".join(cells) + f" | {tot}/{len(sel)} | {go} | {lost} | {gained} | {nodes} | "
                   f"{ratio} |" + (f" (missing {missing})" if missing else ""))
    checks = []
    for r in abl_runs:
        if r.get("metodo") == "D-sub-R-sem-poda" and (r.get("folhas_par") or r.get("aumentos_preservados")):
            checks.append(f"{r['query_id']}: sem-poda with pair leaves or regional augments")
        if r.get("metodo") == "D-sub-R-fluxo-zero" and r.get("fluxos_herdados"):
            checks.append(f"{r['query_id']}: fluxo-zero with inherited flows")
        if r.get("veredito") == "NO-GO" and r.get("status_verificador") not in (None, "VALIDO"):
            checks.append(f"{r['query_id']} {r['metodo']}: proof {r.get('status_verificador')}")
    conflicts = [k for k in sel if any(A.nogo(byq.get(k, {}).get(a)) for a in ABLATIONS) and
                 any(A.go(byq.get(k, {}).get(a)) for a in ABLATIONS)]
    out += ["", f"Controls: " + "; ".join(f"{r['metodo']} {r.get('veredito')} (expected {r.get('verdade_esperada')})"
                                         for r in ctrl),
            f"Test 16 on the records: {'no violation' if not checks else '; '.join(checks)}. "
            f"Conflicts GO against NO-GO: {len(conflicts)}.", ""]
    return out


def root_certificates(runs, queries) -> list[str]:
    imm = {k for k, q in queries.items() if q["classe_inicial"] == "NO-GO_imediato" and q["base"] in EVALUATION}
    rs = [r for r in runs if r.get("metodo") == "CERT-RAIZ"]
    st = Counter((r.get("veredito"), r.get("status_verificador"), r.get("falha")) for r in rs)
    ok = {r["query_id"] for r in rs if A.nogo(r, limit=float("inf"))}
    t = [r.get("T_neg_s") for r in rs if r.get("T_neg_s") is not None]
    return ["## Root certificates of the immediate NO-GO (Section 11.9)", "",
            f"Planned: {len(imm)} queries; records: {len(rs)}; VALIDO: {len(ok & imm)}; outcomes {dict(st)}.",
            f"Time to the checked proof: median {_med(t)} s, maximum {max(t) if t else '-'} s; "
            f"leaves per certificate: {dict(Counter(r.get('folhas_par') for r in rs))} pair leaves.", ""]


def mechanism(runs) -> list[str]:
    from .mechanism import REGION_LIMIT, concluded, lp_finished, region_seconds
    allr = [r for r in runs if r.get("metodo") == "MECANISMO" and r.get("medidas")]
    rs = [r for r in allr if concluded(r["medidas"])]
    cut = [r for r in allr if not concluded(r["medidas"])]
    steps = Counter((r["medidas"].get("etapa_interrompida") or "tempo_total") for r in cut)
    by_base = Counter(r.get("base") or "?" for r in cut)
    out = ["## Mechanism sample (Section 11.3)", "",
           f"Regions with a record: {len(allr)}; concluded within {REGION_LIMIT:.0f} s: {len(rs)}; not concluded: "
           f"{len(cut)} (step: {dict(steps) or 'none'}; dataset: {dict(by_base) or 'none'}). The same rule applies "
           f"to the regions measured before the limit (PO-D64): total time above {REGION_LIMIT:.0f} s means not "
           f"concluded. Median region time among the concluded: {_med([region_seconds(r['medidas']) for r in rs], 1)} s. "
           "Everything below uses the concluded regions only.", "",
           f"Concluded regions: {len(rs)}. Closed: bound <= K. The flow stops at the target for 'closed'; its "
           "value is attributed only when taken to the maximum. LP: cutting planes with Gurobi, 600 s; the "
           "comparison of values is conditioned on the LP ending within its 600 s.", "",
           "| Rep | Bound | Regions | Closed | Median time (s) |", "|---|---|---|---|---|"]
    q_rep = lambda r: r.get("representacao")
    for rep in ("P", "R"):
        sub = [r for r in rs if q_rep(r) == rep]
        if not sub:
            continue
        rows = (("H_int", lambda m: m["fechou_int"], lambda m: m["t_H_int_s"]),
                ("H_par restricted", lambda m: m["rede_restrita"]["fechou"],
                 lambda m: m["rede_restrita"]["t_rede_s"] + m["rede_restrita"]["t_fluxo_alvo_s"]),
                ("H_par complete", lambda m: m["rede_completa"]["fechou"],
                 lambda m: m["rede_completa"]["t_rede_s"] + m["rede_completa"]["t_fluxo_alvo_s"]),
                ("H_LP3", lambda m: (m.get("LP") or {}).get("fechou"), lambda m: (m.get("LP") or {}).get("t_total_s")))
        for name, closed, tm in rows:
            ms = [r["medidas"] for r in sub]
            out.append(f"| {rep} | {name} | {len(ms)} | {sum(bool(closed(m)) for m in ms)} | {_med([tm(m) for m in ms], 3)} |")
    ms = [r["medidas"] for r in rs]
    lp_end = [m for m in ms if lp_finished(m)]
    both = sum(m["rede_completa"]["fechou"] and m["LP"]["fechou"] for m in lp_end)
    only_lp = sum((not m["rede_completa"]["fechou"]) and m["LP"]["fechou"] for m in lp_end)
    only_par = sum(m["rede_completa"]["fechou"] and not m["LP"]["fechou"] for m in lp_end)
    gap = [m["rede_completa"]["H"] - m["LP"]["valor"] for m in lp_end if m["LP"]["valor"] is not None]
    t_lp = [m["LP"]["t_total_s"] for m in lp_end]
    t_par = [m["rede_completa"]["t_rede_s"] + m["rede_completa"]["t_fluxo_max_s"] for m in lp_end]
    ratios = [a / b for a, b in zip(t_lp, t_par) if b > 0]
    restr_only = sum(m["rede_restrita"]["fechou"] and not m["rede_completa"]["fechou"] for m in ms)
    full_only = sum(m["rede_completa"]["fechou"] and not m["rede_restrita"]["fechou"] for m in ms)
    saved = [(m["rede_completa"]["t_rede_s"] + m["rede_completa"]["t_fluxo_alvo_s"])
             - (m["rede_restrita"]["t_rede_s"] + m["rede_restrita"]["t_fluxo_alvo_s"]) for m in ms]
    out += ["", f"LP ended in {len(lp_end)} of {len(ms)} regions. In those: closed by both {both}, only by the LP "
                f"{only_lp}, only by the pair bound (complete network) {only_par}; median H_par - H_LP3 "
                f"{_med(gap, 1)}; time LP / pair bound: ratio of medians "
                f"{(statistics.median(t_lp) / statistics.median(t_par)) if t_lp and statistics.median(t_par) > 0 else '-'}"
                f", median of paired ratios {_med(ratios)} (n = {len(ratios)}).",
            f"Restricted against complete network: closed only by the restricted {restr_only}, only by the complete "
            f"{full_only} (strength lost by the restriction); median time saved per region {_med(saved, 3)} s.",
            f"Inherited path: median cost {_med([m['caminho_herdado']['t_caminho_herdado_s'] for m in ms], 3)} s; "
            f"median marginal cost of the last child {_med([m['caminho_herdado']['t_ultimo_filho_herdado_s'] for m in ms], 4)} s.",
            f"Region maximum by the sub-MIP (60 s): optimal in {sum(bool(m.get('max_regiao_otimo')) for m in ms)} of "
            f"{len(ms)}.", ""]
    return out


def support_blocks(runs, queries) -> list[str]:
    byq = A.by_query([r for r in runs if r.get("papel") != "controle"],
                     blocks=("escala", "pool_heterogeneo", "sensibilidade", "suplemento", None))
    out = ["## Support blocks: D-sub-R and P3, 600 s (Sections 11.4, 11.6, 11.7, 11.8)", ""]
    for block, key in (("escala", lambda q: (q["base"], int(q["m"]))),
                       ("pool_heterogeneo", lambda q: (q["base"], q["representacao"])),
                       ("sensibilidade", lambda q: (f"margem={q.get('margem')}", f"ref={q.get('referencia')}",
                                                    f"D={q.get('D')}")),
                       ("suplemento", lambda q: (q["representacao"],))):
        qs = {k: q for k, q in queries.items() if q.get("bloco_apoio") == block}
        if not qs:
            continue
        groups = defaultdict(list)
        for k, q in qs.items():
            groups[key(q)].append(k)
        out += [f"### {block}", "", "| Group | Queries | GO imm. | NO-GO imm. | Open | Incomplete | D-sub-R NO-GO / GO | "
                "P3 NO-GO / GO |", "|---|---|---|---|---|---|---|---|"]
        for g in sorted(groups):
            ks = groups[g]
            cls = Counter(qs[k]["classe_inicial"] for k in ks)
            dec = {m: (sum(A.nogo(byq.get(k, {}).get(m)) for k in ks), sum(A.go(byq.get(k, {}).get(m)) for k in ks))
                   for m in ("D-sub-R", "P3")}
            out.append(f"| {' '.join(map(str, g))} | {len(ks)} | {cls['GO_imediato']} | {cls['NO-GO_imediato']} | "
                       f"{cls['aberta']} | {cls['triagem_incompleta']} | {dec['D-sub-R'][0]} / {dec['D-sub-R'][1]} | "
                       f"{dec['P3'][0]} / {dec['P3'][1]} |")
        out.append("")
    ctrl = [r for r in runs if r.get("papel") == "controle"]
    out += ["Controls: " + "; ".join(f"{r['metodo']} {r.get('veredito')} (expected {r.get('verdade_esperada')})"
                                    for r in ctrl), ""]
    return out


def development(runs, queries) -> list[str]:
    main = [r for r in runs if r.get("papel") != "controle" and r.get("metodo") != "SONDA"]
    byq = A.by_query(main, blocks=("desenvolvimento", None))
    opened = {k: q for k, q in queries.items() if q["classe_inicial"] == "aberta" and k in byq}
    out = ["## Development block, frozen configuration (Section 11.11; descriptive)", "",
           "| Dataset | Rep | Open | " + " | ".join(MAIN) + " |", "|---|---|---|" + "---|" * len(MAIN)]
    for b in sorted({q["base"] for q in opened.values()}):
        for rep in ("B", "P", "R"):
            pred = lambda c, b=b, rep=rep: c["base"] == b and c["representacao"] == rep
            n = sum(1 for q in opened.values() if A.weight(q, pred))
            if n:
                cov = [A.coverage(byq, opened, m, pred) for m in MAIN]
                out.append(f"| {b} | {rep} | {n} | " + " | ".join("-" if c is None else f"{100 * float(c):.1f}%"
                                                                  for c in cov) + " |")
    out += ["", "| m | Open | " + " | ".join(f"{m} NO-GO / GO" for m in MAIN) + " |", "|---|---|" + "---|" * len(MAIN)]
    for mv in sorted({int(q["m"]) for q in opened.values()}):
        ks = [k for k in opened if int(opened[k]["m"]) == mv]
        out.append(f"| {mv} | {len(ks)} | " + " | ".join(
            f"{sum(A.nogo(byq[k].get(m)) for k in ks)} / {sum(A.go(byq[k].get(m)) for k in ks)}" for m in MAIN) + " |")
    ctrl = [r for r in runs if r.get("papel") == "controle"]
    fails = Counter((r["metodo"], r.get("falha")) for r in main if r.get("falha") not in (None, "limite_de_busca"))
    out += ["", "Controls: " + "; ".join(f"{r['metodo']} {r.get('veredito')} (expected {r.get('verdade_esperada')})"
                                        for r in ctrl), f"Failures other than the time limit: {dict(fails) or 'none'}.", ""]
    return out


def report(sections: dict, root: str = ".") -> str:
    """sections: name -> (campaign, queries dict); missing names are skipped."""
    out = ["# Support blocks of the final evaluation (specification 011)", ""] + _names_table(root)
    main_byq = sections.get("main_byq")
    for name, fn in (("ablacoes", None), ("certificados-raiz", root_certificates), ("mecanismo", mechanism),
                     ("apoio", support_blocks), ("desenvolvimento", development)):
        if name not in sections:
            continue
        camp, Q = sections[name]
        out += [f"_Campaign `{name}`: {_progress(camp)}._", ""]
        runs = camp.collect_with_plan()
        if name == "apoio" and sections.get("apoio_reruns"):
            reruns = sections["apoio_reruns"]
            n_old = sum(r.get("falha") == "processo_encerrado" for r in runs)
            runs = [reruns.get(r["job_id"], r) if r.get("falha") == "processo_encerrado" else r for r in runs]
            out += [f"_Records closed by a crashed worker before the run (`processo_encerrado`): {n_old}; "
                    f"replaced by the rerun of the same job in campaign `apoio-orfaos`: "
                    f"{sum(1 for r in runs if r.get('rerun_de'))}._", ""]
        if name == "ablacoes":
            out += ablations(runs, main_byq or {}, Q)
        elif name == "mecanismo":
            for r in runs:
                q = Q.get(r.get("query_id"))
                if q:
                    r["representacao"] = q["representacao"]
                    r["base"] = q["base"]
            out += fn(runs)
        else:
            out += fn(runs, Q)
    return "\n".join(out) + "\n"
