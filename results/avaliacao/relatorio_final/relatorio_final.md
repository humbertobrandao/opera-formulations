# Final evaluation (specification 011)

- queries.jsonl SHA-256: `d3a47d9c5109dfe93b0f0651f1ea1c9bb35bdd03e96b2ed63f39e47fe44e2fba`
- truth_events.jsonl SHA-256: `4b976ecd45b0a88b66f1d4865de04e1fb0c375727edb1fd96016a2fe866a6f0d` (4020 events)
- cut-off date: 2026-12-20

## Controls

| Query | Method | Expected | Verdict | Counted outcome |
|---|---|---|---|---|
| taiwan s2 m=20 P D=1000 rho=20 FN | E0-G | NO-GO | NO-GO | NO-GO |
| taiwan s2 m=20 P D=1000 rho=20 FN | D-sub-R | None | INCONCLUSIVO | none |
| taiwan s2 m=20 P D=1000 rho=20 FN | PORT | NO-GO | NO-GO | NO-GO |
| taiwan s0 m=20 R D=1000 rho=20 FN | E0-G | NO-GO | NO-GO | NO-GO |
| taiwan s0 m=20 R D=1000 rho=20 FN | D-sub-R | NO-GO | NO-GO | NO-GO |
| taiwan s0 m=20 R D=1000 rho=20 FN | PORT | NO-GO | NO-GO | NO-GO |
| german s2 m=20 R D=1000 rho=5 FN | E0-G | GO | GO | GO |
| german s2 m=20 R D=1000 rho=5 FN | D-sub-R | GO | GO | GO |
| german s2 m=20 R D=1000 rho=5 FN | PORT | GO | GO | GO |

Conflicts GO against NO-GO: 0. 

Failures other than the time limit: M-max processo_encerrado: 1

## NO-GO coverage by dataset and representation (Section 9.3)

Weighted by the cells of each query in the stratum; a GO query counts zero for every method.

| Dataset | Rep | Open | D-sub-R | P3 | E0-G | PORT | P3+ | M-max |
|---|---|---|---|---|---|---|---|---|
| australian | B | 31 | 61.3% | 61.3% | 73.1% | 61.3% | 61.3% | 61.3% |
| australian | P | 37 | 73.0% | 70.3% | 53.3% | 73.0% | 70.3% | 73.0% |
| australian | R | 28 | 71.4% | 67.9% | 62.5% | 71.4% | 67.9% | 71.4% |
| polish | B | 29 | 93.1% | 72.4% | 70.0% | 93.1% | 86.2% | 86.2% |
| polish | P | 75 | 93.3% | 73.3% | 57.9% | 93.3% | 68.0% | 72.0% |
| polish | R | 75 | 89.3% | 60.0% | 57.9% | 89.3% | 61.3% | 60.0% |
| bank | B | 32 | 56.2% | 6.2% | 57.1% | 59.4% | 6.2% | 6.2% |
| bank | P | 80 | 22.5% | 0.0% | 42.9% | 45.0% | 0.0% | 0.0% |
| bank | R | 81 | 21.0% | 0.0% | 28.6% | 37.0% | 0.0% | 0.0% |
| adult | B | 54 | 59.3% | 1.9% | 57.1% | 61.1% | 3.7% | 1.9% |
| adult | P | 79 | 31.6% | 0.0% | 41.0% | 50.6% | 0.0% | 0.0% |
| adult | R | 81 | 30.9% | 0.0% | 28.6% | 44.4% | 0.0% | 0.0% |
| spambase | B | 2 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| spambase | P | 25 | 100.0% | 88.0% | 52.6% | 100.0% | 88.0% | 72.0% |
| spambase | R | 25 | 100.0% | 84.0% | 52.6% | 100.0% | 72.0% | 80.0% |
| magic | P | 26 | 11.5% | 0.0% | 42.9% | 34.6% | 0.0% | 0.0% |
| magic | R | 26 | 11.5% | 0.0% | 38.1% | 30.8% | 0.0% | 0.0% |
| shoppers | B | 54 | 72.2% | 7.4% | 73.8% | 72.2% | 11.1% | 11.1% |
| shoppers | P | 81 | 50.6% | 0.0% | 49.2% | 54.3% | 0.0% | 0.0% |
| shoppers | R | 81 | 50.6% | 0.0% | 42.9% | 51.9% | 0.0% | 0.0% |
| phishing | B | 36 | 55.6% | 13.9% | 48.3% | 55.6% | 16.7% | 19.4% |
| phishing | P | 34 | 64.7% | 17.6% | 46.2% | 64.7% | 17.6% | 17.6% |
| phishing | R | 29 | 44.8% | 13.8% | 28.6% | 44.8% | 20.7% | 20.7% |
| churn | B | 11 | 72.7% | 45.5% | 60.0% | 72.7% | 45.5% | 54.5% |
| churn | P | 15 | 60.0% | 0.0% | 57.1% | 66.7% | 0.0% | 0.0% |
| churn | R | 19 | 57.9% | 0.0% | 47.1% | 57.9% | 0.0% | 0.0% |
| nomao | B | 52 | 67.3% | 9.6% | 70.7% | 69.2% | 11.5% | 7.7% |
| nomao | P | 48 | 37.5% | 0.0% | 42.1% | 45.8% | 0.0% | 0.0% |
| nomao | R | 50 | 52.0% | 0.0% | 30.0% | 56.0% | 0.0% | 0.0% |

