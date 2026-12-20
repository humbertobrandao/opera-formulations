"""Short study of the improvement proposals for the hard pilot queries
(23/11/2026; plan 009 unchanged unless an improvement works).

  study-select   fixes, before any new run, the test set: hard queries (open in
                 Taiwan P/R with no known answer after the pilot confrontation),
                 two per (m, rho) group, plus controls already proved NO-GO
  DIAG-RAIZ      root bounds: H_int, H_mon and the cover LP by cutting planes
                 (heuristic separation, at most 5,000 pairs per round): every
                 value is a valid upper bound; distance to K over time
  DIAG-ESTRUTURA column structure: constant columns after subtracting the column
                 minimum, classes of equivalent columns, precedences by contrast
                 (min_p (A_pj - A_pk) >= max_n (A_nj - A_nk)), longest chain
"""

from __future__ import annotations

import json
import time
from collections import defaultdict

import numpy as np

from .bounds import h_int


def known_truth(runs: list[dict]) -> dict:
    """query_id -> 'GO' | 'NO-GO' | None from the campaign records."""
    out = {}
    for r in runs:
        q = r.get("query_id")
        if r.get("veredito") == "GO" and r.get("regra_GO"):
            out[q] = "GO"
        elif (r.get("veredito") == "NO-GO" and r.get("T_neg_s") is not None and r["T_neg_s"] <= 600
              and (not r["metodo"].startswith("D-sub") or r.get("status_verificador") == "VALIDO")):
            out.setdefault(q, "NO-GO")
    return out


