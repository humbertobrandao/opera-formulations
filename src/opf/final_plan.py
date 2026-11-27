"""Final evaluation (specification 010, Section 11, with the revision of 27/11/2026).

Screening of the twelve evaluation datasets on the dense grid, and the plan of
the main block: on every open query, the D-sub in its working configuration
(D-sub-R), the reference P3, P3+ and M-max (one seed each), E0-G (m <= 32) and
the selector PORT; the three development controls of the frontier pilot run
first; a 5% repetition sample, drawn with a recorded seed, runs again in a
random position of the order.
"""

from __future__ import annotations

import numpy as np

from . import pilot

EVALUATION = ("australian", "polish", "bank", "adult", "spambase", "magic",
              "aps", "shoppers", "phishing", "churn", "htru2", "nomao")
MAIN = ("D-sub-R", "P3", "P3+", "M-max", "E0-G", "PORT")
E0G_MAX_M = 32
REPETITION_SHARE = 0.05


def cells(datasets=EVALUATION):
    for c in pilot.cells(datasets, ms=pilot.GRID_MS):
        c["erro_caro"] = pilot.expensive(c["base"])
        c["papel_base"] = "avaliacao"
        yield c


def main_jobs(queries: list[dict], controls: list[dict], truth: dict, budget: float, seed: int):
    from . import campaign
    first = [campaign.job(mth, q["query_id"], 0, budget,
                          extra={"verdade_esperada": truth[q["query_id"]],
                                 "deve_decidir": mth != "D-sub-R" or truth[q["query_id"]] == "NO-GO"})
             for q in controls for mth in ("E0-G", "D-sub-R", "PORT")]
    measured = []
    for q in queries:
        if q["classe_inicial"] != "aberta":
            continue
        for mth in MAIN:
            if mth == "E0-G" and int(q["m"]) > E0G_MAX_M:
                continue
            measured.append(campaign.job(mth, q["query_id"], 0, budget, extra={"bloco": "principal"}))
    rng = np.random.default_rng(seed)
    k = int(round(REPETITION_SHARE * len(measured)))
    rep = [dict(measured[int(i)], bloco="repeticao") for i in sorted(rng.choice(len(measured), size=k, replace=False))]
    return first, measured + rep
