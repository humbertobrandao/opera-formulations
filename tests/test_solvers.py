"""Each available back end returns the enumerated optimum of small knapsacks.

Gurobi and CPLEX tests are skipped when their modules are absent; in the image
builds they run with the size-limited licenses, which these sizes respect.
"""

import numpy as np
import pytest

from opf import solvers

SEEDS = range(5)
N = 12


def test_generator_is_deterministic():
    a, b = solvers.make_knapsack(N, 3), solvers.make_knapsack(N, 3)
    assert np.array_equal(a.values, b.values) and np.array_equal(a.weights, b.weights)
    assert a.capacity == b.capacity


def test_enumeration_on_a_fixed_example():
    kp = solvers.Knapsack(np.array([6, 10, 12]), np.array([1, 2, 3]), 5)
    assert solvers.optimum_by_enumeration(kp) == 22


def test_rounded_infeasible_solution_is_rejected():
    kp = solvers.Knapsack(np.array([6, 10, 12]), np.array([1, 2, 3]), 5)
    with pytest.raises(ValueError):
        solvers._check(kp, [1.0, 1.0, 1.0])


@pytest.mark.parametrize("backend", solvers.BACKENDS)
@pytest.mark.parametrize("seed", SEEDS)
def test_backend_matches_enumeration(backend, seed):
    if not solvers.available()[backend]:
        pytest.skip(f"{backend} not available in this environment")
    kp = solvers.make_knapsack(N, seed)
    res = solvers.solve(backend, kp)
    assert res.status == "optimal", res.status
    assert res.value == solvers.optimum_by_enumeration(kp)