## Decisions by m (distinct queries, all datasets)

| m | Open | D-sub-R NO-GO / GO | P3 NO-GO / GO | E0-G NO-GO / GO | PORT NO-GO / GO | P3+ NO-GO / GO | M-max NO-GO / GO |
|---|---|---|---|---|---|---|---|
| 20 | 150 | 119 / 8 | 45 / 6 | 142 / 8 | 142 / 8 | 46 / 6 | 42 / 6 |
| 22 | 150 | 110 / 7 | 42 / 5 | 142 / 8 | 142 / 8 | 42 / 5 | 41 / 5 |
| 24 | 142 | 102 / 3 | 34 / 2 | 113 / 4 | 123 / 4 | 34 / 2 | 34 / 2 |
| 26 | 144 | 93 / 4 | 30 / 3 | 65 / 6 | 96 / 6 | 32 / 3 | 31 / 4 |
| 28 | 143 | 84 / 7 | 30 / 4 | 22 / 8 | 84 / 8 | 30 / 3 | 30 / 4 |
| 30 | 144 | 74 / 5 | 29 / 3 | 5 / 5 | 77 / 6 | 29 / 3 | 27 / 4 |
| 32 | 140 | 64 / 5 | 26 / 2 | 2 / 2 | 64 / 5 | 28 / 2 | 26 / 5 |
| 50 | 142 | 36 / 7 | 14 / 7 | not programmed | 36 / 7 | 15 / 8 | 19 / 11 |
| 100 | 141 | 22 / 5 | 10 / 3 | not programmed | 22 / 5 | 9 / 4 | 16 / 11 |

## Confirmatory test: D-sub-R against P3, per dataset (Section 9.4)

Effect = 1/2 sum over P and R of (C_D-sub-R - C_P3), NO-GO coverage within 600 s.

| Dataset | C D-sub-R P | C P3 P | C D-sub-R R | C P3 R | Effect | Status |
|---|---|---|---|---|---|---|
| australian | 73.0% | 70.3% | 71.4% | 67.9% | 0.031 | eligible |
| polish | 93.3% | 73.3% | 89.3% | 60.0% | 0.247 | eligible |
| bank | 22.5% | 0.0% | 21.0% | 0.0% | 0.217 | eligible |
| adult | 31.6% | 0.0% | 30.9% | 0.0% | 0.313 | eligible |
| spambase | 100.0% | 88.0% | 100.0% | 84.0% | 0.140 | eligible |
| magic | 11.5% | 0.0% | 11.5% | 0.0% | 0.115 | eligible |
| aps | - | - | - | - | - | ineligible: no open query in P, R |
| shoppers | 50.6% | 0.0% | 50.6% | 0.0% | 0.506 | eligible |
| phishing | 64.7% | 17.6% | 44.8% | 13.8% | 0.390 | eligible |
| churn | 60.0% | 0.0% | 57.9% | 0.0% | 0.589 | eligible |
| htru2 | - | - | - | - | - | ineligible: no open query in P, R |
| nomao | 37.5% | 0.0% | 52.0% | 0.0% | 0.448 | eligible |

