"""Frontier of the 600 s budget (specification 010, Sections 5.8, 5.9 and 10.7).

probe_tree   Knuth's estimator of the size of the D-sub tree: random dives from
             the root to a leaf with the real bound at every node (inherited
             flow on the forced pairs, BR0 branching), child drawn with
             probability 1/2. A dive closing at depth d estimates 2^d leaves;
             the estimate is the mean. Diagnostic only; it decides nothing.
timed_e0g    The E0-G enumeration as a timed method: GO at the first selection
             with F >= K + 1, NO-GO when every selection was visited.
port         The engine selector PORT: a short probe and a short E0-G sample
             estimate the cost of each engine; the engine of the smaller
             estimate (E0-G or the D-sub with the restriction of positives)
             runs with the time left.

Knuth, D. E. (1975). Estimating the efficiency of backtrack programs.
Mathematics of Computation 29(129).
"""

from __future__ import annotations

import time

import numpy as np

from . import flow, gray
from .bounds import h_int
from .dsub import DsubConfig, restricted_positives
from .pairs import PairState

DEFAULT_PORT_CONFIG = DsubConfig("BR0", restrict=1.4)


def probe_tree(prof, K: int, config: DsubConfig = DsubConfig("BR0"), dives: int = 40, seed: int = 0,
               time_limit: float | None = None) -> dict:
    t0 = time.perf_counter()
    tau = prof.h_free - K
    keep = restricted_positives(prof, K, config.restrict) if config.restrict and tau > 0 else None
    st = PairState(prof, track_sigma=True, positives=keep)
    P, Q = st.Mmax.shape
    rng = np.random.default_rng(seed)

    def node_flow(inherited):
        arcs = flow.Arcs(st.forced_keys(), P, Q)
        g = arcs.inherit(*inherited)
        out = flow.augment_arcs(arcs, st.w_pos, st.c_neg, g, target=max(0, tau))
        nz = np.flatnonzero(g)
        return out.reached, (arcs.keys[nz], g[nz])

    empty = (np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64))
    closed_root, root = node_flow(empty)
    depths, nodes = [], 0
    t_nodes = time.perf_counter()
    if not closed_root:
        for _ in range(dives):
            if time_limit is not None and time.perf_counter() - t0 > time_limit:
                break
            depth, inherited = 0, root
            while True:
                free = st.free
                if not free or h_int(prof, st.F1, st.F0) <= K:
                    break
                reached, inherited = node_flow(inherited)
                nodes += 1
                if reached:
                    break
                sig = st.sigma()
                j = min(free, key=lambda c: (-int(sig[c]), c))
                st.fix(j, int(rng.integers(2)))
                depth += 1
            while st.stack:
                st.undo()
            depths.append(depth)
    sec_nodes = time.perf_counter() - t_nodes
    d = np.array(depths, dtype=float)
    leaves = float(np.mean(2.0 ** d)) if d.size else 1.0
    return {"folhas_estimadas": leaves, "log2_folhas": float(np.log2(leaves)), "mergulhos": len(depths),
            "profundidades": {"min": int(d.min()) if d.size else 0, "mediana": float(np.median(d)) if d.size else 0.0,
                              "max": int(d.max()) if d.size else 0},
            "custo_no_s": sec_nodes / nodes if nodes else None, "nos_sondados": nodes,
            "positivos_mantidos": int(st.pos_index.size), "semente": int(seed), "configuracao": config.name,
            "t_s": time.perf_counter() - t0}


def timed_e0g(prof, q: dict, budget: float) -> dict:
    K = int(q["K"])
    r = gray.enumerate_gray(prof, K=K, time_limit=budget)
    rec = {"metodo": "E0-G", "query_id": q["query_id"], "K": K, "veredito": "INCONCLUSIVO", "falha": None,
           "T_neg_s": None, "T_qualquer_s": None, "selecoes": r.selections, "completa": r.completed,
           "us_por_selecao": r.per_selection_us, "t_busca_s": r.seconds, "orcamento_s": budget,
           "U_estrela": int(r.optimum.value) if r.completed else None, "garantia": None}
    if r.go:
        rec.update(veredito="GO", T_qualquer_s=r.seconds,
                   regra_GO={"x": list(map(int, r.optimum.x)), "t": int(r.optimum.t), "V": int(r.optimum.value)})
    elif r.completed:
        rec.update(veredito="NO-GO", T_neg_s=r.seconds, T_qualquer_s=r.seconds, garantia="enumeracao_completa")
    elif r.seconds >= budget:
        rec["falha"] = "limite_de_busca"
    else:
        rec["falha"] = "parou_antes_do_orcamento"
    rec["dentro_do_orcamento"] = rec["veredito"] != "INCONCLUSIVO" and r.seconds <= budget
    return rec


