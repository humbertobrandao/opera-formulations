# opera-formulations

Exact decision methods for threshold-consensus ensemble selection under
asymmetric payoffs, the subject of the third OPERA article. The guiding
question is: *how fast can we prove that no subset of classifiers beats a
given utility target?* Every verdict is GO (with a witness checked in integer
arithmetic), NO-GO (with a certificate an independent verifier accepts) or
INCONCLUSIVE.

The repository is private until submission. On submission it becomes public
under the MIT license and is deposited on Zenodo with a DOI.

## Status

Scaffold only: images, the single entry point `tools/run.sh`, the compliance
checker and a solver smoke test. The methods are added in later branches,
following the experiment specification of plan 005.

## Layout

```
docker/Dockerfile          images: highs (record), gurobi, cplex
tools/run.sh               single entry point; every command runs inside an image
tools/repo_check.py        compliance checker (run before and after each campaign)
tools/repo_check_selftest.py
src/opf/                   package (python -m opf ...)
tests/                     test suite, run by every image build
data/raw/                  raw inputs, never committed (rebuilt from frozen manifests)
results/                   results and logs, committed right after each run
```

## Build the images

On the execution machine, from the repository root:

```
docker build -f docker/Dockerfile --target highs  -t opera-formulations:highs .
docker build -f docker/Dockerfile --target gurobi -t opera-formulations:gurobi .
docker build -f docker/Dockerfile --target cplex  --build-arg BASE=opera-mlc-cplex:latest \
    -t opera-formulations:cplex .
```

Every build runs the tests. The highs image needs no license and reproduces
every number of the article. The gurobi image reads the WLS license from
`~/.gurobi/gurobi.lic` on the host, mounted read-only by `tools/run.sh`
(override with `GUROBI_LICENSE=/path/to/gurobi.lic`). The cplex image derives
from a local image with IBM CPLEX Studio 22.1.1 and must never be pushed to a
registry. Licenses never enter an image, the repository or a log.

## Run

Everything runs through `tools/run.sh`, detached from the terminal, with the
log in `results/logs/`:

```
mkdir -p results/logs
nohup tools/run.sh env > results/logs/env-highs.log 2>&1 &
nohup tools/run.sh smoke --size both > results/logs/smoke-highs.log 2>&1 &
IMAGE=opera-formulations:gurobi nohup tools/run.sh smoke --size both > results/logs/smoke-gurobi.log 2>&1 &
IMAGE=opera-formulations:cplex  nohup tools/run.sh smoke --size both > results/logs/smoke-cplex.log 2>&1 &
tail -f results/logs/smoke-highs.log
```

The large smoke instance has 2,500 variables, more than the size-limited
licenses accept, so a PASS there also shows that the full Gurobi and CPLEX
licenses are active.

## Execution rules

- One thread per run in every solver; parallelism only across cells, never
  more processes than physical cores (12 on the execution machine). Runs whose
  outcome is time use at most 6 processes pinned to the performance cores
  (`PINNED_CORES=0-11`).
- Results are committed and pushed right after each run. Each campaign branch
  has a `CAMPAIGN.md` with four sections (what the code does, criteria and
  studies, how to run, conclusions).
- `python3 tools/repo_check.py --stage repo` before every push;
  `--stage branch` right after a campaign branch is created; `--stage results`
  after its results are committed.
- Commit subjects follow `<scope>: <imperative sentence>`; no force push on
  `main` or `paper`; dependency versions are pinned.
- Integer arithmetic for every verdict; floating point only in heuristics, with
  the final answer re-evaluated in integers.

## Authors

Humberto Brandão, Assucena Lopes and Ricardo Cerri.
