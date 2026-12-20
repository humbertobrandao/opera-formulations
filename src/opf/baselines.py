"""Comparators with a solver (specification Section 8): S0, S1, M-max, P3, P3+
and CP-SAT (P3 and P3+ are in opf.p3).

Common rules (Section 8.1): the same query and K as the registry; one thread;
integrality and feasibility tolerances 1e-9; a recorded seed. Every GO is
re-checked by the exact evaluator; a solution that fails the check is rejected
and the run is INCONCLUSIVE. Every NO-GO of a solver has guarantee 'reportado'.
Models are built through the matrix interface of the solver, never constraint
by constraint in a Python loop (CP-SAT has no matrix interface; its rows are
built with one weighted sum each).

What each method receives from the screening: the decision models (S0, S1,
CP-SAT) get the witness selection as a hint, since it does not satisfy the
target constraint; M-max gets the full witness (x, t, z) as a feasible start.

Formulations, with x in {0,1}^m, an integer threshold t in [0, Q+1] and z_g in
{0,1}:

  S0  A_p x >= t - (Q+1)(1 - z_p)      for positive profiles p
      A_n x <= t - 1 + (q_n + 1) z_n   for negative profiles n
      sum_g w_g z_g >= K + 1            (zero objective: decision)
  S1  the same with indicator constraints: z_p = 1 => A_p x >= t,
      z_n = 0 => A_n x <= t - 1
  M-max  S1 without the target row, maximizing sum_g w_g z_g, with two stops:
      incumbent >= K + 1 (GO) and bound <= K + 1/2 (NO-GO). In Gurobi 14.0.0
      BestObjStop stops at a solution at least that good and, in maximization,
      BestBdStop stops once the bound has fallen to the value (checked on a
      model with known optimum). The verdict is read from the objective value
      and the bound, not from the status code alone.
  CP-SAT  S1 written with enforcement literals; one worker.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from .evaluate import Rule, evaluate, utility
from .instance import Profiles

TOL = 1e-9
METHODS = ("S0", "S1", "S1-agressivo", "M-max", "P3", "P3+", "CP-SAT", "P3A", "MX", "PRIMAL-H6")


@dataclass
class SolverResult:
    method: str
    verdict: str                 # GO, NO-GO, INCONCLUSIVO
    rule: Rule | None = None
    failure: str | None = None
    status: str = ""
    bound: float | None = None
    nodes: float | None = None
    t_preparo_s: float = 0.0
    t_busca_s: float = 0.0
    start_passed: str | None = None      # "dica" (hint) or "inicial" (feasible start)
    start_accepted: bool | None = None
    seed: int = 0
    extra: dict = field(default_factory=dict)


def _check_go(prof: Profiles, x, K: int, res: SolverResult) -> SolverResult:
    """GO only if the exact evaluator confirms V >= K + 1 for the rounded selection."""
    x = np.rint(np.asarray(x, dtype=float)).astype(np.int64)
    if np.any((x != 0) & (x != 1)):
        res.verdict, res.failure = "INCONCLUSIVO", "incumbente_rejeitado"
        return res
    r = evaluate(prof, x)
    if r.value >= K + 1 and utility(prof, x, r.t) == r.value:
        res.verdict, res.rule = "GO", r
    else:
        res.verdict, res.failure = "INCONCLUSIVO", "incumbente_rejeitado"
        res.extra["valor_conferido"] = r.value
    return res


def _witness_z(prof: Profiles, witness: Rule) -> np.ndarray:
    x = np.asarray(witness.x, dtype=np.int64)
    return (prof.A @ x >= witness.t).astype(np.int64)


# ---------------------------------------------------------------------------
# Gurobi
# ---------------------------------------------------------------------------

class GurobiSession:
    """One Gurobi environment per process, started (license session included)
    before any clock runs; its start-up time is t_inic.

    The academic WLS license allows two simultaneous sessions, and a session
    keeps counting for a while after its process ends. When the license refuses
    a new session for that reason, the session waits on its own: it logs the
    refusal, tries again every retry_s seconds and gives up only after wait_s
    seconds, so nobody has to watch the license by hand."""

    def __init__(self, wait_s: float = 3600.0, retry_s: float = 60.0, log=None):
        import gurobipy as gp
        t = time.perf_counter()
        self.gp = gp
        self.license_waits = 0
        deadline = t + wait_s
        while True:
            env = gp.Env(empty=True)
            # The log is kept inside the process (never printed): the message
            # callback of M-max reads it to learn whether the start was used.
            env.setParam("LogToConsole", 0)
            env.setParam("OutputFlag", 1)
            try:
                env.start()
                break
            except gp.GurobiError as exc:
                env.dispose()
                busy = "too many sessions" in str(exc).lower()
                if not busy or time.perf_counter() + retry_s > deadline:
                    raise LicenseUnavailable(str(exc)) from exc
                self.license_waits += 1
                if log:
                    log(f"license busy ({exc}); waiting {retry_s:.0f} s before trying again")
                time.sleep(retry_s)
        self.env = env
        self.startup_seconds = time.perf_counter() - t
        self.version = ".".join(str(v) for v in gp.gurobi.version())
        if log and self.license_waits:
            log(f"license session opened after {self.license_waits} wait(s), {self.startup_seconds:.0f} s")

    def close(self):
        self.env.dispose()


class LicenseUnavailable(RuntimeError):
    """The license refused a session and did not free one within the waiting time."""


def _gurobi_model(session: GurobiSession, prof: Profiles, K: int | None, indicators: bool, maximize: bool):
    gp = session.gp
    GRB = gp.GRB
    m, N, Q = prof.m, prof.N, prof.Q
    pos, neg = prof.positive, prof.negative
    Apos, Aneg = prof.A[pos].astype(float), prof.A[neg].astype(float)
    model = gp.Model(env=session.env)
    x = model.addMVar(m, vtype=GRB.BINARY, name="x")
    t = model.addMVar(1, lb=0, ub=Q + 1, vtype=GRB.INTEGER, name="t")
    z = model.addMVar(N, vtype=GRB.BINARY, name="z")
    one_p, one_n = np.ones((pos.size, 1)), np.ones((neg.size, 1))
    if indicators:
        if pos.size:
            model.addGenConstrIndicator(z[pos], True, Apos @ x - one_p @ t >= 0)
        if neg.size:
            model.addGenConstrIndicator(z[neg], False, Aneg @ x - one_n @ t <= -1)
    else:
        if pos.size:
            model.addConstr(Apos @ x - one_p @ t - (Q + 1) * z[pos] >= -(Q + 1))
        if neg.size:
            qn = prof.q[neg].astype(float) + 1.0
            model.addConstr(Aneg @ x - one_n @ t - qn * z[neg] <= -1)
    w = prof.w.astype(float)
    if maximize:
        model.setObjective(w @ z, GRB.MAXIMIZE)
    else:
        model.addConstr(w @ z >= K + 1)
        model.setObjective(0.0)
    return model, x, t, z


# Directory where every solver run keeps its log (specification 011, Section 8.4);
# None: no log file. Set by the campaign worker before the clock.
DIAG_DIR: str | None = None
_STOP_NAMES = {2: "OPTIMAL", 3: "INFEASIBLE", 9: "TIME_LIMIT", 10: "SOLUTION_LIMIT", 15: "USER_OBJ_LIMIT"}


def _gurobi_params(model, seed: int, time_limit: float | None, extra: dict):
    model._diag_params = {"Threads": 1, "Seed": seed, "IntFeasTol": TOL, "FeasibilityTol": TOL, **extra}
    model._diag_log = None
    if DIAG_DIR:
        import os
        import uuid
        os.makedirs(DIAG_DIR, exist_ok=True)
        model._diag_log = os.path.join(DIAG_DIR, uuid.uuid4().hex[:16] + ".log")
        model.Params.LogFile = model._diag_log
    model.Params.Threads = 1
    model.Params.Seed = seed
    model.Params.IntFeasTol = TOL
    model.Params.FeasibilityTol = TOL
    if time_limit is not None:
        model.Params.TimeLimit = max(0.0, time_limit)
    for k, v in extra.items():
        model.setParam(k, v)


def diagnostics(model, extra: dict | None = None) -> dict:
    """Per-run diagnosis of a Gurobi run (Section 8.4), read from the model
    attributes and from its log; it changes nothing in the run."""
    import re
    d = {"parametros": {k: (float(v) if isinstance(v, float) else v) for k, v in getattr(model, "_diag_params", {}).items()},
         "linhas": int(model.NumConstrs), "colunas": int(model.NumVars), "nao_zeros": int(model.NumNZs),
         "status": int(model.Status), "status_nome": _STOP_NAMES.get(int(model.Status), str(model.Status)),
         "nos": float(model.NodeCount), "log": getattr(model, "_diag_log", None)}
    d.update(extra or {})
    path = d["log"]
    if path:
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            text = ""
        m = re.search(r"Presolved: (\d+) rows, (\d+) columns, (\d+) nonzeros", text)
        if m:
            d.update(linhas_presolve=int(m.group(1)), colunas_presolve=int(m.group(2)), nao_zeros_presolve=int(m.group(3)))
        m = re.search(r"Presolve time: ([0-9.]+)s", text)
        if m:
            d["t_presolve_s"] = float(m.group(1))
        m = re.search(r"Root relaxation: objective ([-+0-9.eE]+), (\d+) iterations, ([0-9.]+) seconds", text)
        if m:
            d.update(raiz_valor=float(m.group(1)), raiz_iteracoes=int(m.group(2)), t_raiz_s=float(m.group(3)))
        elif "Root relaxation: infeasible" in text:
            d["raiz_valor"] = "inviavel"
        m = re.search(r"Lazy constraints: (\d+)", text)
        if m:
            d["restricoes_preguicosas_log"] = int(m.group(1))
        cuts = dict(re.findall(r"^  ([A-Za-z][A-Za-z -]+): (\d+)$", text.split("Cutting planes:")[-1], re.M)) \
            if "Cutting planes:" in text else {}
        d["cortes"] = {k.strip(): int(v) for k, v in cuts.items()}
    return d


def _start_listener(model):
    """Reads the log through a message callback to learn whether the start was used."""
    seen = {"accepted": None}

    def cb(m, where):
        if where == m._grb.Callback.MESSAGE:
            msg = m.cbGet(m._grb.Callback.MSG_STRING)
            if "MIP start" in msg or "User MIP start" in msg:
                if "produced solution" in msg:
                    seen["accepted"] = True
                elif "did not produce" in msg or "violates" in msg or "infeasible" in msg:
                    if seen["accepted"] is None:
                        seen["accepted"] = False
    return cb, seen


def solve_gurobi(session: GurobiSession, method: str, prof: Profiles, K: int, witness: Rule | None,
                 seed: int = 0, budget: float | None = None) -> SolverResult:
    gp = session.gp
    GRB = gp.GRB
    res = SolverResult(method, "INCONCLUSIVO", seed=seed)
    t0 = time.perf_counter()
    maximize = method == "M-max"
    model, x, t, z = _gurobi_model(session, prof, K, indicators=method != "S0", maximize=maximize)
    extra = {}
    if method == "S1-agressivo":
        extra["Presolve"] = 2
    if maximize:
        extra.update({"BestObjStop": K + 1, "BestBdStop": K + 0.5, "MIPGap": 0.0, "MIPGapAbs": 0.0})
    else:
        extra["SolutionLimit"] = 1
    model.update()
    res.t_preparo_s = time.perf_counter() - t0
    limit = None if budget is None else budget - res.t_preparo_s
    _gurobi_params(model, seed, limit, extra)
    if witness is not None:
        if maximize:
            x.Start = np.asarray(witness.x, dtype=float)
            t.Start = np.array([float(witness.t)])
            z.Start = _witness_z(prof, witness).astype(float)
            res.start_passed = "inicial"
        else:
            x.VarHintVal = np.asarray(witness.x, dtype=float)
            res.start_passed = "dica"
    cb, seen = _start_listener(model)
    model._grb = GRB
    t1 = time.perf_counter()
    if limit is not None and limit <= 0:
        res.failure = "limite_de_busca"
        return res
    model.optimize(cb if maximize else None)
    res.t_busca_s = time.perf_counter() - t1
    res.start_accepted = seen["accepted"] if maximize else None
    res.status = str(model.Status)
    res.nodes = float(model.NodeCount) if hasattr(model, "NodeCount") else None
    has_sol = model.SolCount > 0
    stop = None
    if maximize:
        # The stop is read from what ended the run: an incumbent at or above
        # K + 1 (BestObjStop, gives GO) or a bound at or below K + 1/2
        # (BestBdStop, gives NO-GO); Gurobi reports OPTIMAL instead of
        # USER_OBJ_LIMIT when it closes the gap at the same moment.
        if has_sol and model.ObjVal >= K + 1 - 1e-6:
            stop = "BestObjStop"
        elif model.Status in (GRB.USER_OBJ_LIMIT, GRB.OPTIMAL) and float(model.ObjBound) <= K + 0.5:
            stop = "BestBdStop"
    res.extra["diagnostico"] = diagnostics(model, {"motivo_parada": stop or _STOP_NAMES.get(int(model.Status), str(model.Status))})
    if maximize:
        res.bound = float(model.ObjBound) if model.Status in (GRB.OPTIMAL, GRB.USER_OBJ_LIMIT, GRB.TIME_LIMIT) else None
        if has_sol and model.ObjVal >= K + 1 - 1e-6:
            return _check_go(prof, x.X, K, res)
        if res.bound is not None and res.bound <= K + 0.5 and model.Status in (GRB.OPTIMAL, GRB.USER_OBJ_LIMIT):
            res.verdict = "NO-GO"
            return res
        res.failure = "limite_de_busca" if model.Status == GRB.TIME_LIMIT else f"status_{model.Status}"
        return res
    if model.Status == GRB.INFEASIBLE:
        res.verdict = "NO-GO"
        return res
    if has_sol:
        return _check_go(prof, x.X, K, res)
    res.failure = "limite_de_busca" if model.Status == GRB.TIME_LIMIT else f"status_{model.Status}"
    return res


# ---------------------------------------------------------------------------
# CP-SAT
# ---------------------------------------------------------------------------

def solve_cpsat(prof: Profiles, K: int, witness: Rule | None, seed: int = 0,
                budget: float | None = None) -> SolverResult:
    from ortools.sat.python import cp_model
    res = SolverResult("CP-SAT", "INCONCLUSIVO", seed=seed)
    t0 = time.perf_counter()
    m, N, Q = prof.m, prof.N, prof.Q
    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x{j}") for j in range(m)]
    z = [model.NewBoolVar(f"z{g}") for g in range(N)]
    t = model.NewIntVar(0, Q + 1, "t")
    A = prof.A
    for g in range(N):
        cols = np.flatnonzero(A[g])
        expr = cp_model.LinearExpr.WeightedSum([x[j] for j in cols], [int(A[g, j]) for j in cols])
        if prof.w[g] > 0:
            model.Add(expr - t >= 0).OnlyEnforceIf(z[g])
        else:
            model.Add(expr - t <= -1).OnlyEnforceIf(z[g].Not())
    model.Add(cp_model.LinearExpr.WeightedSum(z, [int(v) for v in prof.w]) >= K + 1)
    if witness is not None:
        for j in range(m):
            model.AddHint(x[j], int(witness.x[j]))
        res.start_passed = "dica"
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = seed
    res.t_preparo_s = time.perf_counter() - t0
    if budget is not None:
        limit = budget - res.t_preparo_s
        if limit <= 0:
            res.failure = "limite_de_busca"
            return res
        solver.parameters.max_time_in_seconds = limit
    t1 = time.perf_counter()
    status = solver.Solve(model)
    res.t_busca_s = time.perf_counter() - t1
    res.status = solver.StatusName(status)
    res.nodes = float(solver.NumBranches())
    if status == cp_model.INFEASIBLE:
        res.verdict = "NO-GO"
        return res
    if status in (cp_model.FEASIBLE, cp_model.OPTIMAL):
        return _check_go(prof, [solver.Value(v) for v in x], K, res)
    res.failure = "limite_de_busca" if status == cp_model.UNKNOWN else f"status_{res.status}"
    return res


def solve(method: str, prof: Profiles, K: int, witness: Rule | None, seed: int = 0, budget: float | None = None,
          session: GurobiSession | None = None) -> SolverResult:
    if method == "CP-SAT":
        return solve_cpsat(prof, K, witness, seed, budget)
    if method in ("P3A", "MX", "PRIMAL-H6"):
        if session is None:
            raise ValueError("a Gurobi session is needed")
        from . import selection_cuts
        if method == "PRIMAL-H6":
            return selection_cuts.solve_hamming_primal(session, prof, K, witness, 6, seed, budget)
        return selection_cuts.solve_cut_master(session, prof, K, witness, seed, budget, with_profiles=method == "P3A")
    if method in ("S0", "S1", "S1-agressivo", "M-max", "P3", "P3+"):
        if session is None:
            raise ValueError("a Gurobi session is needed")
        if method in ("P3", "P3+"):
            from .p3 import solve_p3
            return solve_p3(session, prof, K, witness, seed, budget, plus=method == "P3+")
        return solve_gurobi(session, method, prof, K, witness, seed, budget)
    raise ValueError(f"unknown method {method}")
