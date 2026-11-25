"""Truth campaign for the queries still open after the final round (study of
25/11/2026, proposals for the three open problems; written again in our code
from the description of the proposal, no code of its author is used).

T-DANO-C<k>, T-DANO-W<k>, T-DANO-LIVRE (damage-bounded search, near-GO queries)
    Start from the best rule (x0, t0) of a short primal phase. A profile is
    correct when it is a positive profile that is marked or a negative profile
    that is not. With G the weight of the old errors that a new rule corrects
    and D the weight of the old correct profiles that it loses,
    V_new = L + G - D exactly. Every column and the threshold stay free; the
    model asks for V >= K + 1 and bounds the damage: at most k old correct
    profiles lost (C<k>) or at most k of their absolute weight (W<k>); LIVRE
    has no damage row (the unrestricted control with the same start and
    budget). An infeasible damage model excludes only that neighborhood; only
    LIVRE can give NO-GO.

T-FNI (intervals of the rejected positive weight, queries at 20:1)
    With C0 = sum_g w_g (the rule that marks everything), L+ the weight of the
    rejected positive profiles and G- the absolute weight of the rejected
    negative profiles, V = C0 + G- - L+. GO iff some rule has
    G- - L+ >= D = K + 1 - C0. For an interval [l, u] of L+, the model
    {L+ <= u, G- >= D + l} is a relaxation of "a GO rule with l <= L+ <= u":
    infeasible excludes the whole interval; a feasible rule is evaluated and
    gives GO when V >= K + 1; otherwise the interval is split in two. L+ never
    exceeds G-max - D, so the intervals cover [0, G-max - D]. NO-GO when every
    interval is excluded (guarantee 'reportado', as for every solver).

T-MMAX
    M-max (Gurobi, maximization with the two stops) with the long budget of
    the truth campaign: the control of T-FNI.

All models are the indicator formulation of S1 (opf.baselines), one thread,
tolerances 1e-9. Every GO is checked again by the exact evaluator.
"""

from __future__ import annotations

import time

import numpy as np

from .evaluate import evaluate

DAMAGE_COUNTS = (0, 4, 16, 64, 128)
DAMAGE_WEIGHTS = (16, 64, 256)
METHODS = (tuple(f"T-DANO-C{k}" for k in DAMAGE_COUNTS) + tuple(f"T-DANO-W{k}" for k in DAMAGE_WEIGHTS)
           + ("T-DANO-LIVRE", "T-FNI", "T-MMAX"))
START_SECONDS = 60.0


def _base(method, q, budget, seed):
    return {"metodo": method, "familia": "verdade", "query_id": q["query_id"], "semente": int(seed),
            "orcamento_s": float(budget), "K": int(q["K"]), "L0": int(q["L0"]), "veredito": "INCONCLUSIVO",
            "T_neg_s": None, "T_qualquer_s": None, "falha": None}


def _model(session, prof, seed):
    from .baselines import _gurobi_model, _gurobi_params
    model, x, t, z = _gurobi_model(session, prof, None, indicators=True, maximize=True)
    model.setObjective(0.0)
    _gurobi_params(model, seed, None, {"SolutionLimit": 1})
    return model, x, t, z


def _go_check(prof, xv, K):
    x = np.rint(np.asarray(xv, dtype=float)).astype(np.int64)
    r = evaluate(prof, x)
    return r, r.value >= K + 1


def start_rule(prof, q, queries, seconds=START_SECONDS, seed=0):
    """Best rule of the W2 witness, the archive and M3-EDITS for `seconds`."""
    from . import localsearch as ls
    from . import portfolio
    t0 = time.perf_counter()
    tr = ls.Tracker(prof, int(q["K"]), t0)
    st = ls.start(prof, q, queries, tr)
    if not tr.go:
        portfolio.run(prof, tr, st["guias"], t0 + seconds, np.random.default_rng(seed), full=False)
    return tr, time.perf_counter() - t0


def correct_mask(prof, x, t):
    marked = (prof.A @ np.asarray(x, dtype=np.int64)) >= t
    return np.where(prof.w > 0, marked, ~marked)


