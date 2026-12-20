"""Query, run and truth registries (specification Sections 3.3 and 9.3).

Three JSON Lines files:

  queries.jsonl       one line per query; written once and never changed (a new
                      version is a new file, queries_v2.jsonl, with the reason
                      in CAMPAIGN.md)
  runs.jsonl          one line per execution; append only
  truth_events.jsonl  later evidence of GO (checked rule) or NO-GO (checked
                      proof or complete enumeration); append only

Two cells of the grid with the same integer instance and the same K are the
same mathematical query: it runs once, 'rotulos' keeps the descriptions of the
cells and 'peso' counts them. In every average each planned cell counts once,
so a query enters with its weight. A query is never labelled NO-GO because no
heuristic found a GO.

Field names follow the specification, which fixes the registry vocabulary.
"""

from __future__ import annotations

import hashlib
import json
import os
from fractions import Fraction

# Fields that measure time; they are left out of the screening signature, which
# must be identical on any machine and under any load.
TIME_FIELDS = {"t_W2_s", "t_pares_s", "t_fluxo_global_s"}


def query_id(hash_instancia: str, K: int) -> str:
    """Same instance and same K give the same query."""
    return "q" + hashlib.sha256(f"{hash_instancia}|{int(K)}".encode()).hexdigest()[:16]


def query_record(meta: dict, screening: dict, hash_instancia: str, label: str, versao: int = 1) -> dict:
    """One line of queries.jsonl. meta holds the cell description (registro, base,
    papel_base, semente_celula, representacao, D, m, a, b, referencia, margem)."""
    rec = {"query_id": query_id(hash_instancia, screening["K"]), "versao": versao,
           "hash_instancia": hash_instancia}
    rec.update(meta)
    rec.update(screening)
    # Only a GO is known at freezing time without a separate check: the witness
    # was re-evaluated by the exact evaluator. A NO-GO enters truth_events only
    # after its certificate passes the verifier.
    rec["verdade_no_congelamento"] = "GO" if screening["classe_inicial"] == "GO_imediato" else None
    rec["rotulos"] = [label]
    rec["peso"] = 1
    return rec


class QueryRegistry:
    """Queries of one version, deduplicated by query_id."""

    def __init__(self):
        self.queries: dict[str, dict] = {}

    def add(self, rec: dict) -> dict:
        qid = rec["query_id"]
        if qid not in self.queries:
            self.queries[qid] = dict(rec)
            return self.queries[qid]
        old = self.queries[qid]
        if old["classe_inicial"] != rec["classe_inicial"] or old["K"] != rec["K"]:
            raise ValueError(f"query {qid} screened twice with different results")
        old["rotulos"] = old["rotulos"] + [l for l in rec["rotulos"] if l not in old["rotulos"]]
        old["peso"] += rec["peso"]
        return old

    def lines(self) -> list[str]:
        return [json.dumps(self.queries[q], sort_keys=True, ensure_ascii=True) for q in sorted(self.queries)]

    def write(self, path: str) -> str:
        """Write once; returns hash_consultas, the SHA-256 of the file."""
        if os.path.exists(path):
            raise FileExistsError(f"{path} exists; a query registry is never rewritten")
        data = ("\n".join(self.lines()) + "\n").encode() if self.queries else b""
        with open(path, "xb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        return hashlib.sha256(data).hexdigest()

    def signature(self) -> str:
        """SHA-256 of every field except times: equal signatures mean the same
        queries, classes, bounds and witnesses."""
        clean = [{k: v for k, v in self.queries[q].items() if k not in TIME_FIELDS} for q in sorted(self.queries)]
        return hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()


def append_line(path: str, rec: dict) -> None:
    """Append one record to runs.jsonl or truth_events.jsonl, durably."""
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def read_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def file_sha256(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def solved_no_go(run: dict, T: float) -> bool:
    """Y = 1[T- <= T]: a NO-GO within T seconds (for the D-sub only with a
    verified proof, which the run records as guarantee 'prova_conferida')."""
    t = run.get("T_neg_s")
    return run.get("veredito") == "NO-GO" and t is not None and t <= T


def query_score(runs: list[dict], T: float) -> Fraction:
    """Mean of Y over the repetitions of one method on one query (never the best seed)."""
    if not runs:
        raise ValueError("a planned run is missing")
    return Fraction(sum(solved_no_go(r, T) for r in runs), len(runs))


def coverage(queries: list[dict], runs_by_query: dict, T: float) -> Fraction | None:
    """C = sum_q peso_q * Ybar_q / sum_q peso_q over the open queries given.
    Returns None for an empty collection (not applicable, never zero)."""
    open_q = [q for q in queries if q["classe_inicial"] == "aberta"]
    total = sum(q["peso"] for q in open_q)
    if total == 0:
        return None
    return sum(q["peso"] * query_score(runs_by_query[q["query_id"]], T) for q in open_q) / total
