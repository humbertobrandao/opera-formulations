"""Registry of the datasets of the panel (plan 010 Section 2, decisions D1/D2).

Every entry names the official source, the file that is actually used, the
positive class (the action class) and the economic declaration of Section 5.1.
Hashes of the downloaded files are not written here: they are recorded in
data/manifest.json by `python -m opera_audit_ml data freeze` after the first
download, and every later download is checked against them.

The multi-label files are the public Mulan ARFF/XML pairs used in the OPERA I
panel, taken from that repository at a fixed tag so that the bytes are the
same ones audited there.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

UCI = "https://archive.ics.uci.edu/static/public/"
OPERA1 = "https://raw.githubusercontent.com/humbertobrandao/opera-audit/v1.0-cnor/experiments/mlc/"


@dataclass(frozen=True)
class BinarySource:
    name: str
    uci_id: int
    url: str
    members: tuple          # files inside the zip that are read (after nested extraction)
    positive: str           # meaning of the positive class
    expensive: Literal["FN", "FP"]
    notes: str = ""
    dropped: tuple = ()     # attributes removed, with the reason in notes


@dataclass(frozen=True)
class MultilabelSource:
    name: str
    arff: tuple             # one or more ARFF files (train/test unions are concatenated)
    xml: str
    url_base: str = OPERA1
    notes: str = ""


BINARY: dict[str, BinarySource] = {
    "german": BinarySource(
        "german", 144, UCI + "144/statlog+german+credit+data.zip", ("german.data",),
        positive="bad payer (class 2); action: refuse the loan", expensive="FN",
        notes="Cost ratio 5 corresponds to the matrix documented at UCI."),
    "australian": BinarySource(
        "australian", 143, UCI + "143/statlog+australian+credit+approval.zip", ("australian.dat",),
        positive="class 1 as coded in the source; anonymized target, no default semantics inferred", expensive="FN"),
    "taiwan": BinarySource(
        "taiwan", 350, UCI + "350/default+of+credit+card+clients.zip", ("default of credit card clients.xls",),
        positive="default next month = 1; action: refuse", expensive="FN",
        notes="No temporal validation is promised.", dropped=("ID",)),
    "polish": BinarySource(
        "polish", 365, UCI + "365/polish+companies+bankruptcy+data.zip", ("data.zip", "1year.arff"),
        positive="bankruptcy (class 1); action: alert", expensive="FN",
        notes="First-year file, fixed before training."),
    "bank": BinarySource(
        "bank", 222, UCI + "222/bank+marketing.zip", ("bank.zip", "bank-full.csv"),
        positive="accepts the offer (y = yes); action: call", expensive="FN",
        notes="duration is not available before the call ends.", dropped=("duration",)),
    "adult": BinarySource(
        "adult", 2, UCI + "2/adult.zip", ("adult.data", "adult.test"),
        positive="income > 50K; action: make the offer", expensive="FN",
        notes="Union of the public files; label cleaning (trailing dot in adult.test) before partitioning."),
    "spambase": BinarySource(
        "spambase", 94, UCI + "94/spambase.zip", ("spambase.data",),
        positive="spam (class 1); action: block", expensive="FP",
        notes="Hypothetical costs; a false positive is the expensive error."),
    "magic": BinarySource(
        "magic", 159, UCI + "159/magic+gamma+telescope.zip", ("magic04.data",),
        positive="gamma signal (class g); action: accept", expensive="FP",
        notes="Hypothetical costs; a false positive is the expensive error."),
}

MULTILABEL: dict[str, MultilabelSource] = {
    "emotions": MultilabelSource("emotions", ("raw/emotions/emotions.arff",), "raw/emotions/emotions.xml"),
    "scene": MultilabelSource("scene", ("raw/scene/scene.arff",), "raw/scene/scene.xml"),
    "yeast": MultilabelSource("yeast", ("raw/yeast/yeast.arff",), "raw/yeast/yeast.xml"),
    # birds left the panel on 2026-11-11 (stage 0: 3.0 eligible labels on average, below the
    # five of plan 010 Section 2.2); bibtex entered in its place, for coverage only.
    "bibtex": MultilabelSource("bibtex", ("raw/bibtex/bibtex.arff",), "raw/bibtex/bibtex.xml"),
    "medical": MultilabelSource("medical", ("data/medical.arff",), "data/medical.xml"),
    "enron": MultilabelSource("enron", ("raw/enron/enron.arff",), "raw/enron/enron.xml"),
}

PILOT = ("german", "taiwan")      # Section 11.2, seed 0 only
SEEDS_BINARY = tuple(range(1, 11))
SEEDS_MULTILABEL = tuple(range(1, 6))
SEED_PILOT = 0
