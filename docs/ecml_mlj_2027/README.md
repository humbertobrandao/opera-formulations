# Reproducing the experiments of the article

This branch, `ecml_mlj_2027`, holds the code and the data of the article submitted to the journal track of ECML PKDD 2027 (Machine Learning journal):

> Is there a better ensemble? Proving that no subset of classifiers exceeds a utility target. Humberto Brandão, Assucena Lopes, Ricardo Cerri.

The article proposes REBOUND, an exact algorithm that decides whether some subset of a pool of classifiers, combined by a common threshold, exceeds a utility target on an audit record. Every answer is GO, with a rule checked in integer arithmetic, or NO-GO, with a certificate that an independent verifier accepts. This document explains how to check, recompute and rerun every experiment of the article, step by step, with Docker images pinned by digest.

The commit of this branch at submission is tagged `ecml-mlj-2027-v1`. The NO-GO certificates are attached to the release `data-v1` of this repository; everything else is in the branch.

---

## 1. Three levels of reproduction

| Level | What it does | Needs | Machine time on one host |
|---|---|---|---|
| **A. Check** | Rebuilds every instance from the published pools, checks every certificate with the independent verifier and recomputes every table and figure of the article from the published run records | Docker; no license | hours |
| **B. Rerun** | Runs again the published plans: the same jobs, the same order and the same seeds | Docker; a Gurobi 14.0.0 license for the integer programming comparators (free for academic use) | weeks (Section 5.2) |
| **C. Rebuild** | Downloads the public datasets, trains the pools, screens the grid and plans every campaign again from the published seeds (Section 6.3) | Level B, plus internet access to UCI and OpenML | Level B plus the pools |

Level A confirms every answer of the article, because a GO rule and a NO-GO certificate are checked independently of the time and of the machine. Levels B and C measure times again. The times depend on the processor, so a query decided near the 600 s limit on our host may be decided on the other side of the limit on another host.

---

## 2. Prerequisites

| Item | Requirement |
|---|---|
| Operating system | Linux on x86_64 (the images are `linux/amd64`) |
| Docker | Docker Engine, able to run containers with `--cpuset-cpus` and `--memory` |
| Host tools | `git` and `python3` (standard library only; it runs `tools/campaign.py`, `tools/repro_fetch.py` and `tools/repro_pack.py`) |
| Disk | a few GB for the two images, about 300 MB for the branch and 4 GB more for the certificates |
| Memory | 8 GB for each container that runs at the same time (the cap of `tools/run.sh`, without swap) |
| Processor | Level A: any. Levels B and C: the timed runs are pinned one per physical core (Section 5.1) |
| Gurobi | Levels B and C only: Gurobi 14.0.0 with a Web License Service (WLS) license file; free for academic use (Section 2.1) |

Our host (`humberto-work-01`) has six performance cores with two threads each (CPUs 0 to 11, 4.6 to 4.7 GHz) and eight efficiency cores (CPUs 12 to 19, 3.5 GHz). Every run record names the host, the CPUs, the memory cap, the image digest and the commit.

### 2.1 Gurobi license

