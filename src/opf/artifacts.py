"""Read archived audit registers and matrices, and rebuild them independently.

The archived runs live in a copy of the results directory of the audit
repository, extracted outside its clone (for example with git archive) under
data/raw/. Each run directory holds manifest.json and the artifact parts
artifacts.tar.zst.part000, part001, ...: a tar archive compressed with zstd and
split in parts. Nothing here imports code from that repository.

check_matrices rebuilds B, P and R of every audit run from the calibrated
probabilities of its register, with the rules of opf.instance, and compares
them element by element with the archived matrices.
"""

from __future__ import annotations

import glob
import hashlib
import io
import json
import os
import tarfile
from dataclasses import dataclass, field

import numpy as np
import zstandard

from .instance import Payoffs, aggregate, quantize, score_matrix


class _Concat(io.RawIOBase):
    """Read several files one after the other as one stream."""

    def __init__(self, paths):
        self._paths = list(paths)
        self._fh = None

    def readable(self):
        return True

    def readinto(self, buf):
        while True:
            if self._fh is None:
                if not self._paths:
                    return 0
                self._fh = open(self._paths.pop(0), "rb")
            n = self._fh.readinto(buf)
            if n:
                return n
            self._fh.close()
            self._fh = None

    def close(self):
        if self._fh is not None:
            self._fh.close()
        super().close()


def artifact_parts(run_dir: str) -> list[str]:
    parts = sorted(glob.glob(os.path.join(run_dir, "artifacts.tar.zst.part*")))
    if not parts:
        raise FileNotFoundError(f"no artifact parts in {run_dir}")
    return parts


def read_member(run_dir: str, name: str) -> bytes:
    """Bytes of the first archive member whose base name is `name`."""
    raw = _Concat(artifact_parts(run_dir))
    with zstandard.ZstdDecompressor().stream_reader(raw) as stream:
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            for member in tar:
                if member.isfile() and os.path.basename(member.name) == name:
                    return tar.extractfile(member).read()
    raise FileNotFoundError(f"{name} not found in the artifacts of {run_dir}")


def load_npz(run_dir: str, name: str) -> dict:
    """Arrays of an archived .npz; object arrays are never unpickled."""
    with np.load(io.BytesIO(read_member(run_dir, name)), allow_pickle=False) as z:
        out = {}
        for key in z.files:
            try:
                out[key] = z[key]
            except ValueError:
                continue   # object arrays (timings, failure notes) are not needed
        return out