def estimates(prof, K: int, budget: float, config: DsubConfig = DEFAULT_PORT_CONFIG, seed: int = 0) -> dict:
    """Cost estimates of the two engines, within at most about 10% of the budget."""
    t0 = time.perf_counter()
    est = {"e0g_s": None, "dsub_s": None}
    sample = gray.enumerate_gray(prof, K=K, max_selections=4096)
    if sample.go:                     # early return: the sample already found a GO
        est.update(go_na_amostra=sample, t_estimativa_s=time.perf_counter() - t0)
        return est
    est["e0g_s"] = (2.0 ** prof.m) * sample.per_selection_us * 1e-6      # float: no integer overflow for any m
    pr = probe_tree(prof, K, config, dives=32, seed=seed, time_limit=max(1.0, 0.1 * budget - (time.perf_counter() - t0)))
    cost = pr["custo_no_s"] or 0.0
    est["dsub_s"] = 2.0 * pr["folhas_estimadas"] * cost
    est["sonda"] = pr
    est["t_estimativa_s"] = time.perf_counter() - t0
    return est


def port(prof, q: dict, instance_path: str, queries_path: str, hash_consultas: str, cert_dir: str, verifier,
         budget: float, order: int = 0, t_inic: float = 0.0, config: DsubConfig = DEFAULT_PORT_CONFIG,
         injected: dict | None = None) -> dict:
    """The engine selector PORT (specification 010, Section 5.9). Every second
    spent on the estimates counts in the budget and in the times recorded."""
    import os

    from . import runner
    os.makedirs(cert_dir, exist_ok=True)
    t0 = time.perf_counter()
    K = int(q["K"])
    est = estimates(prof, K, budget, config)
    if injected:                       # tests only (test 28): controlled estimates, probes still charged
        est.update({k: v for k, v in injected.items() if k in ("e0g_s", "dsub_s")})
    if "go_na_amostra" in est:
        sample = est.pop("go_na_amostra")
        sec = time.perf_counter() - t0
        rec = {"metodo": "PORT", "query_id": q["query_id"], "veredito": "GO", "falha": None, "T_neg_s": None,
               "T_qualquer_s": sec, "regra_GO": {"x": list(map(int, sample.optimum.x)), "t": int(sample.optimum.t),
                                                 "V": int(sample.optimum.value)}, "motor": "amostra E0-G",
               "motores": [], "garantia": None}
    else:
        left = budget - (time.perf_counter() - t0)
        # The engine of the smaller estimate runs with the time left, whether
        # or not the estimate fits in it (revision of 27/11/2026: an E0-G that
        # does not fit can still find a GO early; the pilot lost three such GO).
        use_e0g = est["e0g_s"] is not None and est["e0g_s"] <= est["dsub_s"]      # tie: E0-G
        engine = "E0-G" if use_e0g else "D-sub-R"
        t1 = time.perf_counter()
        if use_e0g:
            rec = timed_e0g(prof, q, left)
        else:
            rec = runner.timed_dsub(prof, q, instance_path, queries_path, hash_consultas, cert_dir, verifier,
                                    config, budget=left, order=order, t_inic=t_inic)
        runs = [{"motor": engine, "limite_s": left, "t_s": time.perf_counter() - t1, "veredito": rec["veredito"],
                 "falha": rec.get("falha")}]
        sec = time.perf_counter() - t0
        rec = dict(rec or {"veredito": "INCONCLUSIVO", "falha": "limite_de_busca"})
        rec["motor"] = runs[-1]["motor"] if runs else None
        rec["motores"] = runs
        if rec["veredito"] == "NO-GO":
            rec["T_neg_s"] = sec
        rec["T_qualquer_s"] = sec if rec["veredito"] in ("GO", "NO-GO") else None
        if rec["veredito"] == "INCONCLUSIVO" and rec.get("falha") in (None, "limite_de_busca") and sec < budget - 5.0:
            rec["falha"] = "parou_antes_do_orcamento"
    rec.update(metodo="PORT", query_id=q["query_id"], orcamento_s=budget,
               estimativas={"e0g_s": est["e0g_s"], "dsub_s": est["dsub_s"], "t_estimativa_s": est["t_estimativa_s"],
                            "sonda": est.get("sonda")},
               dentro_do_orcamento=rec["veredito"] in ("GO", "NO-GO") and (time.perf_counter() - t0) <= budget)
    rec.update(runner.provenance())
    return rec
