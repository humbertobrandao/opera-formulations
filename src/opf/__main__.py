"""Command-line entry point.

    python -m opf env                      versions of Python, packages and solver back ends,
                                           and the provenance variables set by tools/run.sh
    python -m opf smoke [--size small|large|both] [--solvers highs,gurobi] [--seed 0]
                                           solve the same knapsack with every back end and
                                           check each answer in integer arithmetic
    python -m opf check-matrices --root DIR [--dataset german] [--seed 0]
                                           rebuild B, P and R of every archived audit run from
                                           its register and compare element by element
    python -m opf check-reference --root DIR [--dataset german] [--seed 0]
                                           test 19: the record reference plus U0 equals the
                                           kappa_ind archived with every audit run
    python -m opf instance --root DIR --dataset german [--seed 0] [--rep P] [--D 1000]
                           [--rho 5] [--expensive FN] [--write-canonical FILE]
                           [--enumerate [--time-limit 86400]]
                                           build one instance, print its size, hashes, trivial
                                           bounds, record reference and utility targets;
                                           optionally write the canonical instance file and
                                           attempt the exact optimum by enumeration (m <= 25)
    python -m opf primal --root DIR --dataset german [--seed 0] [--rep P] [--D 1000] [--rho 5]
                         [--expensive FN] [--budget N] [--w2-seed 0] [--margin 1/100]
                                           W1 and W2 on one instance: witness, its value L0, the
                                           evaluations used and their rate (used to calibrate the
                                           W2 budget), and whether L0 already beats the target
    python -m opf screen-archive --root DIR --out FILE [--D 1000] [--margin 1/100]
                                 [--w2-budget 125000] [--w2-seed 0] [--memory-limit-gb 8]
                                           screening (Section 3.2) of every archived register cell
                                           (B, P and R, every cost ratio): writes a query registry
                                           to FILE (never overwritten) and prints its signature
    python -m opf dsub-archive --root DIR --queries FILE --out DIR [--time-limit 600]
                               [--branching BR1] [--no-pair-pruning]
                                           timed D-sub runs (Section 9.2) on the open queries of a
                                           registry built by screen-archive: canonical instances,
                                           certificates checked by the warm verifier, runs.jsonl
    python -m opf solvers-archive --root DIR --queries FILE --out DIR [--methods S0,S1,M-max,CP-SAT]
                                  [--seeds 0,1,2] [--time-limit 600]
                                           timed comparator runs on the open queries of a registry
    python -m opf gurobi-probe [--hold 20]
                                           open a Gurobi session, solve a model above the size-limited
                                           license, hold the session; run six at once to check that the
                                           license accepts six simultaneous sessions
    python -m opf campaign-plan --out DIR --queries FILE --root DIR --order-seed N [--methods D-sub,S1]
                                           a campaign: every open query with every method, order drawn
    python -m opf worker --campaign DIR --name W --class cronometrada|nao_cronometrada --launch L
                                           long-lived worker of a campaign (tools/campaign.py starts it)
    python -m opf campaign-collect --campaign DIR
                                           records of a campaign in plan order, with a verdict summary
    python -m opf noise-plan --probe DIR --out-b DIR --out-c DIR --sample-seed N --order-seed N
                                           noise sample (Section 9.5) and the two loaded campaigns
    python -m opf noise-report --probe DIR --loaded DIR
                                           loaded/alone time ratios and the noise criterion
    python -m opf pools-data [--datasets a,b] [--freeze]
                                           download the fourteen datasets, check them against data/manifest.json
    python -m opf pools-cell --dataset D --seed S --kind arvores|heterogeneo [--out data/pools]
                                           train one pool cell
    python -m opf pools-plan --out DIR --order-seed N [--datasets a,b] [--seeds 0,1,2] [--kinds arvores]
                                           pool cells as an untimed campaign (efficiency cores)
    python -m opf pilot-calibrate [--pools data/pools] [--out results/pilot/w2_calibracao.json]
                                           W2 budget per m: evaluations in 60 s on Taiwan, median, run alone
    python -m opf pilot-screen-plan --out DIR --order-seed N
                                           the screening of the 162 pilot cells as an untimed campaign
    python -m opf pilot-registry --campaign DIR [--out results/pilot/queries.jsonl]
                                           the pilot query registry (write once) from the screening campaign
    python -m opf pilot-report --campaign DIR [--queries results/pilot/queries.jsonl]
                                           coverage, curves, reference, conflicts, cost per node and gates
    python -m opf study-select --seed N     the test set of the improvement study (hard queries, controls)
    python -m opf study-plan --out DIR --order-seed N [--long]
                                           D-sub-BR0, P3A, MX, Hamming primal and root diagnostics
    python -m opf study-report --campaign DIR [DIR]
                                           one table: verdicts, root bounds, column structure
    python -m opf cores-plan --out DIR --order-seed N
                                           joint-core test: SMOOTH, CORE-DIRECT, CORE-CERT on the open P/R
                                           pilot queries, and E0 on every open query with m = 20
    python -m opf cores-report --campaign DIR
                                           one table per query against the pilot confrontation
    python -m opf methods-plan --out DIR --order-seed N
                                           methods 1 and 2 of 24/11 on every open pilot query
    python -m opf methods-report --campaign DIR [--prior DIR ...]
                                           one report per method family, against the pilot and earlier tests
    python -m opf pools-gate --archive DIR [--pools data/pools]
                                           gate of delivery 1b: retrained quantized P identical to the archive

Exit code 0 means success; 1 means a check failed or a requested back end is missing.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from fractions import Fraction

import numpy as np

from . import __version__
from .log import say
from . import solvers

SMALL_N = 16      # enumerable: 65,536 subsets
LARGE_N = 2500    # above the 2,000-variable limit of the size-limited Gurobi license


def cmd_env(_args) -> int:
    say("env", f"opf {__version__} on Python {platform.python_version()} ({platform.machine()})")
    for dist in ("numpy", "scipy", "highspy", "gurobipy", "pyyaml", "zstandard"):
        say("env", f"{dist:10s} {solvers._version(dist) or 'not installed'}")
    for name, version in solvers.available().items():
        say("env", f"solver {name:7s} {version or 'not available'}")
    lic = os.environ.get("GRB_LICENSE_FILE")
    if lic:
        # Only whether the file is there; its content is never printed.
        say("env", f"GRB_LICENSE_FILE set, file {'readable' if os.access(lic, os.R_OK) else 'NOT readable'}")
    for var in ("GIT_COMMIT", "GIT_DIRTY", "IMAGE_NAME", "IMAGE_ID", "HOST_NAME", "PINNED_CORES"):
        say("env", f"{var:12s} {os.environ.get(var) or '-'}")
    say("env", f"logical CPUs visible: {len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count()}")
    return 0


def cmd_smoke(args) -> int:
    present = {k for k, v in solvers.available().items() if v}
    if args.solvers:
        wanted = [s.strip() for s in args.solvers.split(",") if s.strip()]
        unknown = [s for s in wanted if s not in solvers.BACKENDS]
        if unknown:
            say("smoke", f"FAIL unknown back end(s): {', '.join(unknown)}")
            return 1
    else:
        wanted = [s for s in solvers.BACKENDS if s in present]
    failures = 0
    for s in wanted:
        if s not in present:
            say("smoke", f"FAIL {s}: requested but not available in this image")
            failures += 1
    runnable = [s for s in wanted if s in present]
    sizes = {"small": [SMALL_N], "large": [LARGE_N], "both": [SMALL_N, LARGE_N]}[args.size]
    for n in sizes:
        tag = f"smoke n={n} seed={args.seed}"
        kp = solvers.make_knapsack(n, args.seed)
        say(tag, f"start: {len(runnable)} back end(s): {', '.join(runnable) or 'none'}")
        reference, source = None, None
        if n <= 20:
            reference, source = solvers.optimum_by_enumeration(kp), "enumeration"
            say(tag, f"reference optimum {reference} by enumeration")
        for s in runnable:
            res = solvers.solve(s, kp)
            if res.value is None:
                say(tag, f"FAIL {s}: {res.status} ({res.seconds:.2f} s)")
                failures += 1
                continue
            if reference is None:
                reference, source = res.value, s
                say(tag, f"reference value {reference} taken from {s}")
            ok = res.value == reference
            failures += 0 if ok else 1
            say(tag, f"{'PASS' if ok else 'FAIL'} {s}: value {res.value} vs {reference} ({source}), "
                     f"{res.seconds:.2f} s")
        say(tag, "end")
    say("smoke", f"done: {failures} failure(s)")
    return 1 if failures else 0


def cmd_check_matrices(args) -> int:
    from .artifacts import check_matrices
    tag = "check-matrices"
    say(tag, f"root={args.root} dataset={args.dataset or 'all'} seed={args.seed if args.seed is not None else 'all'}")
    rep = check_matrices(args.root, args.dataset, args.seed, progress=lambda msg: say(tag, msg))
    for (D, r), count in sorted(rep.by_cell.items()):
        say(tag, f"D={D:<5d} {r}: {count} file(s)")
    for line in rep.failures:
        say(tag, f"FAIL {line}")
    ok = rep.files > 0 and rep.different == 0 and not rep.failures
    say(tag, f"{'PASS' if ok else 'FAIL'}: {rep.files} file(s), {rep.elements} element(s), "
             f"{rep.different} different")
    return 0 if ok else 1


def cmd_check_reference(args) -> int:
    from .artifacts import check_reference
    tag = "check-reference"
    say(tag, f"root={args.root} dataset={args.dataset or 'all'} seed={args.seed if args.seed is not None else 'all'}")
    rep = check_reference(args.root, args.dataset, args.seed, progress=lambda msg: say(tag, msg))
    for line in rep.failures:
        say(tag, f"FAIL {line}")
    ok = rep.runs > 0 and rep.different == 0 and not rep.failures
    say(tag, f"{'PASS' if ok else 'FAIL'}: {rep.runs} run(s), {rep.different} different")
    return 0 if ok else 1


MARGINS = (Fraction(0), Fraction(1, 100), Fraction(5, 100))


def cmd_instance(args) -> int:
    from . import canonical
    from .artifacts import find_register, load_register
    from .evaluate import enumerate_all, reference_h0
    from .instance import IntegerBoundError, Payoffs, build_instance, target_from_margin
    tag = f"instance {args.dataset} s{args.seed} {args.rep} D={args.D} rho={args.rho} {args.expensive}"
    reg = load_register(find_register(args.root, args.dataset, args.seed))
    say(tag, f"register {reg.run_id}: register.npz sha256={reg.sha256}")
    payoffs = Payoffs.from_ratio(args.rho, args.expensive)
    try:
        inst = build_instance(reg.prob, reg.y, args.rep, args.D, payoffs, reg.model_ids)
    except IntegerBoundError as exc:
        say(tag, f"FAIL {IntegerBoundError.code}: {exc}")
        return 1
    prof = inst.profiles
    say(tag, f"n={prof.n_cases} positives={prof.n_cases_pos} m={prof.m}; payoffs a={payoffs.a} b={payoffs.b}")
    say(tag, f"profiles N={prof.N} (N+={prof.positive.size}, N-={prof.negative.size}, "
             f"zero-weight rows dropped={prof.zero_weight_rows})")
    say(tag, f"hash_instancia={canonical.instance_hash(prof)}")
    if args.write_canonical:
        h = canonical.write(prof, args.write_canonical)
        back, h_read = canonical.read(args.write_canonical)
        same = h == h_read == canonical.instance_hash(back)
        say(tag, f"canonical file written to {args.write_canonical}; read back {'identical' if same else 'DIFFERENT'}")
        if not same:
            return 1
    levels = [int(np.unique(prof.A[:, j]).size) for j in range(prof.m)]
    say(tag, f"distinct values per column among profiles: min={min(levels)} max={max(levels)}; "
             f"largest score Q={prof.Q}")
    say(tag, f"pair matrix N+ x N- = {prof.positive.size * prof.negative.size} "
             f"({4 * prof.positive.size * prof.negative.size / 1e6:.1f} MB per matrix in int32)")
    v_h0 = reference_h0(inst.P_profiles)
    say(tag, f"H_free={prof.h_free} V_h0={v_h0} (computed on P with D={args.D}); "
             f"U0=-a*n+={-payoffs.a * prof.n_cases_pos}")
    for eps in MARGINS:
        K = target_from_margin(v_h0, prof.n_cases, payoffs, eps)
        say(tag, f"target h0 margin {eps}: K={K} (GO iff some rule reaches {K + 1})")
    if args.enumerate:
        res = enumerate_all(prof, time_limit=args.time_limit)
        if not res.completed:
            say(tag, f"enumeration stopped by the time limit after {res.selections} of {1 << prof.m} "
                     f"selections ({res.seconds:.1f} s); no truth value")
        else:
            sel = [j for j, b in enumerate(res.optimum.x) if b]
            say(tag, f"enumeration: U*={res.optimum.value} t*={res.optimum.t} selection={sel} "
                     f"({res.selections} selections, {res.seconds:.1f} s)")
    return 0


def cmd_primal(args) -> int:
    from . import canonical, primal
    from .artifacts import find_register, load_register
    from .evaluate import reference_h0
    from .instance import Payoffs, build_instance, target_from_margin
    tag = (f"primal {args.dataset} s{args.seed} {args.rep} D={args.D} rho={args.rho} {args.expensive} "
           f"budget={args.budget if args.budget is not None else 'none'} w2seed={args.w2_seed}")
    reg = load_register(find_register(args.root, args.dataset, args.seed))
    payoffs = Payoffs.from_ratio(args.rho, args.expensive)
    inst = build_instance(reg.prob, reg.y, args.rep, args.D, payoffs, reg.model_ids)
    prof = inst.profiles
    say(tag, f"m={prof.m} N={prof.N} hash_instancia={canonical.instance_hash(prof)}")
    res = primal.run(prof, budget=args.budget, seed=args.w2_seed)
    rate = res.evaluations / res.seconds if res.seconds > 0 else float("inf")
    sel = [j for j, b in enumerate(res.rule.x) if b]
    say(tag, f"L0={res.rule.value} t={res.rule.t} selection={sel} witness_sha256={res.witness_hash}")
    say(tag, f"evaluations={res.evaluations} exhausted={res.exhausted} local_optima={res.local_optima} "
             f"seconds={res.seconds:.2f} rate={rate:.1f} evaluations/s")
    K = target_from_margin(reference_h0(inst.P_profiles), prof.n_cases, payoffs, Fraction(args.margin))
    say(tag, f"K={K} (margin {args.margin}): L0 {'beats' if res.rule.value >= K + 1 else 'does not beat'} the target")
    return 0


def cmd_screen_archive(args) -> int:
    from . import canonical
    from .artifacts import audit_runs, load_register
    from .evaluate import reference_h0
    from .instance import Payoffs, build_instance, target_from_margin
    from .registry import QueryRegistry, query_record
    from .screening import screen
    tag = "screen-archive"
    margin = Fraction(args.margin)
    limit = int(args.memory_limit_gb * 1024 ** 3)
    cells = sorted({(str(c["register_run_id"]), str(c["dataset"]), int(c["seed"]), int(c["rho"]), str(c["expensive"]))
                    for _, c in audit_runs(args.root)})
    say(tag, f"{len(cells)} register cell(s); D={args.D} margin={margin} W2 budget={args.w2_budget} "
             f"seed={args.w2_seed} memory limit={args.memory_limit_gb} GB")
    reg = QueryRegistry()
    registers = {}
    for reg_id, dataset, seed, rho, expensive in cells:
        if reg_id not in registers:
            registers[reg_id] = load_register(os.path.join(args.root, reg_id))
        r = registers[reg_id]
        payoffs = Payoffs.from_ratio(rho, expensive)
        for rep in ("B", "P", "R"):
            inst = build_instance(r.prob, r.y, rep, args.D, payoffs, r.model_ids)
            prof = inst.profiles
            K = target_from_margin(reference_h0(inst.P_profiles), prof.n_cases, payoffs, margin)
            s = screen(prof, K, args.w2_budget, args.w2_seed, memory_limit_bytes=limit)
            meta = {"registro": reg_id, "registro_sha256": r.sha256, "base": dataset,
                    "papel_base": "desenvolvimento" if dataset in ("german", "taiwan") else "avaliacao",
                    "semente_celula": seed, "representacao": rep, "D": args.D, "m": prof.m,
                    "a": payoffs.a, "b": payoffs.b, "referencia": "h0", "margem": str(margin)}
            label = f"{dataset} s{seed} {rep} D={args.D} rho={rho} {expensive}"
            reg.add(query_record(meta, s.as_dict(), canonical.instance_hash(prof), label))
            extra = (f"H_mon={s.limite_global}" if s.classe_inicial == "aberta" else
                     f"bound<={s.limite_global}" if s.classe_inicial == "NO-GO_imediato" else "")
            say(tag, f"{label}: N+={int((prof.w > 0).sum())} N-={int((prof.w < 0).sum())} K={K} L0={s.L0} "
                     f"-> {s.classe_inicial} {extra} (W2 {s.avaliacoes_W2} evaluations, {s.t_W2_s:.2f} s; "
                     f"flow {s.t_fluxo_global_s if s.t_fluxo_global_s is None else round(s.t_fluxo_global_s, 2)} s)")
    counts = {}
    for q in reg.queries.values():
        counts[q["classe_inicial"]] = counts.get(q["classe_inicial"], 0) + q["peso"]
    h = reg.write(args.out)
    say(tag, "classes (cells): " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    say(tag, f"queries={len(reg.queries)} written to {args.out} sha256={h}")
    say(tag, f"signature (every field except times) = {reg.signature()}")
    return 0


def cmd_dsub_archive(args) -> int:
    import time as _time
    from . import canonical, runner
    from .artifacts import load_register
    from .dsub import DsubConfig
    from .instance import Payoffs, build_instance
    from .registry import append_line, file_sha256, read_jsonl
    tag = "dsub-archive"
    t0 = _time.perf_counter()
    config = DsubConfig(args.branching, pair_pruning=not args.no_pair_pruning)
    queries = [q for q in read_jsonl(args.queries) if q["classe_inicial"] == "aberta"]
    hash_consultas = file_sha256(args.queries)
    inst_dir, cert_dir = os.path.join(args.out, "instances"), os.path.join(args.out, "certificates")
    os.makedirs(inst_dir, exist_ok=True)
    os.makedirs(cert_dir, exist_ok=True)
    runs_path = os.path.join(args.out, "runs.jsonl")
    warm = runner.warm_up()
    verifier = runner.VerifierProcess()
    t_inic = _time.perf_counter() - t0
    say(tag, f"{len(queries)} open quer(ies); config {config.name}; budget {args.time_limit} s; "
             f"start-up {t_inic:.1f} s (warm-up {warm:.1f} s, verifier {verifier.startup_seconds:.1f} s)")
    registers = {}
    failures = 0
    try:
        for k, q in enumerate(queries):
            if q["registro"] not in registers:
                registers[q["registro"]] = load_register(os.path.join(args.root, q["registro"]))
            r = registers[q["registro"]]
            inst = build_instance(r.prob, r.y, q["representacao"], int(q["D"]), Payoffs(int(q["a"]), int(q["b"])))
            prof = inst.profiles
            path = os.path.join(inst_dir, q["hash_instancia"] + ".bin")
            if canonical.write(prof, path + ".tmp") != q["hash_instancia"]:
                say(tag, f"FAIL {q['query_id']}: rebuilt instance differs from the registry")
                failures += 1
                continue
            os.replace(path + ".tmp", path)
            label = q["rotulos"][0]
            say(tag, f"{label}: start (K={q['K']} L0={q['L0']} H_mon={q['limite_global']})")
            rec = runner.timed_dsub(prof, q, path, args.queries, hash_consultas, cert_dir, verifier, config,
                                    budget=args.time_limit, order=k, t_inic=t_inic)
            append_line(runs_path, rec)
            if rec["falha"] == "prova_invalida":
                failures += 1
            say(tag, f"{label}: {rec['veredito']} nodes={rec['nos']} leaves exato/int/par="
                     f"{rec['folhas_exato']}/{rec['folhas_int']}/{rec['folhas_par']} "
                     f"prep={rec['t_preparo_s']:.2f}s search={rec['t_busca_s']:.2f}s write={rec['t_escrita_s']:.2f}s "
                     f"verify={rec['t_verificacao_s'] if rec['t_verificacao_s'] is None else round(rec['t_verificacao_s'], 2)}s "
                     f"verifier={rec['status_verificador']} T-={rec['T_neg_s'] if rec['T_neg_s'] is None else round(rec['T_neg_s'], 2)} "
                     f"cert={rec['bytes_certificado']} B ({rec['bytes_certificado_comprimido']} B zst) "
                     f"incumbent={rec['incumbente']} failure={rec['falha']}")
    finally:
        verifier.close()
    say(tag, f"done: {len(queries)} run(s), {failures} correctness failure(s); records in {runs_path}")
    return 1 if failures else 0


def cmd_solvers_archive(args) -> int:
    import time as _time
    from . import runner
    from .artifacts import load_register
    from .baselines import METHODS, GurobiSession
    from .instance import Payoffs, build_instance
    from .registry import append_line, file_sha256, read_jsonl
    tag = "solvers-archive"
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]
    unknown = [m for m in methods if m not in METHODS]
    if unknown:
        say(tag, f"FAIL unknown method(s): {', '.join(unknown)}")
        return 1
    seeds = [int(s) for s in args.seeds.split(",")]
    queries = [q for q in read_jsonl(args.queries) if q["classe_inicial"] == "aberta"]
    hash_consultas = file_sha256(args.queries)
    os.makedirs(args.out, exist_ok=True)
    runs_path = os.path.join(args.out, "runs.jsonl")
    t0 = _time.perf_counter()
    session = None
    if any(m != "CP-SAT" for m in methods):
        from .baselines import LicenseUnavailable
        try:
            session = GurobiSession(wait_s=args.wait_license, log=lambda msg: say(tag, msg))
        except LicenseUnavailable as exc:
            say(tag, f"FAIL no Gurobi license session within {args.wait_license:.0f} s: {exc}")
            return 1
    if any(m in ("P3", "P3+") for m in methods):
        from . import p3
        p3.warm_up()
    t_inic = _time.perf_counter() - t0
    say(tag, f"{len(queries)} open quer(ies); methods {methods}; seeds {seeds}; budget {args.time_limit} s; "
             f"start-up {t_inic:.2f} s" + (f" (Gurobi {session.version})" if session else ""))
    registers, failures, order = {}, 0, 0
    try:
        for q in queries:
            if q["registro"] not in registers:
                registers[q["registro"]] = load_register(os.path.join(args.root, q["registro"]))
            r = registers[q["registro"]]
            prof = build_instance(r.prob, r.y, q["representacao"], int(q["D"]), Payoffs(int(q["a"]), int(q["b"]))).profiles
            label = q["rotulos"][0]
            for method in methods:
                for seed in seeds:
                    rec = runner.timed_solver(method, prof, q, hash_consultas, seed, args.time_limit, session,
                                              order, t_inic)
                    order += 1
                    append_line(runs_path, rec)
                    if rec["falha"] == "incumbente_rejeitado":
                        failures += 1
                    say(tag, f"{label} {method} seed={seed}: {rec['veredito']} status={rec['status_solver']} "
                             f"prep={rec['t_preparo_s']:.2f}s search={rec['t_busca_s']:.2f}s nodes={rec['nos']} "
                             f"bound={rec['limite_final']} start={rec['start_passado']}/{rec['start_aceito']} "
                             f"failure={rec['falha']}")
    finally:
        if session is not None:
            session.close()
    say(tag, f"done: {order} run(s), {failures} rejected incumbent(s); records in {runs_path}")
    return 0


def cmd_gurobi_probe(args) -> int:
    import socket
    import time as _time
    from .baselines import GurobiSession
    tag = f"gurobi-probe {socket.gethostname()}"
    try:
        t = _time.perf_counter()
        s = GurobiSession(wait_s=0.0)          # the probe measures the license: it never waits
        say(tag, f"session opened in {_time.perf_counter() - t:.2f} s (Gurobi {s.version})")
        # The model is solved inside this one session, so each probe holds exactly one license session.
        gp = s.gp
        kp = solvers.make_knapsack(LARGE_N, 0)
        model = gp.Model(env=s.env)
        model.Params.Threads = 1
        x = model.addMVar(kp.n, vtype=gp.GRB.BINARY)
        model.setObjective(kp.values.astype(float) @ x, gp.GRB.MAXIMIZE)
        model.addConstr(kp.weights.astype(float) @ x <= kp.capacity)
        model.optimize()
        ok = model.Status == gp.GRB.OPTIMAL
        say(tag, f"model with {LARGE_N} variables: status {model.Status} value {model.ObjVal if model.SolCount else None}")
        _time.sleep(args.hold)
        model.dispose()
        s.close()
    except Exception as exc:              # a refused license arrives here
        say(tag, f"FAIL {type(exc).__name__}: {exc}")
        return 1
    say(tag, "PASS" if ok else "FAIL")
    return 0 if ok else 1


def cmd_campaign_plan(args) -> int:
    from . import campaign
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]
    seeds = [int(x) for x in args.seeds.split(",")]
    jobs = campaign.open_query_jobs(args.queries, methods, seeds, args.budget)
    if not jobs:
        say("campaign-plan", "FAIL the registry has no open query")
        return 1
    info = campaign.write_plan(args.out, args.queries, args.root, jobs, args.order_seed,
                               meta={"tipo": args.kind, "metodos": methods, "sementes": seeds})
    say("campaign-plan", f"{len(jobs)} job(s) written to {args.out} (order seed {args.order_seed}; "
                         f"queries sha256 {info['hash_consultas'][:12]}...)")
    return 0


def cmd_worker(args) -> int:
    from . import campaign
    return campaign.run_worker(args.campaign, args.name, args.cls, args.launch, args.gurobi,
                               args.last_exit, args.wait_license)


def cmd_campaign_collect(args) -> int:
    from . import campaign
    camp = campaign.Campaign(args.campaign)
    runs = camp.collect()
    out = os.path.join(args.campaign, "runs_coletados.jsonl")
    with open(out + ".tmp", "w", encoding="utf-8") as fh:
        for r in runs:
            fh.write(json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n")
    os.replace(out + ".tmp", out)
    prog = camp.progress()
    say("campaign-collect", f"{len(runs)} record(s) of {len(camp.plan)} job(s) in {out}; {json.dumps(prog)}")
    verdicts = {}
    for r in runs:
        k = (r.get("metodo"), r.get("veredito"), r.get("falha"))
        verdicts[k] = verdicts.get(k, 0) + 1
    for (m, v, f), c in sorted(verdicts.items(), key=lambda x: tuple(str(y) for y in x[0])):
        say("campaign-collect", f"  {m}: {v} failure={f} x{c}")
    return 0


def cmd_noise_plan(args) -> int:
    from . import campaign
    tag = "noise-plan"
    probe = campaign.Campaign(args.probe)
    runs = probe.collect()
    if len(runs) < len(probe.plan):
        say(tag, f"FAIL the probe campaign is not finished ({len(runs)} of {len(probe.plan)} jobs)")
        return 1
    chosen, info = campaign.noise_sample(runs, args.sample_seed, args.size)
    say(tag, f"eligible runs (10 s to 300 s): {info['elegiveis']}; sample {info['amostra']} {info['por_metodo']}")
    if info["amostra"] < args.size:
        say(tag, f"WARNING fewer than {args.size} eligible runs: all are used; probe another candidate to complete")
    measured = [campaign.job(r["metodo"], r["query_id"], r["semente"], args.budget) for r in chosen]
    pool = [j for j in probe.plan if j["papel"] == "medida"]
    load = [campaign.job(pool[k % len(pool)]["metodo"], pool[k % len(pool)]["query_id"],
                         pool[k % len(pool)]["semente"], args.load_budget, papel="carga")
            for k in range(args.load_count)]
    qids = sorted({j["query_id"] for j in pool})
    untimed = [campaign.job("E0", qids[k % len(qids)], 0, args.untimed_budget, papel="carga")
               for k in range(args.untimed_load)]
    meta = {"tipo": "ruido", "sonda": probe.info["nome"], "amostra": info}
    q, root = probe.info["consultas"], probe.info["raiz_registros"]
    campaign.write_plan(args.out_b, q, root, measured, args.order_seed, load,
                        dict(meta, versao="nucleos_de_eficiencia_parados"))
    campaign.write_plan(args.out_c, q, root, measured, args.order_seed, load + untimed,
                        dict(meta, versao="nucleos_de_eficiencia_ocupados"))
    say(tag, f"written {args.out_b} (6 timed workers, efficiency cores idle) and {args.out_c} "
             f"(plus untimed load on the efficiency cores): {len(measured)} measured run(s), "
             f"{len(load)} timed load job(s), {len(untimed)} untimed load job(s)")
    return 0


def cmd_noise_report(args) -> int:
    from . import campaign
    tag = "noise-report"
    probe, loaded = campaign.Campaign(args.probe), campaign.Campaign(args.loaded)
    rep = campaign.noise_report(probe.collect(), loaded.collect(), args.max_ratio)
    rep["versao"] = loaded.info.get("versao")
    out = os.path.join(args.loaded, "ruido.json")
    with open(out + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=1, sort_keys=True)
    os.replace(out + ".tmp", out)
    for row in sorted(rep["linhas"], key=lambda r: (r["metodo"], r["query_id"])):
        say(tag, f"  {row['metodo']:<7} {row['query_id']} alone={row['t_sozinha_s']} loaded={row['t_carga_s']} "
                 f"ratio={None if row['razao'] is None else round(row['razao'], 3)} "
                 f"verdict {row['veredito_sozinha']}->{row['veredito_carga']} cores={row['nucleos']}")
    med = rep["razao_mediana"]
    say(tag, f"{rep['versao']}: {rep['execucoes']} run(s); median ratio "
             f"{None if med is None else round(med, 4)}; verdicts changed {rep['vereditos_trocados']}; "
             f"{rep['criterio']}: {'PASS' if rep['aprovado'] else 'FAIL'}")
    return 0 if rep["aprovado"] else 1


def cmd_pools_data(args) -> int:
    from .pools import sources
    tag = "pools-data"
    names = [n.strip() for n in args.datasets.split(",")] if args.datasets else list(sources.ALL)
    records = sources.download(args.root, names)
    problems = sources.check_manifest(args.root, records)
    new = [p for p in problems if p.startswith("not in the manifest")]
    bad = [p for p in problems if not p.startswith("not in the manifest")]
    for r in records:
        say(tag, f"{r['dataset']}: {r['file']} {r['bytes']} bytes sha256 {r['sha256'][:12]}")
    if bad:
        for p in bad:
            say(tag, f"FAIL {p}")
        return 1
    if new and args.freeze:
        path = os.path.join(args.root, "data", "manifest.json")
        with open(path, encoding="utf-8") as fh:
            man = json.load(fh)
        known = {(r["dataset"], r["file"]) for r in man["datasets"]}
        man["datasets"] += [r for r in records if (r["dataset"], r["file"]) not in known]
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(man, fh, indent=2)
            fh.write("\n")
        os.replace(path + ".tmp", path)
        say(tag, f"{len(new)} new file(s) appended to data/manifest.json (existing entries unchanged)")
    elif new:
        for p in new:
            say(tag, f"WARNING {p} (run again with --freeze after checking it)")
    for name in names:
        t = sources.load(args.root, name)
        say(tag, f"{name}: n={t.n} positives={int(t.y.sum())} ({t.y.mean():.3f}) numeric={t.X_num.shape[1]} "
                 f"categorical={t.X_cat.shape[1]} missing_numeric={int(np.isnan(t.X_num).sum())} "
                 f"expensive={sources.expensive_side(name)}")
        if name == "phishing":
            say(tag, f"phishing: share of the positive class by attribute value "
                     f"{json.dumps(sources.phishing_check(sources.raw_files(args.root, name)[0]))}")
    say(tag, f"PASS {len(records)} raw file(s) match the manifest" if not new or args.freeze else "done")
    return 0


def cmd_pools_cell(args) -> int:
    from .pools import cells
    info = cells.run_cell(args.root, args.dataset, args.seed, args.kind, args.out, verbose=args.verbose)
    say("pools-cell", f"{args.dataset} seed={args.seed} {args.kind}: eligible={info['elegivel']} "
                      f"models={info.get('modelos')} failures={len(info.get('falhas', {}))} "
                      f"n_audit={info.get('n_auditoria')} {info.get('t_total_s', 0):.0f} s")
    return 0 if info["elegivel"] else 1


def cmd_pools_plan(args) -> int:
    from . import campaign
    from .pools import sources
    datasets = [d.strip() for d in args.datasets.split(",")] if args.datasets else list(sources.ALL)
    jobs = campaign.pool_jobs(datasets, [int(x) for x in args.seeds.split(",")],
                              [k.strip() for k in args.kinds.split(",")])
    campaign.write_plan(args.out, None, ".", jobs, args.order_seed, meta={"tipo": "pools"})
    say("pools-plan", f"{len(jobs)} pool cell(s) written to {args.out} (order seed {args.order_seed})")
    return 0


def cmd_pools_gate(args) -> int:
    from .pools import gate
    ok = True
    for ds in ("german", "taiwan"):
        r = gate.compare(args.archive, args.pools, ds, 0)
        ok = ok and r["aprovado"]
        say("pools-gate", f"{ds}: models equal={r['modelos_iguais']} audit equal={r['auditoria_igual']} "
                          f"labels equal={r['rotulos_iguais']} max |dp|={r.get('maior_diferenca')} "
                          f"by D={json.dumps(r.get('por_D'))} -> {'PASS' if r['aprovado'] else 'FAIL'}")
    say("pools-gate", "PASS quantized P identical to the archive" if ok else
        "FAIL stop and take the case to Humberto before generating any pool")
    return 0 if ok else 1


def cmd_pilot_calibrate(args) -> int:
    from . import pilot
    tag = "pilot-calibrate"
    if os.path.exists(args.out):
        say(tag, f"FAIL {args.out} exists; the calibration is frozen once")
        return 1
    ms = [int(x) for x in args.ms.split(",")]
    from . import primal
    primal.run(pilot.cell_instance(pilot.load_pool(args.pools, "taiwan", 0), "P", 20, 5)[0].profiles, budget=50)
    out = {"segundos_alvo": args.seconds, "base": "taiwan", "por_m": {}}
    for m in ms:
        r = pilot.calibrate(args.pools, m, seconds=args.seconds, log=lambda s_: say(tag, s_))
        out["por_m"][str(m)] = r
        say(tag, f"m={m}: W2 budget (median of {len(r['instancias'])} Taiwan instances) = {r['orcamento_W2']} evaluations")
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "x", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    say(tag, "budgets " + json.dumps({m: out["por_m"][m]["orcamento_W2"] for m in out["por_m"]}) + f" written to {args.out}")
    return 0


def cmd_pilot_screen_plan(args) -> int:
    from . import campaign, pilot
    with open(args.calibration, encoding="utf-8") as fh:
        cal = json.load(fh)
    budgets = {int(m): int(v["orcamento_W2"]) for m, v in cal["por_m"].items()}
    jobs = [campaign.job("SCREEN", pilot.label(c), 0, 0.0, extra={"celula": c, "orcamento_W2": budgets[c["m"]]})
            for c in pilot.cells()]
    campaign.write_plan(args.out, None, ".", jobs, args.order_seed,
                        meta={"tipo": "triagem_piloto", "orcamentos_W2": budgets})
    say("pilot-screen-plan", f"{len(jobs)} cell(s) written to {args.out}; W2 budgets {budgets}")
    return 0


def cmd_pilot_registry(args) -> int:
    from . import campaign
    from .registry import QueryRegistry
    tag = "pilot-registry"
    camp = campaign.Campaign(args.campaign)
    runs = camp.collect()
    if len(runs) < len(camp.plan):
        say(tag, f"FAIL the screening is not finished ({len(runs)} of {len(camp.plan)} cells)")
        return 1
    reg = QueryRegistry()
    for r in sorted(runs, key=lambda r: r["ordem_plano"]):
        reg.add(r["consulta"])
    h = reg.write(args.out)
    counts = {}
    for q in reg.queries.values():
        k = (q["base"], q["representacao"], q["classe_inicial"])
        counts[k] = counts.get(k, 0) + q["peso"]
    for (b, rep, cls), n in sorted(counts.items()):
        say(tag, f"{b} {rep} {cls}: {n} cell(s)")
    say(tag, f"{len(reg.queries)} distinct quer(ies) from {len(runs)} cell(s) written to {args.out} sha256={h}")
    say(tag, f"signature (every field except times) = {reg.signature()}")
    return 0


def cmd_pilot_report(args) -> int:
    from . import campaign, pilot_report
    from .registry import read_jsonl
    from .stats import as_json
    camp = campaign.Campaign(args.campaign)
    runs = camp.collect()
    rep = pilot_report.report(read_jsonl(args.queries), runs)
    md = pilot_report.markdown(rep)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out + ".md", "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(args.out + ".json", "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=1, sort_keys=True, default=lambda v: float(v))
    print(md)
    say("pilot-report", f"{len(runs)} run(s) of {len(camp.plan)}; written to {args.out}.md and {args.out}.json")
    return 0


def cmd_study_select(args) -> int:
    from . import campaign, study
    from .registry import read_jsonl
    if os.path.exists(args.out):
        say("study-select", f"FAIL {args.out} exists; the test set is fixed once")
        return 1
    sel = study.select(read_jsonl(args.queries), campaign.Campaign(args.campaign).collect(), args.seed)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "x", encoding="utf-8") as fh:
        json.dump(sel, fh, indent=1)
    for q in sel["consultas"]:
        say("study-select", f"{q['grupo']}: {q['rotulo']} ({q['query_id']})")
    say("study-select", f"{len(sel['consultas'])} quer(ies) written to {args.out} (seed {args.seed})")
    return 0


def cmd_study_plan(args) -> int:
    from . import campaign
    with open(args.selection, encoding="utf-8") as fh:
        sel = json.load(fh)
    jobs = []
    for q in sel["consultas"]:
        hard = q["grupo"].startswith("dificil")
        if args.long:
            if hard:
                jobs.append(campaign.job("D-sub-BR0", q["query_id"], 0, args.long_budget))
            continue
        for mth in ("D-sub-BR0", "P3A", "MX") + (("PRIMAL-H6",) if hard else ()):
            jobs.append(campaign.job(mth, q["query_id"], 0, args.budget))
        jobs.append(campaign.job("DIAG-RAIZ", q["query_id"], 0, args.diag_budget))
        jobs.append(campaign.job("DIAG-ESTRUTURA", q["query_id"], 0, 0.0))
    campaign.write_plan(args.out, args.queries, ".", jobs, args.order_seed,
                        meta={"tipo": "estudo_melhorias", "selecao": args.selection, "longo": args.long})
    say("study-plan", f"{len(jobs)} job(s) written to {args.out}")
    return 0


def cmd_cores_plan(args) -> int:
    from . import campaign, cores
    from .registry import read_jsonl
    qs = read_jsonl(args.queries)
    jobs = []
    for q in cores.select_queries(qs):
        jobs.append(campaign.job("SMOOTH", q["query_id"], 0, args.smooth_budget))
        jobs.append(campaign.job("CORE-DIRECT", q["query_id"], 0, args.budget))
        jobs.append(campaign.job("CORE-CERT", q["query_id"], 0, args.budget))
    for q in cores.enumeration_queries(qs):
        jobs.append(campaign.job("E0", q["query_id"], 0, args.e0_budget))
    campaign.write_plan(args.out, args.queries, args.root, jobs, args.order_seed,
                        meta={"tipo": "teste_nucleos", "pacote_sha256": cores.package_hash()})
    say("cores-plan", f"{len(jobs)} job(s) written to {args.out}; package {cores.package_hash()[:12]}")
    return 0


def cmd_cores_report(args) -> int:
    from . import campaign, cores, study
    from .registry import read_jsonl
    qs = {q["query_id"]: q for q in read_jsonl(args.queries)}
    pilot = campaign.Campaign(args.pilot_campaign).collect()
    truth = study.known_truth(pilot)
    runs = campaign.Campaign(args.campaign).collect()
    by = {(r["query_id"], r["metodo"]): r for r in runs}
    best_dsub = {}
    for r in pilot:
        if r.get("metodo", "").startswith("D-sub") and r.get("veredito") in ("GO", "NO-GO"):
            t = r.get("T_neg_s") if r["veredito"] == "NO-GO" else r.get("T_qualquer_s")
            if t is not None and (r["query_id"] not in best_dsub or t < best_dsub[r["query_id"]][1]):
                best_dsub[r["query_id"]] = (r["veredito"], t)

    def e0_truth(qid):
        e = by.get((qid, "E0"))
        if e and e.get("completa") and e.get("U_estrela") is not None:
            return ("GO" if e["U_estrela"] >= qs[qid]["K"] + 1 else "NO-GO"), e["t_enumeracao_s"]
        return None, None

    def cell(r):
        if r is None:
            return "-"
        if r.get("falha"):
            return "failure"
        if r["veredito"] == "NO-GO":
            return f"NO-GO {r['T_neg_s']:.0f}s"
        if r["veredito"] == "GO":
            return f"GO {r['T_qualquer_s']:.0f}s"
        if r["metodo"] == "SMOOTH":
            return f"L={r.get('L')} ({r.get('melhoria', 0):+d})"
        return f"U-K={r['U'] - r['K']}" if r.get("U") is not None else "inc."
    lines = ["| Query | Pilot truth | D-sub (pilot) | K | H_mon-K | L0 | SMOOTH | CORE-DIRECT | pair U-K | obstruction | "
             "CORE-CERT | E0 |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    counts = {m: [0, 0] for m in cores.CORE_METHODS}
    new = []
    for qid in [q["query_id"] for q in cores.select_queries(list(qs.values()))]:
        q = qs[qid]
        d = by.get((qid, "CORE-DIRECT"))
        e0, te0 = e0_truth(qid)
        ds = best_dsub.get(qid)
        for m in cores.CORE_METHODS:
            r = by.get((qid, m))
            if r and r["veredito"] in ("GO", "NO-GO") and (r.get("T_neg_s") or r.get("T_qualquer_s") or 1e9) <= 600:
                counts[m][0] += 1
                if truth.get(qid) is None:
                    new.append(f"{q['rotulos'][0]}: {m} {r['veredito']}")
            counts[m][1] += 1 if r else 0
        ob = (d or {}).get("obstrucao") or {}
        lines.append(f"| {q['rotulos'][0]} | {truth.get(qid) or '?'} | {'-' if ds is None else f'{ds[0]} {ds[1]:.0f}s'} | "
                     f"{q['K']} | {'-' if q.get('limite_global') is None else q['limite_global'] - q['K']} | {q['L0']} | "
                     f"{cell(by.get((qid, 'SMOOTH')))} | {cell(d)} | "
                     f"{'-' if not d or d.get('U_pares') is None else d['U_pares'] - q['K']} | "
                     f"{'-' if not ob else ('yes' if ob['inviabilidade_impossivel_no_acervo'] else 'no') + ' (' + str(ob['folga']) + ')'} | "
                     f"{cell(by.get((qid, 'CORE-CERT')))} | {'-' if e0 is None else f'{e0} {te0:.0f}s'} |")
    e0_rows = [r for r in runs if r["metodo"] == "E0"]
    summary = [f"- {m}: decided {c[0]} of {c[1]} within 600 s" for m, c in counts.items()]
    summary.append(f"- D-sub in the pilot: decided {sum(1 for q in cores.select_queries(list(qs.values())) if q['query_id'] in best_dsub)} of the same queries")
    summary.append(f"- E0 (m = 20, every representation): complete {sum(1 for r in e0_rows if r.get('completa'))} of "
                   f"{len(e0_rows)}; slowest {max([r['t_enumeracao_s'] for r in e0_rows] or [0]):.0f} s")
    summary += ["- New decision on a query without pilot truth: " + n for n in new] or ["- No new decision on a query without pilot truth"]
    md = "# Joint-core test on the open P/R pilot queries\n\n" + "\n".join(summary) + "\n\n" + "\n".join(lines) + "\n"
    print(md)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(md)
    say("cores-report", f"{len(runs)} record(s); table written to {args.out}")
    return 0


def cmd_methods_plan(args) -> int:
    from . import campaign, methods
    from .registry import read_jsonl
    jobs = []
    prim, bnd = {"12": (methods.PRIMAL, methods.BOUNDS), "3": (methods.PRIMAL3, methods.BOUNDS3),
                 "final": (methods.PRIMAL_FINAL, methods.BOUNDS_FINAL)}[args.family]
    qs = read_jsonl(args.queries)
    for q in methods.plan_queries(qs):
        for mth in prim:
            jobs.append(campaign.job(mth, q["query_id"], 0, args.primal_budget))
        for mth in bnd:
            jobs.append(campaign.job(mth, q["query_id"], 0, args.bound_budget))
    if args.family == "final":
        for q in methods.enumeration_queries(qs):
            jobs.append(campaign.job("E0-T", q["query_id"], 0, args.e0_budget))
    campaign.write_plan(args.out, args.queries, args.root, jobs, args.order_seed,
                        meta={"tipo": {"12": "metodos_1_e_2", "3": "metodo_3", "final": "metodos_3_a_5"}[args.family]})
    say("methods-plan", f"{len(jobs)} job(s) written to {args.out}")
    return 0


def _truth_inputs(args):
    from . import campaign, truth
    from .registry import read_jsonl
    qs = read_jsonl(args.queries)
    Q = {q["query_id"]: q for q in qs}
    prior = []
    for c in [args.pilot_campaign] + list(args.prior):
        prior += campaign.Campaign(c).collect()
    return qs, Q, truth.known_truth(prior, Q)


def cmd_truth_plan(args) -> int:
    from . import campaign, truth
    qs, Q, known = _truth_inputs(args)
    jobs, hard, ctrl = truth.plan(qs, known, args.fni_budget, args.damage_budget, args.control_budget)
    say("truth-plan", f"{len(hard)} open queries without truth: " + "; ".join(q["rotulos"][0] for q in hard))
    say("truth-plan", "controls: " + "; ".join(f"{q['rotulos'][0]} ({known[q['query_id']]})" for q in ctrl))
    campaign.write_plan(args.out, args.queries, args.root, jobs, args.order_seed, meta={"tipo": "verdade"})
    say("truth-plan", f"{len(jobs)} job(s) written to {args.out}")
    return 0


def cmd_truth_report(args) -> int:
    from . import campaign
    qs, Q, known = _truth_inputs(args)
    runs = campaign.Campaign(args.campaign).collect()
    out = ["# Truth campaign (damage-bounded search, rejected-weight intervals, long M-max)", ""]
    conflicts = [r for r in runs if r.get("veredito") in ("GO", "NO-GO") and known.get(r["query_id"])
                 and known[r["query_id"]] != r["veredito"]]
    out.append(f"Runs: {len(runs)}. Conflicts with earlier truth: {len(conflicts)}.")
    for r in conflicts:
        out.append(f"- CONFLICT {Q[r['query_id']]['rotulos'][0]} {r['metodo']} {r['veredito']} vs {known[r['query_id']]}")
    out.append("")
    for grp, title in (("quase_GO", "Near-GO queries at 1:1 (damage-bounded search)"),
                       ("dificil", "Queries at 20:1 (rejected-weight intervals vs long M-max)"),
                       ("controle", "Controls with known truth")):
        rs = sorted((r for r in runs if r.get("grupo") == grp), key=lambda r: (Q[r["query_id"]]["rotulos"][0], r["metodo"]))
        if not rs:
            continue
        out += [f"## {title}", "", "| Query | Method | Verdict | Time (s) | Details |", "|---|---|---|---|---|"]
        for r in rs:
            tm = r.get("T_qualquer_s") or r.get("T_neg_s") or r.get("t_total_s")
            if r["metodo"] == "T-FNI":
                det = (f"D={r.get('D')} Lmax={r.get('L_max')} excluded {100 * (r.get('fracao_excluida') or 0):.1f}% "
                       f"intervals {len(r.get('intervalos') or [])} open {len(r.get('intervalos_abertos') or [])} best V-(K+1)="
                       f"{(r.get('melhor_V') or 0) - r['K'] - 1:+d}")
            elif r["metodo"] == "T-MMAX":
                b = r.get("limite_final")
                det = f"bound-K={'-' if b is None else round(b - r['K'])} nodes={r.get('nos')}"
            else:
                det = f"start L-(K+1)={(r.get('L_inicio') or 0) - r['K'] - 1:+d}"
                if r["veredito"] == "GO":
                    det += (f"; trees changed {r.get('arvores_alteradas')}, lost {r.get('perfis_perdidos')} profiles "
                            f"(weight {r.get('peso_perdido')}), corrected {r.get('perfis_corrigidos')} (weight {r.get('peso_corrigido')})")
                elif r.get("vizinhanca_excluida"):
                    det += "; neighborhood excluded (infeasible)"
            fail = f" ({r['falha']})" if r.get("falha") else ""
            out.append(f"| {Q[r['query_id']]['rotulos'][0]} | {r['metodo']} | {r['veredito']}{fail} | "
                       f"{'-' if tm is None else f'{tm:.0f}'} | {det} |")
        out.append("")
    new = sorted({Q[r["query_id"]]["rotulos"][0] + " " + r["veredito"] for r in runs
                  if r.get("veredito") in ("GO", "NO-GO") and r["query_id"] not in known})
    out += ["## New truths", ""] + ([f"- {n}" for n in new] or ["- none"]) + [""]
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    print("\n".join(out))
    return 0


def cmd_frontier_screen_plan(args) -> int:
    from . import campaign, pilot
    with open(args.calibration, encoding="utf-8") as fh:
        cal = json.load(fh)
    calibrated = {int(m): int(v["orcamento_W2"]) for m, v in cal["por_m"].items()}
    budgets = {m: pilot.w2_budget(m, calibrated) for m in pilot.FRONTIER_MS}
    jobs = [campaign.job("SCREEN", pilot.label(c), 0, 0.0, extra={"celula": c, "orcamento_W2": budgets[c["m"]]})
            for c in pilot.cells(ms=pilot.FRONTIER_MS)]
    campaign.write_plan(args.out, None, ".", jobs, args.order_seed,
                        meta={"tipo": "triagem_fronteira", "orcamentos_W2": {str(k): v for k, v in budgets.items()},
                              "orcamentos_calibrados": {str(k): v for k, v in calibrated.items()}})
    say("frontier-screen-plan", f"{len(jobs)} cell(s) written to {args.out}; W2 budgets {budgets}")
    return 0


def cmd_frontier_plan(args) -> int:
    from . import campaign, frontier_plan, truth
    from .registry import read_jsonl
    tag = "frontier-plan"
    pilot_q = read_jsonl(args.pilot_queries)
    front_q = read_jsonl(args.frontier_queries)
    qs = frontier_plan.combined_registry(pilot_q, front_q)
    text = "".join(json.dumps(q, sort_keys=True, ensure_ascii=True) + "\n" for q in qs)
    if os.path.exists(args.registry):
        if open(args.registry, encoding="utf-8").read() != text:
            say(tag, f"FAIL {args.registry} exists with other content; it is never overwritten")
            return 1
    else:
        os.makedirs(os.path.dirname(args.registry) or ".", exist_ok=True)
        with open(args.registry, "w", encoding="utf-8") as fh:
            fh.write(text)
    Q = {q["query_id"]: q for q in pilot_q + front_q}
    pilot_runs = campaign.Campaign(args.pilot_campaign).collect()
    prior = list(pilot_runs)
    for c in args.prior:
        prior += campaign.Campaign(c).collect()
    known = truth.known_truth(prior, Q)
    ctrl = frontier_plan.controls(qs, known, pilot_runs)
    kinds = [known[q["query_id"]] for q in ctrl]
    if kinds.count("NO-GO") < 2 or kinds.count("GO") < 1:
        say(tag, f"FAIL controls found: {kinds}; at least two NO-GO and one GO are needed")
        return 1
    first, measured, untimed = frontier_plan.jobs(qs, ctrl, known, args.budget)
    campaign.write_plan(args.out, args.registry, ".", measured + untimed, args.order_seed, load=None,
                        meta={"tipo": "fronteira", "controles": [q["query_id"] for q in ctrl]}, first=first)
    opened = sum(q["classe_inicial"] == "aberta" for q in qs)
    by_m = {}
    for q in qs:
        if q["classe_inicial"] == "aberta":
            by_m[int(q["m"])] = by_m.get(int(q["m"]), 0) + 1
    say(tag, "controls: " + "; ".join(f"{q['rotulos'][0]} ({known[q['query_id']]})" for q in ctrl))
    say(tag, f"{opened} open quer(ies) by m {dict(sorted(by_m.items()))}; {len(first)} control job(s), "
             f"{len(measured)} timed job(s), {len(untimed)} probe job(s) written to {args.out}")
    return 0


def cmd_frontier_report(args) -> int:
    from . import campaign, frontier_plan, truth
    from .registry import read_jsonl
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    prior = []
    for c in [args.pilot_campaign] + list(args.prior):
        prior += campaign.Campaign(c).collect()
    known = truth.known_truth(prior, Q)
    text = frontier_plan.report(Q, camp.collect(), known)
    if camp.stopped():
        text = f"**Campaign stopped by a control:** {camp.stopped()}\n\n" + text
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


def cmd_final_screen_plan(args) -> int:
    from . import campaign, final_plan, pilot
    with open(args.calibration, encoding="utf-8") as fh:
        cal = json.load(fh)
    calibrated = {int(m): int(v["orcamento_W2"]) for m, v in cal["por_m"].items()}
    budgets = {m: pilot.w2_budget(m, calibrated) for m in pilot.GRID_MS}
    jobs = [campaign.job("SCREEN", pilot.label(c), 0, 0.0, extra={"celula": c, "orcamento_W2": budgets[c["m"]]})
            for c in final_plan.cells()]
    campaign.write_plan(args.out, None, ".", jobs, args.order_seed,
                        meta={"tipo": "triagem_avaliacao", "orcamentos_W2": {str(k): v for k, v in budgets.items()}})
    say("final-screen-plan", f"{len(jobs)} cell(s) of {len(final_plan.EVALUATION)} evaluation datasets written to "
                             f"{args.out}; W2 budgets {budgets}")
    return 0


def cmd_final_plan(args) -> int:
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "final-plan"
    evalq = read_jsonl(args.queries)
    front = campaign.Campaign(args.frontier_campaign)
    ctrl_ids = front.info.get("controles") or []
    devq = {q["query_id"]: q for q in read_jsonl(front.info["consultas"])}
    truth = {}
    for r in front.collect():
        if r.get("verdade_esperada"):
            truth[r["query_id"]] = r["verdade_esperada"]
    ctrl = [devq[i] for i in ctrl_ids if i in devq and i in truth]
    if len(ctrl) != len(ctrl_ids) or not ctrl:
        say(tag, "FAIL the controls of the frontier pilot were not found")
        return 1
    qs = {q["query_id"]: q for q in evalq}
    for q in ctrl:
        qs.setdefault(q["query_id"], q)
    text = "".join(json.dumps(qs[k], sort_keys=True, ensure_ascii=True) + "\n" for k in sorted(qs))
    if os.path.exists(args.registry):
        if open(args.registry, encoding="utf-8").read() != text:
            say(tag, f"FAIL {args.registry} exists with other content; it is never overwritten")
            return 1
    else:
        os.makedirs(os.path.dirname(args.registry) or ".", exist_ok=True)
        with open(args.registry, "w", encoding="utf-8") as fh:
            fh.write(text)
    first, measured = final_plan.main_jobs(evalq, ctrl, truth, args.budget, args.order_seed)
    proj = final_plan.projection(len(measured), sum(j["metodo"] == "M-max" for j in measured), args.start,
                                 args.budget)
    campaign.write_plan(args.out, args.registry, ".", measured, args.order_seed, first=first,
                        meta={"tipo": "avaliacao_principal", "controles": ctrl_ids,
                              "metodos": list(final_plan.MAIN), "fases": {"1": list(final_plan.PHASE_A),
                                                                          "2": list(final_plan.PHASE_B)},
                              "semente_repeticao": args.order_seed, "semente_repeticao_solucionadores": 1,
                              "projecao_contingencia": proj})
    by_base = {}
    for q in evalq:
        if q["classe_inicial"] == "aberta":
            by_base[q["base"]] = by_base.get(q["base"], 0) + 1
    rep = sum(j.get("bloco") == "repeticao" for j in measured)
    fa = sum(j["fase"] == 1 for j in measured)
    say(tag, f"open queries by dataset {dict(sorted(by_base.items()))}")
    say(tag, f"{len(first)} control job(s); phase A (core) {fa} job(s); phase B {len(measured) - fa} job(s); "
             f"{rep} of them are repetitions; written to {args.out}")
    say(tag, f"ceiling of the main block {len(measured) * args.budget / 3600:.0f} h of slot "
             f"({len(measured) * args.budget / 6 / 86400:.1f} days on 6 slots)")
    say(tag, "contingency projection (Section 12): " + json.dumps(proj))
    if not proj["cabe"] or proj["cortes"]:
        say(tag, "the projection asks for cuts: send it to Humberto before launching")
    return 0


def cmd_final_report(args) -> int:
    from . import campaign, final_report
    camp = campaign.Campaign(args.campaign)
    truth_runs = []
    for c in args.truth_campaigns:
        truth_runs += campaign.Campaign(c).collect_with_plan()
    os.makedirs(args.out_dir, exist_ok=True)
    text = final_report.report(camp.info["consultas"], camp.collect_with_plan(), args.out_dir, args.cutoff,
                               reps=args.reps, truth_runs=truth_runs)
    if camp.stopped():
        text = f"**Campaign stopped by a control:** {camp.stopped()}\n\n" + text
    with open(os.path.join(args.out_dir, "relatorio_final.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


def cmd_reference_diagnostic_plan(args) -> int:
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "reference-diagnostic-plan"
    qs = final_plan.reference_queries(read_jsonl(args.queries))
    if len(qs) != 12:
        say(tag, f"FAIL {len(qs)} open development queries found; Section 10.9 expects 12")
        return 1
    methods = args.methods.split(",") if args.methods else list(final_plan.SOLVERS)
    if any(m not in final_plan.SOLVERS for m in methods):
        say(tag, f"FAIL methods must be among {final_plan.SOLVERS}")
        return 1
    if args.bases:
        qs = [q for q in qs if q["base"] in args.bases.split(",")]
    jobs = [campaign.job(m, q["query_id"], 0, args.budget, extra={"bloco": "diagnostico_referencia"})
            for q in qs for m in methods]
    campaign.write_plan(args.out, args.queries, ".", jobs, args.order_seed,
                        meta={"tipo": "diagnostico_referencia", "diagnostico": final_plan.REFERENCE_DIAG})
    say(tag, f"{len(qs)} queries, {len(jobs)} job(s) of {', '.join(methods)} written to {args.out}")
    return 0


def cmd_reference_diagnostic_report(args) -> int:
    from . import campaign, final_plan
    from .registry import read_jsonl
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    text = final_plan.reference_report(Q, camp.collect())
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


def cmd_restriction_check(args) -> int:
    """Test 33 (e): positives kept by the integer rule against the D-sub-R records."""
    from . import campaign, dsub
    from .registry import read_jsonl
    tag = "restriction-check"
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    cache = campaign.InstanceCache(camp, Q)
    seen = bad = 0
    for r in camp.collect():
        if r.get("configuracao") != "D-sub-R" and r.get("metodo") != "D-sub-R":
            continue
        if r.get("positivos_mantidos") in (None, -1):
            continue
        prof = cache.get(r["query_id"])[0]           # (profiles, instance path)
        K = int(Q[r["query_id"]]["K"])
        kept = len(dsub.restricted_positives(prof, K, 1.4)) if prof.h_free - K > 0 else prof.positive.size
        seen += 1
        if kept != int(r["positivos_mantidos"]):
            bad += 1
            say(tag, f"DIFFERS {Q[r['query_id']]['rotulos'][0]}: integer rule {kept}, recorded {r['positivos_mantidos']}")
    say(tag, f"{'PASS' if seen and not bad else 'FAIL'} {seen} D-sub-R record(s) checked, {bad} difference(s)")
    return 0 if seen and not bad else 1


def cmd_dev_plan(args) -> int:
    """Section 11.11: the development block in the frozen configuration."""
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "dev-plan"
    qs = final_plan.development_registry(read_jsonl(args.frontier_queries), read_jsonl(args.pilot_queries))
    text = "".join(json.dumps(q, sort_keys=True, ensure_ascii=True) + "\n" for q in qs)
    front = campaign.Campaign(args.frontier_campaign)
    ctrl_ids = front.info.get("controles") or []
    truth = {r["query_id"]: r["verdade_esperada"] for r in front.collect() if r.get("verdade_esperada")}
    allq = {q["query_id"]: q for q in read_jsonl(front.info["consultas"])}
    ctrl = [allq[i] for i in ctrl_ids if i in allq and i in truth]
    if os.path.exists(args.registry):
        if open(args.registry, encoding="utf-8").read() != text:
            say(tag, f"FAIL {args.registry} exists with other content; it is never overwritten")
            return 1
    else:
        os.makedirs(os.path.dirname(args.registry) or ".", exist_ok=True)
        with open(args.registry, "w", encoding="utf-8") as fh:
            fh.write(text)
    first, measured = final_plan.main_jobs(qs, ctrl, truth, args.budget, args.order_seed, repetition_share=0.0,
                                           block="desenvolvimento")
    campaign.write_plan(args.out, args.registry, ".", measured, args.order_seed, first=first,
                        meta={"tipo": "bloco_desenvolvimento", "controles": ctrl_ids, "metodos": list(final_plan.MAIN)})
    small = sum(int(q["m"]) <= 32 for q in qs)
    say(tag, f"{len(qs)} open development queries ({small} with m <= 32, {len(qs) - small} with m = 50 or 100); "
             f"{len(first)} control job(s), {len(measured)} job(s) written to {args.out}")
    return 0


def cmd_truth_pass_plan(args) -> int:
    """Section 11.10: E0-G without the 600 s limit, outside the clock, increasing m."""
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "truth-pass-plan"
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    jobs = final_plan.truth_pass_jobs(Q, camp.collect_with_plan(), args.budget)
    by_m = {}
    for j in jobs:
        m = int(Q[j["query_id"]]["m"])
        by_m[m] = by_m.get(m, 0) + 1
    campaign.write_plan(args.out, camp.info["consultas"], ".", jobs, 0, keep_order=True,
                        meta={"tipo": "passada_de_verdade", "origem": args.campaign})
    say(tag, f"{len(jobs)} open P/R quer(ies) with m <= {final_plan.TRUTH_PASS_MAX_M} and unknown truth, by m "
             f"{dict(sorted(by_m.items()))}; written to {args.out} (increasing m)")
    return 0


def cmd_ablation_plan(args) -> int:
    """Section 11.2: the four ablations, with the controls of the main block."""
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "ablation-plan"
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    ctrl_jobs = [j for j in camp.plan if j.get("papel") == "controle" and j.get("verdade_esperada")]
    truth = {j["query_id"]: j["verdade_esperada"] for j in ctrl_jobs}
    controls = [Q[k] for k in dict.fromkeys(j["query_id"] for j in ctrl_jobs)]
    first, jobs = final_plan.ablation_jobs(Q, controls, truth, args.budget)
    campaign.write_plan(args.out, camp.info["consultas"], ".", jobs, args.order_seed, first=first,
                        meta={"tipo": "ablacoes", "origem": args.campaign, "metodos": sorted(campaign.ABLATION_METHODS)})
    by_m = {}
    for j in jobs:
        m = int(Q[j["query_id"]]["m"])
        by_m[m] = by_m.get(m, 0) + 1
    say(tag, f"{len(jobs) // 4} open P/R quer(ies) x 4 ablations = {len(jobs)} job(s), by m {dict(sorted(by_m.items()))}; "
             f"{len(first)} control job(s); written to {args.out}")
    return 0


def cmd_root_cert_plan(args) -> int:
    """Section 11.9: root certificates of the immediate NO-GO queries, outside the clock."""
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "root-cert-plan"
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    jobs = final_plan.root_certificate_jobs(Q, args.budget)
    campaign.write_plan(args.out, camp.info["consultas"], ".", jobs, 0, keep_order=True,
                        meta={"tipo": "certificados_raiz", "origem": args.campaign})
    say(tag, f"{len(jobs)} immediate NO-GO quer(ies) of the evaluation datasets; written to {args.out}")
    return 0


def _main_controls(camp):
    from .registry import read_jsonl
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    ctrl_jobs = [j for j in camp.plan if j.get("papel") == "controle" and j.get("verdade_esperada")]
    truth = {j["query_id"]: j["verdade_esperada"] for j in ctrl_jobs}
    return [Q[k] for k in dict.fromkeys(j["query_id"] for j in ctrl_jobs)], truth, Q


def cmd_mechanism_plan(args) -> int:
    """Section 11.3: the mechanism sample on the matrices of the main registry."""
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "mechanism-plan"
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    jobs, missing = final_plan.mechanism_jobs(Q)
    if missing:
        say(tag, f"FAIL matrices without a query in the registry: {missing}")
        return 1
    campaign.write_plan(args.out, camp.info["consultas"], ".", jobs, args.order_seed,
                        meta={"tipo": "mecanismo", "origem": args.campaign})
    say(tag, f"{len(jobs)} region(s) of {len(jobs) // 10} matrices written to {args.out}")
    return 0


def cmd_support_screen_plan(args) -> int:
    """Sections 11.4, 11.6, 11.7 and 11.8: screening of the support-block cells."""
    from . import campaign, final_plan, pilot
    tag = "support-screen-plan"
    with open(args.calibration, encoding="utf-8") as fh:
        cal = json.load(fh)
    calibrated = {int(m): int(v["orcamento_W2"]) for m, v in cal["por_m"].items()}
    camp = campaign.Campaign(args.campaign)
    _, _, Q = _main_controls(camp)
    cells = final_plan.support_cells(Q, camp.collect_with_plan())
    jobs = []
    for block, cs in cells.items():
        for c in cs:
            jobs.append(campaign.job("SCREEN", pilot.label(c), 0, 0.0,
                                     extra={"celula": c, "orcamento_W2": pilot.w2_budget(int(c["m"]), calibrated),
                                            "bloco": block}))
    campaign.write_plan(args.out, None, ".", jobs, args.order_seed,
                        meta={"tipo": "triagem_apoio", "origem": args.campaign,
                              "celulas_por_bloco": {k: len(v) for k, v in cells.items()}})
    say(tag, f"{len(jobs)} cell(s) written to {args.out}: " + ", ".join(f"{k} {len(v)}" for k, v in cells.items()))
    return 0


def cmd_support_registry(args) -> int:
    """Registry of the support blocks: the screened queries plus the controls of the main block."""
    from . import campaign
    from .registry import QueryRegistry
    tag = "support-registry"
    scr = campaign.Campaign(args.screen_campaign)
    runs = scr.collect()
    if len(runs) < len(scr.plan):
        say(tag, f"FAIL the screening is not finished ({len(runs)} of {len(scr.plan)} cells)")
        return 1
    reg = QueryRegistry()
    for r in sorted(runs, key=lambda r: r["ordem_plano"]):
        reg.add(r["consulta"])
    controls, _, _ = _main_controls(campaign.Campaign(args.campaign))
    for q in controls:
        reg.add(dict(q))
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    h = reg.write(args.out)
    counts = {}
    for q in reg.queries.values():
        k = (q.get("bloco_apoio") or "controle", q["classe_inicial"])
        counts[k] = counts.get(k, 0) + 1
    for (b, cls), n in sorted(counts.items()):
        say(tag, f"{b} {cls}: {n} quer(ies)")
    say(tag, f"{len(reg.queries)} distinct quer(ies) written to {args.out} sha256={h}")
    return 0


def cmd_support_plan(args) -> int:
    """D-sub-R and P3 on the open queries of the support blocks, with the main controls."""
    from . import campaign, final_plan
    from .registry import read_jsonl
    tag = "support-plan"
    controls, truth, _ = _main_controls(campaign.Campaign(args.campaign))
    Q = {q["query_id"]: q for q in read_jsonl(args.registry)}
    first, jobs = final_plan.support_jobs(Q, controls, truth, args.budget)
    campaign.write_plan(args.out, args.registry, ".", jobs, args.order_seed, first=first,
                        meta={"tipo": "blocos_de_apoio", "origem": args.campaign,
                              "metodos": list(final_plan.SUPPORT_METHODS)})
    by = {}
    for j in jobs:
        by[j["bloco"]] = by.get(j["bloco"], 0) + 1
    say(tag, f"{len(jobs)} job(s) by block {dict(sorted(by.items()))}; {len(first)} control job(s); written to {args.out}")
    return 0


def cmd_support_report(args) -> int:
    """Report of the support blocks (ablations, root certificates, mechanism, support blocks, development)."""
    from . import analysis as A
    from . import campaign, support_report
    from .registry import read_jsonl
    main = campaign.Campaign(args.campaign)
    Qmain = {q["query_id"]: q for q in read_jsonl(main.info["consultas"])}
    mruns = [r for r in main.collect_with_plan() if r.get("metodo") != "SONDA"
             and not (r.get("papel") == "controle" or r.get("verdade_esperada"))]
    sections = {"main_byq": A.by_query(mruns)}
    for name in ("ablacoes", "certificados-raiz", "mecanismo", "apoio", "desenvolvimento"):
        d = os.path.join(args.campaigns_dir, name)
        if os.path.exists(os.path.join(d, "plan.jsonl")):
            c = campaign.Campaign(d)
            sections[name] = (c, {q["query_id"]: q for q in read_jsonl(c.info["consultas"])} if c.info.get("consultas")
                              else Qmain)
    orf = os.path.join(args.campaigns_dir, "apoio-orfaos")
    if "apoio" in sections and os.path.exists(os.path.join(orf, "plan.jsonl")):
        c = campaign.Campaign(orf)
        origin = {j["job_id"]: j.get("origem") for j in c.plan}
        reruns = {}
        for r in c.collect_with_plan():
            o = origin.get(r["job_id"])
            if o:
                reruns[o] = dict(r, rerun_de=o)
        sections["apoio_reruns"] = reruns
    text = support_report.report(sections)
    os.makedirs(args.out_dir, exist_ok=True)
    with open(os.path.join(args.out_dir, "relatorio_apoio.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 0


def cmd_test_partition_report(args) -> int:
    """PO-D61/62: rules fixed on the audit, evaluated once on the test partition (descriptive)."""
    from . import analysis as A
    from . import campaign, test_partition as TP
    from .final_plan import EVALUATION
    from .registry import read_jsonl
    camp = campaign.Campaign(args.campaign)
    Q = {q["query_id"]: q for q in read_jsonl(camp.info["consultas"])}
    main = [r for r in camp.collect_with_plan() if r.get("metodo") != "SONDA"
            and not (r.get("papel") == "controle" or r.get("verdade_esperada"))]
    extra = []
    for c in args.truth_campaigns:
        extra += [r for r in campaign.Campaign(c).collect_with_plan() if not r.get("verdade_esperada")]
    truth = A.truth_of(A.truth_events(main + extra))
    go_rules = {}
    for r in [r for r in main if r.get("bloco") in ("principal", None)] + extra:
        if r.get("veredito") == "GO" and r.get("regra_GO"):
            go_rules.setdefault(r["query_id"], []).append((r["metodo"], r["regra_GO"]))
    cells = TP.run(Q, truth, go_rules, args.pools, EVALUATION, audit_only=args.audit_only)
    if args.audit_only:
        say("test-partition-report", f"audit checks passed on every cell; the test partition was not read")
        return 0
    os.makedirs(args.out_dir, exist_ok=True)
    A.write_jsonl(os.path.join(args.out_dir, "celulas_teste.jsonl"), cells)
    rows = TP.summarize(cells)
    with open(os.path.join(args.out_dir, "resumo_teste.json"), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=1, sort_keys=True)
    for r in rows:
        print(json.dumps(r, sort_keys=True))
    return 0


def cmd_verify_certificates(args) -> int:
    """Rebuild each instance from its pool and check every certificate of the
    campaigns with the independent verifier (reproduction from the published data)."""
    from . import reproduce
    tag = "verify-certificates"
    bad = 0
    summary = []
    for c in args.campaigns:
        res = reproduce.verify_campaign(c, every=args.every, offset=args.offset,
                                        log=lambda m, c=c: say(tag, f"{os.path.basename(c)}: {m}"))
        summary.append(res)
        bad += len(res["falhas"])
        say(tag, f"{res['campanha']}: {res['validos']} of {res['certificados']} certificate(s) VALIDO, "
                 f"{len(res['falhas'])} failure(s)")
        for f in res["falhas"][:20]:
            say(tag, f"  FAIL {f['job_id']} {f['query_id']}: {f['motivo']}")
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=1)
    return 1 if bad else 0


def cmd_rerun_plan(args) -> int:
    """Rerun given jobs of a campaign in a new campaign (controls stay controls)."""
    from . import campaign
    tag = "rerun-plan"
    camp = campaign.Campaign(args.campaign)
    keep = set(args.jobs)
    sel = [j for j in camp.plan if j["job_id"] in keep]
    if len(sel) != len(keep):
        say(tag, "FAIL some job ids are not in the plan")
        return 1
    strip = lambda j: {k: v for k, v in j.items() if k not in ("job_id", "ordem")}
    first = [dict(strip(j), origem=j["job_id"]) for j in sel if j["papel"] == "controle"]
    meas = [dict(strip(j), origem=j["job_id"]) for j in sel if j["papel"] != "controle"]
    campaign.write_plan(args.out, camp.info["consultas"], camp.info.get("raiz_registros", "."), meas, 0, first=first,
                        meta={"tipo": "repeticao_de_jobs", "origem": args.campaign, "jobs": sorted(keep)})
    say(tag, f"{len(first)} control job(s) and {len(meas)} job(s) of {args.campaign} written to {args.out}")
    return 0


def cmd_methods_report(args) -> int:
    from . import campaign, methods, study
    from .registry import read_jsonl
    qs = {q["query_id"]: q for q in read_jsonl(args.queries)}
    prior = campaign.Campaign(args.pilot_campaign).collect()
    for c in args.prior:
        prior += campaign.Campaign(c).collect()
    truth = study.known_truth(prior)
    for r in prior:                                    # complete enumerations of earlier tests
        if r.get("metodo") == "E0" and r.get("completa") and r.get("U_estrela") is not None:
            K = qs[r["query_id"]]["K"]
            truth.setdefault(r["query_id"], "GO" if r["U_estrela"] >= K + 1 else "NO-GO")
    runs = []
    for c in args.campaign:
        runs += campaign.Campaign(c).collect()
    by = {(r["query_id"], r["metodo"]): r for r in runs}
    open_q = methods.plan_queries(list(qs.values()))
    conflicts, new = [], {}
    for r in runs:
        t = truth.get(r["query_id"])
        if r["veredito"] in ("GO", "NO-GO"):
            if t and t != r["veredito"]:
                conflicts.append(f"{qs[r['query_id']]['rotulos'][0]}: {r['metodo']} {r['veredito']} vs {t}")
            if t is None:
                new.setdefault(r["query_id"], []).append(f"{r['metodo']} {r['veredito']}")

    def cell(r, key="L"):
        if r is None:
            return "-"
        if r.get("falha") and r.get("falha") != "limite_de_busca":
            return "failure"
        if r["veredito"] == "GO":
            return f"GO {r['T_qualquer_s']:.1f}s ({r.get('estagio_GO') or r['metodo']})"
        if r["veredito"] == "NO-GO":
            return f"NO-GO {r['T_neg_s']:.0f}s"
        if r["metodo"].startswith("D-sub"):
            return f"inc. ({int(r.get('nos') or 0)} nodes)"
        if r["metodo"].startswith("E0"):
            return "incomplete"
        if key == "L":
            return f"{r['L'] - r['K'] - 1:+d}"
        return f"{r['U'] - r['K']}"
    out = ["# External methods on the open pilot queries", ""]
    out.append("Primal cells: GO with time and stage, or L - (K + 1) (negative = still short). "
               "Bound cells: NO-GO with time, or U - K.")
    out.append("")
    for fam, prim, bnd in (("Method 1 (200 to 1,024 classifiers)", ("M1-BLOCK-R", "M1-BLOCK-G", "M1-MARGIN"),
                            ("M1-CARD",)),
                           ("Method 2 (Jensen, pairs and triples)", ("M2-RELINK",), ("M2-JENSEN",)),
                           ("Method 3 (joint scale: residual edits, portfolio, cross-class pairings)",
                            ("M3-EDITS", "M3-PORTFOLIO"), ("M3-PAIRING",)),
                           ("Method 4 (NO-GO: pairings with Jensen on the contrasts)", (), ("M4-PAIRJ",)),
                           ("Method 5 (bottlenecks: radius-3 ball, quartet lifting, sparse D-sub)",
                            ("M5-BALL3",), ("M5-LIFT", "D-sub-SPARSE")),
                           ("Smoothed search in our code and timed enumeration", ("SMOOTH-OPF",), ("E0-T",))):
        if not any(r["metodo"] in prim + bnd for r in runs):
            continue
        out += [f"## {fam}", ""]
        for mth in prim + bnd:
            rs = [by.get((q["query_id"], mth)) for q in open_q]
            dec = [r for r in rs if r and r["veredito"] in ("GO", "NO-GO") and
                   (r.get("T_qualquer_s") or r.get("T_neg_s") or 1e9) <= 600]
            nw = [r for r in dec if truth.get(r["query_id"]) is None]
            fails = sum(1 for r in rs if r and r.get("falha") and r.get("falha") != "limite_de_busca")
            out.append(f"- {mth}: decided {len(dec)} of {sum(1 for r in rs if r)}; new (no earlier truth) "
                       f"{len(nw)}; failures {fails}")
        out.append("")
        head = "| Query | Truth before | K | L0 | archive | " + " | ".join(prim + bnd) + " | H_mon-K | NO-GO for every cost from |"
        out += [head, "|" + "---|" * (head.count("|") - 1)]
        for q in open_q:
            qid = q["query_id"]
            a = next((by.get((qid, mth)) for mth in prim if by.get((qid, mth))), None)
            arch = "-" if not a or a.get("L_arquivo") is None else f"{a['L_arquivo'] - q['K'] - 1:+d}"
            ext = [by.get((qid, mth), {}).get("custo_a_partir_do_qual_NO_GO") for mth in bnd]
            ext = [e for e in ext if e is not None]
            out.append(f"| {q['rotulos'][0]} | {truth.get(qid) or '?'} | {q['K']} | {q['L0'] - q['K'] - 1:+d} | {arch} | "
                       + " | ".join(cell(by.get((qid, mth))) for mth in prim) + " | "
                       + " | ".join(cell(by.get((qid, mth)), "U") for mth in bnd) + " | "
                       + f"{'-' if q.get('limite_global') is None else q['limite_global'] - q['K']} | "
                       + f"{min(ext) if ext else '-'} |")
        out.append("")
    out.append("## Conflicts with earlier truth")
    out += [f"- {c}" for c in conflicts] or ["- none"]
    out.append("")
    out.append("## Queries decided for the first time")
    out += [f"- {qs[q]['rotulos'][0]}: {', '.join(v)}" for q, v in new.items()] or ["- none"]
    left = [q for q in open_q if truth.get(q["query_id"]) is None and q["query_id"] not in new]
    out.append("")
    out.append(f"Open queries without truth before: {sum(1 for q in open_q if truth.get(q['query_id']) is None)}; "
               f"after: {len(left)}")
    md = "\n".join(out) + "\n"
    print(md)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(md)
    say("methods-report", f"{len(runs)} record(s); report written to {args.out}")
    return 0


def cmd_study_report(args) -> int:
    from . import campaign
    with open(args.selection, encoding="utf-8") as fh:
        sel = json.load(fh)
    runs = []
    for c in args.campaign:
        runs += campaign.Campaign(c).collect()
    by = {}
    for r in runs:
        key = (r["query_id"], r["metodo"], r.get("orcamento_s"))
        by[key] = r
    lines = ["| Group | Query | D-sub-BR0 600 | D-sub-BR0 3600 | P3A | MX | Primal H6 | H_mon-K | LP-K | Gap removed | Regions (fixed: H_par-K / LP-K) | Precedences / longest chain |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]

    def v(r):
        if r is None:
            return "-"
        if r.get("veredito") == "NO-GO" and r.get("T_neg_s") is not None:
            return f"NO-GO {r['T_neg_s']:.0f}s"
        if r.get("veredito") == "GO":
            return f"GO {r.get('T_qualquer_s') or 0:.0f}s"
        return f"inc. ({int(r.get('nos') or 0)} nodes)"
    for q in sel["consultas"]:
        qid = q["query_id"]
        d = (by.get((qid, "DIAG-RAIZ", 1800.0)) or next((r for k, r in by.items() if k[0] == qid and k[1] == "DIAG-RAIZ"), None))
        e = next((r for k, r in by.items() if k[0] == qid and k[1] == "DIAG-ESTRUTURA"), None)
        dd = d.get("diagnostico") or {} if d else {}
        ee = e.get("diagnostico") or {} if e else {}
        frac = dd.get("fracao_da_distancia_eliminada")
        lines.append(f"| {q['grupo']} | {q['rotulo']} | {v(by.get((qid, 'D-sub-BR0', 600.0)))} | "
                     f"{v(by.get((qid, 'D-sub-BR0', 3600.0)))} | {v(by.get((qid, 'P3A', 600.0)))} | "
                     f"{v(by.get((qid, 'MX', 600.0)))} | {v(by.get((qid, 'PRIMAL-H6', 600.0)))} | "
                     f"{dd.get('distancia_H_mon', '-')} | "
                     f"{'-' if dd.get('distancia_LP') is None else round(dd['distancia_LP'], 1)} | "
                     f"{'-' if frac is None else f'{100 * frac:.0f}%'} | "
                     f"{'; '.join(str(g['colunas_fixadas']) + ': ' + str(g['H_par'] - g['K']) + ' / ' + ('-' if g['LP_coberturas'] is None else str(round(g['LP_coberturas'] - g['K'], 1))) for g in dd.get('regioes', [])) or '-'} | "
                     f"{ee.get('precedencias_estritas', '-')} / {ee.get('maior_cadeia', '-')} |")
    md = "\n".join(lines) + "\n"
    print(md)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(md)
    say("study-report", f"{len(runs)} record(s); table written to {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="opf", description="opera-formulations command line")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("env", help="versions and provenance")
    p = sub.add_parser("smoke", help="knapsack smoke test on every back end")
    p.add_argument("--size", choices=["small", "large", "both"], default="small")
    p.add_argument("--solvers", default="", help="comma-separated list; default: all available")
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("check-matrices", help="rebuild archived matrices and compare")
    p.add_argument("--root", required=True, help="results directory copied from the audit repository")
    p.add_argument("--dataset", default=None)
    p.add_argument("--seed", type=int, default=None)
    p = sub.add_parser("check-reference", help="test 19: record reference against archived kappa_ind")
    p.add_argument("--root", required=True)
    p.add_argument("--dataset", default=None)
    p.add_argument("--seed", type=int, default=None)
    p = sub.add_parser("instance", help="build one instance and print its summary")
    p.add_argument("--root", required=True)
    p.add_argument("--dataset", required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--rep", choices=["B", "P", "R"], default="P")
    p.add_argument("--D", type=int, default=1000)
    p.add_argument("--rho", type=int, default=5)
    p.add_argument("--expensive", choices=["FN", "FP"], default="FN")
    p.add_argument("--write-canonical", default=None, help="write the canonical instance file here")
    p.add_argument("--enumerate", action="store_true", help="attempt the exact optimum by enumeration (m <= 25)")
    p.add_argument("--time-limit", type=float, default=86400.0, help="enumeration time limit in seconds")
    p = sub.add_parser("primal", help="W1 and W2 on one instance")
    p.add_argument("--root", required=True)
    p.add_argument("--dataset", required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--rep", choices=["B", "P", "R"], default="P")
    p.add_argument("--D", type=int, default=1000)
    p.add_argument("--rho", type=int, default=5)
    p.add_argument("--expensive", choices=["FN", "FP"], default="FN")
    p.add_argument("--budget", type=int, default=None, help="evaluations of F (default: until local optima)")
    p.add_argument("--w2-seed", type=int, default=0)
    p.add_argument("--margin", default="1/100")
    p = sub.add_parser("screen-archive", help="screen every archived register cell into a query registry")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--D", type=int, default=1000)
    p.add_argument("--margin", default="1/100")
    p.add_argument("--w2-budget", type=int, default=125000)
    p.add_argument("--w2-seed", type=int, default=0)
    p.add_argument("--memory-limit-gb", type=float, default=8.0)
    p = sub.add_parser("dsub-archive", help="timed D-sub runs on the open queries of a registry")
    p.add_argument("--root", required=True)
    p.add_argument("--queries", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--time-limit", type=float, default=600.0)
    p.add_argument("--branching", choices=["BR1", "BR0"], default="BR1")
    p.add_argument("--no-pair-pruning", action="store_true")
    p = sub.add_parser("solvers-archive", help="timed comparator runs on the open queries of a registry")
    p.add_argument("--root", required=True)
    p.add_argument("--queries", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--methods", default="S0,S1,S1-agressivo,M-max,P3,P3+,CP-SAT")
    p.add_argument("--seeds", default="0,1,2")
    p.add_argument("--time-limit", type=float, default=600.0)
    p.add_argument("--wait-license", type=float, default=3600.0,
                   help="seconds to wait for a free Gurobi license session before giving up")
    p = sub.add_parser("gurobi-probe", help="open and hold one Gurobi session")
    p.add_argument("--hold", type=float, default=20.0)
    p = sub.add_parser("campaign-plan", help="plan a campaign: every open query with every method, order drawn")
    p.add_argument("--out", required=True)
    p.add_argument("--queries", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--methods", default="D-sub,S1")
    p.add_argument("--seeds", default="0")
    p.add_argument("--budget", type=float, default=600.0)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--kind", default="campanha")
    p = sub.add_parser("worker", help="long-lived worker of a campaign (started by tools/campaign.py)")
    p.add_argument("--campaign", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--class", dest="cls", choices=["cronometrada", "nao_cronometrada"], required=True)
    p.add_argument("--launch", required=True)
    p.add_argument("--gurobi", action="store_true")
    p.add_argument("--last-exit", type=int, default=None)
    p.add_argument("--wait-license", type=float, default=3600.0)
    p = sub.add_parser("campaign-collect", help="gather the records of a campaign in plan order")
    p.add_argument("--campaign", required=True)
    p = sub.add_parser("noise-plan", help="draw the noise sample from a probe campaign and plan the loaded runs")
    p.add_argument("--probe", required=True)
    p.add_argument("--out-b", required=True)
    p.add_argument("--out-c", required=True)
    p.add_argument("--sample-seed", type=int, required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--size", type=int, default=30)
    p.add_argument("--budget", type=float, default=600.0)
    p.add_argument("--load-budget", type=float, default=120.0)
    p.add_argument("--load-count", type=int, default=60)
    p.add_argument("--untimed-load", type=int, default=80)
    p.add_argument("--untimed-budget", type=float, default=300.0)
    p = sub.add_parser("noise-report", help="ratios loaded/alone of the noise measurement")
    p.add_argument("--probe", required=True)
    p.add_argument("--loaded", required=True)
    p.add_argument("--max-ratio", type=float, default=1.05)
    p = sub.add_parser("pools-data", help="download the fourteen datasets and check them against data/manifest.json")
    p.add_argument("--root", default=".")
    p.add_argument("--datasets", default="")
    p.add_argument("--freeze", action="store_true")
    p = sub.add_parser("pools-cell", help="train one pool cell (dataset, seed, kind)")
    p.add_argument("--root", default=".")
    p.add_argument("--dataset", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--kind", choices=["arvores", "heterogeneo"], required=True)
    p.add_argument("--out", default="data/pools")
    p.add_argument("--verbose", action="store_true")
    p = sub.add_parser("pools-plan", help="plan the pool cells as an untimed campaign")
    p.add_argument("--out", required=True)
    p.add_argument("--datasets", default="")
    p.add_argument("--seeds", default="0,1,2")
    p.add_argument("--kinds", default="arvores")
    p.add_argument("--order-seed", type=int, required=True)
    p = sub.add_parser("pools-gate", help="gate of delivery 1b: retrained P identical to the archive")
    p.add_argument("--archive", required=True)
    p.add_argument("--pools", default="data/pools")
    p = sub.add_parser("pilot-calibrate", help="calibrate the W2 budget on Taiwan (60 s median, run alone)")
    p.add_argument("--pools", default="data/pools")
    p.add_argument("--out", default="results/pilot/w2_calibracao.json")
    p.add_argument("--ms", default="20,50,100")
    p.add_argument("--seconds", type=float, default=60.0)
    p = sub.add_parser("pilot-screen-plan", help="plan the screening of the 162 pilot cells as an untimed campaign")
    p.add_argument("--out", required=True)
    p.add_argument("--calibration", default="results/pilot/w2_calibracao.json")
    p.add_argument("--order-seed", type=int, required=True)
    p = sub.add_parser("study-select", help="fix the test set of the improvement study (hard queries and controls)")
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--campaign", default="results/campaigns/pilot-confronto")
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", default="results/estudo/consultas_teste.json")
    p = sub.add_parser("study-plan", help="plan the improvement study on the fixed test set")
    p.add_argument("--selection", default="results/estudo/consultas_teste.json")
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p.add_argument("--diag-budget", type=float, default=1800.0)
    p.add_argument("--long", action="store_true")
    p.add_argument("--long-budget", type=float, default=3600.0)
    p = sub.add_parser("study-report", help="table of the improvement study")
    p.add_argument("--selection", default="results/estudo/consultas_teste.json")
    p.add_argument("--campaign", nargs="+", required=True)
    p.add_argument("--out", default="results/estudo/relatorio_estudo.md")
    p = sub.add_parser("cores-plan", help="plan the joint-core test on the open pilot queries")
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p.add_argument("--smooth-budget", type=float, default=120.0)
    p.add_argument("--e0-budget", type=float, default=1800.0)
    p.add_argument("--root", default=".", help="root of the archived registers (not used by pool queries)")
    p = sub.add_parser("cores-report", help="table of the joint-core test")
    p.add_argument("--campaign", required=True)
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--pilot-campaign", default="results/campaigns/pilot-confronto")
    p.add_argument("--out", default="results/nucleos/relatorio_nucleos.md")
    p = sub.add_parser("methods-plan", help="plan methods 1 and 2 on every open pilot query")
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--primal-budget", type=float, default=120.0)
    p.add_argument("--bound-budget", type=float, default=600.0)
    p.add_argument("--family", choices=("12", "3", "final"), default="12",
                   help="methods 1 and 2; method 3; or the final round (methods 3 to 5, smoothing, timed E0)")
    p.add_argument("--e0-budget", type=float, default=1800.0)
    p.add_argument("--root", default=".", help="root of the archived registers (not used by pool queries)")
    p = sub.add_parser("methods-report", help="report of methods 1 and 2")
    p.add_argument("--campaign", nargs="+", required=True)
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--pilot-campaign", default="results/campaigns/pilot-confronto")
    p.add_argument("--prior", nargs="*", default=["results/campaigns/nucleos"])
    p.add_argument("--out", default="results/metodos/relatorio_metodos.md")
    for name, hlp in (("truth-plan", "plan the truth campaign on the open queries without truth"),
                      ("truth-report", "report of the truth campaign")):
        p = sub.add_parser(name, help=hlp)
        p.add_argument("--queries", default="results/pilot/queries.jsonl")
        p.add_argument("--pilot-campaign", default="results/campaigns/pilot-confronto")
        p.add_argument("--prior", nargs="*", default=["results/campaigns/nucleos", "results/campaigns/metodos",
                                                      "results/campaigns/final"])
        if name == "truth-plan":
            p.add_argument("--out", required=True)
            p.add_argument("--order-seed", type=int, required=True)
            p.add_argument("--fni-budget", type=float, default=3600.0)
            p.add_argument("--damage-budget", type=float, default=1800.0)
            p.add_argument("--control-budget", type=float, default=600.0)
            p.add_argument("--root", default=".")
        else:
            p.add_argument("--campaign", required=True)
            p.add_argument("--out", default="results/verdade/relatorio_verdade.md")
    p = sub.add_parser("frontier-screen-plan", help="screening of the new values of m (specification 010)")
    p.add_argument("--calibration", default="results/pilot/w2_calibracao.json")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    for name in ("frontier-plan", "frontier-report"):
        p = sub.add_parser(name, help=f"{name.split('-')[1]} of the complementary pilot (specification 010, 10.7)")
        p.add_argument("--pilot-campaign", default="results/campaigns/pilot-confronto")
        p.add_argument("--prior", nargs="*", default=["results/campaigns/nucleos", "results/campaigns/metodos",
                                                      "results/campaigns/final", "results/campaigns/verdade"])
        if name == "frontier-plan":
            p.add_argument("--pilot-queries", default="results/pilot/queries.jsonl")
            p.add_argument("--frontier-queries", default="results/fronteira/queries.jsonl")
            p.add_argument("--registry", default="results/fronteira/queries_medidas.jsonl")
            p.add_argument("--out", required=True)
            p.add_argument("--order-seed", type=int, required=True)
            p.add_argument("--budget", type=float, default=600.0)
        else:
            p.add_argument("--campaign", required=True)
            p.add_argument("--out", default="results/fronteira/relatorio_fronteira.md")
    p = sub.add_parser("final-screen-plan", help="screening of the twelve evaluation datasets (dense grid)")
    p.add_argument("--calibration", default="results/pilot/w2_calibracao.json")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p = sub.add_parser("final-plan", help="main block of the final evaluation")
    p.add_argument("--queries", default="results/avaliacao/queries.jsonl")
    p.add_argument("--frontier-campaign", default="results/campaigns/fronteira")
    p.add_argument("--registry", default="results/avaliacao/queries_principal.jsonl")
    p.add_argument("--start", required=True, help="expected date of the first timed run (YYYY-MM-DD)")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p = sub.add_parser("final-report", help="report of the final evaluation (Sections 9 and 11)")
    p.add_argument("--campaign", default="results/campaigns/avaliacao")
    p.add_argument("--out-dir", default="results/avaliacao/relatorio")
    p.add_argument("--cutoff", default=None, help="cut-off date of the analysis (YYYY-MM-DD)")
    p.add_argument("--reps", type=int, default=1000)
    p.add_argument("--truth-campaigns", nargs="*", default=[], help="campaigns used only for truth events")
    p = sub.add_parser("reference-diagnostic-plan", help="diagnostic of the reference P3, P3+, M-max (Section 10.9)")
    p.add_argument("--queries", default="results/fronteira/queries_medidas.jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p.add_argument("--methods", default=None, help="subset of P3,P3+,M-max (default: all three)")
    p.add_argument("--bases", default=None, help="subset of german,taiwan (default: both)")
    p = sub.add_parser("reference-diagnostic-report", help="report of the diagnostic of the reference")
    p.add_argument("--campaign", default="results/campaigns/diagnostico-referencia")
    p.add_argument("--out", default="results/fronteira/diagnostico_referencia.md")
    p = sub.add_parser("restriction-check", help="test 33 (e): integer rule against the recorded D-sub-R runs")
    p.add_argument("--campaign", default="results/campaigns/fronteira")
    p = sub.add_parser("dev-plan", help="development block in the frozen configuration (Section 11.11)")
    p.add_argument("--frontier-queries", default="results/fronteira/queries_medidas.jsonl")
    p.add_argument("--pilot-queries", default="results/pilot/queries.jsonl")
    p.add_argument("--frontier-campaign", default="results/campaigns/fronteira")
    p.add_argument("--registry", default="results/desenvolvimento/queries.jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p = sub.add_parser("truth-pass-plan", help="truth pass: E0-G without the 600 s limit (Section 11.10)")
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--budget", type=float, default=30 * 86400.0)
    p = sub.add_parser("ablation-plan", help="the four ablations of Section 5.6 (Section 11.2)")
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p = sub.add_parser("root-cert-plan", help="root certificates of the immediate NO-GO queries (Section 11.9)")
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--budget", type=float, default=3600.0)
    p = sub.add_parser("mechanism-plan", help="mechanism sample, 720 regions (Section 11.3)")
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p = sub.add_parser("support-screen-plan", help="screening of the support blocks (Sections 11.4, 11.6-11.8)")
    p.add_argument("--campaign", required=True)
    p.add_argument("--calibration", default="results/pilot/w2_calibracao.json")
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p = sub.add_parser("support-registry", help="query registry of the support blocks")
    p.add_argument("--screen-campaign", required=True)
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("support-plan", help="D-sub-R and P3 on the support blocks")
    p.add_argument("--registry", required=True)
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--order-seed", type=int, required=True)
    p.add_argument("--budget", type=float, default=600.0)
    p = sub.add_parser("support-report", help="report of the support blocks (Sections 11.2 to 11.9 and 11.11)")
    p.add_argument("--campaign", default="results/campaigns/avaliacao")
    p.add_argument("--campaigns-dir", default="results/campaigns")
    p.add_argument("--out-dir", default="results/avaliacao/relatorio_apoio")
    p = sub.add_parser("verify-certificates", help="rebuild the instances and check every certificate of campaigns")
    p.add_argument("campaigns", nargs="+")
    p.add_argument("--every", type=int, default=1, help="check one record in every k (default: all)")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--out", default=None)
    p = sub.add_parser("test-partition-report", help="rules fixed on the audit, evaluated once on the test partition")
    p.add_argument("--campaign", default="results/campaigns/avaliacao")
    p.add_argument("--truth-campaigns", nargs="*", default=["results/campaigns/verdade-avaliacao"])
    p.add_argument("--pools", default="data/pools")
    p.add_argument("--out-dir", default="results/avaliacao/particao_teste")
    p.add_argument("--audit-only", action="store_true")
    p = sub.add_parser("rerun-plan", help="rerun given jobs of a campaign in a new campaign")
    p.add_argument("--campaign", required=True)
    p.add_argument("--jobs", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("pilot-report", help="coverage, reference, conflicts, cost and gates of the pilot")
    p.add_argument("--campaign", required=True)
    p.add_argument("--queries", default="results/pilot/queries.jsonl")
    p.add_argument("--out", default="results/pilot/relatorio_confronto")
    p = sub.add_parser("pilot-registry", help="write the pilot query registry from the screening campaign")
    p.add_argument("--campaign", required=True)
    p.add_argument("--out", default="results/pilot/queries.jsonl")
    args = parser.parse_args(argv)
    return {"env": cmd_env, "smoke": cmd_smoke, "check-matrices": cmd_check_matrices,
            "check-reference": cmd_check_reference, "instance": cmd_instance,
            "primal": cmd_primal, "screen-archive": cmd_screen_archive,
            "dsub-archive": cmd_dsub_archive, "solvers-archive": cmd_solvers_archive,
            "gurobi-probe": cmd_gurobi_probe, "campaign-plan": cmd_campaign_plan, "worker": cmd_worker,
            "campaign-collect": cmd_campaign_collect, "noise-plan": cmd_noise_plan,
            "noise-report": cmd_noise_report, "pools-data": cmd_pools_data, "pools-cell": cmd_pools_cell,
            "pools-gate": cmd_pools_gate, "pools-plan": cmd_pools_plan, "pilot-calibrate": cmd_pilot_calibrate,
            "pilot-screen-plan": cmd_pilot_screen_plan, "pilot-registry": cmd_pilot_registry,
            "pilot-report": cmd_pilot_report, "study-select": cmd_study_select, "study-plan": cmd_study_plan,
            "study-report": cmd_study_report, "cores-plan": cmd_cores_plan,
            "cores-report": cmd_cores_report, "methods-plan": cmd_methods_plan,
            "methods-report": cmd_methods_report, "truth-plan": cmd_truth_plan,
            "truth-report": cmd_truth_report, "frontier-screen-plan": cmd_frontier_screen_plan,
            "frontier-plan": cmd_frontier_plan, "frontier-report": cmd_frontier_report,
            "final-screen-plan": cmd_final_screen_plan, "final-plan": cmd_final_plan,
            "final-report": cmd_final_report, "reference-diagnostic-plan": cmd_reference_diagnostic_plan,
            "reference-diagnostic-report": cmd_reference_diagnostic_report, "restriction-check": cmd_restriction_check,
            "dev-plan": cmd_dev_plan, "truth-pass-plan": cmd_truth_pass_plan, "rerun-plan": cmd_rerun_plan,
            "ablation-plan": cmd_ablation_plan, "root-cert-plan": cmd_root_cert_plan,
            "mechanism-plan": cmd_mechanism_plan, "support-screen-plan": cmd_support_screen_plan,
            "support-registry": cmd_support_registry, "support-plan": cmd_support_plan,
            "support-report": cmd_support_report, "test-partition-report": cmd_test_partition_report,
            "verify-certificates": cmd_verify_certificates}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