Signed-rank test: n_planejado = 12, n_elegivel = 10, n_nulos = 0, n_nao_nulos = 10, n_positivos = 10, n_negativos = 0, media = 0.300, mediana = 0.280, Z_obs = 55.000, p = 0.002, estado = informative, leitura = inferential evidence in favour of the hypothesis, discordancia_media_Z = False

## Descriptive comparisons, same visibility (Section 9.4)

Each contrast has its own denominator: the open P and R queries on which both methods were programmed (E0-G: m <= 32).

| Dataset | Contrast | Effect | NO-GO common | only first | only second | union |
|---|---|---|---|---|---|---|
| australian | D-sub-R vs E0-G | 0.233 | 31 | 13 | 0 | 44 |
| australian | PORT vs E0-G | 0.233 | 31 | 13 | 0 | 44 |
| australian | D-sub-R vs P3+ | 0.031 | 45 | 2 | 0 | 47 |
| australian | D-sub-R vs M-max | 0.000 | 47 | 0 | 0 | 47 |
| polish | D-sub-R vs E0-G | 0.421 | 66 | 48 | 0 | 114 |
| polish | PORT vs E0-G | 0.421 | 66 | 48 | 0 | 114 |
| polish | D-sub-R vs P3+ | 0.267 | 97 | 40 | 0 | 137 |
| polish | D-sub-R vs M-max | 0.253 | 99 | 38 | 0 | 137 |
| bank | D-sub-R vs E0-G | -0.079 | 15 | 20 | 30 | 65 |
| bank | PORT vs E0-G | 0.167 | 45 | 21 | 0 | 66 |
| bank | D-sub-R vs P3+ | 0.217 | 0 | 35 | 0 | 35 |
| bank | D-sub-R vs M-max | 0.217 | 0 | 35 | 0 | 35 |
| adult | D-sub-R vs E0-G | 0.007 | 17 | 27 | 26 | 70 |
| adult | PORT vs E0-G | 0.217 | 43 | 27 | 0 | 70 |
| adult | D-sub-R vs P3+ | 0.313 | 0 | 50 | 0 | 50 |
| adult | D-sub-R vs M-max | 0.313 | 0 | 50 | 0 | 50 |
| spambase | D-sub-R vs E0-G | 0.474 | 20 | 18 | 0 | 38 |
| spambase | PORT vs E0-G | 0.474 | 20 | 18 | 0 | 38 |
| spambase | D-sub-R vs P3+ | 0.200 | 40 | 10 | 0 | 50 |
| spambase | D-sub-R vs M-max | 0.240 | 38 | 12 | 0 | 50 |
| magic | D-sub-R vs E0-G | -0.262 | 6 | 0 | 11 | 17 |
| magic | PORT vs E0-G | 0.000 | 16 | 1 | 1 | 18 |
| magic | D-sub-R vs P3+ | 0.115 | 0 | 6 | 0 | 6 |
| magic | D-sub-R vs M-max | 0.115 | 0 | 6 | 0 | 6 |
| aps | D-sub-R vs E0-G | not programmed | - | - | - | - |
| aps | PORT vs E0-G | not programmed | - | - | - | - |
| aps | D-sub-R vs P3+ | not programmed | - | - | - | - |
| aps | D-sub-R vs M-max | not programmed | - | - | - | - |
| shoppers | D-sub-R vs E0-G | 0.183 | 53 | 28 | 5 | 86 |
| shoppers | PORT vs E0-G | 0.214 | 57 | 28 | 1 | 86 |
| shoppers | D-sub-R vs P3+ | 0.506 | 0 | 82 | 0 | 82 |
| shoppers | D-sub-R vs M-max | 0.506 | 0 | 82 | 0 | 82 |
| phishing | D-sub-R vs E0-G | 0.316 | 18 | 15 | 0 | 33 |
| phishing | PORT vs E0-G | 0.316 | 18 | 15 | 0 | 33 |
| phishing | D-sub-R vs P3+ | 0.356 | 12 | 23 | 0 | 35 |
| phishing | D-sub-R vs M-max | 0.356 | 12 | 23 | 0 | 35 |
| churn | D-sub-R vs E0-G | 0.124 | 16 | 4 | 0 | 20 |
| churn | PORT vs E0-G | 0.160 | 16 | 5 | 0 | 21 |
| churn | D-sub-R vs P3+ | 0.589 | 0 | 20 | 0 | 20 |
| churn | D-sub-R vs M-max | 0.589 | 0 | 20 | 0 | 20 |
| htru2 | D-sub-R vs E0-G | not programmed | - | - | - | - |
| htru2 | PORT vs E0-G | not programmed | - | - | - | - |
| htru2 | D-sub-R vs P3+ | not programmed | - | - | - | - |
| htru2 | D-sub-R vs M-max | not programmed | - | - | - | - |
| nomao | D-sub-R vs E0-G | 0.201 | 22 | 22 | 6 | 50 |
| nomao | PORT vs E0-G | 0.279 | 28 | 22 | 0 | 50 |
| nomao | D-sub-R vs P3+ | 0.448 | 0 | 44 | 0 | 44 |
| nomao | D-sub-R vs M-max | 0.448 | 0 | 44 | 0 | 44 |

