"""Parsers of the binary datasets into one common in-memory form.

A `Table` keeps numeric columns as float64 with NaN for missing values and
categorical columns as integer codes with -1 for missing, plus the category
labels. Nothing is imputed or encoded here: imputation, indicators, one-hot
encoding and scaling belong to the pool pipeline and are fitted inside each
fold (plan 010 Section 3.3). Only the choices fixed before partitioning live
here: which file, which columns are dropped and which class is positive.
"""

from __future__ import annotations

import csv
import io
import os
from dataclasses import dataclass, field

import numpy as np

from .oaml_registry import BINARY


@dataclass
class Table:
    name: str
    X_num: np.ndarray            # (n, p) float64, NaN = missing
    X_cat: np.ndarray            # (n, q) int64, -1 = missing
    y: np.ndarray                # (n,) int64 in {0, 1}
    num_names: list = field(default_factory=list)
    cat_names: list = field(default_factory=list)
    categories: list = field(default_factory=list)   # per categorical column, list of labels
    positive: str = ""
    notes: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return int(self.y.shape[0])


def _encode_categoricals(columns: list[list[str]], missing: set) -> tuple[np.ndarray, list]:
    codes, cats = [], []
    for col in columns:
        labels = sorted({v for v in col if v not in missing})
        index = {v: k for k, v in enumerate(labels)}
        codes.append(np.array([index.get(v, -1) for v in col], dtype=np.int64))
        cats.append(labels)
    return (np.stack(codes, axis=1) if codes else np.zeros((len(columns[0]) if columns else 0, 0), dtype=np.int64)), cats


def _to_float(col: list[str], missing: set) -> np.ndarray:
    return np.array([np.nan if v in missing else float(v) for v in col], dtype=np.float64)


def _build(name: str, rows: list[list[str]], num_idx: list[int], cat_idx: list[int], y: np.ndarray,
           names: list[str], missing: set, positive: str, notes: dict | None = None) -> Table:
    cols = list(zip(*rows))
    X_num = np.stack([_to_float(list(cols[i]), missing) for i in num_idx], axis=1) if num_idx else np.zeros((len(rows), 0))
    X_cat, cats = _encode_categoricals([list(cols[i]) for i in cat_idx], missing)
    return Table(name, X_num, X_cat, y.astype(np.int64), [names[i] for i in num_idx], [names[i] for i in cat_idx],
                 cats, positive, notes or {})


def _read_delim(path: str, delim: str | None = None, skip_blank: bool = True, strip: bool = True) -> list[list[str]]:
    rows = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if skip_blank and not line.strip():
                continue
            parts = line.split(delim) if delim else line.split()
            rows.append([p.strip() if strip else p for p in parts])
    return rows


# --- individual parsers ----------------------------------------------------

def parse_german(path: str) -> Table:
    rows = _read_delim(path)
    # Attribute types from german.doc: A1,A3,A4,A6,A7,A9,A10,A12,A14,A15,A17,A19,A20 qualitative.
    cat = [0, 2, 3, 5, 6, 8, 9, 11, 13, 14, 16, 18, 19]
    num = [1, 4, 7, 10, 12, 15, 17]
    y = np.array([1 if r[20] == "2" else 0 for r in rows])  # 2 = bad payer
    names = ["A%d" % (i + 1) for i in range(20)]
    return _build("german", [r[:20] for r in rows], num, cat, y, names, set(), BINARY["german"].positive)


def parse_australian(path: str) -> Table:
    rows = _read_delim(path)
    cat = [0, 3, 4, 5, 7, 8, 10, 11]   # A1, A4, A5, A6, A8, A9, A11, A12 are categorical per the source
    num = [1, 2, 6, 9, 12, 13]
    y = np.array([1 if r[14] == "1" else 0 for r in rows])
    names = ["A%d" % (i + 1) for i in range(14)]
    return _build("australian", [r[:14] for r in rows], num, cat, y, names, set(), BINARY["australian"].positive)


