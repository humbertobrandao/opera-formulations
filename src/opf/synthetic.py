"""Synthetic pools of the scale study (specification 011, Section 11.4).

Label y_i ~ Bernoulli(0.3); latent score
    s_ij = kappa_j (2 y_i - 1) + sqrt(c) u_i + sqrt(1 - c) e_ij,
with u_i and e_ij independent standard normals and kappa_j ~ U[0.3, 1.0];
p_ij = 1 / (1 + exp(-s_ij)). The parameter c is the common part of the noise
and controls the correlation between columns. A pool has MAX_M columns; a cell
takes its first m. Pools are generated from the dataset name and the seed and
never stored; the SHA-256 of the arrays is checked like the hash of a register.
"""

from __future__ import annotations

import hashlib
import re

import numpy as np

MAX_M = 200
NS = (1000, 4000, 16000)
MS = (20, 50, 100, 200)
CS = ("0.2", "0.8")
SEEDS = (0, 1, 2)
NAME = re.compile(r"^sint_n(\d+)_c(\d)(\d)$")


def name(n: int, c: str) -> str:
    """Dataset name of a synthetic family: sint_n1000_c02 for n = 1000, c = 0.2."""
    a, b = c.split(".")
    return f"sint_n{int(n)}_c{int(a)}{int(b)}"


def parse(dataset: str) -> tuple[int, float]:
    mt = NAME.match(dataset)
    if not mt:
        raise ValueError(f"not a synthetic dataset name: {dataset!r}")
    return int(mt.group(1)), float(f"{mt.group(2)}.{mt.group(3)}")


def generate(n: int, c: float, seed: int, m: int = MAX_M) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng([20261210, int(n), int(round(10 * c)), int(seed)])
    y = (rng.random(n) < 0.3).astype(np.int64)
    kappa = rng.uniform(0.3, 1.0, size=m)
    u = rng.standard_normal(n)
    e = rng.standard_normal((n, m))
    s = kappa[None, :] * (2 * y[:, None] - 1) + np.sqrt(c) * u[:, None] + np.sqrt(1.0 - c) * e
    p = 1.0 / (1.0 + np.exp(-s))
    return np.round(p, 12), y


def synthetic_pool(dataset: str, seed: int) -> dict:
    """The pool of a synthetic dataset, in the format of opf.pilot.load_pool."""
    n, c = parse(dataset)
    prob, y = generate(n, c, int(seed))
    h = hashlib.sha256(np.ascontiguousarray(prob).tobytes() + np.ascontiguousarray(y).tobytes()).hexdigest()
    return {"prob": prob, "y": y, "model_ids": [f"s{j:03d}" for j in range(prob.shape[1])], "sha256": h,
            "path": f"synthetic:{dataset}/seed{seed}"}
