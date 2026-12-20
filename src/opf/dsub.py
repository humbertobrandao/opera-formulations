"""D-sub: exact decision of a utility target by search over subcubes
(specification Section 5, engineering stage 1).

Input: an instance, the target K (GO iff some rule has V >= K + 1), the witness
of the screening, a time limit and a configuration. Output: GO with a rule
checked by the exact evaluator; NO-GO with a certificate written in preorder
during the search; or INCONCLUSIVE.

    1. Preparation: pair matrix M; maximum flow of the whole cube (the query is
       open, so this flow stays below tau = H_free - K). Incumbent: the witness.
    2. Depth-first search from the root, keeping M, the intervals and the flow.
       visit(node):
         a. no free column: F(x) >= K + 1 is GO, otherwise leaf 'exato';
         b. primal probe: free columns at 0, at 1, copied from the incumbent;
         c. L-int <= K: leaf 'int';
         d. L-par: augment the inherited flow up to tau; reached: leaf 'par'
            with the flow; otherwise the flow of the node is maximal;
         e. branch on column j with BR1 (or BR0); the child with the smaller
            estimated bound is visited first and the branch records it.
    3. Every node closed: NO-GO. Time limit: INCONCLUSIVE.

The leaves partition the cube and each carries a valid bound <= K, hence
U* <= K. The flow of a node is restored exactly when the search leaves it.

Ablation 'sem poda regional' (Section 5.6): step d never closes a region and no
regional flow is computed anywhere (also not in the preparation); it requires
BR0, since BR1 computes flows in the children.

Ablation 'fluxo do zero' (specification 011, Section 5.6): every regional flow
of step d starts from the zero flow instead of the flow inherited from the
parent; the root still computes the flow of the cube (preparation).

Implementation rules fixed here (recorded in CAMPAIGN.md): with BR0 the child
x_j = 0 is visited first; with BR1 ties between the two children go to x_j = 0.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

import numpy as np

from . import flow
from .bounds import h_int
from .evaluate import Rule, evaluate, utility
from .instance import Profiles
from .pairs import PairState

CERTIFICATE_VERSION = 3
DEFAULT_CERTIFICATE_CAP = 4 * 1024 ** 3          # bytes, uncompressed (Section 6.3)


@dataclass(frozen=True)
class DsubConfig:
    branching: str = "BR1"            # "BR1" or "BR0"
    pair_pruning: bool = True         # False: ablation without regional pair pruning
    candidates: int = 4               # candidate columns of BR1
    engine: str = "dense"             # "dense" (pair matrix) or "sparse" (opf.dsub_sparse)
    restrict: float = 0.0             # D-sub-R: keep the positives of lowest mean score whose
                                      # capacity reaches restrict * tau (integer test); 0 keeps all
    inherit_flow: bool = True         # False: ablation 'flow from zero' (every regional flow starts at zero)

    def __post_init__(self):
        if self.branching not in ("BR1", "BR0"):
            raise ValueError("branching must be BR1 or BR0")
        if self.engine not in ("dense", "sparse"):
            raise ValueError("engine must be dense or sparse")
        if self.engine == "sparse" and (self.branching != "BR0" or not self.pair_pruning):
            raise ValueError("the sparse engine uses BR0 with pair pruning")
        if not self.pair_pruning and self.branching != "BR0":
            raise ValueError("the ablation without regional pair pruning uses BR0")
        if self.restrict and (self.restrict < 1.0 or self.engine != "dense"):
            raise ValueError("the restriction of positives needs restrict >= 1 and the dense engine")
        if not self.inherit_flow and (self.engine != "dense" or not self.pair_pruning or self.branching != "BR0"):
            raise ValueError("the ablation 'flow from zero' uses the dense engine, BR0 and pair pruning")

    @property
    def name(self) -> str:
        return (f"{self.branching}" + ("" if self.pair_pruning else "-sem-poda-par")
                + ("-sparse" if self.engine == "sparse" else "")
                + (f"-R{self.restrict:g}" if self.restrict else "")
                + ("" if self.inherit_flow else "-fluxo-zero"))


def restricted_positives(prof: Profiles, K: int, factor) -> np.ndarray:
    """Positive profiles of lowest mean score (ties by canonical index) whose
    capacity sum(w_p) first reaches factor * tau, tau = H - K (specification
    011, Section 5.7). The comparison is made in integers: with factor = a / b
    in lowest terms (1.4 = 7 / 5), a capacity c reaches it when b c >= a tau.
    Every positive is kept when their whole capacity stays below (total rule)."""
    from fractions import Fraction
    fr = Fraction(str(factor)) if not isinstance(factor, Fraction) else factor
    a, b = fr.numerator, fr.denominator
    pos = prof.positive
    tau = int(prof.h_free) - int(K)
    if pos.size == 0:
        return pos
    order = pos[np.lexsort((pos, prof.A[pos].sum(axis=1)))]
    cum = np.cumsum(prof.w[order].astype(np.int64))
    if a * max(tau, 0) >= 2 ** 62 or b * int(cum[-1]) >= 2 ** 62:
        raise OverflowError("estouro_inteiro: the integer test of the restriction of positives exceeds 2^62")
    need = a * tau
    hit = np.flatnonzero(b * cum >= need)
    k = int(hit[0]) + 1 if hit.size else order.size
    return np.sort(order[:k])


@dataclass
class DsubResult:
    verdict: str                          # "GO", "NO-GO" or "INCONCLUSIVO"
    rule: Rule | None = None
    failure: str | None = None            # reason of an INCONCLUSIVO
    t_preparo_s: float = 0.0
    t_busca_s: float = 0.0
    t_escrita_s: float = 0.0
    nodes: int = 0                        # internal nodes (branches)
    leaves: dict = field(default_factory=lambda: {"exato": 0, "int": 0, "par": 0})
    leaves_by_depth: dict = field(default_factory=dict)
    augments_kept: int = 0                # augmenting paths in step d
    augments_probe: int = 0               # augmenting paths in BR1 probes (discarded)
    residual_searches: int = 0            # BFS phases
    certificate_bytes: int = 0
    pairs_bytes: int = 0
    incumbent: int = -1
    positives_kept: int = -1              # positive profiles in the pair matrix (D-sub-R)
    inherited_flows: int = 0              # regional flows started from a nonzero inherited flow


class _Found(Exception):
    def __init__(self, rule):
        self.rule = rule


class _Stop(Exception):
    def __init__(self, reason):
        self.reason = reason


class CertificateWriter:
    """Writes the certificate as JSON Lines while the search runs, and measures
    the time spent writing. Beyond the cap the run stops with a write failure."""

    def __init__(self, path: str | None, header: dict, cap: int = DEFAULT_CERTIFICATE_CAP):
        self.path, self.cap = path, cap
        self.seconds = 0.0
        self.bytes = 0
        self.fh = open(path, "w", encoding="utf-8") if path else None
        self.write(header)

    def write(self, rec: dict) -> None:
        t = time.perf_counter()
        line = json.dumps(rec, separators=(",", ":")) + "\n"
        self.bytes += len(line)
        if self.bytes > self.cap:
            raise _Stop("escrita_da_prova_incompleta")
        if self.fh is not None:
            self.fh.write(line)
        self.seconds += time.perf_counter() - t

    def close(self, keep: bool) -> None:
        if self.fh is None:
            return
        t = time.perf_counter()
        self.fh.flush()
        os.fsync(self.fh.fileno())
        self.fh.close()
        self.seconds += time.perf_counter() - t
        if not keep and os.path.exists(self.path):
            os.remove(self.path)


def certificate_header(query_id: str, hash_instancia: str, m: int, K: int) -> dict:
    return {"versao": CERTIFICATE_VERSION, "query_id": query_id, "hash_instancia": hash_instancia,
            "m": int(m), "K": int(K)}


def pair_leaf(state: PairState, f: np.ndarray) -> dict:
    """Leaf 'par' from a dense flow matrix, with canonical profile indices."""
    a, b = np.nonzero(f)
    entries = [[int(state.pos_index[i]), int(state.neg_index[j]), int(f[i, j])] for i, j in zip(a, b)]
    return {"no": "folha", "tipo": "par", "fluxo": entries}


def pair_leaf_arcs(state: PairState, arcs: flow.Arcs, f: np.ndarray) -> dict:
    """Leaf 'par' from a flow on sparse arcs, with canonical profile indices."""
    nz = np.flatnonzero(f)
    entries = [[int(state.pos_index[arcs.arc_p[a]]), int(state.neg_index[arcs.arc_n[a]]), int(f[a])] for a in nz]
    return {"no": "folha", "tipo": "par", "fluxo": entries}


def run(prof: Profiles, K: int, witness: Rule | None, config: DsubConfig = DsubConfig(),
        time_limit: float | None = None, certificate: str | None = None, query_id: str = "",
        hash_instancia: str = "", certificate_cap: int = DEFAULT_CERTIFICATE_CAP) -> DsubResult:
    """Decide the query on prof. The time limit counts preparation and search."""
    if config.engine == "sparse":
        from . import dsub_sparse
        return dsub_sparse.run(prof, K, witness, time_limit=time_limit, certificate=certificate,
                               query_id=query_id, hash_instancia=hash_instancia)
    clock = time.perf_counter()
    deadline = None if time_limit is None else clock + time_limit
    res = DsubResult("INCONCLUSIVO")
    writer = CertificateWriter(certificate, certificate_header(query_id, hash_instancia, prof.m, K),
                               certificate_cap)
    h_free = prof.h_free
    tau = h_free - K
    # ---- preparation ----------------------------------------------------------
    keep = restricted_positives(prof, K, config.restrict) if config.restrict and tau > 0 else None
    st = PairState(prof, track_sigma=True, positives=keep)
    res.positives_kept = int(st.pos_index.size)
    P, Q = st.Mmax.shape
    inc_value, inc_x = (-1, None) if witness is None else (witness.value, np.array(witness.x, dtype=np.int64))
    if witness is not None and witness.value >= K + 1:
        res.verdict, res.rule = "GO", witness
        writer.close(keep=False)
        res.t_preparo_s = time.perf_counter() - clock
        return res
    prep_done = False
    empty = (np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64))

    def check_time():
        if deadline is not None and time.perf_counter() > deadline:
            raise _Stop("limite_de_busca")

    def write_leaf(rec, depth):
        writer.write(rec)
        res.leaves[rec["tipo"]] += 1
        res.leaves_by_depth[depth] = res.leaves_by_depth.get(depth, 0) + 1

    def flow_to_target(arcs, g):
        out = flow.augment_arcs(arcs, st.w_pos, st.c_neg, g, target=max(0, tau), deadline=deadline)
        res.residual_searches += out.phases
        if out.timed_out:
            raise _Stop("limite_de_busca")
        return out

    def nonzero(arcs, g):
        nz = np.flatnonzero(g)
        return arcs.keys[nz], g[nz]

    def found(x):
        r = evaluate(prof, x)
        assert utility(prof, np.asarray(x), r.t) == r.value
        return r

    def probe():
        nonlocal inc_value, inc_x
        free = st.value == -1
        completions = [np.where(free, 0, st.value), np.where(free, 1, st.value)]
        if inc_x is not None:
            completions.append(np.where(free, inc_x, st.value))
        for x in completions:
            r = found(x)
            if r.value > inc_value:
                inc_value, inc_x = r.value, np.array(r.x, dtype=np.int64)
            if r.value >= K + 1:
                raise _Found(r)

    def child_bound(j, val, arcs, flow_nz):
        """Estimated bound of child x_j = val for BR1: K when it closes. M is not
        touched: the child's arcs are the node's arcs plus the newly forced ones."""
        F1, F0 = st.F1, st.F0
        if h_int(prof, F1 + [j] * val, F0 + [j] * (1 - val)) <= K:
            return K, True
        new = st.newly_forced(j, val)
        child = arcs.extended(new) if new.size else arcs
        g = child.inherit(*flow_nz)
        out = flow_to_target(child, g)
        res.augments_probe += out.paths
        if out.reached:
            return K, True
        return h_free - out.value, False

    def choose(arcs, flow_nz):
        free = st.free
        sig = st.sigma()
        order = sorted(free, key=lambda j: (-int(sig[j]), j))
        if config.branching == "BR0":
            return order[0], 0
        best = None
        for j in order[: config.candidates]:
            l0, c0 = child_bound(j, 0, arcs, flow_nz)
            l1, c1 = child_bound(j, 1, arcs, flow_nz)
            key = ((not c0) + (not c1), max(l0, l1), l0 + l1, j)
            first = 0 if l0 <= l1 else 1
            if best is None or key < best[0]:
                best = (key, j, first)
        return best[1], best[2]

    def visit(depth, inherited):
        check_time()
        free = st.free
        if not free:
            r = found(st.value.copy())
            if r.value >= K + 1:
                raise _Found(r)
            write_leaf({"no": "folha", "tipo": "exato"}, depth)
            return
        probe()
        if h_int(prof, st.F1, st.F0) <= K:
            write_leaf({"no": "folha", "tipo": "int"}, depth)
            return
        arcs, flow_nz = None, empty
        if config.pair_pruning:
            arcs = flow.Arcs(st.forced_keys(), P, Q)
            if not config.inherit_flow:
                inherited = empty                 # ablation 'flow from zero'
            if inherited[0].size:
                res.inherited_flows += 1
            g = arcs.inherit(*inherited)
            out = flow_to_target(arcs, g)
            res.augments_kept += out.paths
            if out.reached:
                write_leaf(pair_leaf_arcs(st, arcs, g), depth)
                return
            flow_nz = nonzero(arcs, g)            # maximal flow of the node, inherited by the children
        j, b = choose(arcs, flow_nz)
        writer.write({"no": "ramo", "col": int(j), "primeiro": int(b)})
        res.nodes += 1
        for val in (b, 1 - b):
            st.fix(j, val)
            try:
                visit(depth + 1, flow_nz)
            finally:
                st.undo()

    try:
        root_flow = empty
        reached_at_root = False
        if config.pair_pruning:
            arcs = flow.Arcs(st.forced_keys(), P, Q)
            g = np.zeros(len(arcs), dtype=np.int64)
            out = flow_to_target(arcs, g)                 # maximum flow of the cube (below tau)
            res.augments_kept += out.paths
            res.pairs_bytes = st.Mmax.nbytes + 3 * 8 * len(arcs)
            reached_at_root = out.reached
            root_flow = nonzero(arcs, g)
        else:
            res.pairs_bytes = st.Mmax.nbytes
        res.t_preparo_s = time.perf_counter() - clock
        prep_done = True
        search_clock = time.perf_counter()
        if reached_at_root:
            # The query was not open: the global flow already proves NO-GO.
            write_leaf(pair_leaf_arcs(st, arcs, g), 0)
        else:
            visit(0, root_flow)
        res.verdict = "NO-GO"
        writer.close(keep=True)
    except _Found as exc:
        res.verdict, res.rule = "GO", exc.rule
        writer.close(keep=False)
    except _Stop as exc:
        res.verdict, res.failure = "INCONCLUSIVO", exc.reason
        writer.close(keep=False)
    end = time.perf_counter()
    if not prep_done:
        res.t_preparo_s = end - clock
    else:
        res.t_escrita_s = writer.seconds
        res.t_busca_s = max(0.0, (end - search_clock) - writer.seconds)
    res.certificate_bytes = writer.bytes if res.verdict == "NO-GO" else 0
    res.incumbent = inc_value
    return res


def decide(prof: Profiles, K: int, w2_budget: int | None = None, w2_seed: int = 0,
           config: DsubConfig = DsubConfig(), time_limit: float | None = None, certificate: str | None = None,
           query_id: str = "", hash_instancia: str = ""):
    """Whole pipeline of one query: the common screening and, on an open query,
    the D-sub. An immediate NO-GO gets the one-leaf certificate made of the
    global flow. Returns (screening, result)."""
    from .screening import screen
    keep = {}
    s = screen(prof, K, w2_budget, w2_seed, keep=keep)
    if s.classe_inicial == "GO_imediato":
        return s, DsubResult("GO", rule=keep["rule"])
    if s.classe_inicial == "NO-GO_imediato":
        writer = CertificateWriter(certificate, certificate_header(query_id, hash_instancia, prof.m, K))
        writer.write(pair_leaf(keep["state"], keep["flow"]))
        writer.close(keep=True)
        out = DsubResult("NO-GO", certificate_bytes=writer.bytes)
        out.leaves["par"] = 1
        out.leaves_by_depth = {0: 1}
        return s, out
    if s.classe_inicial == "triagem_incompleta":
        return s, DsubResult("INCONCLUSIVO", failure=s.motivo_triagem_incompleta)
    return s, run(prof, K, keep["rule"], config, time_limit, certificate, query_id, hash_instancia)
