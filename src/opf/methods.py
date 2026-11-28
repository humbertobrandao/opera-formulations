"""Campaign methods of the study of 24/11/2026: two external proposals written
again in our code from their descriptions (no code of the authors is used).

Method 1 ("200 to 1,024 classifiers"):
  M1-BLOCK-R   block tabu search, random blocks
  M1-BLOCK-G   block tabu search, guided blocks
  M1-MARGIN    margin LP with rounding, then guided blocks with the time left
  M1-CARD      band bound with affine majorants (exact head q <= 2, tail q >= 3)
Method 2 ("Jensen, pairs and triples"):
  M2-RELINK    path relinking towards archived selections and exact radius-2 ball
  M2-JENSEN    band bound with positive-part majorants, then pairs, then triples

The four primal methods start from the same point: the best of the frozen W2
witness and the archive of W2 witnesses of the same register. A GO is checked
again here, V(x, t) >= K + 1 straight from the definition. A NO-GO needs U <= K
and the certificate recomputed by slab.verify; the bound methods also record
the smallest cost from which the certified bound implies NO-GO for every
larger cost (the cost extension of both proposals).
"""

from __future__ import annotations

import time

import numpy as np

PRIMAL = ("M1-BLOCK-R", "M1-BLOCK-G", "M1-MARGIN", "M2-RELINK")
BOUNDS = ("M1-CARD", "M2-JENSEN")
PRIMAL3 = ("M3-EDITS", "M3-PORTFOLIO")
BOUNDS3 = ("M3-PAIRING",)
PRIMAL_FINAL = ("M3-EDITS", "M3-PORTFOLIO", "M5-BALL3", "SMOOTH-OPF")
BOUNDS_FINAL = ("M3-PAIRING", "M4-PAIRJ", "M5-LIFT", "D-sub-SPARSE")
ALL = PRIMAL + BOUNDS
ALL3 = PRIMAL3 + BOUNDS3
FAMILY = {"M1-BLOCK-R": "metodo1", "M1-BLOCK-G": "metodo1", "M1-MARGIN": "metodo1", "M1-CARD": "metodo1",
          "M2-RELINK": "metodo2", "M2-JENSEN": "metodo2", "M3-EDITS": "metodo3", "M3-PORTFOLIO": "metodo3",
          "M3-PAIRING": "metodo3", "M4-PAIRJ": "metodo4", "M5-LIFT": "metodo5", "M5-BALL3": "metodo5",
          "D-sub-SPARSE": "metodo5", "SMOOTH-OPF": "suavizada", "E0-T": "enumeracao"}
STAGES = {"M1-CARD": ("affine",), "M2-JENSEN": ("hinge", "pairs", "triples"),
          "M5-LIFT": ("hinge", "pairs", "triples")}


def _base(method, q, budget, seed):
    return {"metodo": method, "familia": FAMILY[method], "query_id": q["query_id"], "semente": int(seed),
            "orcamento_s": float(budget), "K": int(q["K"]), "L0": int(q["L0"]), "veredito": "INCONCLUSIVO",
            "T_neg_s": None, "T_qualquer_s": None, "falha": None}