def load_manifest(run_dir: str) -> dict:
    with open(os.path.join(run_dir, "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)


@dataclass
class Register:
    """Calibrated probabilities of one pool on the audit cases of one record."""

    run_id: str
    dataset: str
    seed: int
    prob: np.ndarray
    y: np.ndarray
    model_ids: tuple
    audit_index: np.ndarray
    sha256: str = ""          # SHA-256 of register.npz as archived (Section 1.1)
    meta: dict = field(default_factory=dict)


def load_register(run_dir: str) -> Register:
    raw = read_member(run_dir, "register.npz")
    with np.load(io.BytesIO(raw), allow_pickle=False) as npz:
        z = {}
        for key in npz.files:
            try:
                z[key] = npz[key]
            except ValueError:
                continue
    return Register(run_id=os.path.basename(os.path.normpath(run_dir)),
                    dataset=str(z["dataset"]) if "dataset" in z else "",
                    seed=int(z["seed"]) if "seed" in z else -1,
                    prob=np.asarray(z["prob_audit"], dtype=np.float64),
                    y=np.asarray(z["y_audit"], dtype=np.int64),
                    model_ids=tuple(str(s) for s in z.get("model_ids", ())),
                    audit_index=np.asarray(z.get("audit_index", ()), dtype=np.int64),
                    sha256=hashlib.sha256(raw).hexdigest())


def _config(manifest: dict) -> dict:
    return manifest.get("config", {}) if isinstance(manifest.get("config"), dict) else {}


def audit_runs(results_root: str, dataset: str | None = None, seed: int | None = None):
    """(run_dir, config) of every audit run, optionally filtered."""
    for manifest_path in sorted(glob.glob(os.path.join(results_root, "*", "manifest.json"))):
        run_dir = os.path.dirname(manifest_path)
        cfg = _config(load_manifest(run_dir))
        if "representation" not in cfg or "register_run_id" not in cfg:
            continue
        if dataset is not None and str(cfg.get("dataset", "")).lower() != dataset.lower():
            continue
        if seed is not None and int(cfg.get("seed", -1)) != seed:
            continue
        yield run_dir, cfg


def find_register(results_root: str, dataset: str, seed: int) -> str:
    """Run directory of the register used by the audit runs of (dataset, seed)."""
    for _, cfg in audit_runs(results_root, dataset, seed):
        run_dir = os.path.join(results_root, str(cfg["register_run_id"]))
        if os.path.isdir(run_dir):
            return run_dir
    raise FileNotFoundError(f"no register found for dataset={dataset} seed={seed} under {results_root}")


@dataclass
class MatrixCheck:
    files: int = 0
    elements: int = 0
    different: int = 0
    by_cell: dict = field(default_factory=dict)   # (D, representation) -> files
    failures: list = field(default_factory=list)


def check_matrices(results_root: str, dataset: str | None = None, seed: int | None = None,
                   progress=None) -> MatrixCheck:
    """Rebuild A_audit and P_audit of every audit run and compare with the archive."""
    report = MatrixCheck()
    registers = {}
    for run_dir, cfg in audit_runs(results_root, dataset, seed):
        reg_id = str(cfg["register_run_id"])
        if reg_id not in registers:
            registers[reg_id] = load_register(os.path.join(results_root, reg_id))
        reg = registers[reg_id]
        rep, D = str(cfg["representation"]).upper(), int(cfg["D"])
        payoffs = Payoffs.from_ratio(int(cfg["rho"]), str(cfg["expensive"]))
        archived = load_npz(run_dir, "matrices.npz")
        rebuilt = {"A_audit": score_matrix(reg.prob, rep, D, payoffs),
                   "P_audit": quantize(reg.prob, D),
                   "y_audit": reg.y}
        diff = 0
        for key, value in rebuilt.items():
            ref = np.asarray(archived[key], dtype=np.int64)
            if ref.shape != value.shape:
                report.failures.append(f"{os.path.basename(run_dir)} {key}: shape {ref.shape} vs {value.shape}")
                diff += ref.size
                continue
            diff += int((ref != value).sum())
            report.elements += int(ref.size)
        report.files += 1
        report.different += diff
        report.by_cell[(D, rep)] = report.by_cell.get((D, rep), 0) + 1
        if diff:
            report.failures.append(f"{os.path.basename(run_dir)} {rep} D={D} rho={cfg['rho']}: {diff} different")
        if progress:
            progress(f"{os.path.basename(run_dir)} {rep} D={D} rho={cfg['rho']} {cfg['expensive']}: "
                     f"{'ok' if diff == 0 else str(diff) + ' different'}")
    return report


@dataclass
class ReferenceCheck:
    runs: int = 0
    different: int = 0
    failures: list = field(default_factory=list)


def check_reference(results_root: str, dataset: str | None = None, seed: int | None = None,
                    progress=None) -> ReferenceCheck:
    """Test 19: V_h0 + U0 equals the kappa_ind archived in summary.json of every audit run.

    V_h0 is the record reference of opf.evaluate.reference_h0, computed on P with
    the D of the run; U0 = -a * n_pos is the utility of flagging nobody in the
    cost scenario of the archived runs.
    """
    from .evaluate import reference_h0
    report = ReferenceCheck()
    registers = {}
    for run_dir, cfg in audit_runs(results_root, dataset, seed):
        name = os.path.basename(run_dir)
        summary_path = os.path.join(run_dir, "summary.json")
        if not os.path.exists(summary_path):
            report.failures.append(f"{name}: summary.json missing")
            continue
        with open(summary_path, encoding="utf-8") as fh:
            archived = int(json.load(fh)["kappa_ind"])
        reg_id = str(cfg["register_run_id"])
        if reg_id not in registers:
            registers[reg_id] = load_register(os.path.join(results_root, reg_id))
        reg = registers[reg_id]
        D = int(cfg["D"])
        payoffs = Payoffs.from_ratio(int(cfg["rho"]), str(cfg["expensive"]))
        v_h0 = reference_h0(aggregate(quantize(reg.prob, D), reg.y, payoffs))
        u0 = -payoffs.a * int(reg.y.sum())
        report.runs += 1
        ok = v_h0 + u0 == archived
        if not ok:
            report.different += 1
            report.failures.append(f"{name} D={D} rho={cfg['rho']} {cfg['expensive']}: "
                                   f"V_h0 + U0 = {v_h0 + u0}, archived kappa_ind = {archived}")
        if progress:
            progress(f"{name} {cfg['representation']} D={D} rho={cfg['rho']} {cfg['expensive']}: "
                     f"V_h0={v_h0} U0={u0} kappa_ind={archived} {'ok' if ok else 'DIFFERENT'}")
    return report
