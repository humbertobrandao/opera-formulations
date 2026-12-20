"""Timed runs of the D-sub and their records (specification Sections 9.2 and 6.3).

Clock rules:
  t_inic      process start-up: libraries, compiled code loaded from the cache
              and warmed up on a fixed toy instance, verifier process started and
              warmed up on its own toy instance. Outside the budget; recorded.
  t_preparo   pair matrix and global flow of the D-sub.
  t_busca     search, without the time spent writing the certificate.
  t_escrita   writing the certificate during the search, and closing it.
  t_verif     the verifier on this query: reading the instance, its hash, K and
              the certificate. Only its start-up is outside the budget.

  T- = t_preparo + t_busca + t_escrita + t_verif, counted only when the
  verifier returns VALIDO; a proof emitted at 590 s and verified at 890 s does
  not count within 600 s, but both times stay in the record.

After the clock the certificate is compressed with zstd; its hash is the hash
of the uncompressed file that the verifier read.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time

import numpy as np
import zstandard

from . import __version__, dsub
from .evaluate import Rule
from .instance import profiles_from_weights


class VerifierProcess:
    """The verifier as a separate, warm process: started and warmed up before
    the clock; it imports nothing from the solver."""

    def __init__(self):
        t = time.perf_counter()
        self.proc = subprocess.Popen([sys.executable, "-m", "opfverify", "serve"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True)
        ready = json.loads(self.proc.stdout.readline())
        if not ready.get("ready"):
            raise RuntimeError(f"verifier failed its warm-up: {ready}")
        self.startup_seconds = time.perf_counter() - t

    def check(self, instance: str, queries: str, certificate: str) -> dict:
        self.proc.stdin.write(json.dumps({"instance": instance, "queries": queries,
                                          "certificate": certificate}) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(timeout=60)


def warm_up() -> float:
    """Load every compiled routine of the D-sub on a fixed toy instance."""
    t = time.perf_counter()
    prof = profiles_from_weights(np.array([[6, 6], [10, 2], [2, 10]]), np.array([1, -1, -1]))
    for cfg in (dsub.DsubConfig("BR1"), dsub.DsubConfig("BR0", False), dsub.DsubConfig("BR0", engine="sparse")):
        dsub.run(prof, 0, None, cfg)
    return time.perf_counter() - t


def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def provenance() -> dict:
    return {"commit": os.environ.get("GIT_COMMIT"), "arvore_alterada": os.environ.get("GIT_DIRTY"),
            "imagem": {"name": os.environ.get("IMAGE_NAME"), "digest": os.environ.get("IMAGE_ID")},
            "maquina": os.environ.get("HOST_NAME") or platform.node(), "cpu": platform.processor() or platform.machine(),
            "nucleos": os.environ.get("PINNED_CORES") or None, "limite_memoria": os.environ.get("MEMORY_LIMIT"),
            "threads_efetivos": 1, "versao_opf": __version__}


def timed_dsub(prof, query: dict, instance_path: str, queries_path: str, hash_consultas: str,
               cert_dir: str, verifier: VerifierProcess, config: dsub.DsubConfig = dsub.DsubConfig(),
               budget: float = 600.0, order: int = 0, t_inic: float = 0.0) -> dict:
    """One timed D-sub run on an open query; returns the runs.jsonl record."""
    qid, K = query["query_id"], int(query["K"])
    w = query["testemunha_W2"]
    witness = Rule(tuple(w["x"]), int(w["t"]), int(query["L0"]))
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = hashlib.sha256(f"{qid}|D-sub|{config.name}|{stamp}".encode()).hexdigest()[:16]
    cert = os.path.join(cert_dir, f"{run_id}.jsonl")
    res = dsub.run(prof, K, witness, config, time_limit=budget, certificate=cert, query_id=qid,
                   hash_instancia=query["hash_instancia"])
    t_verif, status, ver = None, None, None
    if res.verdict == "NO-GO":
        t = time.perf_counter()
        ver = verifier.check(instance_path, queries_path, cert)
        t_verif = time.perf_counter() - t
        status = ver["status"]
    total = res.t_preparo_s + res.t_busca_s + res.t_escrita_s + (t_verif or 0.0)
    valid = status == "VALIDO"
    rec = {"run_id": run_id, "query_id": qid, "hash_consultas": hash_consultas, "metodo": "D-sub",
           "configuracao": config.name, "semente": 0, "ordem_execucao": order,
           "veredito": res.verdict if (res.verdict != "NO-GO" or valid) else "INCONCLUSIVO",
           "garantia": "prova_conferida" if (res.verdict == "NO-GO" and valid) else None,
           "falha": res.failure if res.verdict != "NO-GO" else (None if valid else "prova_invalida"),
           "t_inic_s": t_inic, "t_preparo_s": res.t_preparo_s, "t_busca_s": res.t_busca_s,
           "t_escrita_s": res.t_escrita_s, "t_verificacao_s": t_verif,
           "T_neg_s": total if (res.verdict == "NO-GO" and valid) else None,
           "T_emissao_s": (res.t_preparo_s + res.t_busca_s + res.t_escrita_s) if res.verdict == "NO-GO" else None,
           "dentro_do_orcamento": bool(res.verdict == "NO-GO" and valid and total <= budget),
           "T_qualquer_s": (res.t_preparo_s + res.t_busca_s + res.t_escrita_s) if res.verdict in ("GO", "NO-GO") else None,
           "orcamento_s": budget, "nos": res.nodes, "folhas_exato": res.leaves["exato"],
           "folhas_int": res.leaves["int"], "folhas_par": res.leaves["par"],
           "folhas_por_profundidade": {str(k): v for k, v in sorted(res.leaves_by_depth.items())},
           "positivos_mantidos": res.positives_kept, "fluxos_herdados": res.inherited_flows,
           "aumentos_preservados": res.augments_kept, "aumentos_sondagem": res.augments_probe,
           "buscas_residuais": res.residual_searches, "incumbente": res.incumbent,
           "regra_GO": None if res.rule is None else {"x": list(res.rule.x), "t": res.rule.t, "V": res.rule.value},
           "start_passado": True, "start_aceito": True,
           "status_verificador": status, "versao_verificador": "opfverify " + __import__("opfverify").__version__,
           "memoria_pico_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
           "memoria_pares_mb": res.pairs_bytes / 1024 ** 2,
           "bytes_certificado": None, "bytes_certificado_comprimido": None, "hash_certificado": None,
           "data_hora": stamp, "versao_solver": None}
    rec.update(provenance())
    if res.verdict == "NO-GO" and os.path.exists(cert):
        # After the clock: hash of what the verifier read, then compress and drop the plain file.
        rec["hash_certificado"] = file_sha256(cert)
        rec["bytes_certificado"] = os.path.getsize(cert)
        with open(cert, "rb") as src, open(cert + ".zst", "wb") as dst:
            zstandard.ZstdCompressor(level=10).copy_stream(src, dst)
        rec["bytes_certificado_comprimido"] = os.path.getsize(cert + ".zst")
        os.remove(cert)
    return rec


def timed_solver(method: str, prof, query: dict, hash_consultas: str, seed: int, budget: float = 600.0,
                 session=None, order: int = 0, t_inic: float = 0.0) -> dict:
    """One timed comparator run on an open query; returns the runs.jsonl record.
    T- = t_preparo + t_busca when the solver reports NO-GO (guarantee 'reportado')."""
    from . import baselines
    qid, K = query["query_id"], int(query["K"])
    w = query["testemunha_W2"]
    witness = Rule(tuple(w["x"]), int(w["t"]), int(query["L0"]))
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = hashlib.sha256(f"{qid}|{method}|{seed}|{stamp}".encode()).hexdigest()[:16]
    r = baselines.solve(method, prof, K, witness, seed=seed, budget=budget, session=session)
    total = r.t_preparo_s + r.t_busca_s
    if method == "CP-SAT":
        import ortools
        version = "ortools " + ortools.__version__
    else:
        version = "gurobi " + session.version
    rec = {"run_id": run_id, "query_id": qid, "hash_consultas": hash_consultas, "metodo": method,
           "configuracao": method, "semente": seed, "ordem_execucao": order, "veredito": r.verdict,
           "garantia": "reportado" if r.verdict == "NO-GO" else None, "falha": r.failure,
           "t_inic_s": t_inic, "t_preparo_s": r.t_preparo_s, "t_busca_s": r.t_busca_s,
           "t_escrita_s": None, "t_verificacao_s": None,
           "T_neg_s": total if r.verdict == "NO-GO" else None,
           "dentro_do_orcamento": bool(r.verdict == "NO-GO" and total <= budget),
           "T_qualquer_s": total if r.verdict in ("GO", "NO-GO") else None, "orcamento_s": budget,
           "nos": r.nodes, "status_solver": r.status, "limite_final": r.bound,
           "start_passado": r.start_passed, "start_aceito": r.start_accepted,
           "regra_GO": None if r.rule is None else {"x": list(r.rule.x), "t": r.rule.t, "V": r.rule.value},
           "t_separacao_s": r.extra.get("t_separacao_s"), "chamadas_separacao": r.extra.get("chamadas_separacao"),
           "extra": {k: v for k, v in r.extra.items() if k != "diagnostico"}, "diagnostico": r.extra.get("diagnostico"),
           "versao_solver": version, "data_hora": stamp,
           "memoria_pico_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0}
    rec.update(provenance())
    return rec