def parse_taiwan(path: str) -> Table:
    import xlrd  # .xls workbook from UCI

    book = xlrd.open_workbook(path)
    sh = book.sheet_by_index(0)
    header = [str(v) for v in sh.row_values(1)]       # row 0 holds X1..X23 codes, row 1 the names
    rows = [[str(v) if isinstance(v, str) else ("%g" % v) for v in sh.row_values(r)] for r in range(2, sh.nrows)]
    names = header[1:-1]                                # drop ID and the target
    body = [r[1:-1] for r in rows]
    y = np.array([1 if r[-1] in ("1", "1.0") else 0 for r in rows])
    cat_names = {"SEX", "EDUCATION", "MARRIAGE"}
    cat = [i for i, nm in enumerate(names) if nm in cat_names]
    num = [i for i in range(len(names)) if i not in cat]
    return _build("taiwan", body, num, cat, y, names, set(), BINARY["taiwan"].positive, {"dropped": ["ID"]})


def _read_arff_rows(path: str):
    import arff  # liac-arff

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        d = arff.load(fh)
    return d["attributes"], d["data"]


def parse_polish(path: str) -> Table:
    attrs, data = _read_arff_rows(path)
    names = [a[0] for a in attrs[:-1]]
    rows = [["" if v is None else str(v) for v in r[:-1]] for r in data]
    y = np.array([1 if str(r[-1]) == "1" else 0 for r in data])
    return _build("polish", rows, list(range(len(names))), [], y, names, {""}, BINARY["polish"].positive)


def parse_bank(path: str) -> Table:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh, delimiter=";")
        header = [h.strip().strip('"') for h in next(reader)]
        rows = [[v.strip().strip('"') for v in r] for r in reader if r]
    yi = header.index("y")
    drop = {"duration", "y"}
    keep = [i for i, h in enumerate(header) if h not in drop]
    names = [header[i] for i in keep]
    numeric = {"age", "balance", "day", "campaign", "pdays", "previous"}
    num = [k for k, nm in enumerate(names) if nm in numeric]
    cat = [k for k in range(len(names)) if k not in num]
    y = np.array([1 if r[yi] == "yes" else 0 for r in rows])
    return _build("bank", [[r[i] for i in keep] for r in rows], num, cat, y, names, set(), BINARY["bank"].positive,
                  {"dropped": ["duration"]})


def parse_adult(paths: list[str]) -> Table:
    rows = []
    for p in paths:
        for r in _read_delim(p, delim=","):
            if len(r) != 15 or r[0].startswith("|"):
                continue  # adult.test starts with a comment line
            rows.append(r)
    names = ["age", "workclass", "fnlwgt", "education", "education-num", "marital-status", "occupation",
             "relationship", "race", "sex", "capital-gain", "capital-loss", "hours-per-week", "native-country"]
    num = [0, 2, 4, 10, 11, 12]
    cat = [1, 3, 5, 6, 7, 8, 9, 13]
    y = np.array([1 if r[14].rstrip(".") == ">50K" else 0 for r in rows])  # adult.test labels end with a dot
    return _build("adult", [r[:14] for r in rows], num, cat, y, names, {"?"}, BINARY["adult"].positive,
                  {"files": [os.path.basename(p) for p in paths]})


def parse_spambase(path: str) -> Table:
    rows = _read_delim(path, delim=",")
    names = ["f%d" % (i + 1) for i in range(57)]
    y = np.array([1 if r[57] == "1" else 0 for r in rows])
    return _build("spambase", [r[:57] for r in rows], list(range(57)), [], y, names, set(), BINARY["spambase"].positive)


def parse_magic(path: str) -> Table:
    rows = _read_delim(path, delim=",")
    names = ["fLength", "fWidth", "fSize", "fConc", "fConc1", "fAsym", "fM3Long", "fM3Trans", "fAlpha", "fDist"]
    y = np.array([1 if r[10] == "g" else 0 for r in rows])
    return _build("magic", [r[:10] for r in rows], list(range(10)), [], y, names, set(), BINARY["magic"].positive)


PARSERS = {
    "german": lambda files: parse_german(files[0]),
    "australian": lambda files: parse_australian(files[0]),
    "taiwan": lambda files: parse_taiwan(files[0]),
    "polish": lambda files: parse_polish(files[0]),
    "bank": lambda files: parse_bank(files[0]),
    "adult": lambda files: parse_adult(files),
    "spambase": lambda files: parse_spambase(files[0]),
    "magic": lambda files: parse_magic(files[0]),
}


def load_binary(root: str, name: str) -> Table:
    from .oaml_download import binary_files

    files = binary_files(root, BINARY[name])
    missing = [f for f in files if not os.path.exists(f)]
    if missing:
        raise FileNotFoundError("raw files missing, run `data download`: " + ", ".join(missing))
    return PARSERS[name](files)
