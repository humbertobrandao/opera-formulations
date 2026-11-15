"""Solver back ends available in the running image, and a smoke test for each.

The smoke test solves the same 0-1 knapsack with every back end and checks the
answer in integer arithmetic: the solution must be feasible and its value must
match the reference. For the small instance the reference is the optimum by
enumeration; for the large one (more variables than the size-limited licenses
of Gurobi and CPLEX allow) it is the value found by HiGHS, so the large test
also shows whether the full licenses are active.

Every back end runs with one thread and a zero optimality gap, as every timed
experiment of the project does.
"""

from __future__ import annotations

import importlib.metadata
import itertools
import time
from dataclasses import dataclass

import numpy as np

BACKENDS = ("highs", "gurobi", "cplex")


@dataclass
class Knapsack:
    """A 0-1 knapsack with integer data: max v.x subject to w.x <= capacity."""

    values: np.ndarray
    weights: np.ndarray
    capacity: int

    @property
    def n(self) -> int:
        return len(self.values)


@dataclass
class SolveResult:
    backend: str
    status: str            # "optimal" or the reason it is not
    x: np.ndarray | None   # 0-1 vector rounded from the solver output
    value: int | None      # objective recomputed in integers
    seconds: float


def make_knapsack(n: int, seed: int) -> Knapsack:
    """Random knapsack with values and weights in 1..100 and capacity at half the total weight."""
    rng = np.random.default_rng(seed)
    values = rng.integers(1, 101, size=n, dtype=np.int64)
    weights = rng.integers(1, 101, size=n, dtype=np.int64)
    return Knapsack(values, weights, int(weights.sum() // 2))


def optimum_by_enumeration(kp: Knapsack) -> int:
    """Exact optimum by enumerating every subset (only for small n)."""
    best = 0
    for bits in itertools.product((0, 1), repeat=kp.n):
        x = np.array(bits, dtype=np.int64)
        if int(kp.weights @ x) <= kp.capacity:
            best = max(best, int(kp.values @ x))
    return best


def _version(dist: str) -> str | None:
    try:
        return importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError:
        return None


def available() -> dict[str, str | None]:
    """Map each back end to its version string, or None when it cannot be imported."""
    found: dict[str, str | None] = {}
    try:
        import highspy  # noqa: F401
        found["highs"] = _version("highspy") or "unknown"
    except ImportError:
        found["highs"] = None
    try:
        import gurobipy
        found["gurobi"] = ".".join(str(p) for p in gurobipy.gurobi.version())
    except ImportError:
        found["gurobi"] = None
    try:
        import cplex
        found["cplex"] = cplex.Cplex().get_version()
    except ImportError:
        found["cplex"] = None
    return found


def _check(kp: Knapsack, raw: list[float] | np.ndarray) -> tuple[np.ndarray, int]:
    """Round the solver output to 0-1 and return it with its integer value.

    Raises ValueError when the rounded vector is not feasible in integers, so a
    tolerance artifact of a solver can never pass as a solution.
    """
    x = np.rint(np.asarray(raw, dtype=float)).astype(np.int64)
    if np.any((x != 0) & (x != 1)):
        raise ValueError("solution is not 0-1 after rounding")
    if int(kp.weights @ x) > kp.capacity:
        raise ValueError("solution violates the capacity in integer arithmetic")
    return x, int(kp.values @ x)


def _solve_highs(kp: Knapsack) -> tuple[str, list[float] | None]:
    import highspy

    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("threads", 1)
    h.setOptionValue("mip_rel_gap", 0.0)
    h.setOptionValue("mip_abs_gap", 0.0)
    lp = highspy.HighsLp()
    lp.num_col_ = kp.n
    lp.num_row_ = 1
    lp.sense_ = highspy.ObjSense.kMaximize
    lp.col_cost_ = kp.values.astype(float)
    lp.col_lower_ = np.zeros(kp.n)
    lp.col_upper_ = np.ones(kp.n)
    lp.row_lower_ = np.array([-highspy.kHighsInf])
    lp.row_upper_ = np.array([float(kp.capacity)])
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = np.arange(kp.n + 1, dtype=np.int32)
    lp.a_matrix_.index_ = np.zeros(kp.n, dtype=np.int32)
    lp.a_matrix_.value_ = kp.weights.astype(float)
    lp.integrality_ = [highspy.HighsVarType.kInteger] * kp.n
    h.passModel(lp)
    h.run()
    status = h.getModelStatus()
    if status != highspy.HighsModelStatus.kOptimal:
        return h.modelStatusToString(status), None
    return "optimal", list(h.getSolution().col_value)


def _solve_gurobi(kp: Knapsack) -> tuple[str, list[float] | None]:
    import gurobipy as gp

    try:
        env = gp.Env(empty=True)
        env.setParam("OutputFlag", 0)
        env.setParam("Threads", 1)
        env.start()
        model = gp.Model(env=env)
        model.Params.MIPGap = 0.0
        model.Params.MIPGapAbs = 0.0
        x = model.addMVar(kp.n, vtype=gp.GRB.BINARY)
        model.setObjective(kp.values.astype(float) @ x, gp.GRB.MAXIMIZE)
        model.addConstr(kp.weights.astype(float) @ x <= kp.capacity)
        model.optimize()
    except gp.GurobiError as exc:
        # Size-limited or missing license, expired WLS token, and similar.
        return f"gurobi error {exc.errno}: {exc}", None
    if model.Status != gp.GRB.OPTIMAL:
        return f"gurobi status {model.Status}", None
    return "optimal", list(x.X)


def _solve_cplex(kp: Knapsack) -> tuple[str, list[float] | None]:
    import cplex

    c = cplex.Cplex()
    # Errors are silenced too: they are caught below and reported on one line.
    for stream in (c.set_log_stream, c.set_results_stream, c.set_warning_stream, c.set_error_stream):
        stream(None)
    c.parameters.threads.set(1)
    c.parameters.mip.tolerances.mipgap.set(0.0)
    c.parameters.mip.tolerances.absmipgap.set(0.0)
    c.objective.set_sense(c.objective.sense.maximize)
    try:
        c.variables.add(obj=[float(v) for v in kp.values], lb=[0.0] * kp.n,
                        ub=[1.0] * kp.n, types="B" * kp.n)
        c.linear_constraints.add(
            lin_expr=[cplex.SparsePair(ind=list(range(kp.n)), val=[float(w) for w in kp.weights])],
            senses="L", rhs=[float(kp.capacity)])
        c.solve()
    except cplex.exceptions.CplexError as exc:
        # The community edition refuses models above its size limit here.
        return f"cplex error: {exc}", None
    sol = c.solution
    if sol.get_status() not in (sol.status.MIP_optimal, sol.status.optimal_tolerance):
        return f"cplex status {sol.get_status_string()}", None
    return "optimal", sol.get_values()


_SOLVERS = {"highs": _solve_highs, "gurobi": _solve_gurobi, "cplex": _solve_cplex}


def solve(backend: str, kp: Knapsack) -> SolveResult:
    """Solve the knapsack with one back end and check the answer in integers."""
    start = time.perf_counter()
    status, raw = _SOLVERS[backend](kp)
    seconds = time.perf_counter() - start
    if raw is None:
        return SolveResult(backend, status, None, None, seconds)
    try:
        x, value = _check(kp, raw)
    except ValueError as exc:
        return SolveResult(backend, f"rejected: {exc}", None, None, seconds)
    return SolveResult(backend, status, x, value, seconds)
