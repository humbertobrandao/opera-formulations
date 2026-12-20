"""Check a certificate against the canonical integer instance and the query registry.

Certificate (JSON Lines): one header line, then the nodes in preorder.

    {"versao": 3, "query_id": ..., "hash_instancia": ..., "m": ..., "K": ...}
    {"no": "ramo", "col": j, "primeiro": b}    followed by the subtree x_j = b,
                                               then the subtree x_j = 1 - b
    {"no": "folha", "tipo": "exato"}
    {"no": "folha", "tipo": "int"}
    {"no": "folha", "tipo": "par", "fluxo": [[p, n, f], ...]}

Indices p and n are positions in the canonical profile order. No bound value is
read from the file: everything is recomputed here.

Checks:
  1. the instance file hashes to the hash of the header and of the query
     registry; K and m are read from the registry and the instance;
  2. a stack rebuilds F1 and F0: 'primeiro' is 0 or 1, every branch has exactly
     two subtrees, a column is valid and never repeated on a path, and the file
     ends exactly when the root is complete, so the leaves partition the cube;
  3. leaf 'exato': every column fixed and F(x) <= K;
  4. leaf 'int': interval bound <= K;
  5. leaf 'par': entries are integers with p positive, n negative and f >= 0;
     repeated arcs are summed; every arc has M_pn(F1, F0) <= 0; capacities hold;
     H_free - sum f <= K.

The file is read as a stream; memory is the instance, the stack and the largest
leaf.
"""

from __future__ import annotations

import hashlib
import json
import os
import time

import numpy as np
from numba import njit

MAGIC = b"OPFINST1"


class Invalid(Exception):
    """The first failure found; the certificate is rejected."""


# ---------------------------------------------------------------------------
# Instance
# ---------------------------------------------------------------------------

def read_instance(path: str):
    """(A, w, a, b, hash) from a canonical file, with the structural checks."""
    with open(path, "rb") as fh:
        data = fh.read()
    digest = hashlib.sha256(data).hexdigest()
    if data[:8] != MAGIC or len(data) < 56:
        raise Invalid("instance: bad magic")
    head = np.frombuffer(data, dtype="<i8", count=6, offset=8)
    version, m, a, b, N, reserved = (int(v) for v in head)
    if version != 1 or reserved != 0 or m < 0 or N < 0 or a <= 0 or b <= 0:
        raise Invalid("instance: bad header")
    if len(data) != 56 + 8 * (N * m + 2 * N):
        raise Invalid("instance: length does not match the header")
    A = np.frombuffer(data, dtype="<i8", count=N * m, offset=56).astype(np.int64).reshape(N, m)
    npos = np.frombuffer(data, dtype="<i8", count=N, offset=56 + 8 * N * m).astype(np.int64)
    nneg = np.frombuffer(data, dtype="<i8", count=N, offset=56 + 8 * (N * m + N)).astype(np.int64)
    if (A < 0).any() or (npos < 0).any() or (nneg < 0).any():
        raise Invalid("instance: negative entry")
    w = a * npos - b * nneg
    if (w == 0).any():
        raise Invalid("instance: profile of weight zero")
    for g in range(1, N):
        if tuple(A[g - 1]) >= tuple(A[g]):
            raise Invalid("instance: rows not strictly increasing")
    return A, w, digest


