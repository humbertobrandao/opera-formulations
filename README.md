# opera-formulations

Certified utility target decisions for classifier subset selection. A pool of
classifiers, a record of audit cases and a utility target K define a query:
does some subset of the classifiers, combined by a common score threshold,
reach a utility above K? Every answer is GO (with a rule checked in integer
arithmetic), NO-GO (with a certificate that an independent verifier accepts,
or reported by a solver) or INCONCLUSIVE.

The guiding question is: *how fast can we prove that no subset of classifiers
beats a given utility target?*

The repository is private until submission. On submission it becomes public
under the MIT license, with a permanent identifier, together with the integer
instances, the query and run registries, the certificates and the verifier, so
that any reader can check every NO-GO of the article without a commercial
solver.

## Status

Delivery 1 of the experiment specification: score matrices B, P and R built
from archived audit registers, weighted profiles, the canonical integer
instance and its hash, the exact evaluator, the enumeration, the record
reference and the utility target. Later deliveries add the classifier pools,
the primal search, the bounds and the query screening, the branch-and-bound
with certificates and the verifier, the comparators, and the pilot.

## Reproduction

`REPRODUCING.md` explains how to download the data of the article from the
release (pools, campaign records, certificates), check every certificate with
the independent verifier and recompute the reports.

## Layout

```
docker/Dockerfile          images: highs (record) and gurobi (comparators)
tools/run.sh               single entry point; every command runs inside an image
tools/campaign.py          campaign supervisor on the host: long-lived workers pinned to cores
tools/status.sh            is anything still running, campaign progress, last log lines
tools/repro_pack.py        pack the data of the article into release parts (MANIFEST.json, SHA-256)
tools/repro_fetch.py       download, check and reassemble those parts
tools/repo_check.py        compliance checker (run before and after each campaign)
tools/repo_check_selftest.py
NAMES.md                   campaign labels (field metodo) and the method names used in the paper
src/opf/                   package (python -m opf ...)
tests/                     test suite, run by every image build
data/raw/                  raw inputs, never committed
results/                   query and run registries, certificates, logs
```

## Build the images

On the execution machine, from the repository root:

```
docker build -f docker/Dockerfile --target highs  -t opera-formulations:highs .
docker build -f docker/Dockerfile --target gurobi -t opera-formulations:gurobi .
```

Every build runs the tests. The highs image needs no license. The gurobi image
reads the WLS license from `~/.gurobi/gurobi.lic` on the host, mounted
read-only by `tools/run.sh` (override with `GUROBI_LICENSE=/path/to/gurobi.lic`).
Licenses never enter an image, the repository or a log.

## Run

Everything runs through `tools/run.sh`, detached from the terminal, with the
log in `results/logs/`:

```
mkdir -p results/logs
nohup tools/run.sh env > results/logs/env-highs.log 2>&1 &
nohup tools/run.sh smoke --size both > results/logs/smoke-highs.log 2>&1 &
IMAGE=opera-formulations:gurobi nohup tools/run.sh smoke --size both > results/logs/smoke-gurobi.log 2>&1 &
tail -f results/logs/smoke-highs.log
```

Campaigns (many timed runs) are planned inside the image and run by the
supervisor, which keeps one long-lived worker container per core:

```
tools/run.sh campaign-plan --out results/campaigns/NAME --queries FILE --root DIR --order-seed N
nohup python3 tools/campaign.py launch NAME --timed 6 --untimed 0 > results/logs/NAME.log 2>&1 &
tools/status.sh
```

A stopped or interrupted campaign resumes with the same launch command; runs
with a record are never repeated.

The large smoke instance has 2,500 variables, more than the size-limited
Gurobi license accepts, so a PASS there also shows that the full license is
active.

## Execution rules

- One thread per run in every solver and in every compiled routine.
- Timed runs: at most six at a time, each pinned to the two logical CPUs of one
  physical performance core (`PINNED_CORES=0,1`, pairs from `lscpu -e`), never
  on efficiency cores, with the same memory cap for every method
  (`MEMORY_LIMIT`, 8 GB by default). At most two Gurobi sessions per license;
  each Gurobi worker opens its session once and reuses it. Efficiency cores
  take only untimed work, and only while the noise measurement shows no effect
  on the timed runs.
- Query screening is deterministic (budgets in evaluations, not seconds), so
  the set of open queries does not depend on the machine load.
- Results are committed and pushed right after each run. Each campaign branch
  has a `CAMPAIGN.md` with four sections (what the code does, hypotheses, how
  to run, conclusions).
- `python3 tools/repo_check.py --stage repo` before every push;
  `--stage branch` right after a campaign branch is created; `--stage results`
  after its results are committed.
- Commit subjects follow `<scope>: <imperative sentence>`; no force push on
  `main` or `paper`; dependency versions are pinned.
- Integer arithmetic for every verdict; floating point only in heuristics, with
  the final answer re-evaluated in integers. Instances whose sums could reach
  2^62 are refused, never computed approximately.

## Authors

Humberto Brandão, Assucena Lopes and Ricardo Cerri.