def damage(session, prof, q, queries, method, budget, seed=0) -> dict:
    gp = session.gp
    GRB = gp.GRB
    t0 = time.perf_counter()
    rec = _base(method, q, budget, seed)
    K = int(q["K"])
    tr, t_start = start_rule(prof, q, queries, min(START_SECONDS, 0.1 * budget), seed)
    x0, th0, L = tr.x, tr.t, int(tr.best)
    rec.update(L_inicio=L, t_inicio_s=t_start, estagio_inicio=tr.stage, regra_inicio={"x": list(map(int, x0)), "t": int(th0)})
    if L >= K + 1:
        rec.update(veredito="GO", T_qualquer_s=t_start, regra_GO={"x": list(map(int, x0)), "t": int(th0), "valor": L},
                   estagio_GO="inicio")
        return rec
    model, x, t, z = _model(session, prof, seed)
    w = prof.w.astype(float)
    model.addConstr(w @ z >= K + 1)
    corr = correct_mask(prof, x0, th0)
    C = np.flatnonzero(corr)
    pos_c = C[prof.w[C] > 0]
    neg_c = C[prof.w[C] < 0]
    kind, k = None, None
    if method != "T-DANO-LIVRE":
        kind, k = method[7], int(method[8:])
        cp = np.ones(pos_c.size) if kind == "C" else np.abs(w[pos_c])
        cn = np.ones(neg_c.size) if kind == "C" else np.abs(w[neg_c])
        # lost: a positive correct profile that is no longer marked (1 - z), a
        # negative correct profile that is now marked (z)
        model.addConstr(cn @ z[neg_c] - cp @ z[pos_c] <= k - cp.sum())
    x.VarHintVal = x0.astype(float)
    rec.update(tipo_dano={"C": "perfis", "W": "peso"}.get(kind), orcamento_dano=k, perfis_corretos_inicio=int(C.size),
               peso_correto_inicio=int(np.abs(prof.w[C]).sum()))
    model.update()
    rest = budget - (time.perf_counter() - t0)
    if rest <= 1:
        rec["falha"] = "limite_de_busca"
        return rec
    model.Params.TimeLimit = rest
    t1 = time.perf_counter()
    model.optimize()
    rec.update(t_busca_s=time.perf_counter() - t1, status_solver=int(model.Status), nos=float(model.NodeCount))
    total = time.perf_counter() - t0
    rec["t_total_s"] = total
    if model.SolCount > 0:
        r, go = _go_check(prof, x.X, K)
        if go:
            xn = np.asarray(r.x, dtype=np.int64)
            cn_ = correct_mask(prof, xn, r.t)
            lost = corr & ~cn_
            gained = ~corr & cn_
            rec.update(veredito="GO", T_qualquer_s=total, regra_GO={"x": list(map(int, xn)), "t": int(r.t), "valor": int(r.value)},
                       arvores_alteradas=int(np.sum(xn != x0)), perfis_perdidos=int(lost.sum()),
                       peso_perdido=int(np.abs(prof.w[lost]).sum()), perfis_corrigidos=int(gained.sum()),
                       peso_corrigido=int(np.abs(prof.w[gained]).sum()), estagio_GO="modelo")
        else:
            rec["falha"] = "incumbente_rejeitado"
    elif model.Status == GRB.INFEASIBLE:
        if method == "T-DANO-LIVRE":
            rec.update(veredito="NO-GO", T_neg_s=total, garantia="reportado")
        else:
            rec["vizinhanca_excluida"] = True
    else:
        rec["falha"] = "limite_de_busca"
    rec["dentro_do_orcamento"] = total <= budget + 5.0
    return rec


def fn_intervals(session, prof, q, budget, seed=0, sub_share=0.125, min_sub=60.0) -> dict:
    gp = session.gp
    GRB = gp.GRB
    t0 = time.perf_counter()
    rec = _base("T-FNI", q, budget, seed)
    K = int(q["K"])
    w = prof.w
    pos, neg = prof.positive, prof.negative
    C0 = int(w.sum())
    D = K + 1 - C0
    Gmax = int(-w[neg].sum())
    Lmax = Gmax - D
    rec.update(C0=C0, D=D, G_max=Gmax, L_max=Lmax)
    if D <= 0:
        rec["falha"] = "the rule that marks everything already reaches K + 1"
        return rec
    if Lmax < 0:
        rec.update(veredito="NO-GO", T_neg_s=time.perf_counter() - t0, garantia="exata", intervalos=[])
        return rec
    model, x, t, z = _model(session, prof, seed)
    wf = w.astype(float)
    # L+ = sum_pos w_p (1 - z_p) <= u   <=>  -sum_pos w_p z_p <= u - sum_pos w_p
    # G- = sum_neg |w_n| (1 - z_n) >= D + l  <=>  -sum_neg |w_n| z_n >= D + l - Gmax
    Wp = float(wf[pos].sum())
    cu = model.addConstr(-(wf[pos] @ z[pos]) <= 0.0)
    cl = model.addConstr(-(np.abs(wf[neg]) @ z[neg]) >= 0.0)
    wit = q["testemunha_W2"]
    x.VarHintVal = np.asarray(wit["x"], dtype=float)
    sub_limit = max(min_sub, sub_share * budget)
    stack = [(0, Lmax)]
    done = []
    best = -1
    while stack:
        rest = budget - (time.perf_counter() - t0)
        if rest <= 1:
            break
        lo, hi = stack.pop()
        cu.RHS = hi - Wp
        cl.RHS = D + lo - Gmax
        model.Params.TimeLimit = min(rest, sub_limit)
        model.reset()
        t1 = time.perf_counter()
        model.optimize()
        sec = time.perf_counter() - t1
        item = {"l": int(lo), "u": int(hi), "t_s": round(sec, 2), "nos": float(model.NodeCount)}
        if model.SolCount > 0:
            r, go = _go_check(prof, x.X, K)
            best = max(best, int(r.value))
            item.update(estado="viavel", V=int(r.value))
            if go:
                total = time.perf_counter() - t0
                item["estado"] = "GO"
                done.append(item)
                rec.update(veredito="GO", T_qualquer_s=total, regra_GO={"x": list(map(int, r.x)), "t": int(r.t),
                                                                         "valor": int(r.value)})
                break
            if lo >= hi:
                item["estado"] = "anomalia"
                rec["falha"] = f"unit interval [{lo}, {hi}] feasible without GO"
                done.append(item)
                break
            mid = (lo + hi) // 2
            stack.append((mid + 1, hi))       # popped after the lower half
            stack.append((lo, mid))
        elif model.Status == GRB.INFEASIBLE:
            item["estado"] = "excluido"
        else:
            item["estado"] = "aberto"
        done.append(item)
    open_iv = [d for d in done if d["estado"] == "aberto"] + [{"l": int(a), "u": int(b), "estado": "nao_visitado"} for a, b in stack]
    excl = sum(d["u"] - d["l"] + 1 for d in done if d["estado"] == "excluido")
    total = time.perf_counter() - t0
    rec.update(intervalos=done, intervalos_abertos=open_iv, largura_excluida=int(excl),
               fracao_excluida=excl / (Lmax + 1), melhor_V=best, t_total_s=total)
    if rec["veredito"] == "INCONCLUSIVO" and rec["falha"] is None:
        if not open_iv:
            rec.update(veredito="NO-GO", T_neg_s=total, garantia="reportado")
        else:
            rec["falha"] = "limite_de_busca"
    rec["dentro_do_orcamento"] = total <= budget + 5.0
    return rec


