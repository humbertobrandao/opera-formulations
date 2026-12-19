"""Campaigns: a fixed plan of runs shared by long-lived workers
(specification Section 9.5; decisions PO-D29 to PO-D33).

A campaign is a directory (results/campaigns/<name>/) with:

  campaign.json   what the plan was built from (queries file and its hash,
                  register root, order seed, budgets); written once
  plan.jsonl      the jobs, in the drawn order; written once
  claims/         <job_id>.<launch> created atomically by the worker that takes
                  the job (O_CREAT | O_EXCL), so no job runs twice in a launch
  runs/           <job_id>.json, the record of a finished job (atomic rename)
  instances/      canonical instances read by the verifier

Workers are processes that live through the whole campaign, one per container,
pinned by tools/campaign.py to their cores:

  timed workers     one per physical performance core (both logical CPUs);
                    a timed worker with a Gurobi license opens one session at
                    start-up and reuses it for every run (t_inic, outside the
                    budget), so sessions are never opened in bursts
  untimed workers   one per efficiency core; untimed jobs only (enumerations)

Each worker walks the plan in its order and takes the first job it may run:
the right class, a license if the job needs Gurobi, no record yet, no claim in
this launch. Load jobs (papel 'carga') exist only to keep the machine under the
planned load while measured jobs run; a worker takes one only while some
measured job has no record yet. The slot of each run is therefore the first
free worker in a randomly drawn order; it is recorded in the run (nucleos,
trabalhador, licenca).

Resume: a new launch (a new launch id) redoes every job without a record; jobs
with a record are never repeated. When a worker container dies in the middle
of a job (for instance killed for exceeding its memory limit), the supervisor
starts it again and the worker closes the orphan job with an INCONCLUSIVO
record ('estouro_memoria' when the exit code was 137), so a job that breaks
the memory limit is not retried forever.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import time

import numpy as np

from .log import say
from .registry import file_sha256, read_jsonl

# Ablations of specification 011, Section 5.6 (one change each with respect to D-sub-R);
# D-sub-BR0 is the ablation without the restriction of positives.
ABLATION_METHODS = {"D-sub-R-sem-poda", "D-sub-R-fluxo-zero", "D-sub-BR0", "D-sub-R-BR1"}
# Root certificate of an immediate NO-GO (Section 11.9): D-sub without the
# restriction of positives, outside the clock; it closes at the root.
ROOT_CERTIFICATE = "CERT-RAIZ"
TRUTH_METHODS = {"T-DANO-C0", "T-DANO-C4", "T-DANO-C16", "T-DANO-C64", "T-DANO-C128", "T-DANO-W16",
                 "T-DANO-W64", "T-DANO-W256", "T-DANO-LIVRE", "T-FNI", "T-MMAX"}
MECHANISM = "MECANISMO"          # mechanism sample (Section 11.3): bounds of one region, no verdict
GUROBI_METHODS = {"S0", "S1", "S1-agressivo", "M-max", "P3", "P3+", "P3A", "MX", "PRIMAL-H6", MECHANISM} | TRUTH_METHODS
TIMED_METHODS = GUROBI_METHODS | {"D-sub", "D-sub-BR0", "D-sub-sem-poda", "CP-SAT", "SMOOTH", "CORE-DIRECT",
                                   "CORE-CERT", "M1-BLOCK-R", "M1-BLOCK-G", "M1-MARGIN", "M1-CARD",
                                   "M2-RELINK", "M2-JENSEN", "M3-EDITS", "M3-PORTFOLIO",
                                   "M3-PAIRING", "M4-PAIRJ", "M5-LIFT", "M5-BALL3", "D-sub-SPARSE",
                                   "SMOOTH-OPF", "E0-T", "E0-G", "D-sub-R", "PORT"} | ABLATION_METHODS
UNTIMED_METHODS = {"E0", "POOL-arvores", "POOL-heterogeneo", "SCREEN", "DIAG-RAIZ", "DIAG-ESTRUTURA", "SONDA",
                   "E0-G-V", ROOT_CERTIFICATE}
STOP_FILE = "STOP"
WAIT = {"_esperar": True}


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _write_once(path: str, text: str) -> None:
    with open(path, "x", encoding="utf-8") as fh:
        fh.write(text)


def unique_tmp(path: str) -> str:
    """Temporary name for an atomic write. Never built from the PID: every
    container runs its worker as PID 1, so the PID does not tell two workers
    apart (control j00001 of the main block, 28/11/2026)."""
    import uuid
    return f"{path}.tmp-{uuid.uuid4().hex}"


def _atomic_json(path: str, rec: dict) -> None:
    tmp = unique_tmp(path)
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, sort_keys=True, ensure_ascii=True)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def job(method: str, query_id: str, seed: int, budget: float, papel: str = "medida", extra: dict | None = None) -> dict:
    if method not in TIMED_METHODS | UNTIMED_METHODS:
        raise ValueError(f"unknown method {method}")
    out = {"metodo": method, "query_id": query_id, "semente": int(seed), "orcamento_s": float(budget),
           "classe": "nao_cronometrada" if method in UNTIMED_METHODS else "cronometrada",
           "gurobi": method in GUROBI_METHODS, "papel": papel}
    out.update(extra or {})
    return out


def write_plan(camp: str, queries_path: str, root: str, measured: list[dict], order_seed: int,
               load: list[dict] | None = None, meta: dict | None = None, first: list[dict] | None = None,
               keep_order: bool = False) -> dict:
    """Draw the order of the measured jobs (seed recorded), append the load jobs
    after them, and write campaign.json and plan.jsonl once. The jobs in first
    (controls, papel 'controle') come before everything, in the given order."""
    os.makedirs(camp, exist_ok=False)
    for sub in ("claims", "runs", "instances"):
        os.makedirs(os.path.join(camp, sub))
    perm = (np.arange(len(measured)) if keep_order else np.random.default_rng(order_seed).permutation(len(measured))) \
        if measured else []
    jobs = ([dict(j, papel="controle") for j in (first or [])] + [dict(measured[int(i)]) for i in perm]
            + [dict(j) for j in (load or [])])
    for k, j in enumerate(jobs):
        j["job_id"] = f"j{k:05d}"
        j["ordem"] = k
    info = {"nome": os.path.basename(os.path.normpath(camp)), "criado": now(), "consultas": queries_path,
            "hash_consultas": file_sha256(queries_path) if queries_path else None, "raiz_registros": root, "semente_ordem": int(order_seed),
            "n_medidas": len(measured), "n_carga": len(load or []), "n_controles": len(first or [])}
    info.update(meta or {})
    _write_once(os.path.join(camp, "campaign.json"), json.dumps(info, indent=1, sort_keys=True) + "\n")
    _write_once(os.path.join(camp, "plan.jsonl"),
                "".join(json.dumps(j, sort_keys=True) + "\n" for j in jobs))
    return info


def pool_jobs(datasets: list[str], seeds: list[int], kinds: list[str]) -> list[dict]:
    """One untimed job per pool cell (dataset, seed, kind); query_id holds the dataset."""
    return [job("POOL-" + k, d, s, 0.0) for d in datasets for s in seeds for k in kinds]


def open_query_jobs(queries_path: str, methods: list[str], seeds: list[int], budget: float) -> list[dict]:
    """Every open query of the registry with every method; the D-sub is
    deterministic and runs once, the solvers once per seed."""
    out = []
    for q in read_jsonl(queries_path):
        if q["classe_inicial"] != "aberta":
            continue
        for m in methods:
            for s in ([0] if m.startswith("D-sub") or m == "E0" else seeds):
                out.append(job(m, q["query_id"], s, budget))
    return out


class Campaign:
    def __init__(self, camp: str):
        self.dir = camp
        with open(os.path.join(camp, "campaign.json"), encoding="utf-8") as fh:
            self.info = json.load(fh)
        self.plan = read_jsonl(os.path.join(camp, "plan.jsonl"))

    def result_path(self, job_id: str) -> str:
        return os.path.join(self.dir, "runs", job_id + ".json")

    def done(self) -> set[str]:
        return {f[:-5] for f in os.listdir(os.path.join(self.dir, "runs")) if f.endswith(".json")}

    def claims(self, launch: str) -> dict[str, dict]:
        out = {}
        for f in os.listdir(os.path.join(self.dir, "claims")):
            jid, _, lid = f.partition(".")
            if lid == launch:
                try:
                    with open(os.path.join(self.dir, "claims", f), encoding="utf-8") as fh:
                        out[jid] = json.load(fh)
                except (OSError, ValueError):
                    out[jid] = {}
        return out

    def claim(self, job_id: str, launch: str, worker: str) -> bool:
        path = os.path.join(self.dir, "claims", f"{job_id}.{launch}")
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            return False
        with os.fdopen(fd, "w") as fh:
            json.dump({"trabalhador": worker, "inicio": now(), "pid": os.getpid()}, fh)
        return True

    def stopped(self) -> str | None:
        path = os.path.join(self.dir, STOP_FILE)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                return fh.read().strip() or "stopped"
        return None

    def stop(self, reason: str) -> None:
        with open(os.path.join(self.dir, STOP_FILE), "a", encoding="utf-8") as fh:
            fh.write(reason + "\n")

    def next_job(self, launch: str, worker_class: str, has_gurobi: bool, worker: str) -> dict | None:
        """The next job of this worker; None when nothing is left (or the
        campaign was stopped); WAIT while the controls of the campaign are not
        all finished and this worker cannot take one of them."""
        if self.stopped():
            return None
        done, claimed = self.done(), self.claims(launch)
        controls = [j for j in self.plan if j["papel"] == "controle"]
        if controls and any(j["job_id"] not in done for j in controls):
            for j in controls:
                if (j["classe"] != worker_class or j["job_id"] in done or j["job_id"] in claimed
                        or (j["gurobi"] and not has_gurobi)):
                    continue
                if self.claim(j["job_id"], launch, worker):
                    return j
            return WAIT
        # Phases (specification 011, Section 11.1): a job with a phase starts
        # only when every job of the earlier phases has a record.
        phased = [j for j in self.plan if j.get("fase") is not None]
        gate = min((j["fase"] for j in phased if j["job_id"] not in done), default=None)
        if gate is not None and worker_class == "cronometrada":
            for j in phased:
                if (j["fase"] != gate or j["classe"] != worker_class or j["job_id"] in done or j["job_id"] in claimed
                        or (j["gurobi"] and not has_gurobi)):
                    continue
                if self.claim(j["job_id"], launch, worker):
                    return j
            if any(j["fase"] == gate and j["classe"] == worker_class and j["job_id"] not in done
                   and j["job_id"] in claimed for j in phased):
                return WAIT
        measured_open = any(j["papel"] == "medida" and j["job_id"] not in done for j in self.plan)
        for j in self.plan:
            if j.get("fase") is not None:
                continue
            if (j["classe"] != worker_class or (j["gurobi"] and not has_gurobi)
                    or j["job_id"] in done or j["job_id"] in claimed):
                continue
            if j["papel"] == "carga" and not measured_open:
                continue
            if self.claim(j["job_id"], launch, worker):
                return j
        return None

    def progress(self) -> dict:
        done = self.done()
        by = {}
        for j in self.plan:
            k = (j["papel"], j["classe"])
            tot, fin = by.get(k, (0, 0))
            by[k] = (tot + 1, fin + (j["job_id"] in done))
        return {f"{p}/{c}": {"total": t, "feitos": f} for (p, c), (t, f) in sorted(by.items())}

    def collect_with_plan(self) -> list[dict]:
        """collect() with the plan fields every analysis needs (bloco, fase)
        copied from the plan by job_id: the run records of the main block
        launched on 28/11/2026 do not carry them, and without them a
        repetition would be read as an original run."""
        plan = {j["job_id"]: j for j in self.plan}
        out = []
        for r in self.collect():
            j = plan.get(r.get("job_id"), {})
            for k in ("bloco", "fase"):
                if r.get(k) is None and j.get(k) is not None:
                    r[k] = j[k]
            out.append(r)
        return out

    def collect(self) -> list[dict]:
        """The records of the finished jobs, in plan order."""
        out = []
        for j in self.plan:
            p = self.result_path(j["job_id"])
            if os.path.exists(p):
                with open(p, encoding="utf-8") as fh:
                    out.append(json.load(fh))
        return out


class InstanceCache:
    """Rebuild each query's integer instance from its register and check its hash."""

    def __init__(self, camp: Campaign, queries: dict[str, dict]):
        self.camp, self.queries = camp, queries
        self.registers: dict[str, object] = {}
        self.profiles: dict[str, object] = {}

    def get(self, qid: str):
        from . import canonical
        from .artifacts import load_register
        from .instance import Payoffs, build_instance
        if qid in self.profiles:
            return self.profiles[qid]
        q = self.queries[qid]
        if q.get("tipo_pool"):
            from . import pilot
            # The kind is part of the key: the same dataset and seed have a tree pool and
            # a heterogeneous pool (support blocks, 18/12/2026: 36 jobs stopped here).
            key = (q["base"], int(q["semente_celula"]), q["tipo_pool"])
            if key not in self.registers:
                self.registers[key] = pilot.load_pool("data/pools", key[0], key[1], kind=key[2])
            pool = self.registers[key]
            if pool["sha256"] != q["registro_sha256"]:
                raise RuntimeError(f"the pool of {qid} differs from the one screened")
            prof = pilot.cell_instance(pool, q["representacao"], int(q["m"]), int(q["rho"]),
                                       q.get("erro_caro", "FN"), int(q.get("D", pilot.D)))[0].profiles
            return self._store(qid, q, prof)
        if q["registro"] not in self.registers:
            self.registers[q["registro"]] = load_register(os.path.join(self.camp.info["raiz_registros"],
                                                                       q["registro"]))
        r = self.registers[q["registro"]]
        prof = build_instance(r.prob, r.y, q["representacao"], int(q["D"]), Payoffs(int(q["a"]), int(q["b"]))).profiles
        return self._store(qid, q, prof)

    def _store(self, qid: str, q: dict, prof):
        from . import canonical
        path = os.path.join(self.camp.dir, "instances", q["hash_instancia"] + ".bin")
        tmp = unique_tmp(path)
        if canonical.write(prof, tmp) != q["hash_instancia"]:
            raise RuntimeError(f"rebuilt instance of {qid} differs from the registry")
        try:
            os.replace(tmp, path)          # identical bytes: the last writer wins harmlessly
        except FileNotFoundError:
            if not (os.path.exists(path) and hashlib.sha256(open(path, "rb").read()).hexdigest() == q["hash_instancia"]):
                raise
        if len(self.profiles) > 8:
            self.profiles.pop(next(iter(self.profiles)))
        self.profiles[qid] = (prof, path)
        return self.profiles[qid]