def read_query(path: str, query_id: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rec = json.loads(line)
                if rec.get("query_id") == query_id:
                    return rec
    raise Invalid(f"query {query_id} not in the registry")


# ---------------------------------------------------------------------------
# Bounds, recomputed independently
# ---------------------------------------------------------------------------

def value_of(A, w, x) -> int:
    """F(x): best threshold over the distinct scores, never below 0."""
    if w.size == 0:
        return 0
    s = A @ x
    order = np.argsort(-s, kind="stable")
    ss, cum = s[order], np.cumsum(w[order])
    last = np.r_[ss[1:] != ss[:-1], True]
    return int(max(0, int(cum[last].max())))


def interval_bound(A, w, fixed) -> int:
    """Interval bound with fixed[j] in {-1 free, 0, 1}, by a direct threshold sweep."""
    if w.size == 0:
        return 0
    lo = A[:, fixed == 1].sum(axis=1)
    hi = lo + A[:, fixed == -1].sum(axis=1)
    pos, neg = w > 0, w < 0
    ts = np.unique(np.r_[0, hi[pos], lo[neg] + 1])
    best = 0
    hp, wp = hi[pos], w[pos]
    ln, wn = lo[neg], w[neg]
    for t in ts:
        v = int(wp[hp >= t].sum() + wn[ln >= t].sum())
        if v > best:
            best = v
    return best


@njit(cache=True)
def _arcs_forced(A, ps, ns, fixed):
    """True when every arc (ps[k], ns[k]) has M_pn(F1, F0) <= 0 on the region."""
    m = A.shape[1]
    for k in range(ps.size):
        p = ps[k]
        n = ns[k]
        s = 0
        for j in range(m):
            d = A[p, j] - A[n, j]
            if fixed[j] == 1:
                s += d
            elif fixed[j] == -1 and d > 0:
                s += d
        if s > 0:
            return k
    return -1


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_pair_leaf(A, w, fixed, entries, K):
    if not isinstance(entries, list):
        raise Invalid("leaf par: flow is not a list")
    N = w.size
    total = {}
    for e in entries:
        if not (isinstance(e, list) and len(e) == 3 and all(_is_int(v) for v in e)):
            raise Invalid("leaf par: entry is not [p, n, f] with integers")
        p, n, f = e
        if not (0 <= p < N and w[p] > 0):
            raise Invalid(f"leaf par: {p} is not a positive profile")
        if not (0 <= n < N and w[n] < 0):
            raise Invalid(f"leaf par: {n} is not a negative profile")
        if f < 0:
            raise Invalid("leaf par: negative flow")
        total[(p, n)] = total.get((p, n), 0) + f
    arcs = [k for k, v in total.items() if v > 0]
    if arcs:
        ps = np.array([p for p, _ in arcs], dtype=np.int64)
        ns = np.array([n for _, n in arcs], dtype=np.int64)
        bad = _arcs_forced(A, ps, ns, fixed)
        if bad >= 0:
            raise Invalid(f"leaf par: arc ({ps[bad]}, {ns[bad]}) is not forced in the region")
    out, inn = {}, {}
    for (p, n), f in total.items():
        out[p] = out.get(p, 0) + f
        inn[n] = inn.get(n, 0) + f
    for p, f in out.items():
        if f > int(w[p]):
            raise Invalid(f"leaf par: capacity of positive {p} exceeded")
    for n, f in inn.items():
        if f > int(-w[n]):
            raise Invalid(f"leaf par: capacity of negative {n} exceeded")
    h_free = int(w[w > 0].sum())
    if h_free - sum(total.values()) > K:
        raise Invalid("leaf par: flow does not reach H_free - K")


# ---------------------------------------------------------------------------
# Certificate
# ---------------------------------------------------------------------------

def verify(instance_path: str, queries_path: str, certificate_path: str) -> dict:
    """VALIDO or the first failure, with leaf counts, time and size."""
    start = time.perf_counter()
    counts = {"ramo": 0, "exato": 0, "int": 0, "par": 0}
    size = os.path.getsize(certificate_path) if os.path.exists(certificate_path) else 0
    try:
        A, w, digest = read_instance(instance_path)
        N, m = A.shape
        with open(certificate_path, encoding="utf-8") as fh:
            header_line = fh.readline()
            try:
                header = json.loads(header_line)
            except json.JSONDecodeError:
                raise Invalid("header is not JSON")
            if header.get("versao") != 3:
                raise Invalid("unsupported certificate version")
            query = read_query(queries_path, header.get("query_id"))
            if header.get("hash_instancia") != digest or query.get("hash_instancia") != digest:
                raise Invalid("instance hash differs from the certificate or from the registry")
            K = query["K"]
            if not _is_int(K) or header.get("K") != K or header.get("m") != m:
                raise Invalid("K or m in the header differ from the registry and the instance")
            fixed = np.full(m, -1, dtype=np.int64)
            stack = []          # [col, primeiro, second_child_started]
            complete = False
            for lineno, line in enumerate(fh, 2):
                if not line.strip():
                    continue
                if complete:
                    raise Invalid(f"line {lineno}: content after the root is complete")
                node = json.loads(line)
                kind = node.get("no")
                if kind == "ramo":
                    j, b = node.get("col"), node.get("primeiro")
                    if not _is_int(j) or not 0 <= j < m:
                        raise Invalid(f"line {lineno}: invalid column")
                    if not _is_int(b) or b not in (0, 1):
                        raise Invalid(f"line {lineno}: 'primeiro' is not 0 or 1")
                    if fixed[j] != -1:
                        raise Invalid(f"line {lineno}: column {j} repeated on the path")
                    fixed[j] = b
                    stack.append([j, b, False])
                    counts["ramo"] += 1
                    continue
                if kind != "folha":
                    raise Invalid(f"line {lineno}: unknown node")
                tipo = node.get("tipo")
                if tipo == "exato":
                    if (fixed == -1).any():
                        raise Invalid(f"line {lineno}: leaf exato with a free column")
                    if value_of(A, w, fixed.copy()) > K:
                        raise Invalid(f"line {lineno}: leaf exato with F(x) > K")
                elif tipo == "int":
                    if interval_bound(A, w, fixed) > K:
                        raise Invalid(f"line {lineno}: leaf int with bound > K")
                elif tipo == "par":
                    try:
                        check_pair_leaf(A, w, fixed, node.get("fluxo"), K)
                    except Invalid as exc:
                        raise Invalid(f"line {lineno}: {exc}")
                else:
                    raise Invalid(f"line {lineno}: unknown leaf type")
                counts[tipo] += 1
                # Close finished branches; open the second child of the first unfinished one.
                while stack:
                    top = stack[-1]
                    if not top[2]:
                        top[2] = True
                        fixed[top[0]] = 1 - top[1]
                        break
                    fixed[top[0]] = -1
                    stack.pop()
                if not stack:
                    complete = True
            if not complete:
                raise Invalid("certificate ends before the root is complete")
        status = "VALIDO"
    except Invalid as exc:
        status = f"INVALIDO: {exc}"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        status = f"INVALIDO: unreadable input ({exc})"
    return {"status": status, "ramos": counts["ramo"], "folhas_exato": counts["exato"],
            "folhas_int": counts["int"], "folhas_par": counts["par"],
            "segundos": time.perf_counter() - start, "bytes": size}
