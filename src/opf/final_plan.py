"""Final evaluation (specification 011, Sections 11.1 and 12).

Screening of the twelve evaluation datasets on the dense grid, and the plan of
the main block in two phases: phase A, the confirmatory core (D-sub-R and the
reference P3 on every open query, every m), then phase B, the descriptive
methods (E0-G with m <= 32, PORT, P3+, M-max). The three development controls
run before everything. In each phase 5% of the runs, drawn with the plan seed,
run again in a random position of the same phase; the repetitions of the
solvers use seed 1. The contingency projection is computed from the planned
runs only.
"""

from __future__ import annotations

import numpy as np

from . import pilot

EVALUATION = ("australian", "polish", "bank", "adult", "spambase", "magic",
              "aps", "shoppers", "phishing", "churn", "htru2", "nomao")
PHASE_A = ("D-sub-R", "P3")
PHASE_B = ("E0-G", "PORT", "P3+", "M-max")
MAIN = PHASE_A + PHASE_B
SOLVERS = ("P3", "P3+", "M-max")
GUROBI_BLOCKS_H = {"desenvolvimento": 186, "mecanismo": 132, "escala": 48, "pool_heterogeneo": 36,
                   "sensibilidade": 180, "suplemento": 108}     # ceilings of Section 12 (hours of slot)
CUT_ORDER = ("suplemento", "sensibilidade", "escala", "pool_heterogeneo", "desenvolvimento", "M-max")
E0G_MAX_M = 32
REPETITION_SHARE = 0.05


def cells(datasets=EVALUATION):
    for c in pilot.cells(datasets, ms=pilot.GRID_MS):
        c["erro_caro"] = pilot.expensive(c["base"])
        c["papel_base"] = "avaliacao"
        yield c


def main_jobs(queries: list[dict], controls: list[dict], truth: dict, budget: float, seed: int,
              repetition_share: float = REPETITION_SHARE, block: str = "principal"):
    """(controls, jobs): the jobs carry "fase" (1 = core, 2 = descriptive) and
    "bloco" (principal or repeticao); the order inside each phase is drawn by
    campaign.write_plan with the same seed, after the phases are laid out."""
    from . import campaign
    first = [campaign.job(mth, q["query_id"], 0, budget,
                          extra={"verdade_esperada": truth[q["query_id"]], "fase": 0,
                                 "deve_decidir": mth != "D-sub-R" or truth[q["query_id"]] == "NO-GO"})
             for q in controls for mth in ("E0-G", "D-sub-R", "PORT")]
    rng = np.random.default_rng(seed)
    out = []
    for phase, methods in ((1, PHASE_A), (2, PHASE_B)):
        jobs = []
        for q in queries:
            if q["classe_inicial"] != "aberta":
                continue
            for mth in methods:
                if mth == "E0-G" and int(q["m"]) > E0G_MAX_M:
                    continue
                jobs.append(campaign.job(mth, q["query_id"], 0, budget, extra={"bloco": block, "fase": phase}))
        k = int(round(repetition_share * len(jobs)))
        picks = sorted(rng.choice(len(jobs), size=k, replace=False)) if k else []
        rep = []
        for i in picks:
            j = dict(jobs[int(i)], bloco="repeticao")
            if j["metodo"] in SOLVERS:
                j["semente"] = 1
            rep.append(j)
        out += jobs + rep
    return first, out


def projection(n_runs: int, n_mmax: int, start: str, budget: float = 600.0, slots: int = 6, reserve_days: float = 3.0,
               deadline: str = "2027-02-10") -> dict:
    """Contingency trigger (Section 12, item 2): planned Gurobi-dependent runs of
    the main block times the budget, plus the other Gurobi blocks at their
    ceilings, over the slots, plus the reserve; cut whole blocks in CUT_ORDER
    until it ends by the deadline. Uses planned runs only, never results."""
    import datetime as dt
    d0 = dt.date.fromisoformat(start)
    end_limit = dt.date.fromisoformat(deadline)
    hours = {"principal": n_runs * budget / 3600.0}           # every planned run of the main block
    mmax_h = n_mmax * budget / 3600.0
    hours.update(GUROBI_BLOCKS_H)
    cut = []

    def finish():
        days = sum(hours.values()) / slots / 24.0 + reserve_days
        return d0 + dt.timedelta(days=days), days

    end, days = finish()
    for block in CUT_ORDER:
        if end <= end_limit:
            break
        if block == "M-max":
            hours["principal"] -= mmax_h
        else:
            hours.pop(block, None)
        cut.append(block)
        end, days = finish()
    return {"inicio": start, "fim_projetado": end.isoformat(), "dias": round(days, 1), "limite": deadline,
            "cabe": end <= end_limit, "cortes": cut, "horas": {k: round(v) for k, v in hours.items()}}