## Repetitions (Section 9.5)

| Method | Repeated | Same counted outcome | Median time ratio | PORT engine changed |
|---|---|---|---|---|
| D-sub-R | 60 | 60 | 0.99 | - |
| P3 | 70 | 69 | 0.93 | - |
| E0-G | 51 | 51 | 1.00 | - |
| PORT | 66 | 65 | 1.00 | 0 |
| P3+ | 60 | 60 | 0.96 | - |
| M-max | 68 | 67 | 1.00 | - |

## Composition of the open queries by guarantee (Section 11.9)

- GO with a checked rule: 69
- NO-GO only by complete enumeration: 184
- NO-GO with a verified proof: 708
- unknown: 335

### Composition of every query of the evaluation datasets (Section 11.9, PO-D44)

Each query counts once, by its strongest guarantee; cells weight a query by its planned cells. An immediate NO-GO without an archived certificate is the limit of the global flow of the screening.

| Line | Distinct queries | Cells |
|---|---|---|
| immediate GO | 705 | 705 |
| GO in the runs (checked rule) | 69 | 69 |
| NO-GO with prova_conferida | 708 | 708 |
| NO-GO with enumeracao_completa | 184 | 184 |
| NO-GO only reported by a solver | 0 | 0 |
| immediate NO-GO with a root certificate | 897 | 915 |
| immediate NO-GO without an archived certificate | 0 | 0 |
| unknown truth | 335 | 335 |

NO-GO share (consultas): 61.7% to 73.3%

NO-GO share (celulas): 62.0% to 73.5%

### Open queries without any decision (Section 11.9)

Distance below the target, K + 1 - L (best known rule of any run or of the screening), and above it, U - K (best valid global bound); one line per query in `inconclusivas.jsonl`.

| m | Queries | Median K + 1 - L | Median U - K | Median N+ x N- |
|---|---|---|---|---|
| 28 | 2 | 185 | 492 | 2716004 |
| 30 | 61 | 87 | 573 | 4820112 |
| 32 | 70 | 94 | 482 | 6520158 |
| 50 | 95 | 71 | 494 | 4923828 |
| 100 | 107 | 75 | 542 | 5055600 |

## Proof time against m (Section 11.10)

Fixed-effect slope of log2 T- on m, right-censored at 600 s; cohort: open P and R queries whose truth is NO-GO at the cut-off; interval from paired blocks (dataset, rho, cell seed), only with six blocks or more.

| Method | m range | Families | Queries | Censored | Slope | Decided only | Sensitivity | Interval | Blocks | Unknown truth / open |
|---|---|---|---|---|---|---|---|---|---|---|
| D-sub-R | all | 79 | 528 | 32 | 0.10 | 0.09 | 0.13 | [0.07, 0.15] | 58 | 268 / 995 |
| P3 | all | 31 | 233 | 36 | 0.11 | 0.06 | 0.12 | [0.06, 0.20] | 58 | 268 / 995 |
| PORT | all | 111 | 686 | 103 | 0.09 | 0.08 | 0.13 | [0.06, 0.14] | 58 | 268 / 995 |
| P3+ | all | 29 | 218 | 26 | 0.09 | 0.05 | 0.09 | [0.05, 0.16] | 58 | 268 / 995 |
| M-max | all | 30 | 225 | 30 | 0.06 | 0.05 | 0.07 | [0.03, 0.11] | 58 | 268 / 995 |
| D-sub-R | <= 32 | 79 | 480 | 31 | 0.32 | 0.30 | 0.35 | [0.25, 0.40] | 58 | 113 / 780 |
| E0-G | <= 32 | 111 | 638 | 298 | 1.04 | 1.04 | 1.04 | [1.04, 1.04] | 58 | 113 / 780 |

