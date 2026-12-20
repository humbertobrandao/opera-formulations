"""Development / audit / test partitions and eligibility (plan 010 Sections 2.3 and 3.1).

Fractions 50 / 25 / 25 (decision D4). Binary tasks are stratified by class;
multi-label datasets use iterative stratification (Sechidis, Tsoumakas and
Vlahavas, 2011) over the label matrix, so that one partition serves every
label of the dataset. Every method of the same cell shares the partition,
which is a pure function of (dataset, seed).

Eligibility: at least ten positives and ten negatives in development, in the
train and validation side of every calibration fold, and in the audit.
A test part with fewer than five positives is flagged as low information
after the test is opened, never excluded.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FRACTIONS = {"development": 0.5, "audit": 0.25, "test": 0.25}
MIN_PER_CLASS = 10
LOW_INFO_TEST_POSITIVES = 5
CALIBRATION_FOLDS = 3


@dataclass(frozen=True)
class Partition:
    development: np.ndarray
    audit: np.ndarray
    test: np.ndarray
    seed: int

    def as_dict(self) -> dict:
        return {"development": self.development.tolist(), "audit": self.audit.tolist(), "test": self.test.tolist(), "seed": self.seed}


def _split_counts(n: int) -> tuple[int, int, int]:
    n_dev = int(round(FRACTIONS["development"] * n))
    n_audit = int(round(FRACTIONS["audit"] * n))
    return n_dev, n_audit, n - n_dev - n_audit


def stratified_binary(y: np.ndarray, seed: int) -> Partition:
    """Stratified by class: each class is shuffled and cut in 50/25/25."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y)
    parts = {"development": [], "audit": [], "test": []}
    for cls in (0, 1):
        idx = np.where(y == cls)[0]
        rng.shuffle(idx)
        n_dev, n_audit, _ = _split_counts(idx.size)
        parts["development"].append(idx[:n_dev])
        parts["audit"].append(idx[n_dev:n_dev + n_audit])
        parts["test"].append(idx[n_dev + n_audit:])
    return Partition(*(np.sort(np.concatenate(parts[k])) for k in ("development", "audit", "test")), seed=seed)


def iterative_stratification(Y: np.ndarray, seed: int) -> Partition:
    """Iterative stratification over labels, three folds of unequal size.

    At each step the label with the fewest remaining positives is taken and
    its remaining examples are assigned one by one to the subset that still
    desires the most of that label, ties broken by the subset that desires
    the most examples overall, then at random (seeded).
    """
    rng = np.random.default_rng(seed)
    Y = np.asarray(Y, dtype=np.int64)
    n, L = Y.shape
    ratios = np.array([FRACTIONS["development"], FRACTIONS["audit"], FRACTIONS["test"]])
    desired_total = ratios * n
    desired_label = np.outer(ratios, Y.sum(axis=0)).astype(float)   # (3, L)
    remaining = np.ones(n, dtype=bool)
    assignment = -np.ones(n, dtype=np.int64)
    order = rng.permutation(n)  # random order of examination inside a label
    while remaining.any():
        counts = Y[remaining].sum(axis=0)
        active = np.where(counts > 0)[0]
        if active.size == 0:
            # Examples without any remaining positive label: distribute by total desire.
            for i in order[remaining[order]]:
                k = _pick(desired_total, None, rng)
                assignment[i] = k
                desired_total[k] -= 1
                remaining[i] = False
            break
        lab = active[np.argmin(counts[active])]
        for i in order:
            if not remaining[i] or Y[i, lab] == 0:
                continue
            k = _pick(desired_total, desired_label[:, lab], rng)
            assignment[i] = k
            remaining[i] = False
            desired_total[k] -= 1
            desired_label[k] -= Y[i]
    parts = [np.sort(np.where(assignment == k)[0]) for k in range(3)]
    return Partition(parts[0], parts[1], parts[2], seed=seed)


def _pick(desired_total: np.ndarray, desired_label: np.ndarray | None, rng) -> int:
    if desired_label is not None:
        best = np.where(desired_label == desired_label.max())[0]
        if best.size == 1:
            return int(best[0])
        sub = desired_total[best]
    else:
        best = np.arange(desired_total.size)
        sub = desired_total
    top = best[np.where(sub == sub.max())[0]]
    return int(top[0]) if top.size == 1 else int(rng.choice(top))


def calibration_folds(y_dev: np.ndarray, seed: int, k: int = CALIBRATION_FOLDS) -> list[tuple[np.ndarray, np.ndarray]]:
    """Stratified k folds inside development for the Platt calibration."""
    rng = np.random.default_rng(seed + 1_000_003)
    y_dev = np.asarray(y_dev)
    folds = [[] for _ in range(k)]
    for cls in (0, 1):
        idx = np.where(y_dev == cls)[0]
        rng.shuffle(idx)
        for f, chunk in enumerate(np.array_split(idx, k)):
            folds[f].extend(chunk.tolist())
    folds = [np.sort(np.array(f, dtype=np.int64)) for f in folds]
    out = []
    for f in range(k):
        val = folds[f]
        train = np.sort(np.concatenate([folds[g] for g in range(k) if g != f]))
        out.append((train, val))
    return out


@dataclass(frozen=True)
class Eligibility:
    eligible: bool
    reasons: tuple
    counts: dict


def eligibility(y: np.ndarray, part: Partition, seed: int) -> Eligibility:
    """Ten positives and ten negatives in development, in each calibration
    fold (train and validation) and in the audit (Section 2.3)."""
    y = np.asarray(y)
    reasons = []
    counts = {}

    def check(label, idx):
        pos = int(y[idx].sum())
        neg = int(idx.size - pos)
        counts[label] = {"pos": pos, "neg": neg}
        if pos < MIN_PER_CLASS or neg < MIN_PER_CLASS:
            reasons.append("%s has %d positives and %d negatives" % (label, pos, neg))

    check("development", part.development)
    check("audit", part.audit)
    for f, (tr, va) in enumerate(calibration_folds(y[part.development], seed)):
        check("fold%d_train" % f, part.development[tr])
        check("fold%d_validation" % f, part.development[va])
    pos_test = int(y[part.test].sum())
    counts["test"] = {"pos": pos_test, "neg": int(part.test.size - pos_test),
                      "low_information": pos_test < LOW_INFO_TEST_POSITIVES}
    return Eligibility(not reasons, tuple(reasons), counts)
