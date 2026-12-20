"""Analysis rules of the final evaluation (specification 011, Sections 9.2 to
9.4, 11.9 and 11.10). Pure functions over run and query records.

Outcome   a NO-GO counts when T- <= 600 s (the verifier inside the clock for
          the D-sub); a GO counts when T_any <= 600 s and the rule was
          checked. The field 'veredito' alone is never used.
Counting  by distinct query_id; inside a stratum the weight of a query is the
          number of its cells (rotulos) in that stratum.
Truth     events from GO with a checked rule, NO-GO with a verified proof (at
          any time) and complete enumerations; a NO-GO only reported by a
          solver gives no event.
Slope     log2 T- = alpha_family + beta m + eps, normal errors, right-censored
          at 600 s, by maximum likelihood; on the cohort of queries whose
          truth is NO-GO; bootstrap of paired blocks (base, rho, cell seed).
Frontier  per method and group (base, representation, rho): first level
          with a failure, frontier, levels without open queries, and the
          three situations of Section 11.10.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from fractions import Fraction

import numpy as np

LIMIT = 600.0
LABEL = re.compile(r"^(\S+) s(\d+) m=(\d+) (\S+) D=\d+ rho=(\d+)")


def cell_of(label: str) -> dict:
    m = LABEL.match(label)
    if not m:
        raise ValueError(f"unreadable label {label!r}")
    return {"base": m.group(1), "semente_celula": int(m.group(2)), "m": int(m.group(3)),
            "representacao": m.group(4), "rho": int(m.group(5))}


def fields(q: dict) -> dict:
    """Base, representation, rho, cell seed and m of a query: its own fields,
    else its first label, else neutral values (registries of the archive)."""
    keys = ("base", "representacao", "rho", "semente_celula", "m")
    if all(k in q for k in keys):
        return {k: q[k] if k in ("base", "representacao") else int(q[k]) for k in keys}
    try:
        c = cell_of(q["rotulos"][0])
    except (KeyError, IndexError, ValueError):
        c = {}
    return {"base": q.get("base", c.get("base", "?")), "representacao": q.get("representacao", c.get("representacao", "?")),
            "rho": int(q.get("rho", c.get("rho", 0))), "semente_celula": int(q.get("semente_celula", c.get("semente_celula", 0))),
            "m": int(q.get("m", c.get("m", 0)))}


def nogo(r: dict | None, limit: float = LIMIT) -> bool:
    if not r or r.get("veredito") != "NO-GO" or r.get("T_neg_s") is None or r["T_neg_s"] > limit:
        return False
    if ((r.get("metodo") or "").startswith("D-sub") or r.get("metodo") == "CERT-RAIZ") \
            and r.get("status_verificador") not in (None, "VALIDO"):
        return False
    return True


def go(r: dict | None, limit: float = LIMIT) -> bool:
    return bool(r and r.get("veredito") == "GO" and r.get("regra_GO") and r.get("T_qualquer_s") is not None
                and r["T_qualquer_s"] <= limit)


def decided(r: dict | None, limit: float = LIMIT) -> bool:
    return nogo(r, limit) or go(r, limit)


def truth_events(runs: list[dict]) -> list[dict]:
    """One event per (query, verdict, source); a reported NO-GO gives none."""
    ev = []
    for r in runs:
        v, q = r.get("veredito"), r.get("query_id")
        if v == "GO" and r.get("regra_GO"):
            ev.append({"query_id": q, "verdade": "GO", "fonte": r.get("metodo"), "garantia": "regra_conferida"})
        elif v == "NO-GO" and r.get("garantia") in ("prova_conferida", "enumeracao_completa"):
            ev.append({"query_id": q, "verdade": "NO-GO", "fonte": r.get("metodo"), "garantia": r["garantia"],
                       "dentro_de_600s": nogo(r)})
    ev.sort(key=lambda e: (e["query_id"], e["verdade"], str(e["fonte"]), e["garantia"]))
    return ev


def truth_of(events: list[dict]) -> dict:
    out = {}
    for e in events:
        prev = out.get(e["query_id"])
        if prev and prev != e["verdade"]:
            raise RuntimeError(f"conflicting truth for {e['query_id']}")
        out[e["query_id"]] = e["verdade"]
    return out


def write_jsonl(path: str, rows: list[dict]) -> str:
    text = "".join(json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n" for r in rows)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return hashlib.sha256(text.encode()).hexdigest()


def weight(q: dict, pred=None) -> int:
    """Cells of the query (its labels) that satisfy pred; all of them without pred."""
    return sum(1 for lab in q["rotulos"] if pred is None or pred(cell_of(lab)))


def by_query(runs: list[dict], methods=None, blocks=("principal", None)) -> dict:
    out = defaultdict(dict)
    for r in runs:
        if r.get("verdade_esperada") or r.get("metodo") == "SONDA":
            continue
        if r.get("bloco") not in blocks:
            continue
        if methods and r["metodo"] not in methods:
            continue
        if r["metodo"] in out[r["query_id"]] and r.get("bloco") == "principal":
            raise RuntimeError(f"two main-block runs of {r['metodo']} on {r['query_id']}")
        out[r["query_id"]][r["metodo"]] = r
    return out


def programmed(byq: dict, qid: str, method: str) -> bool:
    """A run that was not programmed has no result (Section 12, item 6): it is
    neither INCONCLUSIVO nor 600 s, and it enters no coverage. Every programmed
    run writes a record, failures included."""
    return method in byq.get(qid, {})


def coverage(byq, queries: dict, method: str, pred=None, outcome=nogo) -> Fraction | None:
    """Weighted share of the open queries of the stratum, among those on which
    the method was programmed, with the outcome; None if none was programmed."""
    num = den = 0
    for qid, q in queries.items():
        if q["classe_inicial"] != "aberta" or not programmed(byq, qid, method):
            continue
        w = weight(q, pred)
        if not w:
            continue
        den += w
        num += w * bool(outcome(byq[qid][method]))
    return Fraction(num, den) if den else None


def delta(byq, queries, base, a, b, pred=None) -> tuple:
    """(effect, C_a and C_b in P, C_a and C_b in R): half the sum over P and R; None if a cell is empty."""
    terms = {}
    for rep in ("P", "R"):
        def pr(c, rep=rep):
            return c["base"] == base and c["representacao"] == rep and (pred is None or pred(c))
        terms[rep] = (coverage(byq, queries, a, pr), coverage(byq, queries, b, pr))
    if any(x is None for t in terms.values() for x in t):
        return None, terms
    return sum((ca - cb) for ca, cb in terms.values()) / 2, terms


def overlap(byq, queries, a, b, pred=None) -> dict:
    """NO-GO counted by distinct query_id, on the queries where both methods were programmed."""
    both = [q for q in byq if q in queries and weight(queries[q], pred) and programmed(byq, q, a)
            and programmed(byq, q, b)]
    sa = {q for q in both if nogo(byq[q][a])}
    sb = {q for q in both if nogo(byq[q][b])}
    return {"consultas": len(both), "comuns": len(sa & sb), f"so_{a}": len(sa - sb), f"so_{b}": len(sb - sa),
            "uniao": len(sa | sb), a: len(sa), b: len(sb)}


# ------------------------------------------------------------------ slope

def _design(ms, fams):
    levels = sorted(set(fams))
    X = np.zeros((len(ms), 1 + len(levels)))
    X[:, 0] = ms
    for i, f in enumerate(fams):
        X[i, 1 + levels.index(f)] = 1.0
    return X


def _tobit(X, y, cens):
    from scipy.optimize import minimize
    from scipy.special import log_ndtr
    b0 = np.linalg.lstsq(X[~cens], y[~cens], rcond=None)[0] if (~cens).sum() >= X.shape[1] else \
        np.linalg.lstsq(X, y, rcond=None)[0]
    res0 = y[~cens] - X[~cens] @ b0
    s0 = max(float(np.std(res0)) if res0.size > 1 else 1.0, 0.3)

    def nll(t):
        b, s = t[:-1], math.exp(t[-1])
        z = (y - X @ b) / s
        return -(np.sum(-0.5 * z[~cens] ** 2 - math.log(s)) + np.sum(log_ndtr(-z[cens])))

    r = minimize(nll, np.concatenate([b0, [math.log(s0)]]), method="BFGS", options={"gtol": 1e-8, "maxiter": 2000})
    return float(r.x[0])


def slope(points: list[tuple], limit: float = LIMIT) -> dict:
    """points: (family, m, T or None for not decided). Families with decided
    runs at two or more values of m enter; returns the censored and the
    decided-only fixed-effect slopes."""
    fams = defaultdict(set)
    for f, m, t in points:
        if t is not None and t <= limit:
            fams[f].add(m)
    ok = {f for f, s in fams.items() if len(s) >= 2}
    pts = [(f, m, t) for f, m, t in points if f in ok]
    if not pts:
        return {"familias": 0, "consultas": 0, "censuradas": 0, "inclinacao": None, "inclinacao_decididas": None}
    cens = np.array([t is None or t > limit for _, _, t in pts])
    y = np.array([math.log2(limit) if c else math.log2(max(t, 1e-6)) for (_, _, t), c in zip(pts, cens)])
    X = _design(np.array([m for _, m, _ in pts], float), [f for f, _, _ in pts])
    dec = float(np.linalg.lstsq(X[~cens], y[~cens], rcond=None)[0][0])
    tob = _tobit(X, y, cens) if cens.any() else dec
    return {"familias": len(ok), "consultas": len(pts), "censuradas": int(cens.sum()), "inclinacao": tob,
            "inclinacao_decididas": dec}


def bootstrap(points, block_of, reps: int = 300, seed: int = 0, min_blocks: int = 6, draws: list | None = None) -> dict:
    """Percentile interval from resampling whole paired blocks (base, rho, cell
    seed: both representations and every m). points is a list, or a dict
    method -> list; with a dict, every method uses the same drawn blocks in each
    replicate. No interval below min_blocks. draws, if a list, receives the
    blocks drawn in each replicate (tests)."""
    single = not isinstance(points, dict)
    by_method = {None: points} if single else points
    blocks = defaultdict(lambda: defaultdict(list))
    for mth, pts in by_method.items():
        for p in pts:
            blocks[block_of(p[0])][mth].append(p)
    keys = sorted(blocks)
    if len(keys) < min_blocks:
        out = {mth: {"blocos": len(keys), "intervalo": None} for mth in by_method}
        return out[None] if single else out
    rng = np.random.default_rng(seed)
    vals = defaultdict(list)
    for _ in range(reps):
        pick = rng.integers(0, len(keys), size=len(keys))
        if draws is not None:
            draws.append([keys[i] for i in pick])
        for mth in by_method:
            sample = []
            for k, i in enumerate(pick):
                sample += [((k, f), m, t) for f, m, t in blocks[keys[i]][mth]]
            s = slope(sample)["inclinacao"]
            if s is not None:
                vals[mth].append(s)
    out = {}
    for mth in by_method:
        v = vals[mth]
        iv = [float(x) for x in np.percentile(v, [2.5, 97.5])] if v else None
        out[mth] = {"blocos": len(keys), "intervalo": iv, "reamostras": len(v)}
    return out[None] if single else out


def block_of(family: tuple) -> tuple:
    """Paired block of a family (base, representation, rho, cell seed)."""
    return (family[0], family[2], family[3])


# ------------------------------------------------------------------ frontier

def frontier(byq: dict, queries: dict, method: str, max_m: int | None = None) -> dict:
    """Per group (base, representation, rho): levels, first failure, frontier and situation."""
    groups = defaultdict(lambda: defaultdict(list))
    for qid, q in queries.items():
        if q["classe_inicial"] != "aberta":
            continue
        if (max_m is not None and fields(q)["m"] > max_m) or not programmed(byq, qid, method):
            continue
        f = fields(q)
        groups[(f["base"], f["representacao"], f["rho"])][f["m"]].append(qid)
    out = {}
    for g, lv in groups.items():
        levels = sorted(lv)
        first_fail = next((m for m in levels if not all(decided(byq.get(qid, {}).get(method)) for qid in lv[m])), None)
        if first_fail is None:
            out[g] = {"situacao": "complete coverage up to the last level", "ultimo_nivel": levels[-1],
                      "fronteira": None, "primeira_falha": None}
        elif first_fail == levels[0]:
            out[g] = {"situacao": "failure at the first eligible level", "fronteira": f"below {first_fail}",
                      "primeira_falha": first_fail}
        else:
            out[g] = {"situacao": "frontier", "fronteira": max(m for m in levels if m < first_fail),
                      "primeira_falha": first_fail}
        out[g]["niveis_com_abertas"] = levels
    return out


def family_of(q: dict) -> tuple:
    f = fields(q)
    return (f["base"], f["representacao"], f["rho"], f["semente_celula"])


def slope_points(byq: dict, queries: dict, method: str, truth: dict, unknown: bool = False, pred=None) -> list:
    """Cohort: open queries whose truth is NO-GO (plus unknown truth when
    unknown=True). T is the time of a counted NO-GO, None otherwise."""
    pts = []
    for qid, q in queries.items():
        if q["classe_inicial"] != "aberta" or (pred and not pred(q)):
            continue
        t = truth.get(qid)
        if not (t == "NO-GO" or (unknown and t is None)):
            continue
        r = byq.get(qid, {}).get(method)
        if r is None:
            continue
        pts.append((family_of(q), fields(q)["m"], r["T_neg_s"] if nogo(r) else None))
    return pts


def slope_report(byq, queries, method, truth, pred=None, reps=300) -> dict:
    pts = slope_points(byq, queries, method, truth, pred=pred)
    sens = slope_points(byq, queries, method, truth, unknown=True, pred=pred)
    cohort = {qid for qid, q in queries.items() if q["classe_inicial"] == "aberta" and (not pred or pred(q))}
    unknown = sum(1 for q in cohort if q not in truth)
    out = {"coorte": slope(pts), "sensibilidade": slope(sens),
           "bootstrap": bootstrap(pts, block_of, reps=reps),
           "consultas_sem_verdade": unknown, "consultas_abertas": len(cohort)}
    out["so_descritiva"] = bool(cohort) and unknown * 3 > len(cohort)
    return out


# ------------------------------------------------------------------ GO by representation (PO-D49)

def cell_key(label: str) -> tuple:
    c = cell_of(label)
    return (c["base"], c["semente_celula"], c["m"], c["rho"])


def query_status(q: dict, truth: dict, byq: dict, operational: bool) -> str:
    """GO, NO-GO or unknown for one query. Immediate classes of the screening
    count in both readings. truth (operational=False): any established verdict
    at the cut-off; operational: a counted outcome within 600 s of any
    programmed method of the main block."""
    cls = q["classe_inicial"]
    if cls == "GO_imediato":
        return "GO"
    if cls == "NO-GO_imediato":
        return "NO-GO"
    if not operational:
        return truth.get(q["query_id"], "desconhecida")
    rs = byq.get(q["query_id"], {}).values()
    if any(go(r) for r in rs):
        return "GO"
    if any(nogo(r) for r in rs):
        return "NO-GO"
    return "desconhecida"


def go_by_representation(queries: dict, truth: dict, byq: dict, operational: bool = False, bases=None) -> dict:
    """Section 11.12 (PO-D49): per grid cell (dataset, cell seed, m, rho) the
    status in B, P and R; only cells present in the three representations with
    the same K enter; cells whose K differs are counted apart."""
    cells = defaultdict(dict)
    for q in queries.values():
        for lab in q["rotulos"]:
            k = cell_key(lab)
            if bases is not None and k[0] not in bases:
                continue
            cells[k][cell_of(lab)["representacao"]] = (query_status(q, truth, byq, operational), q.get("K"))
    full = {k: v for k, v in cells.items() if set(v) == {"B", "P", "R"}}
    same_k = {k: {r: s for r, (s, _) in v.items()} for k, v in full.items() if len({kk for _, kk in v.values()}) == 1}
    out = {"celulas": len(same_k), "celulas_K_diferente": len(full) - len(same_k),
           "celulas_incompletas": len(cells) - len(full), "por_representacao": {}, "pares": {}, "uniao": {}}
    n = len(same_k)
    for rep in "BPR":
        c = Counter(v[rep] for v in same_k.values())
        out["por_representacao"][rep] = {"GO": c["GO"], "NO-GO": c["NO-GO"], "desconhecida": c["desconhecida"],
                                         "fracao_GO_intervalo": None if not n else
                                         [c["GO"] / n, (c["GO"] + c["desconhecida"]) / n]}
    for a, b in (("B", "P"), ("B", "R"), ("P", "R")):
        c = Counter()
        for v in same_k.values():
            sa, sb = v[a], v[b]
            if "desconhecida" in (sa, sb):
                c["alguma_desconhecida"] += 1
            elif sa == "GO" and sb == "GO":
                c["ambos"] += 1
            elif sa == "GO":
                c[f"so_{a}"] += 1
            elif sb == "GO":
                c[f"so_{b}"] += 1
            else:
                c["nenhum"] += 1
        out["pares"][f"{a}x{b}"] = dict(c)
    u = Counter()
    for v in same_k.values():
        s = set(v.values())
        u["GO_em_alguma"] += "GO" in s
        u["GO_so_fora_de_B"] += v["B"] != "GO" and "GO" in (v["P"], v["R"])
        u["todas_NO-GO"] += s == {"NO-GO"}
    out["uniao"] = dict(u)
    return out



def common_support_slope(byq, queries, truth, a: str, b: str, pred=None, reps: int = 1000) -> dict:
    """Section 11.10: slopes of a and b on the families where both close
    queries at two or more values of m, with the ratio a / b; the interval
    resamples the same paired blocks for both methods in every replicate."""
    pts = {mth: slope_points(byq, queries, mth, truth, pred=pred) for mth in (a, b)}

    def ok(p):
        fams = defaultdict(set)
        for f, m, t in p:
            if t is not None and t <= LIMIT:
                fams[f].add(m)
        return {f for f, ms in fams.items() if len(ms) >= 2}
    common = ok(pts[a]) & ok(pts[b])
    cp = {mth: [p for p in pts[mth] if p[0] in common] for mth in pts}
    est = {mth: slope(cp[mth]) for mth in cp}
    keys = sorted({block_of(f) for f in common})
    out = {"familias": len(common), "blocos": len(keys), "estimativas": est, "razao": None, "intervalo_razao": None,
           "intervalos": {a: None, b: None}}
    if est[a]["inclinacao"] is not None and est[b]["inclinacao"]:
        out["razao"] = est[a]["inclinacao"] / est[b]["inclinacao"]
    if len(keys) >= 6 and out["razao"] is not None:
        blocks = defaultdict(lambda: defaultdict(list))
        for mth, pp in cp.items():
            for x in pp:
                blocks[block_of(x[0])][mth].append(x)
        rng = np.random.default_rng(0)
        vals = defaultdict(list)
        for _ in range(reps):
            pick = rng.integers(0, len(keys), size=len(keys))
            sv = {}
            for mth in cp:
                sample = []
                for k, i in enumerate(pick):
                    sample += [((k, f), mm, t) for f, mm, t in blocks[keys[i]][mth]]
                sv[mth] = slope(sample)["inclinacao"]
            if sv[a] is not None and sv[b]:
                vals[a].append(sv[a])
                vals[b].append(sv[b])
                vals["r"].append(sv[a] / sv[b])
        if vals["r"]:
            pc = lambda v: [float(x) for x in np.percentile(v, [2.5, 97.5])]
            out["intervalos"] = {a: pc(vals[a]), b: pc(vals[b])}
            out["intervalo_razao"] = pc(vals["r"])
            out["reamostras"] = len(vals["r"])
    return out


def composition(queries: dict, events: list[dict], byq: dict, bases) -> dict:
    """Section 11.9 (PO-D44): seven lines by distinct query and by planned cell
    (weights), each query counted once by its strongest guarantee."""
    ev = defaultdict(list)
    for e in events:
        ev[e["query_id"]].append(e)
    lines = ("immediate GO", "GO in the runs (checked rule)", "NO-GO with prova_conferida",
             "NO-GO with enumeracao_completa", "NO-GO only reported by a solver",
             "immediate NO-GO with a root certificate", "immediate NO-GO without an archived certificate",
             "unknown truth")
    q_cnt, c_cnt = Counter(), Counter()
    for k, q in queries.items():
        if q["base"] not in bases:
            continue
        cls, evs = q["classe_inicial"], ev.get(k, [])
        if cls == "GO_imediato":
            line = lines[0]
        elif cls == "NO-GO_imediato":
            line = lines[5] if any(e["garantia"] == "prova_conferida" for e in evs) else lines[6]
        elif any(e["verdade"] == "GO" for e in evs):
            line = lines[1]
        elif any(e["garantia"] == "prova_conferida" for e in evs):
            line = lines[2]
        elif any(e["garantia"] == "enumeracao_completa" for e in evs):
            line = lines[3]
        elif any((r.get("veredito") == "NO-GO") for r in byq.get(k, {}).values()):
            line = lines[4]
        else:
            line = lines[7]
        q_cnt[line] += 1
        c_cnt[line] += sum(1 for lab in q["rotulos"] if cell_of(lab)["base"] in bases)
    out = {"linhas": lines, "consultas": dict(q_cnt), "celulas": dict(c_cnt)}
    for unit, cnt in (("consultas", q_cnt), ("celulas", c_cnt)):
        n = sum(cnt.values())
        no = sum(cnt[x] for x in lines[2:4] + lines[5:7])
        unk = cnt[lines[7]] + cnt[lines[4]]
        out[f"fracao_NOGO_{unit}"] = None if not n else [no / n, (no + unk) / n]
    return out