Common support, m <= 32 (families where both D-sub-R and E0-G close queries at two or more values of m): 79 families, 42 blocks; D-sub-R 0.325 [0.26, 0.40], E0-G 1.043 [1.04, 1.05]; ratio D-sub-R / E0-G 0.311 [0.24, 0.38] (1000 replicates).

## Frontier of 600 s by group (Section 11.10)

| Dataset | Rep | rho | D-sub-R | P3 | E0-G | PORT | P3+ | M-max |
|---|---|---|---|---|---|---|---|---|
| adult | B | 1 | 28 (first failure 30) | below 20 (first failure 20) | 26 (first failure 28) | 28 (first failure 30) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | B | 5 | 24 (first failure 26) | below 20 (first failure 20) | 26 (first failure 28) | 26 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| adult | P | 1 | below 20 (first failure 20) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | P | 5 | below 20 (first failure 20) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | P | 20 | 50 (first failure 100) | below 20 (first failure 20) | 24 (first failure 26) | 50 (first failure 100) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | R | 1 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | R | 5 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| adult | R | 20 | 50 (first failure 100) | below 20 (first failure 20) | 22 (first failure 24) | 50 (first failure 100) | below 20 (first failure 20) | below 20 (first failure 20) |
| aps | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | B | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | P | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | P | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | P | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | R | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| australian | B | 1 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 32 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 100 |
| australian | B | 5 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 32 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 100 |
| australian | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| australian | P | 1 | complete coverage up to 100 | 50 (first failure 100) | complete coverage up to 22 | complete coverage up to 100 | 50 (first failure 100) | complete coverage up to 100 |
| australian | P | 5 | complete coverage up to 28 | complete coverage up to 28 | complete coverage up to 28 | complete coverage up to 28 | complete coverage up to 28 | complete coverage up to 28 |
| australian | P | 20 | 32 (first failure 50) | 50 (first failure 100) | 26 (first failure 28) | 32 (first failure 50) | 50 (first failure 100) | complete coverage up to 100 |
| australian | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| australian | R | 5 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 |
| australian | R | 20 | 32 (first failure 50) | 32 (first failure 50) | 28 (first failure 30) | 32 (first failure 50) | 32 (first failure 50) | complete coverage up to 100 |
| bank | B | 1 | 50 (first failure 100) | 50 (first failure 100) | not programmed | 50 (first failure 100) | 50 (first failure 100) | 50 (first failure 100) |
| bank | B | 5 | 26 (first failure 28) | below 20 (first failure 20) | 26 (first failure 28) | 26 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| bank | P | 1 | 30 (first failure 32) | below 20 (first failure 20) | 24 (first failure 26) | 30 (first failure 32) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | P | 5 | below 20 (first failure 20) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | P | 20 | below 20 (first failure 20) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | R | 1 | 28 (first failure 30) | below 20 (first failure 20) | 22 (first failure 24) | 30 (first failure 32) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | R | 5 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | R | 20 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| churn | B | 1 | 32 (first failure 100) | complete coverage up to 100 | 30 (first failure 32) | 32 (first failure 100) | complete coverage up to 100 | complete coverage up to 100 |
| churn | B | 5 | complete coverage up to 32 | 24 (first failure 26) | 28 (first failure 30) | complete coverage up to 32 | 24 (first failure 26) | 26 (first failure 28) |
| churn | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| churn | P | 1 | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) |
| churn | P | 5 | complete coverage up to 32 | below 20 (first failure 20) | 26 (first failure 32) | complete coverage up to 32 | below 20 (first failure 20) | below 20 (first failure 20) |
| churn | P | 20 | 28 (first failure 30) | below 20 (first failure 20) | 26 (first failure 28) | 30 (first failure 32) | below 20 (first failure 20) | below 20 (first failure 20) |
| churn | R | 1 | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) | below 30 (first failure 30) |
| churn | R | 5 | complete coverage up to 30 | below 20 (first failure 20) | 26 (first failure 28) | complete coverage up to 30 | below 20 (first failure 20) | below 20 (first failure 20) |
| churn | R | 20 | 28 (first failure 30) | below 20 (first failure 20) | 26 (first failure 28) | 28 (first failure 30) | below 20 (first failure 20) | below 20 (first failure 20) |
| htru2 | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | B | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | P | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | P | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | P | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| htru2 | R | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | B | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | P | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | P | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | P | 20 | 20 (first failure 22) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| magic | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | R | 20 | 20 (first failure 22) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| nomao | B | 1 | 24 (first failure 26) | below 20 (first failure 20) | 28 (first failure 30) | 26 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |
| nomao | B | 5 | 32 (first failure 50) | below 20 (first failure 20) | 28 (first failure 30) | 32 (first failure 50) | 20 (first failure 22) | below 20 (first failure 20) |
| nomao | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| nomao | P | 1 | below 20 (first failure 20) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| nomao | P | 5 | 24 (first failure 26) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| nomao | P | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| nomao | R | 1 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| nomao | R | 5 | 30 (first failure 32) | below 20 (first failure 20) | 22 (first failure 24) | 30 (first failure 32) | below 20 (first failure 20) | below 20 (first failure 20) |
| nomao | R | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| phishing | B | 1 | 32 (first failure 50) | 22 (first failure 24) | 28 (first failure 30) | 32 (first failure 50) | 22 (first failure 24) | 22 (first failure 24) |
| phishing | B | 5 | 32 (first failure 50) | below 20 (first failure 20) | 28 (first failure 30) | 32 (first failure 50) | below 20 (first failure 20) | below 20 (first failure 20) |
| phishing | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| phishing | P | 1 | 24 (first failure 26) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| phishing | P | 5 | 26 (first failure 28) | below 20 (first failure 20) | 24 (first failure 26) | 26 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |
| phishing | P | 20 | complete coverage up to 100 | complete coverage up to 100 | 24 (first failure 26) | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 100 |
| phishing | R | 1 | 50 (first failure 100) | below 20 (first failure 20) | complete coverage up to 22 | 50 (first failure 100) | below 20 (first failure 20) | below 20 (first failure 20) |
| phishing | R | 5 | 24 (first failure 26) | below 20 (first failure 20) | 24 (first failure 26) | 28 (first failure 30) | below 20 (first failure 20) | below 20 (first failure 20) |
| phishing | R | 20 | complete coverage up to 100 | 24 (first failure 26) | 24 (first failure 26) | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 100 |
| polish | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| polish | B | 5 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 30 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 100 |
| polish | B | 20 | 50 (first failure 100) | 28 (first failure 30) | 28 (first failure 30) | 50 (first failure 100) | 32 (first failure 50) | 32 (first failure 50) |
| polish | P | 1 | complete coverage up to 100 | complete coverage up to 100 | 26 (first failure 28) | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 100 |
| polish | P | 5 | 50 (first failure 100) | 24 (first failure 26) | 26 (first failure 28) | 50 (first failure 100) | 20 (first failure 22) | 20 (first failure 22) |
| polish | P | 20 | 32 (first failure 50) | 22 (first failure 24) | 26 (first failure 28) | 32 (first failure 50) | 20 (first failure 22) | 22 (first failure 24) |
| polish | R | 1 | complete coverage up to 100 | 32 (first failure 50) | 26 (first failure 28) | complete coverage up to 100 | 32 (first failure 50) | complete coverage up to 100 |
| polish | R | 5 | 32 (first failure 50) | 20 (first failure 22) | 26 (first failure 28) | 32 (first failure 50) | below 20 (first failure 20) | below 20 (first failure 20) |
| polish | R | 20 | 32 (first failure 50) | below 20 (first failure 20) | 26 (first failure 28) | 32 (first failure 50) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | B | 1 | 30 (first failure 32) | below 20 (first failure 20) | 28 (first failure 30) | 30 (first failure 32) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | B | 5 | 28 (first failure 30) | below 20 (first failure 20) | 28 (first failure 30) | 28 (first failure 30) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| shoppers | P | 1 | 20 (first failure 22) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | P | 5 | 24 (first failure 26) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | P | 20 | 32 (first failure 50) | below 20 (first failure 20) | 24 (first failure 26) | 32 (first failure 50) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | R | 1 | 24 (first failure 26) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | R | 5 | 22 (first failure 24) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| shoppers | R | 20 | 32 (first failure 50) | below 20 (first failure 20) | 24 (first failure 26) | 32 (first failure 50) | below 20 (first failure 20) | below 20 (first failure 20) |
| spambase | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | B | 5 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 | complete coverage up to 26 |
| spambase | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | P | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | P | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | P | 20 | complete coverage up to 100 | 32 (first failure 50) | 26 (first failure 28) | complete coverage up to 100 | 32 (first failure 50) | 22 (first failure 24) |
| spambase | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | R | 20 | complete coverage up to 100 | 30 (first failure 32) | 26 (first failure 28) | complete coverage up to 100 | 26 (first failure 28) | 24 (first failure 26) |