def _orphan_record(j: dict, worker: str, last_exit: int | None) -> dict:
    return {"job_id": j["job_id"], "ordem_plano": j["ordem"], "papel": j["papel"], "metodo": j["metodo"],
            "query_id": j["query_id"], "semente": j["semente"], "orcamento_s": j["orcamento_s"],
            "veredito": "INCONCLUSIVO", "T_neg_s": None, "T_qualquer_s": None, "dentro_do_orcamento": False,
            "falha": "estouro_memoria" if last_exit == 137 else "processo_encerrado",
            "codigo_saida_processo": last_exit, "trabalhador": worker, "fim": now(),
            "nucleos": os.environ.get("PINNED_CORES") or None}


def ablation_configs() -> dict:
    """The four ablations of specification 011, Section 5.6, each one change from
    D-sub-R (BR0, restriction of positives with lambda = 1.4)."""
    from .dsub import DsubConfig
    return {"D-sub-R-sem-poda": DsubConfig("BR0", pair_pruning=False, restrict=1.4),
            "D-sub-R-fluxo-zero": DsubConfig("BR0", restrict=1.4, inherit_flow=False),
            "D-sub-BR0": DsubConfig("BR0"),
            "D-sub-R-BR1": DsubConfig("BR1", restrict=1.4)}