The integer programming comparators (MIP-FEAS, MIP-FEAS-CUT and MIP-MAX) run Gurobi 14.0.0 inside the `gurobi` image. **Academic licenses of Gurobi are free.** Gurobi is commercial software, but students, faculty and staff of accredited degree-granting institutions obtain academic licenses at no cost, for teaching and non-commercial research, with no limit on the model size (https://www.gurobi.com/academia/academic-program-and-licenses/). The academic WLS license used below is one of these free licenses, so reproducing the comparators requires no purchase.

The runs execute inside containers, so the license must be of the Web License Service (WLS) type, which validates over the internet from any machine. A named-user license is tied to one machine and does not serve this setup. To obtain an academic WLS license:

1. Register a free academic account at https://www.gurobi.com and log in; the academic license is validated from the network of your institution.
2. In the User Portal of your account, request an academic WLS license (the steps are in the academic FAQ cited below).
3. Download the license file `gurobi.lic`, which holds the access identifiers of the license, and save it on the host as `~/.gurobi/gurobi.lic`.

`tools/run.sh` mounts this file read-only into the container (another path is given by `GUROBI_LICENSE=/path/to/gurobi.lic`). The file never enters an image, the repository or a log. An academic license is valid for up to one year and can be renewed while you remain eligible; the frequently asked questions of Gurobi on academic licenses are at https://support.gurobi.com/hc/en-us/articles/25770868793105. Each of our WLS licenses allowed two sessions at the same time, so `tools/campaign.py` opens at most two sessions per license file (Section 5.1). Check the session limit of your license; with a single license of two sessions, run at most two timed workers with Gurobi.

---

## 3. Code, images and data

### 3.1 Clone

```
git clone --branch ecml_mlj_2027 https://github.com/humbertobrandao/opera-formulations.git
cd opera-formulations
git checkout ecml-mlj-2027-v1
```

### 3.2 Build the images

```
docker build -f docker/Dockerfile --target highs  -t opera-formulations:highs .
docker build -f docker/Dockerfile --target gurobi -t opera-formulations:gurobi .
```

The base image is `python:3.11.15-slim-bookworm`, pinned by digest, and every Python package is pinned by version (`requirements-highs.txt`, `requirements-gurobi.txt`). Every build runs the whole test suite, and a failing test stops the build. The `highs` image needs no license: it builds the instances, runs REBOUND, ENUM and SELECT, the verifier and the analyses. The `gurobi` image adds `gurobipy` 14.0.0 for MIP-FEAS, MIP-FEAS-CUT and MIP-MAX.

Check the environment:

```
tools/run.sh env
tools/run.sh smoke --size small
```

### 3.3 Certificates

```
python3 tools/repro_fetch.py --tag data-v1 --only certificates
```

`repro_fetch.py` downloads the parts listed in `MANIFEST.json`, checks the SHA-256 of every part and of the reassembled archive, and only then extracts the certificates into `results/campaigns/*/certificates/`. It never writes outside the repository and never replaces a file that already exists.

### 3.4 What the branch holds

| Path | Content |
|---|---|
| `src/opf/` | the package: instances, screening, REBOUND, the comparators, the campaigns and the analyses |
| `src/opfverify/` | the independent verifier of the certificates; it imports nothing from `opf` |
| `data/pools/` | the classifier pools: calibrated predictions on the audit and test partitions, labels and split, per dataset and seed |
| `data/manifest.json` | sources and SHA-256 of the raw datasets |
| `results/avaliacao/`, `results/apoio/`, `results/desenvolvimento/` | the query registries and the reports |
| `results/campaigns/<name>/` | per campaign: `campaign.json` (settings and seeds), `plan.jsonl`, `runs/` and `runs_coletados.jsonl`; the scheduling locks, the instances (rebuilt from the pools), the certificates (release `data-v1`) and the solver logs are not in the branch |
| `NAMES.md` | the campaign labels of the records and the method names of the article |
| `CAMPAIGN.md` | the frozen settings and every protocol deviation, with its date |

The records keep the campaign labels. The article uses other names, listed in `NAMES.md`:

| Article | Records |
|---|---|
| REBOUND | `D-sub-R` |
| MIP-FEAS | `P3` |
| MIP-FEAS-CUT | `P3+` |
| MIP-MAX | `M-max` |
| ENUM | `E0-G` (`E0-G-V` without the time limit) |
| SELECT | `PORT` |

---

## 4. Level A: check the answers and recompute the article

Every command below runs in the `highs` image through `tools/run.sh`, which fixes the image, the memory cap, one thread per run and the provenance fields.

### 4.1 Certificates

```
tools/run.sh verify-certificates results/campaigns/avaliacao results/campaigns/verdade-avaliacao \
  results/campaigns/desenvolvimento results/campaigns/ablacoes results/campaigns/certificados-raiz \
  results/campaigns/apoio results/campaigns/apoio-orfaos --out results/verificacao.json
```

The same check, split into eight processes on the efficiency cores (about 1 to 1.5 hours on our host, against 6 to 7 hours in one process):

```
nohup tools/verify_all.sh > results/logs/verify_all.log 2>&1 &
```

For each record with a certificate, the command rebuilds the instance from its pool, compares its SHA-256 with the registry, compares the SHA-256 of the certificate with the record and submits both to `opfverify`. The exit code is 0 only when every certificate is `VALIDO`. `--every 10` checks one record in ten.

### 4.2 Reports

```
tools/run.sh final-report --campaign results/campaigns/avaliacao --out-dir results/avaliacao/relatorio_final \
  --truth-campaigns results/campaigns/verdade-avaliacao results/campaigns/ablacoes results/campaigns/certificados-raiz
tools/run.sh support-report --out-dir results/avaliacao/relatorio_apoio
tools/run.sh test-partition-report --out-dir results/avaliacao/particao_teste
```

| Report | Sections of the article |
|---|---|
| `final-report` | Section 7 (confirmatory test, coverage, frontier, proof time against *m*, composition of the answers, representations) and Appendix F |
| `support-report` | ablations, root certificates, mechanism sample, scale, heterogeneous pools, sensitivity, supplement and development block (Appendices D and F) |
| `test-partition-report` | the descriptive analysis of the test partition (Appendix F) |

The article cites "the reports of the repository" for its complementary results; they are these files. `relatorio_final.md` holds the frontier by group, the results by cost ratio, B by dataset, the repetitions, the diagnostics of the formulations and the development datasets; `relatorio_apoio.md` holds the ablations with nodes and times, the root certificates, the mechanism sample and the support blocks; `CAMPAIGN.md` holds the detail of every protocol deviation. The published copies are in `results/avaliacao/relatorio_final/` and `results/avaliacao/relatorio_apoio/`.

`test-partition-report` first checks, on the audit partition, every recorded utility, reference and rank map, and only then evaluates each rule once on the test partition.

### 4.3 Numbers to compare

| Result | Value in the article |
|---|---|
| Confirmatory test, REBOUND against MIP-FEAS | positive effect in the 10 datasets with open queries; exact *p*-value 2/1024 |
| Open queries with probabilities and ranks closed with NO-GO in 600 s | REBOUND 506 of 995; MIP-FEAS 198 |
| Cells with an established NO-GO | 1,807 of 2,916 (915 by the screening, 708 with a checked proof, 184 by complete enumeration) |
| Test partition | GO cells above the target on the test: 515 of 774; NO-GO cells: 35 of 1,807 |
| Root certificates | 897 of 897 `VALIDO` |
| Mechanism sample | 664 of 720 regions concluded; where the linear program ended within 600 s (194 regions), the pair bound closed 94 of the 110 regions closed by the linear bound |
| Support blocks, heterogeneous pools | open queries closed with NO-GO: REBOUND 28 of 28, MIP-FEAS 11 of 28 |

---

## 5. Level B: rerun the published plans

### 5.1 How a campaign runs

A campaign is a folder with a plan (`plan.jsonl`). `tools/campaign.py` starts long-lived workers, each in its own container, and each worker takes the next job of the plan:

```
nohup python3 tools/campaign.py launch <name> --timed 6 --untimed 0 \
  --licenses gurobi.lic,gurobi-2.lic,gurobi-3.lic > results/logs/<name>.log 2>&1 &
tools/status.sh
```

- **Timed workers** (`--timed`, at most six) are pinned to the two logical CPUs of one physical performance core each. **Untimed workers** (`--untimed`, at most eight) use the efficiency cores.
- **Licenses.** Worker *i* uses the license file *i* // 2, so no license ever holds more than two Gurobi sessions. The files are read from `~/.gurobi/`; with fewer licenses, give fewer files and fewer timed workers.
- **Controls first.** The control queries, with known answers, run before the measured jobs. A control with a wrong answer writes `STOP` and ends the campaign.
- **Resume.** Each job writes one record. A new `launch` takes only the jobs without a record, so a stopped campaign resumes where it stopped (`python3 tools/campaign.py stop <name>`).
- **One timed campaign at a time.** Two timed campaigns on the same host compete for memory bandwidth and caches and change the times. In our runs, only untimed campaigns ran beside a timed one.

To rerun a published plan in a clean folder, copy `campaign.json` and `plan.jsonl` of the campaign into `results/campaigns/<name>/` and launch it. The published records then serve as the comparison.

### 5.2 The campaigns of the article, in the order we ran them

| Order | Campaign (folder name) | In English | What it measures | Article | Jobs | Workers | Gurobi | Upper bound of machine time on our host |
|---|---|---|---|---|---:|---|---|---|
| 1 | `pools-arvores`, `pools-heterogeneo` | tree pools; heterogeneous pools | the pools of 100 trees (14 datasets, seeds 0 to 2) and of 20 classifiers of different families | Section 6, Appendix D | 42; 12 | untimed | no | hours |
| 2 | `triagem-avaliacao` | screening of the evaluation | the common screening of the 2,916 cells of the twelve evaluation datasets | Section 6, Appendix F | 2,916 | untimed | no | hours |
| 3 | `avaliacao` | main evaluation | the main block: REBOUND and MIP-FEAS (phase A), then ENUM (*m* ≤ 32), SELECT, MIP-FEAS-CUT and MIP-MAX (phase B), 600 s each, with 5% repetitions | Section 7 | 7,877 | 6 timed | yes | 9.1 days (7,868 measured runs × 600 s / 6) |
| 4 | `verdade-avaliacao` | truth pass | ENUM without the time limit on the open P and R queries with *m* ≤ 28 that no method decided | Section 7, Appendix F | 105 | untimed | no | days |
| 5 | `desenvolvimento` | development block | the main-block methods on German and Taiwan | Appendix F | 1,122 | 6 timed | yes | 1.3 days |
| 6 | `ablacoes` | ablations | four ablations of REBOUND on the open P and R queries with *m* ∈ {20, 26, 32} | Section 7, Appendix D | 1,348 | 6 timed | no | 1.6 days |
| 7 | `certificados-raiz` | root certificates | the certificates of the queries closed by the screening (NO-GO without search) | Appendix F | 897 | untimed | no | minutes (each certificate took at most 1.5 s) |
| 8 | `triagem-apoio` | screening of the support blocks | the screening of the support blocks (sensitivity, heterogeneous pools, synthetic scale, supplement) | Appendix D | 934 | untimed | no | hours |
| 9 | `apoio` | support blocks | REBOUND and MIP-FEAS on the open queries of the support blocks, 600 s | Appendix D | 816 | 6 timed | yes | 0.9 day (810 measured runs × 600 s / 6) |
| 9b | `apoio-orfaos` | rerun of orphaned support jobs | the 36 jobs of `apoio` stopped by a worker error before they ran (`CAMPAIGN.md`), run again alone | Appendix D | 36 | 6 timed | yes | 1 hour |
| 10 | `mecanismo` | mechanism sample | the bounds measured in 720 regions (72 matrices, ten regions each), with a limit of 7,200 s per region | Appendix D | 720 | 6 timed | yes | 10 days (720 regions × 7,200 s / 6) |

The campaign names, the folder names and the field names of the records are in Portuguese, the working language of the project; the column "In English" translates the campaign names. The fields used by the reports are `veredito` (answer: GO, NO-GO or INCONCLUSIVO, inconclusive), `garantia` (guarantee: `prova_conferida`, checked proof; `enumeracao_completa`, complete enumeration; `reportado`, reported by a solver), `status_verificador` (verifier status; `VALIDO`, valid), `regra_GO` (the GO rule), `T_neg_s` (time to the NO-GO, in seconds), `T_qualquer_s` (time to any answer) and `bloco` (block: `principal`, main; `repeticao`, repetition).

The upper bound counts every run at its full budget, divided by the timed workers; most runs end earlier. Our real calendar is in `CAMPAIGN.md`, with the dates of every campaign and every deviation.

`tools/final_part2b.sh` and `tools/final_part2c.sh` ran orders 9, 9b and 10 and the reports in sequence; both refuse to start while a campaign container runs.

---

## 6. Level C: rebuild from the public datasets

Level C repeats every step that produced the published files. Each command refuses to overwrite a file that already exists with other content, so run it in a fresh clone.

### 6.1 Pools

```
tools/run.sh pools-data
tools/run.sh pools-plan --out results/campaigns/pools-arvores --kinds arvores --order-seed {{seed}}
nohup python3 tools/campaign.py launch pools-arvores --timed 0 --untimed 8 > results/logs/pools-arvores.log 2>&1 &
```

`pools-data` downloads the fourteen datasets and checks them against `data/manifest.json`. Each pool cell is a pure function of the dataset and the seed: the partition (50% development, 25% audit, 25% test, stratified by class), the preprocessing and the Platt calibration are fitted on the development partition only. The heterogeneous pools use `--kinds heterogeneo`.

### 6.2 Screening and query registry

```
tools/run.sh final-screen-plan --out results/campaigns/triagem-avaliacao --order-seed 1111
nohup python3 tools/campaign.py launch triagem-avaliacao --timed 0 --untimed 8 > results/logs/triagem-avaliacao.log 2>&1 &
tools/run.sh pilot-registry --campaign results/campaigns/triagem-avaliacao --out results/avaliacao/queries.jsonl
```

The screening uses the budget of the local search calibrated on the development datasets (`results/pilot/w2_calibracao.json`, included in the branch). The registry gathers the cells with the same instance and the same utility target into one query; its SHA-256 is recorded in every report.

### 6.3 Plans of the campaigns

| Campaign | Command |
|---|---|
| `avaliacao` | `tools/run.sh final-plan --out results/campaigns/avaliacao --order-seed 1112 --start <date of the first run>` |
| `verdade-avaliacao` | `tools/run.sh truth-pass-plan --campaign results/campaigns/avaliacao --out results/campaigns/verdade-avaliacao` |
| `desenvolvimento` | `tools/run.sh dev-plan --out results/campaigns/desenvolvimento --order-seed 1113` |
| `ablacoes` | `tools/run.sh ablation-plan --campaign results/campaigns/avaliacao --out results/campaigns/ablacoes --order-seed 20261210` |
| `certificados-raiz` | `tools/run.sh root-cert-plan --campaign results/campaigns/avaliacao --out results/campaigns/certificados-raiz` |
| `mecanismo` | `tools/run.sh mechanism-plan --campaign results/campaigns/avaliacao --out results/campaigns/mecanismo --order-seed 20261211` |
| `triagem-apoio` | `tools/run.sh support-screen-plan --campaign results/campaigns/avaliacao --out results/campaigns/triagem-apoio --order-seed 20261211` |
| `apoio` | `tools/run.sh support-registry --screen-campaign results/campaigns/triagem-apoio --campaign results/campaigns/avaliacao --out results/apoio/queries.jsonl`, then `tools/run.sh support-plan --registry results/apoio/queries.jsonl --campaign results/campaigns/avaliacao --out results/campaigns/apoio --order-seed 20261211` |

`final-plan` and `dev-plan` take their control queries from the frontier pilot of the development datasets (`results/campaigns/fronteira`, included in the branch). The same seed reproduces the same plan: the order of the jobs and the 5% repetitions. Then launch each campaign as in Section 5 and recompute the reports as in Section 4.

---

## 7. What the published records allow and what they do not

- Every GO rule is recomputed on every profile in integer arithmetic, and every NO-GO certificate is checked by `opfverify`. Thus, the answers do not depend on the host.
- The coverage within 600 s and the proof times do depend on the host. Another processor moves the queries near the limit, and the comparison between methods holds for runs on the same host, one run per physical core.
- The integer programming comparators depend on Gurobi 14.0.0. Another version of the solver may take other paths.
- The analysis of the test partition is descriptive and was added after the runs; `CAMPAIGN.md` and Appendix F list it among the deviations.

---

## 8. Data, license and citation

The datasets come from the UCI Machine Learning Repository and OpenML (`data/manifest.json`) and remain under the licenses of their sources. The code is released under the MIT license (`LICENSE`). To cite the article and the software, use `CITATION.cff`. After the review, a Zenodo DOI will archive this branch and the certificates.
