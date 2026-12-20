"""Training, calibration and prediction of the pool for one cell (dataset, seed).

Plan 010 Section 3.3: all preprocessing is part of the pipeline and is
refitted inside each fold; Platt calibration uses three folds of the
development part (CalibratedClassifierCV, method sigmoid, cv = 3,
ensemble = False), so the calibrator sees out-of-fold predictions and the
final estimator is fitted on the whole development part. The same frozen
function then produces the probabilities of the audit and of the test.

The output of a cell is a register: probability matrices (n_audit, m) and
(n_test, m), the labels, the ids of the models that succeeded, timings and
failures. Models that fail are recorded with the reason and never replaced
by performance (Section 2.3); B/P/R later use the common intersection.
"""

from __future__ import annotations

import time
import traceback
import warnings
from dataclasses import dataclass, field

import numpy as np

from .oaml_parse import Table
from .oaml_partition import Partition, calibration_folds
from .oaml_configs import SCALED_FAMILIES, pool_configs


@dataclass
class Register:
    dataset: str
    seed: int
    model_ids: list
    prob_audit: np.ndarray        # (n_audit, m_effective)
    prob_test: np.ndarray         # (n_test, m_effective)
    y_audit: np.ndarray
    y_test: np.ndarray
    audit_index: np.ndarray       # row indices in the original table
    test_index: np.ndarray
    seconds: dict = field(default_factory=dict)
    failures: dict = field(default_factory=dict)
    random_states: list = field(default_factory=list)


def random_states(seed: int, m: int = 20) -> list[int]:
    """One state per configuration, derived from the cell seed."""
    ss = np.random.SeedSequence(seed)
    return [int(s) for s in ss.generate_state(m)]


def make_pipeline(table: Table, family: str, estimator):
    # scikit-learn is imported here, not at module level: the solver image
    # (CPLEX, Python 3.10) audits registers but never trains and does not ship it.
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    """Imputation with indicators, one-hot that ignores unknown categories,
    and scaling only for LR, SVM, MLP and KNN."""
    num_steps = [("impute", SimpleImputer(strategy="median", add_indicator=True))]
    if family in SCALED_FAMILIES:
        num_steps.append(("scale", StandardScaler()))
    transformers = []
    if table.X_num.shape[1]:
        transformers.append(("num", Pipeline(num_steps), list(range(table.X_num.shape[1]))))
    if table.X_cat.shape[1]:
        offset = table.X_num.shape[1]
        transformers.append(("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                             list(range(offset, offset + table.X_cat.shape[1]))))
    pre = ColumnTransformer(transformers, remainder="drop")
    return Pipeline([("pre", pre), ("model", estimator)])


def design_matrix(table: Table) -> np.ndarray:
    """Numeric block followed by categorical codes; the pipeline splits them by position."""
    return np.hstack([table.X_num, table.X_cat.astype(np.float64)])


def fit_calibrated(pipe, X_dev: np.ndarray, y_dev: np.ndarray, folds):
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.model_selection import PredefinedSplit
    """Platt calibration on predefined development folds; final estimator on all of development."""
    fold_id = np.empty(y_dev.shape[0], dtype=np.int64)
    for f, (_, val) in enumerate(folds):
        fold_id[val] = f
    cal = CalibratedClassifierCV(pipe, method="sigmoid", cv=PredefinedSplit(fold_id), ensemble=False)
    cal.fit(X_dev, y_dev)
    return cal


def train_cell(table: Table, part: Partition, seed: int, config_ids: list[str] | None = None,
               verbose: bool = False) -> Register:
    X = design_matrix(table)
    y = table.y
    states = random_states(seed)
    folds = calibration_folds(y[part.development], seed)
    ids, probs_a, probs_t, seconds, failures = [], [], [], {}, {}
    for cid, family, est in pool_configs(states):
        if config_ids is not None and cid not in config_ids:
            continue
        t0 = time.perf_counter()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                pipe = make_pipeline(table, family, est)
                cal = fit_calibrated(pipe, X[part.development], y[part.development], folds)
                pa = cal.predict_proba(X[part.audit])[:, 1]
                pt = cal.predict_proba(X[part.test])[:, 1]
        except Exception as exc:  # recorded, never silently replaced (Section 2.3)
            failures[cid] = {"error": repr(exc), "trace": traceback.format_exc(limit=3), "seconds": time.perf_counter() - t0}
            if verbose:
                print("  %s failed: %r" % (cid, exc))
            continue
        seconds[cid] = time.perf_counter() - t0
        ids.append(cid)
        probs_a.append(pa)
        probs_t.append(pt)
        if verbose:
            print("  %s ok in %.1f s" % (cid, seconds[cid]))
    prob_audit = np.stack(probs_a, axis=1) if probs_a else np.zeros((part.audit.size, 0))
    prob_test = np.stack(probs_t, axis=1) if probs_t else np.zeros((part.test.size, 0))
    return Register(table.name, seed, ids, prob_audit, prob_test, y[part.audit], y[part.test],
                    part.audit, part.test, seconds, failures, states)


def save_register(reg: Register, path: str) -> None:
    np.savez_compressed(path, model_ids=np.array(reg.model_ids), prob_audit=reg.prob_audit, prob_test=reg.prob_test,
                        y_audit=reg.y_audit, y_test=reg.y_test, audit_index=reg.audit_index, test_index=reg.test_index,
                        seed=reg.seed, dataset=reg.dataset, random_states=np.array(reg.random_states),
                        seconds=np.array([[k, v] for k, v in reg.seconds.items()], dtype=object),
                        failures=np.array([[k, v["error"]] for k, v in reg.failures.items()], dtype=object))


def load_register(path: str) -> Register:
    z = np.load(path, allow_pickle=True)
    seconds = {str(k): float(v) for k, v in z["seconds"]} if z["seconds"].size else {}
    failures = {str(k): {"error": str(v)} for k, v in z["failures"]} if z["failures"].size else {}
    return Register(str(z["dataset"]), int(z["seed"]), [str(i) for i in z["model_ids"]], z["prob_audit"], z["prob_test"],
                    z["y_audit"], z["y_test"], z["audit_index"], z["test_index"], seconds, failures,
                    [int(s) for s in z["random_states"]])