def select(queries: list[dict], runs: list[dict], seed: int, per_group: int = 2, extra_group=(20, 1),
           extra: int = 2, controls: int = 4) -> dict:
    truth = known_truth(runs)
    rng = np.random.default_rng(seed)
    hard, ctrl = defaultdict(list), []
    for q in sorted(queries, key=lambda q: q["query_id"]):
        if q["classe_inicial"] != "aberta" or q["base"] != "taiwan" or q["representacao"] not in ("P", "R"):
            continue
        t = truth.get(q["query_id"])
        if t is None:
            hard[(q["m"], q["rho"])].append(q)
        elif t == "NO-GO":
            ctrl.append(q)
    chosen = []
    for key in sorted(hard):
        group = hard[key]
        want = per_group + (extra if key == tuple(extra_group) else 0)
        # alternate P and R as far as the group allows
        P = [q for q in group if q["representacao"] == "P"]
        R = [q for q in group if q["representacao"] == "R"]
        rng.shuffle(P)
        rng.shuffle(R)
        pick = []
        while len(pick) < want and (P or R):
            for lst in (P, R):
                if lst and len(pick) < want:
                    pick.append(lst.pop())
        chosen += [dict(q, grupo=f"dificil m={key[0]} rho={key[1]}") for q in pick]
    rng.shuffle(ctrl)
    cP = [q for q in ctrl if q["representacao"] == "P"][: controls // 2]
    cR = [q for q in ctrl if q["representacao"] == "R"][: controls - len(cP)]
    chosen += [dict(q, grupo="controle NO-GO") for q in cP + cR]
    return {"semente": seed, "consultas": [{"query_id": q["query_id"], "grupo": q["grupo"],
                                              "rotulo": q["rotulos"][0]} for q in chosen]}


def diag_regions(prof, K: int, witness_x, fractions=(0.5, 0.75, 0.9), seed: int = 0,
                 time_limit: float = 300.0, max_pairs: int = 5000) -> list[dict]:
    """Pair bound against the cover LP in regions deeper in the tree: a random
    subset of a fraction of the columns fixed at the witness values."""
    from . import p3
    from .bounds import h_par
    from .pairs import PairState
    rng = np.random.default_rng(seed)
    m = prof.m
    out = []
    for fr in fractions:
        cols = sorted(rng.choice(m, size=max(1, int(round(fr * m))), replace=False).tolist())
        F1 = [j for j in cols if witness_x[j] == 1]
        F0 = [j for j in cols if witness_x[j] == 0]
        st = PairState(prof)
        for j in F1:
            st.fix(j, 1)
        for j in F0:
            st.fix(j, 0)
        hp, _, f = h_par(st)
        ip, i_n = np.nonzero(f)
        support = (st.pos_index[ip], st.neg_index[i_n])
        hi = h_int(prof, F1, F0)
        lp = p3.lp3_reference(prof, F1, F0, backend="highs", time_limit=time_limit, max_pairs=max_pairs, mode=1,
                              extra_pairs=support)
        out.append({"fracao_fixada": fr, "colunas_fixadas": len(cols), "K": int(K), "H_int": int(hi),
                    "H_par": int(hp), "LP_coberturas": lp.get("valor"), "LP_rodadas": lp["rodadas"],
                    "LP_tempo_s": lp.get("t_total_s"), "par_fecha": hp <= K,
                    "LP_fecha": lp.get("valor") is not None and lp["valor"] <= K + 1 - 1e-6})
    return out


def diag_root(prof, K: int, h_mon: int | None, time_limit: float = 1800.0, max_pairs: int = 5000,
              witness_x=None) -> dict:
    from . import p3
    t = time.perf_counter()
    hi = h_int(prof, [], [])
    t_int = time.perf_counter() - t
    lp = p3.lp3_reference(prof, (), (), backend="highs", time_limit=time_limit, max_pairs=max_pairs, mode=1)
    val = lp.get("valor")
    out = {"K": int(K), "H_livre": int(prof.h_free), "H_int": int(hi), "t_H_int_s": t_int, "H_mon": h_mon,
           "LP_coberturas": val, "LP_rodadas": lp["rodadas"], "LP_cortes": lp["cortes"],
           "LP_tempo_s": lp.get("t_total_s"), "LP_estado": lp["estado"],
           "LP_trajetoria": lp.get("trajetoria", [])[-40:]}
    if h_mon is not None and val is not None:
        out["distancia_H_mon"] = h_mon - K
        out["distancia_LP"] = val - K
        out["fracao_da_distancia_eliminada"] = (h_mon - val) / max(1e-9, h_mon - K)
    if witness_x is not None:
        out["regioes"] = diag_regions(prof, K, witness_x, time_limit=min(300.0, time_limit), max_pairs=max_pairs)
    return out


def diag_structure(prof) -> dict:
    A = prof.A.astype(np.int64)
    m = prof.m
    B = A - A.min(axis=0, keepdims=True)
    const = int((B.max(axis=0) == 0).sum())
    keys = {}
    for j in range(m):
        keys.setdefault(B[:, j].tobytes(), []).append(j)
    classes = [v for v in keys.values()]
    pos, neg = prof.w > 0, prof.w < 0
    prec = np.zeros((m, m), dtype=bool)
    if pos.any() and neg.any():
        for j in range(m):
            dj = A[:, [j]] - A                        # (N, m): A_gj - A_gk
            lo = dj[pos].min(axis=0)
            hi = dj[neg].max(axis=0)
            prec[j] = lo >= hi
        np.fill_diagonal(prec, False)
    strict = prec & ~prec.T
    # longest chain in the strict precedence order (a DAG)
    order = np.argsort(-strict.sum(axis=1))
    longest = np.ones(m, dtype=int)
    changed = True
    while changed:
        changed = False
        for j in range(m):
            for k in np.flatnonzero(strict[j]):
                if longest[k] < longest[j] + 1 and longest[j] + 1 <= m:
                    longest[k] = longest[j] + 1
                    changed = True
    return {"m": m, "colunas_constantes": const, "classes_equivalentes": len(classes),
            "maior_classe": max(len(c) for c in classes) if classes else 0,
            "precedencias": int(prec.sum()), "precedencias_estritas": int(strict.sum()),
            "colunas_com_alguma_precedencia": int((prec.any(axis=0) | prec.any(axis=1)).sum()),
            "maior_cadeia": int(longest.max()) if m else 0}