REFERENCE_DIAG = {"bases": ("german", "taiwan"), "semente_celula": 0, "representacoes": ("P", "R"), "rho": 20,
                  "ms": (20, 26, 32), "metodos": SOLVERS}


def reference_queries(queries: list[dict]) -> list[dict]:
    """The development queries of the reference diagnostic (Section 10.9)."""
    d = REFERENCE_DIAG
    return sorted((q for q in queries if q["base"] in d["bases"] and int(q["semente_celula"]) == d["semente_celula"]
                   and q["representacao"] in d["representacoes"] and int(q["rho"]) == d["rho"]
                   and int(q["m"]) in d["ms"] and q["classe_inicial"] == "aberta"),
                  key=lambda q: (q["base"], q["representacao"], int(q["m"])))


def reference_report(queries: dict, runs: list[dict]) -> str:
    """Time split and stop reason of each run of the reference diagnostic."""
    out = ["# Diagnostic of the reference (specification 011, Section 10.9)", "",
           "| Query | K | Method | Verdict | T (s) | Prep. (s) | Presolve (s) | Root (s) | Root value | Nodes | "
           "Rows -> presolved | Cuts | Stop | Failure | Our separation (s) | P3+ root rounds / covers / s / stop |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    key = lambda r: (queries[r["query_id"]]["rotulos"][0], SOLVERS.index(r["metodo"]))
    for r in sorted((r for r in runs if r.get("metodo") in SOLVERS), key=key):
        q, d = queries[r["query_id"]], r.get("diagnostico") or {}
        T = r.get("T_qualquer_s") or ((r.get("t_preparo_s") or 0) + (r.get("t_busca_s") or 0))
        cuts = sum((d.get("cortes") or {}).values())
        f = lambda x, n=1: "-" if not isinstance(x, (int, float)) else f"{x:.{n}f}"
        out.append(f"| {q['rotulos'][0]} | {q['K']} | {r['metodo']} | {r['veredito']} | {f(T)} | {f(r.get('t_preparo_s'), 2)} | "
                   f"{f(d.get('t_presolve_s'), 2)} | {f(d.get('t_raiz_s'), 2)} | {d.get('raiz_valor', '-')} | "
                   f"{f(d.get('nos'), 0)} | {d.get('linhas', '-')} -> {d.get('linhas_presolve', '-')} | {cuts} | "
                   f"{d.get('motivo_parada', '-')} | {r.get('falha') or ''} | {f((r.get('extra') or {}).get('t_separacao_s'))} | "
                   + (f"{(r.get('extra') or {}).get('rodadas_raiz')} / {(r.get('extra') or {}).get('cortes_raiz')} / "
                      f"{f((r.get('extra') or {}).get('t_raiz_p3plus_s'))} / {(r.get('extra') or {}).get('parada_raiz')}"
                      if r["metodo"] == "P3+" else "-") + " |")
    out += ["", "Reading (Section 10.9): this diagnostic does not change the reference. A defect of implementation "
                "(a parameter, a model or a stop that differs from Section 8.4) goes back to Humberto before the "
                "screening."]
    return "\n".join(out) + "\n"


def development_registry(frontier_queries: list[dict], pilot_queries: list[dict]) -> list[dict]:
    """Section 11.11: the open queries of the two frozen development registries,
    the frontier pilot (m from 20 to 32) and the pilot (m = 50 and 100)."""
    out = {q["query_id"]: q for q in frontier_queries if q["classe_inicial"] == "aberta"}
    for q in pilot_queries:
        if q["classe_inicial"] == "aberta" and int(q["m"]) in (50, 100):
            out.setdefault(q["query_id"], q)
    return [out[k] for k in sorted(out)]


TRUTH_PASS_MAX_M = 28
TRUTH_PASS_BUDGET = 30 * 86400.0          # seconds; the pass has no 600 s limit (Section 11.10)


def truth_pass_jobs(queries: dict, runs: list[dict], budget: float = TRUTH_PASS_BUDGET, bases=EVALUATION):
    """Section 11.10: E0-G without the 600 s limit on every open P and R query
    with m <= 28 whose truth is unknown after the block, in increasing m."""
    from . import analysis as A
    from . import campaign
    truth = A.truth_of(A.truth_events([r for r in runs if not r.get("verdade_esperada")]))
    sel = [q for q in queries.values() if q["classe_inicial"] == "aberta" and q["representacao"] in ("P", "R")
           and q["base"] in bases and int(q["m"]) <= TRUTH_PASS_MAX_M and q["query_id"] not in truth]
    sel.sort(key=lambda q: (int(q["m"]), q["base"], q["representacao"], q["query_id"]))
    return [campaign.job("E0-G-V", q["query_id"], 0, budget, extra={"bloco": "passada_de_verdade"}) for q in sel]


# ------------------------------------------------------------------ delivery 14

ABLATION_MS = (20, 26, 32)
ROOT_CERTIFICATE_BUDGET = 3600.0          # seconds, outside the clock (Section 11.9)


def ablation_jobs(queries: dict, controls: list[dict], truth: dict, budget: float = 600.0, bases=EVALUATION):
    """Section 11.2: the four ablations of Section 5.6 on the open P and R
    queries of the evaluation datasets with m in {20, 26, 32}; the D-sub-R of
    comparison is the one of the main block (not rerun). Controls: every
    ablation on every control query, without the duty to decide (an ablation
    may be slower), so a control fails only on a wrong verdict or a failure."""
    from . import campaign
    methods = sorted(campaign.ABLATION_METHODS)
    first = [campaign.job(mth, q["query_id"], 0, budget,
                          extra={"verdade_esperada": truth[q["query_id"]], "fase": 0, "deve_decidir": False})
             for q in controls for mth in methods]
    sel = sorted((q for q in queries.values() if q["classe_inicial"] == "aberta" and q["base"] in bases
                  and q["representacao"] in ("P", "R") and int(q["m"]) in ABLATION_MS),
                 key=lambda q: q["query_id"])
    jobs = [campaign.job(mth, q["query_id"], 0, budget, extra={"bloco": "ablacoes"}) for q in sel for mth in methods]
    return first, jobs


def root_certificate_jobs(queries: dict, budget: float = ROOT_CERTIFICATE_BUDGET, bases=EVALUATION):
    """Section 11.9: one root certificate per immediate NO-GO query of the
    evaluation datasets, outside the clock."""
    from . import campaign
    sel = sorted((q for q in queries.values() if q["classe_inicial"] == "NO-GO_imediato" and q["base"] in bases),
                 key=lambda q: (int(q["m"]), q["base"], q["query_id"]))
    return [campaign.job(campaign.ROOT_CERTIFICATE, q["query_id"], 0, budget, extra={"bloco": "certificados_raiz"})
            for q in sel]



# ------------------------------------------------------------------ delivery 14, second part

def _cells_of(queries: dict) -> dict:
    """(base, cell seed, m, representation, rho) -> query, over every label."""
    from . import analysis as A
    out = {}
    for q in queries.values():
        for lab in q["rotulos"]:
            c = A.cell_of(lab)
            out[(c["base"], c["semente_celula"], c["m"], c["representacao"], c["rho"])] = q
    return out


def mechanism_jobs(queries: dict, bases=EVALUATION):
    """Section 11.3: ten regions per matrix (cell seed 0, rho = 20, m in
    {20, 26, 32}, P and R), the same subcubes in P and R."""
    from . import campaign, mechanism
    cells = _cells_of(queries)
    jobs, missing = [], []
    for b in bases:
        for m in mechanism.MS:
            regs = mechanism.regions(b, m)
            for rep in ("P", "R"):
                q = cells.get((b, mechanism.CELL_SEED, m, rep, mechanism.RHO))
                if q is None:
                    missing.append((b, m, rep))
                    continue
                for r in regs:
                    jobs.append(campaign.job(campaign.MECHANISM, q["query_id"], 0, mechanism.LP_LIMIT + mechanism.MIP_LIMIT,
                                             extra={"bloco": "mecanismo", "regiao": r["regiao"],
                                                    "profundidade": r["profundidade"], "caminho": r["caminho"],
                                                    "semente_regioes": mechanism.region_seed(b, m)}))
    return jobs, missing


SENSITIVITY_M = 26
SENSITIVITY_VARIANTS = ({"margem": "0"}, {"margem": "5/100"}, {"referencia": "pool"}, {"D": 10}, {"D": 100})
HETEROGENEOUS_M = 20


def support_cells(queries: dict, runs: list[dict], bases=EVALUATION, pools_dir: str = "data/pools",
                  exists=None) -> dict:
    """The cells to screen for the support blocks: sensitivity (11.6),
    heterogeneous pool (11.8), synthetic scale (11.4) and supplement (11.7)."""
    import os
    from . import analysis as A
    from . import synthetic
    exists = exists or os.path.exists
    out = {"sensibilidade": [], "pool_heterogeneo": [], "escala": [], "suplemento": []}
    for b in bases:
        side = pilot.expensive(b)
        for rho in pilot.RHOS:
            for rep in pilot.REPS:
                base = {"base": b, "semente_celula": 0, "representacao": rep, "rho": rho, "erro_caro": side,
                        "papel_base": "avaliacao"}
                for v in SENSITIVITY_VARIANTS:
                    out["sensibilidade"].append(dict(base, m=SENSITIVITY_M, bloco="sensibilidade", **v))
                if exists(pilot.pool_path(pools_dir, b, 0, "heterogeneo")):
                    out["pool_heterogeneo"].append(dict(base, m=HETEROGENEOUS_M, tipo_pool="heterogeneo",
                                                        bloco="pool_heterogeneo"))
    for n in synthetic.NS:
        for c in synthetic.CS:
            for seed in synthetic.SEEDS:
                for m in synthetic.MS:
                    for rep in ("P", "R"):
                        out["escala"].append({"base": synthetic.name(n, c), "semente_celula": seed, "m": m,
                                              "representacao": rep, "rho": 5, "erro_caro": "FN",
                                              "papel_base": "sintetica", "tipo_pool": "sintetico", "bloco": "escala"})
    ustar = {}
    for r in runs:
        if r.get("metodo") == "E0-G" and r.get("completa") and r.get("U_estrela") is not None \
                and r.get("bloco") in ("principal", None) and not r.get("verdade_esperada"):
            ustar[r["query_id"]] = int(r["U_estrela"])
    for qid in sorted(ustar):
        q = queries.get(qid)
        if q is None or q["base"] not in bases or q["classe_inicial"] != "aberta" or int(q["m"]) != 20:
            continue
        c = A.cell_of(q["rotulos"][0])
        out["suplemento"].append({"base": c["base"], "semente_celula": c["semente_celula"], "m": 20,
                                  "representacao": c["representacao"], "rho": c["rho"],
                                  "erro_caro": q.get("erro_caro", "FN"), "papel_base": "avaliacao",
                                  "K_fixo": ustar[qid], "bloco": "suplemento", "consulta_origem": qid})
    return out


SUPPORT_METHODS = ("D-sub-R", "P3")


def support_jobs(queries: dict, controls: list[dict], truth: dict, budget: float = 600.0):
    """D-sub-R and P3, one run each, on every open query of the support blocks."""
    from . import campaign
    first = [campaign.job(mth, q["query_id"], 0, budget,
                          extra={"verdade_esperada": truth[q["query_id"]], "fase": 0,
                                 "deve_decidir": mth == "D-sub-R" and truth[q["query_id"]] == "NO-GO"})
             for q in controls for mth in SUPPORT_METHODS]
    sel = sorted((q for q in queries.values() if q["classe_inicial"] == "aberta" and q.get("bloco_apoio")),
                 key=lambda q: q["query_id"])
    jobs = [campaign.job(mth, q["query_id"], 0, budget, extra={"bloco": q["bloco_apoio"]})
            for q in sel for mth in SUPPORT_METHODS]
    return first, jobs
