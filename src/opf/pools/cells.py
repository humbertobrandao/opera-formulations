"""One cell of the pools: (dataset, seed, kind).

  kind 'arvores'      the 100 bootstrap trees of trees.py (nested 20/50/100)
  kind 'heterogeneo'  the 20 models of opera-audit-ml (oaml_train.train_cell, unchanged)

The partition is oaml_partition.stratified_binary(y, seed) and the calibration
folds use seed + 1_000_003, as in opera-audit-ml; for German and Taiwan with
seed 0 they coincide with the archived registers (gate.py checks it). Training
runs with one thread per model.

Output in <out>/<kind>/<dataset>/seed<s>/:
  register.npz   the fields of opera-audit-ml's register (prob_audit, prob_test,
                 y_audit, y_test, audit_index, test_index, model_ids, ...)
  bootstrap.npz  trees only: the bootstrap indices of each tree's final fit
  cell.json      eligibility, sizes, timings, failures and the SHA-256 of the files
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import traceback
import warnings

import numpy as np

from . import oaml_partition, oaml_train, sources, trees


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def train_trees(table, part, seed: int, n: int = trees.N_TREES, verbose: bool = False):
    X = oaml_train.design_matrix(table)
    y = table.y
    folds = oaml_partition.calibration_folds(y[part.development], seed)
    ids, pa_all, pt_all, seconds, failures, boot = [], [], [], {}, {}, []
    for cid, family, est in trees.tree_configs(seed, n):
        t0 = time.perf_counter()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                pipe = oaml_train.make_pipeline(table, family, est)
                cal = oaml_train.fit_calibrated(pipe, X[part.development], y[part.development], folds)
                pa = cal.predict_proba(X[part.audit])[:, 1]
                pt = cal.predict_proba(X[part.test])[:, 1]
                final = cal.calibrated_classifiers_[0].estimator.named_steps["model"]
                boot.append(np.asarray(final.bootstrap_indices_, dtype=np.uint32))
        except Exception as exc:  # recorded, never replaced
            failures[cid] = {"error": repr(exc), "trace": traceback.format_exc(limit=3),
                             "seconds": time.perf_counter() - t0}
            continue
        seconds[cid] = time.perf_counter() - t0
        ids.append(cid)
        pa_all.append(pa)
        pt_all.append(pt)
        if verbose:
            print("  %s ok in %.1f s" % (cid, seconds[cid]), flush=True)
    reg = oaml_train.Register(table.name, seed, ids,
                              np.stack(pa_all, axis=1) if pa_all else np.zeros((part.audit.size, 0)),
                              np.stack(pt_all, axis=1) if pt_all else np.zeros((part.test.size, 0)),
                              y[part.audit], y[part.test], part.audit, part.test, seconds, failures,
                              trees.tree_seeds(seed, n))
    return reg, boot


def run_cell(root: str, dataset: str, seed: int, kind: str, out: str, verbose: bool = False) -> dict:
    if kind not in ("arvores", "heterogeneo"):
        raise ValueError(f"unknown pool kind {kind}")
    t0 = time.perf_counter()
    table = sources.load(root, dataset)
    part = oaml_partition.stratified_binary(table.y, seed)
    elig = oaml_partition.eligibility(table.y, part, seed)
    d = os.path.join(out, kind, dataset, f"seed{seed}")
    os.makedirs(d, exist_ok=True)
    info = {"base": dataset, "semente_celula": seed, "tipo": kind, "n": table.n, "positivos": int(table.y.sum()),
            "colunas_numericas": int(table.X_num.shape[1]), "colunas_categoricas": int(table.X_cat.shape[1]),
            "erro_caro": sources.expensive_side(dataset), "elegivel": elig.eligible,
            "motivos_inelegivel": list(elig.reasons), "contagens": elig.counts}
    if not elig.eligible:
        info["t_total_s"] = time.perf_counter() - t0
        _write_json(os.path.join(d, "cell.json"), info)
        return info
    if kind == "arvores":
        reg, boot = train_trees(table, part, seed, verbose=verbose)
        bpath = os.path.join(d, "bootstrap.npz")
        np.savez_compressed(bpath + ".tmp.npz", model_ids=np.array(reg.model_ids),
                            indices=np.stack(boot) if boot else np.zeros((0, 0), dtype=np.uint32))
        os.replace(bpath + ".tmp.npz", bpath)
        info["sha256_bootstrap"] = _sha(bpath)
        info["arvores_aninhadas"] = list(trees.NESTED)
    else:
        reg = oaml_train.train_cell(table, part, seed, verbose=verbose)
    rpath = os.path.join(d, "register.npz")
    oaml_train.save_register(reg, rpath + ".tmp.npz")
    os.replace(rpath + ".tmp.npz", rpath)
    info.update({"modelos": len(reg.model_ids), "falhas": {k: v["error"] for k, v in reg.failures.items()},
                 "segundos_por_modelo": reg.seconds, "sha256_registro": _sha(rpath),
                 "n_auditoria": int(part.audit.size), "t_total_s": time.perf_counter() - t0})
    _write_json(os.path.join(d, "cell.json"), info)
    return info


def _write_json(path: str, obj: dict) -> None:
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=str)
    os.replace(path + ".tmp", path)
