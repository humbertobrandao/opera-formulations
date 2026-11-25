"""D-sub without the dense pair matrix (method 5 of 24/11/2026, "bottlenecks";
our implementation, written from its description).

The dense engine keeps M (N+ x N-) for the current subcube and updates it at
every fixation. Here no such matrix is updated. Each node keeps the arcs proved
forced at its ancestors (still forced: fixing columns only lowers the maximum
contrast) and the flow inherited from its parent. The flow is augmented towards
tau = H - K. When it stops short, the positives reachable from the source in the
residual network (R) and the negatives not reachable (U) are computed; only a
forced pair from R to U can raise the flow, so only R x U is searched, with the
maximum contrast of the pair over the subcube computed on the fly
    sum_{F1} d_j + sum_J max(d_j, 0) = Pbase_pn - sum_{F} max(d_j, 0) + sum_{F1} d_j,
from a read-only matrix Pbase of sum_j max(d_j, 0) built once. New arcs are
added and the flow augmented again; when the separation finds nothing, the
flow is maximum over every forced pair of the subcube, so the bound and the
decision of the node equal those of the dense engine.
Leaves and certificate: the same 'par' leaves (arcs with their flow), 'int' and
'exato' leaves of opf.dsub, checked by the same verifier.
Branching: static order of the columns by total absolute contrast (the dense
BR0 score needs M), child x_j = 0 first.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

import numba as nb
import numpy as np

from . import flow
from .bounds import h_int
from .dsub import CertificateWriter, DsubResult, _Found, _Stop, certificate_header, pair_leaf_arcs
from .evaluate import evaluate, utility
from .pairs import total_abs_contrast


@nb.njit(cache=True)
def _pbase(Apos, Aneg):
    P, m = Apos.shape
    Q = Aneg.shape[0]
    out = np.empty((P, Q), dtype=np.int64)
    for p in range(P):
        for n in range(Q):
            s = 0
            for j in range(m):
                d = Apos[p, j] - Aneg[n, j]
                if d > 0:
                    s += d
            out[p, n] = s
    return out


@nb.njit(cache=True)
def _reachable(P, Q, rowptr, arc_n, colptr, colarc, arc_p, f, out_p, w):
    rp = np.zeros(P, dtype=np.bool_)
    rn = np.zeros(Q, dtype=np.bool_)
    stack = np.empty(P + Q, dtype=np.int64)
    top = 0
    for p in range(P):
        if out_p[p] < w[p]:
            rp[p] = True
            stack[top] = p
            top += 1
    while top > 0:
        top -= 1
        v = stack[top]
        if v < P:
            for a in range(rowptr[v], rowptr[v + 1]):
                n = arc_n[a]
                if not rn[n]:
                    rn[n] = True
                    stack[top] = P + n
                    top += 1
        else:
            n = v - P
            for k in range(colptr[n], colptr[n + 1]):
                a = colarc[k]
                if f[a] > 0:
                    p = arc_p[a]
                    if not rp[p]:
                        rp[p] = True
                        stack[top] = p
                        top += 1
    return rp, rn


@nb.njit(cache=True)
def _separate(Pbase, Apos, Aneg, s1p, s1n, fcols, R, U, cap):
    """Keys p * Q + n of the forced pairs of R x U (at most cap)."""
    Q = Aneg.shape[0]
    out = np.empty(cap, dtype=np.int64)
    k = 0
    nf = fcols.shape[0]
    for p in R:
        for n in U:
            v = Pbase[p, n] + s1p[p] - s1n[n]
            for t in range(nf):
                d = Apos[p, fcols[t]] - Aneg[n, fcols[t]]
                if d > 0:
                    v -= d
            if v <= 0:
                out[k] = p * Q + n
                k += 1
                if k == cap:
                    return out[:k]
    return out[:k]


def run(prof, K: int, witness, time_limit: float | None = None, certificate: str | None = None,
        query_id: str = "", hash_instancia: str = "", sep_cap: int = 500_000) -> DsubResult:
    clock = time.perf_counter()
    deadline = None if time_limit is None else clock + time_limit
    res = DsubResult("INCONCLUSIVO")
    res.separations = 0
    res.separated_arcs = 0
    writer = CertificateWriter(certificate, certificate_header(query_id, hash_instancia, prof.m, K))
    pos, neg = prof.positive, prof.negative
    st = SimpleNamespace(pos_index=pos, neg_index=neg)
    Apos = np.ascontiguousarray(prof.A[pos], dtype=np.int64)
    Aneg = np.ascontiguousarray(prof.A[neg], dtype=np.int64)
    w = prof.w[pos].astype(np.int64)
    c = (-prof.w[neg]).astype(np.int64)
    P, Q = len(pos), len(neg)
    tau = prof.h_free - K
    inc_value, inc_x = (-1, None) if witness is None else (witness.value, np.array(witness.x, dtype=np.int64))
    if witness is not None and witness.value >= K + 1:
        res.verdict, res.rule = "GO", witness
        writer.close(keep=False)
        res.t_preparo_s = time.perf_counter() - clock
        return res
    order = list(np.argsort(-total_abs_contrast(Apos, Aneg), kind="stable"))
    value = np.full(prof.m, -1, dtype=np.int64)
    s1p = np.zeros(P, dtype=np.int64)
    s1n = np.zeros(Q, dtype=np.int64)
    prep_done = False

    def check_time():
        if deadline is not None and time.perf_counter() > deadline:
            raise _Stop("limite_de_busca")

    def found(x):
        r = evaluate(prof, x)
        assert utility(prof, np.asarray(x), r.t) == r.value
        return r

    def probe():
        nonlocal inc_value, inc_x
        free = value == -1
        comps = [np.where(free, 0, value), np.where(free, 1, value)]
        if inc_x is not None:
            comps.append(np.where(free, inc_x, value))
        for x in comps:
            r = found(x)
            if r.value > inc_value:
                inc_value, inc_x = r.value, np.array(r.x, dtype=np.int64)
            if r.value >= K + 1:
                raise _Found(r)

    def node_flow(arcs, f):
        """Augment with separation until tau is reached or the flow is maximum."""
        while True:
            out = flow.augment_arcs(arcs, w, c, f, target=max(0, tau), deadline=deadline)
            res.residual_searches += out.phases
            res.augments_kept += out.paths
            if out.timed_out:
                raise _Stop("limite_de_busca")
            if out.reached:
                return arcs, f, True
            out_p, _ = flow._sums(arcs.arc_p, arcs.arc_n, f, P, Q)
            rp, rn = _reachable(P, Q, arcs.rowptr, arcs.arc_n, arcs.colptr, arcs.colarc, arcs.arc_p, f, out_p, w)
            R = np.flatnonzero(rp)
            U = np.flatnonzero(~rn)
            fcols = np.flatnonzero(value >= 0)
            new = _separate(Pbase, Apos, Aneg, s1p, s1n, fcols, R, U, sep_cap)
            res.separations += 1
            if new.size == 0:
                return arcs, f, False
            res.separated_arcs += int(new.size)
            nz = np.flatnonzero(f)
            old_keys, old_vals = arcs.keys[nz], f[nz]
            arcs = arcs.extended(np.sort(new))
            f = arcs.inherit(old_keys, old_vals)
            check_time()

    def visit(depth, arcs, f):
        check_time()
        free = np.flatnonzero(value == -1)
        if free.size == 0:
            r = found(value.copy())
            if r.value >= K + 1:
                raise _Found(r)
            writer.write({"no": "folha", "tipo": "exato"})
            res.leaves["exato"] += 1
            return
        probe()
        F1 = [int(j) for j in np.flatnonzero(value == 1)]
        F0 = [int(j) for j in np.flatnonzero(value == 0)]
        if h_int(prof, F1, F0) <= K:
            writer.write({"no": "folha", "tipo": "int"})
            res.leaves["int"] += 1
            return
        arcs, f, reached = node_flow(arcs, f)
        if reached:
            writer.write(pair_leaf_arcs(st, arcs, f))
            res.leaves["par"] += 1
            res.leaves_by_depth[depth] = res.leaves_by_depth.get(depth, 0) + 1
            return
        j = next(int(k) for k in order if value[k] == -1)
        writer.write({"no": "ramo", "col": j, "primeiro": 0})
        res.nodes += 1
        for val in (0, 1):
            value[j] = val
            if val == 1:
                s1p[:] += Apos[:, j]
                s1n[:] += Aneg[:, j]
            try:
                visit(depth + 1, arcs, f.copy())
            finally:
                if val == 1:
                    s1p[:] -= Apos[:, j]
                    s1n[:] -= Aneg[:, j]
                value[j] = -1

    try:
        Pbase = _pbase(Apos, Aneg)
        keys = np.flatnonzero(Pbase.ravel() <= 0).astype(np.int64)
        arcs = flow.Arcs(keys, P, Q)
        f = np.zeros(len(arcs), dtype=np.int64)
        res.pairs_bytes = Pbase.nbytes
        res.t_preparo_s = time.perf_counter() - clock
        prep_done = True
        search_clock = time.perf_counter()
        visit(0, arcs, f)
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