def mmax(session, prof, q, budget, seed=0) -> dict:
    from .baselines import solve
    from .evaluate import Rule
    rec = _base("T-MMAX", q, budget, seed)
    w = q["testemunha_W2"]
    r = solve("M-max", prof, int(q["K"]), Rule(tuple(w["x"]), int(w["t"]), int(q["L0"])), seed, budget, session)
    total = r.t_preparo_s + r.t_busca_s
    rec.update(veredito=r.verdict, falha=r.failure, limite_final=r.bound, nos=r.nodes, status_solver=r.status,
               t_total_s=total, T_qualquer_s=total if r.verdict == "GO" else None,
               T_neg_s=total if r.verdict == "NO-GO" else None,
               garantia="reportado" if r.verdict == "NO-GO" else None,
               regra_GO=None if r.rule is None else {"x": list(map(int, r.rule.x)), "t": int(r.rule.t), "valor": int(r.rule.value)},
               dentro_do_orcamento=total <= budget + 5.0)
    return rec


def run(session, method, prof, q, queries, budget, seed=0) -> dict:
    if method == "T-FNI":
        return fn_intervals(session, prof, q, budget, seed)
    if method == "T-MMAX":
        return mmax(session, prof, q, budget, seed)
    if method.startswith("T-DANO-"):
        return damage(session, prof, q, queries, method, budget, seed)
    raise ValueError(method)


# ----------------------------------------------------------------- planning

def known_truth(runs: list[dict], queries: dict) -> dict:
    """query_id -> GO | NO-GO from every earlier campaign: any checked GO, a
    NO-GO of the pilot rule (opf.study) and complete enumerations."""
    from . import study
    truth = study.known_truth(runs)
    for r in runs:
        if r.get("metodo") in ("E0", "E0-T") and r.get("completa") and r.get("U_estrela") is not None:
            K = queries[r["query_id"]]["K"]
            truth.setdefault(r["query_id"], "GO" if r["U_estrela"] >= K + 1 else "NO-GO")
    return truth


def plan(queries: list[dict], truth: dict, budget_fni=3600.0, budget_damage=1800.0, budget_control=600.0):
    from . import campaign
    open_q = [q for q in sorted(queries, key=lambda q: q["query_id"]) if q["classe_inicial"] == "aberta"]
    hard = [q for q in open_q if q["query_id"] not in truth]
    jobs = []
    for q in hard:
        if int(q["rho"]) == 1:
            for mth in METHODS[:-2]:
                jobs.append(campaign.job(mth, q["query_id"], 0, budget_damage, extra={"grupo": "quase_GO"}))
        else:
            for mth in ("T-FNI", "T-MMAX"):
                jobs.append(campaign.job(mth, q["query_id"], 0, budget_fni, extra={"grupo": "dificil"}))
    # Controls with known truth, Taiwan P/R: two NO-GO at 20:1 (m = 20) for
    # T-FNI and two GO at 1:1 for T-FNI and one damage arm.
    tw = [q for q in open_q if q["base"] == "taiwan" and q["representacao"] in ("P", "R")]
    nogo = [q for q in tw if truth.get(q["query_id"]) == "NO-GO" and int(q["rho"]) == 20][:2]
    go = [q for q in tw if truth.get(q["query_id"]) == "GO" and int(q["rho"]) == 1 and int(q["m"]) >= 50][:2]
    for q in nogo + go:
        jobs.append(campaign.job("T-FNI", q["query_id"], 0, budget_control, extra={"grupo": "controle"}))
    for q in go:
        jobs.append(campaign.job("T-DANO-C16", q["query_id"], 0, budget_control, extra={"grupo": "controle"}))
    return jobs, hard, nogo + go
