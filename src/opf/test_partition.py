"""Descriptive analysis of the test partition (decisions PO-D61 and PO-D62).

The 25% test partition of every pool was never read by the screening, the
methods or the analyses of the evaluation. This module evaluates on it, once,
rules that were all fixed on the audit partition, and nothing is refitted:

  rule r   GO cells: the checked GO rule. Immediate GO: the witness of the
           screening. Open queries: among the GO rules of the runs, the one of
           largest audit utility; ties by the order of METHOD_ORDER.
           NO-GO and unknown cells: the best rule of the screening (value L0 <= K).
  rule h0  the reference of the audit: the best of the two constant rules and of
           every single classifier with its best threshold, always in P; ties
           by the order: mark none, mark all, column 0, 1, ... and, within a
           column, the smallest threshold.

Each rule is applied to the test observations in its own representation:
P = min(floor(D p + 1e-9), D); B = 1[P >= ceil(b D / (a + b))]; R through the
rank map of the audit, psi_j(v) = max(#{i in audit : P_ij <= v} - 1, 0), which
reproduces the ranks on the audit observations exactly (checked). Utilities
are integers, a per marked positive and -b per marked negative.

Fixed before the test was opened (16/12/2026): the rules above, the tie
orders, the map of R and the quantities of summarize(). One run only.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from fractions import Fraction

import numpy as np

from .instance import Payoffs, binarize, quantize, upper_ranks

METHOD_ORDER = ("D-sub-R", "E0-G", "PORT", "P3", "P3+", "M-max", "E0-G-V")


def rank_map(P_audit_col: np.ndarray, values: np.ndarray) -> np.ndarray:
    """psi_j(v) = max(#{audit entries <= v} - 1, 0)."""
    s = np.sort(np.asarray(P_audit_col, dtype=np.int64))
    return np.maximum(np.searchsorted(s, np.asarray(values, dtype=np.int64), side="right") - 1, 0)


def represent(P_audit: np.ndarray, P_other: np.ndarray, rep: str, D: int, pay: Payoffs) -> np.ndarray:
    """Matrix of P_other in representation rep, with the ranks of the audit."""
    if rep == "P":
        return P_other
    if rep == "B":
        return binarize(P_other, D, pay)
    out = np.empty_like(P_other)
    for j in range(P_other.shape[1]):
        out[:, j] = rank_map(P_audit[:, j], P_other[:, j])
    return out


def utility_obs(A: np.ndarray, y: np.ndarray, x, t: int, pay: Payoffs) -> int:
    marked = (A @ np.asarray(x, dtype=np.int64)) >= int(t)
    pos = int((marked & (y == 1)).sum())
    neg = int((marked & (y == 0)).sum())
    return pay.a * pos - pay.b * neg


def reference_rule(P: np.ndarray, y: np.ndarray, pay: Payoffs) -> dict:
    """h0 on the audit in P, with the tie order of the module docstring."""
    w = np.where(y == 1, pay.a, -pay.b).astype(np.int64)
    best = {"tipo": "nenhum", "coluna": None, "t": None, "valor": 0}
    allv = int(w.sum())
    if allv > best["valor"]:
        best = {"tipo": "todos", "coluna": None, "t": None, "valor": allv}
    for j in range(P.shape[1]):
        col = P[:, j]
        vals = np.unique(col)                                  # ascending
        order = np.argsort(-col, kind="stable")
        cs = np.cumsum(w[order])
        sorted_desc = col[order]
        # utility of threshold v = sum of w over col >= v
        idx = np.searchsorted(-sorted_desc, -vals, side="right") - 1
        util = cs[idx]
        k = int(np.argmax(util))                               # first max = smallest threshold
        if int(util[k]) > best["valor"]:
            best = {"tipo": "coluna", "coluna": j, "t": int(vals[k]), "valor": int(util[k])}
    return best


def apply_reference(h0: dict, P: np.ndarray, y: np.ndarray, pay: Payoffs) -> int:
    if h0["tipo"] == "nenhum":
        return 0
    if h0["tipo"] == "todos":
        return int(np.where(y == 1, pay.a, -pay.b).sum())
    marked = P[:, h0["coluna"]] >= h0["t"]
    return pay.a * int((marked & (y == 1)).sum()) - pay.b * int((marked & (y == 0)).sum())


def choose_go_rule(rules: list[tuple[str, dict]]) -> tuple[str, dict]:
    """Largest audit utility; ties by METHOD_ORDER."""
    rank = {m: i for i, m in enumerate(METHOD_ORDER)}
    return sorted(rules, key=lambda mr: (-int(mr[1]["V"]), rank.get(mr[0], len(rank))))[0]


def evaluate_cell(reg: dict, q: dict, cell: dict, status: str, rule: tuple[str, dict], margin: Fraction,
                  audit_only: bool = False) -> dict | None:
    """One cell: the rule r and the reference h0, on the audit (checks) and on the test.
    audit_only: run the checks on the audit and never read the test partition."""
    m, D = int(cell["m"]), int(q.get("D", 1000))
    pay = Payoffs(int(q["a"]), int(q["b"]))
    Pa = quantize(reg["prob_audit"][:, :m], D)
    ya = reg["y_audit"].astype(np.int64)
    rep = cell["representacao"]
    Aa = represent(Pa, Pa, rep, D, pay)
    if rep == "R" and not np.array_equal(Aa, upper_ranks(Pa)):
        raise AssertionError("the rank map does not reproduce the ranks of the audit")
    src, r = rule
    u_aud = utility_obs(Aa, ya, r["x"], r["t"], pay)
    if u_aud != int(r["V"]):
        raise AssertionError(f"audit utility {u_aud} differs from the recorded {r['V']} ({q['query_id']})")
    h0 = reference_rule(Pa, ya, pay)
    na = int(ya.size)
    scale_a = na * (pay.a + pay.b)
    K = int(q["K"])
    v_h0 = K - (margin.numerator * scale_a) // margin.denominator
    if h0["valor"] != v_h0:
        raise AssertionError(f"reference {h0['valor']} differs from V_h0 {v_h0} ({q['query_id']})")
    if audit_only:
        return None
    Pt = quantize(reg["prob_test"][:, :m], D)
    yt = reg["y_test"].astype(np.int64)
    At = represent(Pa, Pt, rep, D, pay)
    nt = int(yt.size)
    scale_t = nt * (pay.a + pay.b)
    u_t = utility_obs(At, yt, r["x"], r["t"], pay)
    h_t = apply_reference(h0, Pt, yt, pay)
    k_t = h_t + (margin.numerator * scale_t) // margin.denominator
    return {"query_id": q["query_id"], "base": cell["base"], "semente_celula": cell["semente_celula"], "m": m,
            "representacao": rep, "rho": cell["rho"], "a": pay.a, "b": pay.b, "estado": status, "origem_regra": src,
            "n_auditoria": na, "n_teste": nt, "positivos_teste": int(yt.sum()),
            "U_aud_r": u_aud, "V_h0_aud": h0["valor"], "U_teste_r": u_t, "U_teste_h0": h_t,
            "g_aud": (u_aud - h0["valor"]) / scale_a, "g_teste": (u_t - h_t) / scale_t,
            "supera_alvo_teste": u_t >= k_t + 1, "h0": h0}


def summarize(cells: list[dict]) -> list[dict]:
    """Per representation and state: medians per dataset, then median, minimum
    and maximum over the datasets; shares over all cells of the group."""
    out = []
    for rep in ("B", "P", "R"):
        for st in ("GO", "NO-GO", "desconhecida"):
            cs = [c for c in cells if c["representacao"] == rep and c["estado"] == st]
            if not cs:
                continue
            by = defaultdict(list)
            for c in cs:
                by[c["base"]].append(c)
            med_a = [statistics.median(c["g_aud"] for c in v) for v in by.values()]
            med_t = [statistics.median(c["g_teste"] for c in v) for v in by.values()]
            out.append({"representacao": rep, "estado": st, "bases": len(by), "celulas": len(cs),
                        "g_aud_mediana": statistics.median(med_a), "g_aud_min": min(med_a), "g_aud_max": max(med_a),
                        "g_teste_mediana": statistics.median(med_t), "g_teste_min": min(med_t),
                        "g_teste_max": max(med_t),
                        "ganho_positivo_teste": sum(c["g_teste"] > 0 for c in cs) / len(cs),
                        "supera_alvo_teste": sum(c["supera_alvo_teste"] for c in cs) / len(cs),
                        "n_teste_mediana": statistics.median(c["n_teste"] for c in cs)})
    return out


def run(queries: dict, truth: dict, go_rules: dict, pools_dir: str, bases, audit_only: bool = False) -> list[dict]:
    """Every cell of the given datasets; go_rules: query_id -> [(method, regra_GO), ...]."""
    import os
    from . import analysis as A
    regs = {}

    def reg(base, seed):
        if (base, seed) not in regs:
            z = np.load(os.path.join(pools_dir, "arvores", base, f"seed{seed}", "register.npz"), allow_pickle=True)
            d = {"prob_audit": z["prob_audit"], "y_audit": z["y_audit"]}
            if not audit_only:
                d.update(prob_test=z["prob_test"], y_test=z["y_test"])
            regs[(base, seed)] = d
        return regs[(base, seed)]
    out = []
    for q in queries.values():
        if q["base"] not in bases:
            continue
        cls = q["classe_inicial"]
        st = "GO" if cls == "GO_imediato" else "NO-GO" if cls == "NO-GO_imediato" else \
            {"GO": "GO", "NO-GO": "NO-GO"}.get(truth.get(q["query_id"]), "desconhecida")
        w = q["testemunha_W2"]
        rule = choose_go_rule(go_rules[q["query_id"]]) if (st == "GO" and cls != "GO_imediato") else \
            ("triagem", {"x": w["x"], "t": w["t"], "V": q["L0"]})
        for lab in q["rotulos"]:
            c = A.cell_of(lab)
            if c["base"] not in bases:
                continue
            res = evaluate_cell(reg(c["base"], c["semente_celula"]), q, c, st, rule, Fraction(q["margem"]),
                                audit_only=audit_only)
            if res is not None:
                out.append(res)
    return out
