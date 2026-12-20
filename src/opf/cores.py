"""Test of the joint-core methods of the external scaling package on the pilot
queries (24/11/2026; plan 009 unchanged unless a method works).

The package (opera_iii_escala, delivered as a zip) is kept outside the
repository, in data/external/opera_iii_escala, and imported from there; every
record carries the SHA-256 of its Python sources. Three timed methods start
from the frozen W2 witness of the query:

  SMOOTH       smoothed utility search (sigmoid, L-BFGS-B) with integer
               re-evaluation of every candidate; can only give GO
  CORE-DIRECT  joint cores from the pair closure (initial phase), then cores
               separated directly against the cheapest error cover; certified
               packing bound checked by the package verifier in a separate
               process; NO-GO when the bound is at most K
  CORE-CERT    the integrated certified core search: cores, exact error-space
               branch and bound, new cores from candidate error patterns; a
               NO-GO proof is checked by the package verifier in a separate
               process

A GO is re-evaluated here on the integer profiles (V(x, t) >= K + 1) before it
is recorded. Profiles never have zero weight, so the instance passes as is.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np

EXTERNAL_DIR = os.environ.get("OPF_CORES_DIR", "data/external/opera_iii_escala")
CORE_METHODS = ("SMOOTH", "CORE-DIRECT", "CORE-CERT")


def package_hash(path: str = EXTERNAL_DIR) -> str:
    h = hashlib.sha256()
    for name in sorted(os.listdir(path)):
        if name.endswith(".py"):
            h.update(name.encode())
            with open(os.path.join(path, name), "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def _import(path: str = EXTERNAL_DIR):
    path = os.path.abspath(path)
    if not os.path.isfile(os.path.join(path, "certified_core_search.py")):
        raise FileNotFoundError(f"the scaling package is not in {path}")
    if path not in sys.path:
        sys.path.insert(0, path)
    import certified_core_search
    import core_bounds
    import core_certificate_io
    import cover_guided_oracle
    import smooth_primal
    return {"ccs": certified_core_search, "cb": core_bounds, "cio": core_certificate_io,
            "cgo": cover_guided_oracle, "sp": smooth_primal, "dir": path}


def arrays(prof):
    A = np.ascontiguousarray(prof.A, dtype=np.int64)
    w = np.ascontiguousarray(prof.w, dtype=np.int64)
    if np.any(w == 0):
        raise ValueError("profiles with zero weight")
    return A, w


def rule_value(A, w, x, t) -> int:
    s = A @ np.asarray(x, dtype=np.int64)
    return int(w[s >= int(t)].sum())


def best_threshold(A, w, x) -> tuple[int, int]:
    """max_t V(x, t) by sorting the scores (ties kept together)."""
    s = A @ np.asarray(x, dtype=np.int64)
    order = np.argsort(-s, kind="stable")
    ss, ww = s[order], w[order]
    csum = np.cumsum(ww)
    last = np.r_[ss[1:] != ss[:-1], True]       # end of each tie block
    vals = csum[last]
    k = int(np.argmax(vals))
    best, t = int(vals[k]), int(ss[last][k])
    return (best, t) if best > 0 else (0, int(s.max()) + 1)


def _verify(pkg, module: str, cert_path: str, A, w) -> tuple[dict, float]:
    """Run the package verifier in a separate process on a separate copy of the instance."""
    t = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        inst = os.path.join(tmp, "instance.json")
        with open(inst, "w") as fh:
            json.dump({"A": A.tolist(), "w": w.tolist()}, fh)
        out = subprocess.run([sys.executable, "-S", os.path.join(pkg["dir"], module), "--certificate", cert_path,
                              "--instance", inst], capture_output=True, text=True)
    if out.returncode != 0:
        return {"valid": False, "erro": out.stderr[-2000:]}, time.perf_counter() - t
    return json.loads(out.stdout), time.perf_counter() - t


def _base(method, query, budget, seed) -> dict:
    return {"metodo": method, "query_id": query["query_id"], "semente": int(seed), "orcamento_s": float(budget),
            "K": int(query["K"]), "L0": int(query["L0"]), "veredito": "INCONCLUSIVO", "T_neg_s": None,
            "T_qualquer_s": None, "pacote_sha256": package_hash(), "falha": None}


def _go(rec, A, w, K, x, t, seconds, budget):
    v = rule_value(A, w, x, t)
    if v >= K + 1:
        rec.update(veredito="GO", regra_GO={"x": [int(e) for e in x], "t": int(t), "valor": v},
                   T_qualquer_s=seconds, dentro_do_orcamento=seconds <= budget)
    return v


def run_smooth(prof, query, budget, seed=0) -> dict:
    pkg = _import()
    t0 = time.perf_counter()
    A, w = arrays(prof)
    K, x0 = int(query["K"]), np.asarray(query["testemunha_W2"]["x"], dtype=np.int64)
    rec = _base("SMOOTH", query, budget, seed)
    L0 = best_threshold(A, w, x0)[0]
    if L0 != int(query["L0"]):
        rec["falha"] = f"W2 value {L0} differs from the registry {query['L0']}"
        return rec
    r = pkg["sp"].solve_smooth_primal(A, w, K, budget, x0, seed=seed)
    sec = time.perf_counter() - t0
    v = _go(rec, A, w, K, r["x"], r["t"], sec, budget)
    rec.update(L=v, melhoria=v - L0, t_total_s=sec, partidas=r["smooth_starts"], estagios=r["smooth_stages"],
               avaliacoes_inteiras=r["rounding_exact_evaluations"], buscas_locais=r["local_calls"],
               dentro_do_orcamento=rec.get("dentro_do_orcamento", sec <= budget + 1.0))
    return rec


def run_direct(prof, query, budget, seed, cert_dir, job_id, initial_s=60.0) -> dict:
    pkg = _import()
    t0 = time.perf_counter()
    A, w = arrays(prof)
    K, x0 = int(query["K"]), np.asarray(query["testemunha_W2"]["x"], dtype=np.int64)
    rec = _base("CORE-DIRECT", query, budget, seed)
    L0 = best_threshold(A, w, x0)[0]
    if L0 != int(query["L0"]):
        rec["falha"] = f"W2 value {L0} differs from the registry {query['L0']}"
        return rec
    t1 = time.perf_counter()
    src = pkg["cb"].core_bound(A, w, time_limit=initial_s, max_rounds=10000, seed=seed, include_pairs=True,
                               polish_budget=10, return_details=True)
    t2 = time.perf_counter()
    best, trace = pkg["cgo"].solve(A, w, K, x0, src, time_limit=max(1.0, budget - (t2 - t0)), seed=seed)
    t3 = time.perf_counter()
    path = os.path.join(cert_dir, f"{job_id}-core-bound.json")
    pkg["cio"].export_certificate(A, w, best, path, include_instance=False)
    t4 = time.perf_counter()
    ver, t_ver = _verify(pkg, "core_certificate_io.py", path, A, w)
    U = ver.get("upper_bound") if ver.get("valid") else None
    total = time.perf_counter() - t0
    trace.pop("history", None)
    trace.pop("candidate_costs", None)
    rec.update(L=L0, U=U, U_pares=int(src["pair_ub"]), U_inicial=int(src["certified_ub"]),
               pares_globais=int(src["global_pairs"]), nucleos_conjuntos_iniciais=int(src["new_cores"]),
               t_preparo_s=t1 - t0, t_inicial_s=t2 - t1, t_busca_s=t3 - t2, t_escrita_s=t4 - t3,
               t_verificacao_s=t_ver, t_total_s=total, verificacao_valida=bool(ver.get("valid")),
               rastro=trace, H_livre=int(w[w > 0].sum()))
    rec["obstrucao"] = obstruction(pkg, A, w, K, best, src)
    if U is not None and U <= K:
        rec.update(veredito="NO-GO", T_neg_s=total, dentro_do_orcamento=total <= budget)
    else:
        rec["dentro_do_orcamento"] = total <= budget + 5.0
    return rec


def obstruction(pkg, A, w, K, best, src) -> dict:
    """Cheap test of the package (diagnosticar_acervo): a cover of all pairs plus
    one profile per known joint core; when its cost fits the error budget B, no
    tree over the current core collection can prove NO-GO by infeasibility."""
    pc = int(src["global_pairs"])
    cores = [tuple(c) for c in best["cores"]]
    errors, flow = pkg["cgo"].minimum_pair_cover(w, cores[:pc])
    hit = set(np.flatnonzero(errors).tolist())
    joint = [frozenset(c) for c in cores[pc:]]
    active = [c for c in joint if c.isdisjoint(hit)]
    aw = np.abs(w)
    while active:
        cnt: dict[int, int] = {}
        for c in active:
            for i in c:
                cnt[i] = cnt.get(i, 0) + 1
        i = min(cnt, key=lambda i: (-cnt[i] / aw[i], aw[i], i))
        hit.add(i)
        active = [c for c in active if i not in c]
    B = int(w[w > 0].sum()) - K - 1
    cost = int(aw[list(hit)].sum()) if hit else 0
    return {"B": B, "custo_cobertura_pares": int(flow), "nucleos_conjuntos": len(joint),
            "custo_cobertura_com_nucleos": cost, "inviabilidade_impossivel_no_acervo": cost <= B,
            "folga": B + 1 - cost}


def run_cert(prof, query, budget, seed, cert_dir, job_id, initial_s=60.0) -> dict:
    pkg = _import()
    t0 = time.perf_counter()
    A, w = arrays(prof)
    K, x0 = int(query["K"]), np.asarray(query["testemunha_W2"]["x"], dtype=np.int64)
    rec = _base("CORE-CERT", query, budget, seed)
    L0 = best_threshold(A, w, x0)[0]
    if L0 != int(query["L0"]):
        rec["falha"] = f"W2 value {L0} differs from the registry {query['L0']}"
        return rec
    t1 = time.perf_counter()
    r = pkg["ccs"].solve_certified_core_search(A, w, K, time_limit=max(1.0, budget - (t1 - t0)), initial_x=x0,
                                               seed=seed, initial_core_seconds=initial_s, polish_budget=10,
                                               batch_size=8, return_details=True, embed_instance=False)
    t2 = time.perf_counter()
    rec.update(L=int(r["lower"]), U=int(r["upper"]), estado_pacote=r["status"], motivo=r["reason"],
               nos_arvore_erros=int(r["bnb_nodes"]), nucleos_finais=int(r["final_core_count"]),
               nucleos_novos=int(r["new_core_count"]), t_preparo_s=t1 - t0, t_busca_s=t2 - t1,
               t_fonte_inicial_s=r["source_initial_seconds"], t_arvore_erros_s=r["error_search_seconds"],
               t_oraculo_s=r["core_discovery_seconds"], H_livre=int(r["h_free"]))
    if r["status"] == "GO":
        _go(rec, A, w, K, r["x"], r["t"], t2 - t0, budget)
    elif r["status"] == "NO-GO" and r.get("certificate") is not None:
        path = os.path.join(cert_dir, f"{job_id}-error-tree.json")
        t3 = time.perf_counter()
        with open(path, "w") as fh:
            json.dump(r["certificate"], fh)
        t4 = time.perf_counter()
        ver, t_ver = _verify(pkg, "error_bnb_certificate_io.py", path, A, w)
        total = time.perf_counter() - t0
        ok = bool(ver.get("valid")) and int(ver.get("upper_bound", K + 1)) <= K
        rec.update(t_escrita_s=t4 - t3, t_verificacao_s=t_ver, verificacao_valida=ok,
                   nos_certificado=int(r["certificate_nodes"]))
        if ok:
            rec.update(veredito="NO-GO", T_neg_s=total, dentro_do_orcamento=total <= budget)
        else:
            rec["falha"] = "certificate rejected by the verifier"
    rec["t_total_s"] = time.perf_counter() - t0
    rec.setdefault("dentro_do_orcamento", rec["t_total_s"] <= budget + 5.0)
    return rec


def run(method, prof, query, budget, seed, cert_dir, job_id) -> dict:
    if method == "SMOOTH":
        return run_smooth(prof, query, budget, seed)
    if method == "CORE-DIRECT":
        return run_direct(prof, query, budget, seed, cert_dir, job_id)
    if method == "CORE-CERT":
        return run_cert(prof, query, budget, seed, cert_dir, job_id)
    raise ValueError(method)


def select_queries(queries: list[dict]) -> list[dict]:
    """The open P/R queries of the pilot."""
    return [q for q in sorted(queries, key=lambda q: q["query_id"])
            if q["classe_inicial"] == "aberta" and q["representacao"] in ("P", "R")]


def enumeration_queries(queries: list[dict]) -> list[dict]:
    """Every open query of the pilot with m = 20 (B, P and R)."""
    return [q for q in sorted(queries, key=lambda q: q["query_id"])
            if q["classe_inicial"] == "aberta" and int(q.get("m") or 0) == 20]