def check_control(j: dict, rec: dict) -> str | None:
    """A control fails when its verdict contradicts the known truth, or when a
    method that must decide it (deve_decidir) ends without a verdict."""
    want, got = j.get("verdade_esperada"), rec.get("veredito")
    if got in ("GO", "NO-GO") and want and got != want:
        return f"verdict {got} contradicts the known truth {want}"
    if j.get("deve_decidir") and got not in ("GO", "NO-GO"):
        return f"no verdict ({rec.get('falha')}) where the method must decide"
    if rec.get("falha") and rec.get("falha") not in ("limite_de_busca",) and got not in ("GO", "NO-GO"):
        return f"failure {rec.get('falha')}"
    return None


def run_worker(camp_dir: str, worker: str, worker_class: str, launch: str, use_gurobi: bool,
               last_exit: int | None = None, wait_license: float = 3600.0) -> int:
    from . import runner
    from .dsub import DsubConfig
    tag = f"worker {worker}"
    camp = Campaign(camp_dir)
    queries = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])} if camp.info["consultas"] else {}
    if camp.info["consultas"] and file_sha256(camp.info["consultas"]) != camp.info["hash_consultas"]:
        say(tag, "FAIL the query registry changed after the plan was written")
        return 1
    # Jobs of this worker left without a record by a previous container of the same launch.
    done = camp.done()
    for jid, c in camp.claims(launch).items():
        if c.get("trabalhador") == worker and jid not in done:
            j = next(x for x in camp.plan if x["job_id"] == jid)
            rec = _orphan_record(j, worker, last_exit)
            if j.get("papel") == "controle":
                rec["verdade_esperada"] = j.get("verdade_esperada")
                rec["controle_falhou"] = check_control(j, rec) or f"failure {rec['falha']}"
            _atomic_json(camp.result_path(jid), rec)
            say(tag, f"{jid} {j['metodo']} closed as INCONCLUSIVO (container ended during the run, "
                     f"exit code {last_exit})")
            if rec.get("controle_falhou"):     # a control that never finished is a failed control
                camp.stop(f"{jid} {j['metodo']} {j['query_id']}: {rec['controle_falhou']}")
                say(tag, f"CONTROL FAILED, campaign stopped: {rec['controle_falhou']}")
    t0 = time.perf_counter()
    session, verifier = None, None
    mine = [j for j in camp.plan if j["classe"] == worker_class]
    if worker_class == "cronometrada":
        if use_gurobi and any(j["gurobi"] for j in mine):
            from .baselines import GurobiSession, LicenseUnavailable
            try:
                session = GurobiSession(wait_s=wait_license, log=lambda m: say(tag, m))
            except LicenseUnavailable as exc:
                say(tag, f"no Gurobi session within {wait_license:.0f} s ({exc}); taking only jobs without Gurobi")
        if any(j["metodo"] in ("P3", "P3+") for j in mine):
            from . import p3
            p3.warm_up()
        if any(j["metodo"] in ("M1-CARD", "M2-JENSEN", "M3-PAIRING", "M4-PAIRJ", "M5-LIFT") for j in mine):
            from . import pairing, slab
            slab.warm_up()
            pairing.warm_up()
        if any(j["metodo"] in ("E0-G", "PORT") for j in mine):
            from . import gray
            gray.warm_up()
        if any(j["metodo"].startswith("D-sub") or j["metodo"] == "PORT" for j in mine):
            runner.warm_up()
            verifier = runner.VerifierProcess()
    elif any(j["metodo"] == ROOT_CERTIFICATE for j in mine):         # untimed D-sub with a certificate
        verifier = runner.VerifierProcess()
    if session is not None:
        from . import baselines
        baselines.DIAG_DIR = os.path.join(camp.dir, "solver_logs")
    t_inic = time.perf_counter() - t0
    lic = os.environ.get("GUROBI_LICENSE_NAME") if session else None
    say(tag, f"start-up {t_inic:.1f} s; class {worker_class}; cores {os.environ.get('PINNED_CORES')}; "
             f"Gurobi {'session open (' + str(lic) + ')' if session else 'no'}; launch {launch}")
    cache = InstanceCache(camp, queries)
    configs = {"D-sub": DsubConfig("BR1"), "D-sub-BR0": DsubConfig("BR0"),
               "D-sub-SPARSE": DsubConfig("BR0", engine="sparse"),
               "D-sub-R": DsubConfig("BR0", restrict=1.4),
               "D-sub-sem-poda": DsubConfig("BR0", pair_pruning=False),
               **ablation_configs(), ROOT_CERTIFICATE: DsubConfig("BR0")}
    count = 0
    try:
        while True:
            j = camp.next_job(launch, worker_class, session is not None, worker)
            if j is None:
                if camp.stopped():
                    say(tag, f"campaign stopped: {camp.stopped()}")
                break
            if j is WAIT:
                time.sleep(10)
                continue
            start = now()
            if j["metodo"] == "SCREEN":
                from .pilot import screen_cell
                q = screen_cell("data/pools", j["celula"], int(j["orcamento_W2"]))
                rec = {"metodo": "SCREEN", "query_id": q["query_id"], "veredito": None, "consulta": q}
                rec.update(runner.provenance())
                rec.update({"job_id": j["job_id"], "ordem_plano": j["ordem"], "papel": j["papel"],
                            "trabalhador": worker, "inicio": start, "fim": now(), "lancamento": launch})
                _atomic_json(camp.result_path(j["job_id"]), rec)
                count += 1
                say(tag, f"{j['job_id']} SCREEN {q['rotulos'][0]}: K={q['K']} L0={q['L0']} -> {q['classe_inicial']} "
                         f"(W2 {q['avaliacoes_W2']} evaluations {q['t_W2_s']:.1f} s)")
                continue
            if j["metodo"].startswith("POOL-"):
                from .pools import cells
                info = cells.run_cell(".", j["query_id"], j["semente"], j["metodo"][5:], "data/pools")
                rec = {"metodo": j["metodo"], "query_id": j["query_id"], "veredito": None,
                       "elegivel": info["elegivel"], "modelos": info.get("modelos"),
                       "falhas": info.get("falhas"), "sha256_registro": info.get("sha256_registro"),
                       "t_total_s": info.get("t_total_s")}
                rec.update(runner.provenance())
                rec.update({"job_id": j["job_id"], "ordem_plano": j["ordem"], "papel": j["papel"],
                            "trabalhador": worker, "inicio": start, "fim": now(), "lancamento": launch})
                _atomic_json(camp.result_path(j["job_id"]), rec)
                count += 1
                say(tag, f"{j['job_id']} {j['metodo']} {j['query_id']} seed={j['semente']}: "
                         f"eligible={info['elegivel']} models={info.get('modelos')} "
                         f"failures={len(info.get('falhas') or {})} {info.get('t_total_s', 0):.0f} s")
                continue
            q = queries[j["query_id"]]
            prof, path = cache.get(j["query_id"])
            if j["metodo"].startswith("DIAG-"):
                from . import study
                t_d = time.perf_counter()
                if j["metodo"] == "DIAG-RAIZ":
                    diag = study.diag_root(prof, int(q["K"]), q.get("limite_global"), time_limit=j["orcamento_s"],
                                           witness_x=q["testemunha_W2"]["x"])
                else:
                    diag = study.diag_structure(prof)
                rec = {"metodo": j["metodo"], "query_id": j["query_id"], "veredito": None, "diagnostico": diag,
                       "t_total_s": time.perf_counter() - t_d}
                rec.update(runner.provenance())
                rec.update({"job_id": j["job_id"], "ordem_plano": j["ordem"], "papel": j["papel"],
                            "trabalhador": worker, "inicio": start, "fim": now(), "lancamento": launch})
                _atomic_json(camp.result_path(j["job_id"]), rec)
                count += 1
                say(tag, f"{j['job_id']} {j['metodo']} {q['rotulos'][0]}: {json.dumps({k: v for k, v in diag.items() if k != 'LP_trajetoria'})}")
                continue
            if j["metodo"] == "SONDA":
                from . import frontier
                from .dsub import DsubConfig
                out = {}
                for name, cfg in (("BR0", DsubConfig("BR0")), ("D-sub-R", frontier.DEFAULT_PORT_CONFIG)):
                    out[name] = frontier.probe_tree(prof, int(q["K"]), cfg, dives=int(j.get("mergulhos", 40)),
                                                    seed=int(j["semente"]), time_limit=j["orcamento_s"] / 2)
                rec = {"metodo": "SONDA", "query_id": j["query_id"], "veredito": None, "sonda": out}
                rec.update(runner.provenance())
            elif j["metodo"] == MECHANISM:
                from . import mechanism
                med = mechanism.measure(prof, int(q["K"]), j["caminho"], session)
                rec = {"metodo": MECHANISM, "query_id": j["query_id"], "veredito": None, "regiao": j["regiao"],
                       "profundidade": j["profundidade"], "caminho": j["caminho"], "medidas": med}
                rec.update(runner.provenance())
            elif j["metodo"] in ("E0-G", "E0-G-V"):        # E0-G-V: truth pass, outside the clock
                from . import frontier
                rec = frontier.timed_e0g(prof, q, j["orcamento_s"])
                rec["metodo"] = j["metodo"]
                rec.update(runner.provenance())
            elif j["metodo"] == "PORT":
                from . import frontier
                rec = frontier.port(prof, q, path, camp.info["consultas"], camp.info["hash_consultas"],
                                    os.path.join(camp.dir, "certificates"), verifier, j["orcamento_s"],
                                    j["ordem"], t_inic)
            elif j["metodo"] in TRUTH_METHODS:
                from . import truth
                rec = truth.run(session, j["metodo"], prof, q, queries, j["orcamento_s"], j["semente"])
                rec["grupo"] = j.get("grupo")
                rec.update(runner.provenance())
            elif j["metodo"].startswith(("M1-", "M2-", "M3-", "M4-", "M5-")) or j["metodo"] == "SMOOTH-OPF":
                from . import methods
                cert_dir = os.path.join(camp.dir, "certificates")
                os.makedirs(cert_dir, exist_ok=True)
                rec = methods.run(j["metodo"], prof, q, queries, j["orcamento_s"], j["semente"], cert_dir,
                                  j["job_id"])
                rec.update(runner.provenance())
            elif j["metodo"] in ("SMOOTH", "CORE-DIRECT", "CORE-CERT"):
                from . import cores
                cert_dir = os.path.join(camp.dir, "certificates")
                os.makedirs(cert_dir, exist_ok=True)
                rec = cores.run(j["metodo"], prof, q, j["orcamento_s"], j["semente"], cert_dir, j["job_id"])
                rec.update(runner.provenance())
            elif j["metodo"] in configs:
                cert_dir = os.path.join(camp.dir, "certificates")
                os.makedirs(cert_dir, exist_ok=True)
                rec = runner.timed_dsub(prof, q, path, camp.info["consultas"], camp.info["hash_consultas"],
                                        cert_dir, verifier, configs[j["metodo"]], budget=j["orcamento_s"],
                                        order=j["ordem"], t_inic=t_inic)
                rec["metodo"] = j["metodo"]
            elif j["metodo"] in ("E0", "E0-T"):
                from .evaluate import enumerate_all
                e = enumerate_all(prof, time_limit=j["orcamento_s"])
                rec = {"metodo": j["metodo"], "query_id": j["query_id"],
                       "U_estrela": None if e.optimum is None else int(e.optimum.value),
                       "completa": bool(e.completed), "selecoes_avaliadas": int(e.selections),
                       "t_enumeracao_s": e.seconds, "veredito": None}
                if j["metodo"] == "E0-T" and e.completed and e.optimum is not None:
                    go = int(e.optimum.value) >= int(q["K"]) + 1
                    rec.update(veredito="GO" if go else "NO-GO", K=int(q["K"]),
                               T_qualquer_s=e.seconds if go else None, T_neg_s=None if go else e.seconds,
                               regra_GO={"x": list(map(int, e.optimum.x)), "t": int(e.optimum.t),
                                         "valor": int(e.optimum.value)} if go else None,
                               dentro_do_orcamento=e.seconds <= j["orcamento_s"])
                rec.update(runner.provenance())
            else:
                rec = runner.timed_solver(j["metodo"], prof, q, camp.info["hash_consultas"], j["semente"],
                                          j["orcamento_s"], session, j["ordem"], t_inic)
            rec.update({"job_id": j["job_id"], "ordem_plano": j["ordem"], "papel": j["papel"],
                        "trabalhador": worker, "licenca": lic if j["gurobi"] else None,
                        "inicio": start, "fim": now(), "lancamento": launch,
                        "orcamento_s": j["orcamento_s"], "bloco": j.get("bloco"), "fase": j.get("fase")})
            if j["papel"] == "controle":
                rec["verdade_esperada"] = j.get("verdade_esperada")
                bad = check_control(j, rec)
                if bad:
                    rec["controle_falhou"] = bad
            _atomic_json(camp.result_path(j["job_id"]), rec)
            if j["papel"] == "controle" and rec.get("controle_falhou"):
                camp.stop(f"{j['job_id']} {j['metodo']} {q['rotulos'][0]}: {rec['controle_falhou']}")
                say(tag, f"CONTROL FAILED, campaign stopped: {rec['controle_falhou']}")
            count += 1
            say(tag, f"{j['job_id']} {j['papel']} {j['metodo']} seed={j['semente']} {q['rotulos'][0]}: "
                     f"{rec.get('veredito')} T-={rec.get('T_neg_s')} failure={rec.get('falha')}")
    finally:
        if verifier is not None:
            verifier.close()
        if session is not None:
            session.close()
    say(tag, f"done: {count} job(s) in this container; campaign progress {json.dumps(camp.progress())}")
    return 0