## GO by representation, paired by grid cell (Section 11.12; descriptive)

Unit: grid cell (dataset, cell seed, m, rho) present in B, P and R with the same K. Truth reading: verdict established at the cut-off by any source (screening, checked GO rule, verified proof, complete enumeration). Operational reading: counted outcome within 600 s of any programmed method, plus the immediate classes of the screening. Not part of the confirmatory test; it says nothing about generalization outside the audit sample, and choosing the representation after seeing which one gives GO is a different decision rule from fixing one in advance.

### Reading: truth

Cells: 972 (K different across representations: 0; cells without the three representations: 0).

| Representation | GO | NO-GO | Unknown | GO share (bounds) |
|---|---|---|---|---|
| B | 224 | 681 | 67 | 23.0% to 29.9% |
| P | 270 | 570 | 132 | 27.8% to 41.4% |
| R | 280 | 556 | 136 | 28.8% to 42.8% |

| Pair | only first | only second | both | neither | some unknown |
|---|---|---|---|---|---|
| B x P | 1 | 48 | 219 | 566 | 138 |
| B x R | 0 | 56 | 221 | 554 | 141 |
| P x R | 8 | 17 | 256 | 545 | 146 |

GO in at least one representation: 296; GO in P or R but not in B: 72; NO-GO in all three: 543.