def cost_extension(prof, U: int) -> int | None:
    """Smallest integer cost a >= current a from which U (certified at the
    current cost a = h, b = 1) implies NO-GO for every larger cost, with
    K(a) >= a N+ - N- + floor(n (a + 1) / 100). None when b != 1."""
    pay = prof.payoffs
    if int(pay.b) != 1:
        return None
    h = int(pay.a)
    Np, n = int(prof.n_cases_pos), int(prof.n_cases)
    Nm = n - Np
    num = 100 * (U - h * Np + Nm)
    return max(h, -(-num // n) - 1)


def run_primal(method, prof, q, queries, budget, seed) -> dict:
    from . import localsearch as ls
    t0 = time.perf_counter()
    deadline = t0 + budget
    rec = _base(method, q, budget, seed)
    rng = np.random.default_rng(seed)
    tr = ls.Tracker(prof, int(q["K"]), t0)
    st = ls.start(prof, q, queries, tr)
    if st["L_W2"] != int(q["L0"]):
        rec["falha"] = f"W2 value {st['L_W2']} differs from the registry {q['L0']}"
        return rec
    rec.update(L_W2=st["L_W2"], L_arquivo=st["L_arquivo"], tamanho_arquivo=st["tamanho_arquivo"])
    info = {}
    if not tr.go:
        if method == "M1-BLOCK-R":
            info = ls.block_search(prof, tr.x, tr, deadline, rng, "random")
        elif method == "M1-BLOCK-G":
            info = ls.block_search(prof, tr.x, tr, deadline, rng, "guided")
        elif method == "M1-MARGIN":
            info = ls.margin_starts(prof, tr, deadline, rng)
            if not tr.go:
                info["bloco"] = ls.block_search(prof, tr.x, tr, deadline, rng, "guided")
        elif method == "M2-RELINK":
            info = ls.relink_search(prof, st["guias"], tr, deadline)
        elif method == "M5-BALL3":
            info = ls.ball_search(prof, tr, deadline, radius=3)
        elif method == "SMOOTH-OPF":
            from . import smooth
            info = smooth.run(prof, tr, deadline, rng)
        elif method in ("M3-EDITS", "M3-PORTFOLIO"):
            from . import portfolio
            info = portfolio.run(prof, tr, st["guias"], deadline, rng, full=method == "M3-PORTFOLIO")
    sec = time.perf_counter() - t0
    x = tr.x
    v = int(prof.w[(prof.A @ x) >= tr.t].sum())
    rec.update(L=v, melhoria=v - st["L_W2"], estagio_melhor=tr.stage, t_total_s=sec, detalhes=info,
               rastro=tr.trace[-20:], dentro_do_orcamento=sec <= budget + 1.0)
    if v != tr.best:
        rec["falha"] = f"recomputed value {v} differs from the search value {tr.best}"
    elif v >= int(q["K"]) + 1:
        rec.update(veredito="GO", regra_GO={"x": [int(e) for e in x], "t": int(tr.t), "valor": v},
                   T_qualquer_s=tr.t_go, estagio_GO=tr.stage)
    return rec


def run_bound(method, prof, q, budget, seed, cert_dir, job_id) -> dict:
    import gzip
    import json
    import os

    from . import slab
    t0 = time.perf_counter()
    rec = _base(method, q, budget, seed)
    K = int(q["K"])
    r = slab.bound(prof, K, STAGES[method], time_limit=budget, lift_share=0.4 if method == "M5-LIFT" else 0.0)
    t1 = time.perf_counter()
    ver = slab.verify(prof, r["certificado"])
    t_ver = time.perf_counter() - t1
    total = time.perf_counter() - t0
    U = r["U"]
    rec.update({k: v for k, v in r.items() if k != "certificado"})
    rec.update(U=U, t_busca_s=t1 - t0, t_verificacao_s=t_ver, t_total_s=total,
               verificacao=ver, H_mon=q.get("limite_global"), L=int(q["L0"]),
               custo_a_partir_do_qual_NO_GO=(cost_extension(prof, ver["U"]) if ver.get("valido") else None))
    if not ver.get("valido") or ver["U"] > U:
        rec["falha"] = f"certificate rejected: {ver}"
        return rec
    if U <= K:
        rec.update(veredito="NO-GO", T_neg_s=total, dentro_do_orcamento=total <= budget)
        cert = dict(r["certificado"])
        cert["faixas"] = [{k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in b.items()}
                          for b in cert["faixas"]]
        with gzip.open(os.path.join(cert_dir, f"{job_id}-{method}.json.gz"), "wt") as fh:
            json.dump(cert, fh)
    else:
        rec["dentro_do_orcamento"] = total <= budget + 60.0
    return rec


def run_pairing(prof, q, budget, seed, cert_dir, job_id, method="M3-PAIRING") -> dict:
    import gzip
    import json
    import os

    from . import pairing, slab
    t0 = time.perf_counter()
    rec = _base(method, q, budget, seed)
    K = int(q["K"])
    hv = slab.head(prof)["valor"] if prof.m >= 3 else None
    share = 0.6 if method == "M4-PAIRJ" else 1.0
    r = pairing.bound(prof, K, time_limit=max(1.0, share * budget - (time.perf_counter() - t0)), head_value=hv)
    if method == "M4-PAIRJ" and r["certificado"] and hv is not None and r["U"] > K:
        c = pairing.contrast_bound(prof, r["certificado"], K, hv)
        r["U_M3"] = r["U"]
        r.update(c)
        r["U"] = min(r["U"], c["U_contraste"])
        r["certificado"]["U_pareamento"] = r["certificado"]["U"]
        r["certificado"]["contraste"] = True
    t1 = time.perf_counter()
    if r["certificado"] and r["certificado"].get("contraste"):
        ver = pairing.verify_contrast(prof, r["certificado"], K, hv, r["U"])
    else:
        ver = pairing.verify(prof, r["certificado"]) if r["certificado"] else {"valido": True, "U": r["U"]}
    t_ver = time.perf_counter() - t1
    total = time.perf_counter() - t0
    U = r["U"]
    rec.update({k: v for k, v in r.items() if k != "certificado"})
    rec.update(U=U, U_cabeca=hv, U_q1=(r["certificado"] or {}).get("U_q1"), U_q3=(r["certificado"] or {}).get("U_q3"),
               t_busca_s=t1 - t0, t_verificacao_s=t_ver, t_total_s=total, verificacao=ver,
               H_mon=q.get("limite_global"), L=int(q["L0"]),
               custo_a_partir_do_qual_NO_GO=(cost_extension(prof, ver["U"]) if ver.get("valido") else None))
    if not ver.get("valido") or ver["U"] > U:
        rec["falha"] = f"certificate rejected: {ver}"
        return rec
    if U <= K:
        rec.update(veredito="NO-GO", T_neg_s=total, dentro_do_orcamento=total <= budget)
        with gzip.open(os.path.join(cert_dir, f"{job_id}-{method}.json.gz"), "wt") as fh:
            json.dump(r["certificado"], fh)
    else:
        rec["dentro_do_orcamento"] = total <= budget + 60.0
    return rec


def run(method, prof, q, queries, budget, seed, cert_dir, job_id) -> dict:
    if method in ("M3-PAIRING", "M4-PAIRJ"):
        return run_pairing(prof, q, budget, seed, cert_dir, job_id, method)
    if method in PRIMAL or method in PRIMAL3 or method in ("M5-BALL3", "SMOOTH-OPF"):
        return run_primal(method, prof, q, queries, budget, seed)
    if method in BOUNDS or method == "M5-LIFT":
        return run_bound(method, prof, q, budget, seed, cert_dir, job_id)
    raise ValueError(method)


def enumeration_queries(queries: list[dict]) -> list[dict]:
    return [q for q in plan_queries(queries) if int(q.get("m") or 0) == 20]


def plan_queries(queries: list[dict]) -> list[dict]:
    """Every open query of the pilot (B, P and R)."""
    return [q for q in sorted(queries, key=lambda q: q["query_id"]) if q["classe_inicial"] == "aberta"]