# ---------------------------------------------------------------- noise measurement (Section 9.5)

def run_seconds(r: dict) -> float | None:
    """Time to a verdict, as compared by the noise measurement: for the D-sub
    preparation, search, writing and verification; for a solver preparation
    and search. None when the run reached no verdict."""
    if r.get("veredito") not in ("GO", "NO-GO"):
        return None
    return sum(r.get(k) or 0.0 for k in ("t_preparo_s", "t_busca_s", "t_escrita_s", "t_verificacao_s"))


def noise_sample(probe_runs: list[dict], seed: int, size: int = 30, methods=("D-sub", "S1"),
                 lo: float = 10.0, hi: float = 300.0) -> tuple[list[dict], dict]:
    """Draw the runs of the noise measurement: half of each method among the
    probe runs that took between lo and hi seconds; a method with too few runs
    gives all of them and the rest comes from the other runs in range (other
    candidates included), drawn with the same seed."""
    rng = np.random.default_rng(seed)
    eligible = [r for r in probe_runs if r.get("papel") == "medida" and run_seconds(r) is not None
                and lo <= run_seconds(r) <= hi]
    eligible.sort(key=lambda r: r["job_id"])
    per = size // len(methods)
    chosen: list[dict] = []
    for m in methods:
        pool = [r for r in eligible if r["metodo"] == m]
        idx = rng.permutation(len(pool))[:per]
        chosen += [pool[int(i)] for i in sorted(idx)]
    if len(chosen) < size:
        ids = {r["job_id"] for r in chosen}
        rest = [r for r in eligible if r["job_id"] not in ids]
        idx = rng.permutation(len(rest))[:size - len(chosen)]
        chosen += [rest[int(i)] for i in sorted(idx)]
    info = {"semente_amostra": seed, "elegiveis": len(eligible), "amostra": len(chosen),
            "por_metodo": {m: sum(r["metodo"] == m for r in chosen) for m in sorted({r["metodo"] for r in chosen})},
            "faixa_s": [lo, hi]}
    return chosen, info


