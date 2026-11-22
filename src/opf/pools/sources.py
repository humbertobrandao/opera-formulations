"""The fourteen datasets: the eight of opera-audit-ml (development German and
Taiwan; evaluation Australian, Polish, Bank Marketing, Adult, Spambase, MAGIC)
and the six evaluation datasets of decision PO-D36, each with its source, the
positive (action) class and the expensive error declared before any run.

Raw files live in data/raw/<dataset>/ (never committed); data/manifest.json
holds their sizes and SHA-256 and every later download is checked against it.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import zipfile
from dataclasses import dataclass
from typing import Literal

import numpy as np

from . import oaml_download, oaml_parse
from .oaml_parse import Table, _build
from .oaml_registry import BINARY as OAML_BINARY

UCI = "https://archive.ics.uci.edu/static/public/"
DEVELOPMENT = ("german", "taiwan")
EVALUATION_OAML = ("australian", "polish", "bank", "adult", "spambase", "magic")
EVALUATION_NEW = ("aps", "shoppers", "phishing", "churn", "htru2", "nomao")
ALL = DEVELOPMENT + EVALUATION_OAML + EVALUATION_NEW


@dataclass(frozen=True)
class NewSource:
    name: str
    origin: str                  # "UCI <id>" or "OpenML <id>"
    url: str
    members: tuple               # files read (inside the zip, or the downloaded file itself)
    positive: str
    expensive: Literal["FN", "FP"]
    notes: str = ""
    md5: str | None = None       # published checksum of a direct download (OpenML)


NEW: dict[str, NewSource] = {
    "aps": NewSource(
        "aps", "UCI 421", UCI + "421/aps+failure+at+scania+trucks.zip",
        ("aps_failure_training_set.csv", "aps_failure_test_set.csv"),
        positive="APS component failure (class pos); action: send the truck to repair", expensive="FN",
        notes="Union of the public training and test files; the source publishes the costs 500 (missed "
              "failure) and 10 (needless check). 'na' is a missing value."),
    "shoppers": NewSource(
        "shoppers", "UCI 468", UCI + "468/online+shoppers+purchasing+intention+dataset.zip",
        ("online_shoppers_intention.csv",),
        positive="the session ends in a purchase (Revenue = TRUE); action: make the offer", expensive="FN",
        notes="Month, OperatingSystems, Browser, Region, TrafficType, VisitorType and Weekend are categorical."),
    "phishing": NewSource(
        "phishing", "UCI 327", UCI + "327/phishing+websites.zip", ("Training Dataset.arff",),
        positive="phishing website; action: block", expensive="FN",
        notes="Attributes coded -1, 0, 1 are kept as ordinal numbers."),
    "churn": NewSource(
        "churn", "OpenML 40701", "https://openml.org/data/v1/download/4965302/churn.arff", ("churn.arff",),
        positive="the customer leaves (class 1); action: retention offer", expensive="FN",
        md5="607c0c779ce118bcd68b7668b01582c2", notes="Attribute types as declared in the ARFF file."),
    "htru2": NewSource(
        "htru2", "UCI 372", UCI + "372/htru2.zip", ("HTRU_2.csv",),
        positive="pulsar (class 1); action: follow-up observation", expensive="FN",
        notes="Rows end in a bare carriage return."),
    "nomao": NewSource(
        "nomao", "OpenML 1486", "https://openml.org/data/v1/download/1592278/nomao.arff", ("nomao.arff",),
        positive="the two records are the same place; action: merge them", expensive="FP",
        md5="8fc1ac73fbe5236892e166f9f24d7221", notes="Attribute types as declared in the ARFF file."),
}

# Class codes of the positive class (inspection of 22/11/2026, execution memory):
#   Phishing Websites: Result -1 = phishing (4,898 rows), 1 = legitimate (6,157);
#     the attributes follow the same coding (-1 phishing, 0 suspicious, 1
#     legitimate), checked by pools-data through the association with
#     having_IP_Address and SSLfinal_State.
#   Nomao (OpenML 1486): Class 2 (24,621 rows) is the original UCI label +1, "the
#     two spots refer to the same place"; Class 1 (9,844) is -1.
PHISHING_POSITIVE = "-1"
NOMAO_POSITIVE = "2"


def expensive_side(name: str) -> str:
    return OAML_BINARY[name].expensive if name in OAML_BINARY else NEW[name].expensive


def raw_files(root: str, name: str) -> list[str]:
    if name in OAML_BINARY:
        return oaml_download.binary_files(root, OAML_BINARY[name])
    return [os.path.join(root, "data", "raw", name, m) for m in NEW[name].members]


def download(root: str, names=ALL, force: bool = False) -> list[dict]:
    """Fetch what is missing and return one record (file, url, bytes, sha256) per raw file."""
    records = []
    for name in names:
        if name in OAML_BINARY:
            records += oaml_download.download(root, [name], force)
            continue
        src = NEW[name]
        out = os.path.join(root, "data", "raw", name)
        os.makedirs(out, exist_ok=True)
        files = raw_files(root, name)
        if force or not all(os.path.exists(f) for f in files):
            blob = oaml_download._fetch(src.url)
            if src.url.endswith(".zip"):
                oaml_download._extract_members(blob, src.members, out)
            else:
                if src.md5 and hashlib.md5(blob).hexdigest() != src.md5:
                    raise RuntimeError(f"{name}: md5 differs from the one published by the source")
                with open(files[0], "wb") as fh:
                    fh.write(blob)
        for f in files:
            records.append({"dataset": name, "file": os.path.relpath(f, root), "url": src.url,
                            "bytes": os.path.getsize(f), "sha256": oaml_download.sha256_file(f)})
    return records


def check_manifest(root: str, records: list[dict]) -> list[str]:
    """Compare downloaded files with data/manifest.json; returns the problems."""
    with open(os.path.join(root, "data", "manifest.json"), encoding="utf-8") as fh:
        frozen = {(r["dataset"], r["file"]): r for r in json.load(fh)["datasets"]}
    problems = []
    for r in records:
        f = frozen.get((r["dataset"], r["file"]))
        if f is None:
            problems.append(f"not in the manifest: {r['file']}")
        elif (f["sha256"], f["bytes"]) != (r["sha256"], r["bytes"]):
            problems.append(f"differs from the manifest: {r['file']}")
    return problems


# ---------------------------------------------------------------- parsers of the new datasets

def _arff(path: str):
    import arff  # liac-arff
    with open(path, encoding="utf-8", errors="replace") as fh:
        return arff.load(fh)


def _parse_arff(name: str, path: str, target: str, positive_code: str, positive: str, ordinal_nominal=False):
    d = _arff(path)
    attrs = [a[0] for a in d["attributes"]]
    ti = attrs.index(target)
    names = [a for k, a in enumerate(attrs) if k != ti]
    kinds = [d["attributes"][k][1] for k in range(len(attrs)) if k != ti]
    rows = [["" if v is None else str(v) for k, v in enumerate(r) if k != ti] for r in d["data"]]
    y = np.array([1 if str(r[ti]) == positive_code else 0 for r in d["data"]])
    if ordinal_nominal:
        num, cat = list(range(len(names))), []
    else:
        num = [k for k, t in enumerate(kinds) if not isinstance(t, list)]
        cat = [k for k, t in enumerate(kinds) if isinstance(t, list)]
    return _build(name, rows, num, cat, y, names, {""}, positive)


def parse_aps(paths: list[str]) -> Table:
    rows, header = [], None
    for p in paths:
        lines = open(p, encoding="utf-8").read().splitlines()
        h = next(i for i, l in enumerate(lines) if l.startswith("class,"))
        header = lines[h].split(",")
        rows += [l.split(",") for l in lines[h + 1:] if l.strip()]
    y = np.array([1 if r[0] == "pos" else 0 for r in rows])
    names = header[1:]
    return _build("aps", [r[1:] for r in rows], list(range(len(names))), [], y, names, {"na"}, NEW["aps"].positive,
                  {"files": [os.path.basename(p) for p in paths]})


def parse_shoppers(path: str) -> Table:
    with open(path, encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = [r for r in reader if r]
    yi = header.index("Revenue")
    names = [h for k, h in enumerate(header) if k != yi]
    body = [[v for k, v in enumerate(r) if k != yi] for r in rows]
    categorical = {"Month", "OperatingSystems", "Browser", "Region", "TrafficType", "VisitorType", "Weekend"}
    cat = [k for k, nm in enumerate(names) if nm in categorical]
    num = [k for k in range(len(names)) if k not in cat]
    y = np.array([1 if r[yi] == "TRUE" else 0 for r in rows])
    return _build("shoppers", body, num, cat, y, names, set(), NEW["shoppers"].positive)


def parse_htru2(path: str) -> Table:
    raw = open(path, encoding="utf-8", newline="").read()
    rows = [r.split(",") for r in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n") if r.strip()]
    names = ["mean_ip", "sd_ip", "kurtosis_ip", "skewness_ip", "mean_dmsnr", "sd_dmsnr", "kurtosis_dmsnr",
             "skewness_dmsnr"]
    y = np.array([1 if r[8] == "1" else 0 for r in rows])
    return _build("htru2", [r[:8] for r in rows], list(range(8)), [], y, names, set(), NEW["htru2"].positive)


def phishing_check(path: str) -> dict:
    """Share of the positive class among rows whose IP-address and SSL attributes
    say 'phishing' (-1) and 'legitimate' (1): the positive class must be far more
    frequent in the first group."""
    d = _arff(path)
    attrs = [a[0] for a in d["attributes"]]
    ti = attrs.index("Result")
    out = {}
    for a in ("having_IP_Address", "SSLfinal_State"):
        k = attrs.index(a)
        for v in ("-1", "1"):
            rows = [r for r in d["data"] if str(r[k]) == v]
            out[f"{a}={v}"] = round(sum(str(r[ti]) == PHISHING_POSITIVE for r in rows) / max(1, len(rows)), 3)
    return out


def parse_phishing(path: str) -> Table:
    return _parse_arff("phishing", path, "Result", PHISHING_POSITIVE, NEW["phishing"].positive, ordinal_nominal=True)


def parse_churn(path: str) -> Table:
    return _parse_arff("churn", path, "class", "1", NEW["churn"].positive)


def parse_nomao(path: str) -> Table:
    return _parse_arff("nomao", path, "Class", NOMAO_POSITIVE, NEW["nomao"].positive)


PARSERS = {
    "aps": parse_aps, "shoppers": lambda f: parse_shoppers(f[0]), "phishing": lambda f: parse_phishing(f[0]),
    "churn": lambda f: parse_churn(f[0]), "htru2": lambda f: parse_htru2(f[0]), "nomao": lambda f: parse_nomao(f[0]),
}


def _fix_empty_categorical(t: Table) -> Table:
    """opera-audit-ml builds X_cat with zero rows when a dataset has no
    categorical column, and its design matrix then fails to stack; give it n
    rows and zero columns. Nothing else changes (German and Taiwan have
    categorical columns, so the archived registers are unaffected)."""
    if t.X_cat.shape[0] != t.n:
        t.X_cat = np.zeros((t.n, 0), dtype=np.int64)
    if t.X_num.shape[0] != t.n:
        t.X_num = np.zeros((t.n, 0), dtype=np.float64)
    return t


def load(root: str, name: str) -> Table:
    if name in OAML_BINARY:
        return _fix_empty_categorical(oaml_parse.load_binary(root, name))
    files = raw_files(root, name)
    missing = [f for f in files if not os.path.exists(f)]
    if missing:
        raise FileNotFoundError("raw files missing, run pools-data: " + ", ".join(missing))
    return _fix_empty_categorical(PARSERS[name](files))