| Dataset | Cells | GO share B | GO share P | GO share R |
|---|---|---|---|---|
| australian | 81 | 43-43% | 67-67% | 75-75% |
| polish | 81 | 0-2% | 0-5% | 0-10% |
| bank | 81 | 0-16% | 1-41% | 0-41% |
| adult | 81 | 0-26% | 2-36% | 0-33% |
| spambase | 81 | 67-67% | 67-67% | 67-67% |
| magic | 81 | 67-67% | 68-81% | 68-81% |
| aps | 81 | 0-0% | 0-0% | 0-0% |
| shoppers | 81 | 0-19% | 0-36% | 0-37% |
| phishing | 81 | 38-42% | 32-43% | 51-58% |
| churn | 81 | 57-57% | 84-88% | 79-86% |
| htru2 | 81 | 0-0% | 0-0% | 0-0% |
| nomao | 81 | 5-21% | 12-33% | 6-25% |

### Reading: operational, 600 s

Cells: 972 (K different across representations: 0; cells without the three representations: 0).

| Representation | GO | NO-GO | Unknown | GO share (bounds) |
|---|---|---|---|---|
| B | 224 | 681 | 67 | 23.0% to 29.9% |
| P | 269 | 524 | 179 | 27.7% to 46.1% |
| R | 280 | 499 | 193 | 28.8% to 48.7% |

| Pair | only first | only second | both | neither | some unknown |
|---|---|---|---|---|---|
| B x P | 0 | 47 | 219 | 524 | 182 |
| B x R | 0 | 56 | 221 | 499 | 196 |
| P x R | 5 | 14 | 256 | 488 | 209 |

GO in at least one representation: 295; GO in P or R but not in B: 71; NO-GO in all three: 488.


## Solver diagnostics (Section 8.4)

| Method | Runs | Stop reasons | Median presolve (s) | Median root (s) | Median nodes |
|---|---|---|---|---|---|
| P3 | 1366 | {'TIME_LIMIT': 1060, 'INFEASIBLE': 270, 'OPTIMAL': 36} | 0.00 | 0.00 | 150 |
| P3+ | 1356 | {'TIME_LIMIT': 1039, 'INFEASIBLE': 277, 'OPTIMAL': 40} | 0.05 | 0.02 | 127 |
| M-max | 1363 | {'TIME_LIMIT': 1026, 'BestObjStop': 57, 'BestBdStop': 280} | 0.14 | 0.20 | 7645 |