def noise_report(probe_runs: list[dict], loaded_runs: list[dict], max_ratio: float = 1.05) -> dict:
    """Ratio loaded/solo per measured run; criterion: median ratio <= max_ratio
    and no verdict changed."""
    solo = {(r["metodo"], r["query_id"], r["semente"]): r for r in probe_runs if r.get("papel") == "medida"}
    rows, changed = [], 0
    for r in loaded_runs:
        if r.get("papel") != "medida":
            continue
        s = solo.get((r["metodo"], r["query_id"], r["semente"]))
        if s is None:
            continue
        ts, tl = run_seconds(s), run_seconds(r)
        swap = s.get("veredito") != r.get("veredito")
        changed += swap
        rows.append({"metodo": r["metodo"], "query_id": r["query_id"], "semente": r["semente"],
                     "t_sozinha_s": ts, "t_carga_s": tl, "razao": (tl / ts) if (ts and tl) else None,
                     "veredito_sozinha": s.get("veredito"), "veredito_carga": r.get("veredito"),
                     "veredito_trocado": swap, "nucleos": r.get("nucleos")})
    ratios = sorted(x["razao"] for x in rows if x["razao"] is not None)
    med = None
    if ratios:
        n = len(ratios)
        med = ratios[n // 2] if n % 2 else (ratios[n // 2 - 1] + ratios[n // 2]) / 2
    ok = med is not None and med <= max_ratio and changed == 0
    return {"execucoes": len(rows), "razao_mediana": med, "razao_min": ratios[0] if ratios else None,
            "razao_max": ratios[-1] if ratios else None, "vereditos_trocados": changed,
            "criterio": f"median ratio <= {max_ratio} and no verdict changed", "aprovado": ok, "linhas": rows}
