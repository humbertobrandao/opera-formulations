# Final evaluation (specification 011)

- queries.jsonl SHA-256: `d3a47d9c5109dfe93b0f0651f1ea1c9bb35bdd03e96b2ed63f39e47fe44e2fba`
- truth_events.jsonl SHA-256: `3255292f00cef84191db61ed3f9935b6064afc5ec5fb8a0b2a64d4a35d61c961` (931 events)
- cut-off date: 2026-11-30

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

Failures other than the time limit: none

## NO-GO coverage by dataset and representation (Section 9.3)

Weighted by the cells of each query in the stratum; a GO query counts zero for every method.

| Dataset | Rep | Open | D-sub-R | P3 | E0-G | PORT | P3+ | M-max |
|---|---|---|---|---|---|---|---|---|
| australian | B | 31 | 61.3% | 61.3% | 100.0% | 60.0% | 75.0% | 0.0% |
| australian | P | 37 | 73.0% | 70.3% | not programmed | 100.0% | 50.0% | 0.0% |
| australian | R | 28 | 71.4% | 67.9% | 50.0% | 50.0% | 75.0% | 100.0% |
| polish | B | 29 | 93.1% | 72.4% | 66.7% | 100.0% | 100.0% | 100.0% |
| polish | P | 75 | 93.3% | 73.3% | 20.0% | 100.0% | 70.0% | 0.0% |
| polish | R | 75 | 89.3% | 60.0% | 0.0% | 100.0% | 50.0% | 80.0% |
| bank | B | 32 | 56.2% | 6.2% | not programmed | 100.0% | not programmed | 0.0% |
| bank | P | 80 | 22.5% | 0.0% | 33.3% | 38.5% | 0.0% | 0.0% |
| bank | R | 81 | 21.0% | 0.0% | 71.4% | 37.5% | 0.0% | 0.0% |
| adult | B | 54 | 59.3% | 1.9% | 66.7% | 0.0% | 0.0% | 0.0% |
| adult | P | 79 | 31.6% | 0.0% | 20.0% | 40.0% | 0.0% | 0.0% |
| adult | R | 81 | 30.9% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% |
| spambase | B | 2 | 0.0% | 0.0% | not programmed | not programmed | not programmed | not programmed |
| spambase | P | 25 | 100.0% | 88.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| spambase | R | 25 | 100.0% | 84.0% | 50.0% | 100.0% | 50.0% | 100.0% |
| magic | P | 26 | 11.5% | 0.0% | 80.0% | not programmed | 0.0% | 0.0% |
| magic | R | 26 | 11.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| shoppers | B | 54 | 72.2% | 7.4% | 50.0% | 100.0% | 33.3% | 0.0% |
| shoppers | P | 81 | 50.6% | 0.0% | 50.0% | 44.4% | 0.0% | 0.0% |
| shoppers | R | 81 | 50.6% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% |
| phishing | B | 36 | 55.6% | 13.9% | 100.0% | 50.0% | 25.0% | 16.7% |
| phishing | P | 34 | 64.7% | 17.6% | not programmed | 50.0% | not programmed | 0.0% |
| phishing | R | 29 | 44.8% | 13.8% | not programmed | 0.0% | 40.0% | 0.0% |
| churn | B | 11 | 72.7% | 45.5% | not programmed | 0.0% | 0.0% | 100.0% |
| churn | P | 15 | 60.0% | 0.0% | not programmed | 100.0% | 0.0% | not programmed |
| churn | R | 19 | 57.9% | 0.0% | 0.0% | not programmed | not programmed | 0.0% |
| nomao | B | 52 | 67.3% | 9.6% | 100.0% | 50.0% | 33.3% | 0.0% |
| nomao | P | 48 | 37.5% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% |
| nomao | R | 50 | 52.0% | 0.0% | 50.0% | 75.0% | 0.0% | 0.0% |

## Decisions by m (distinct queries, all datasets)

| m | Open | D-sub-R NO-GO / GO | P3 NO-GO / GO | E0-G NO-GO / GO | PORT NO-GO / GO | P3+ NO-GO / GO | M-max NO-GO / GO |
|---|---|---|---|---|---|---|---|
| 20 | 150 | 119 / 8 | 45 / 6 | 8 / 0 | 5 / 0 | 3 / 2 | 2 / 0 |
| 22 | 150 | 110 / 7 | 42 / 5 | 11 / 0 | 17 / 0 | 3 / 0 | 1 / 0 |
| 24 | 142 | 102 / 3 | 34 / 2 | 8 / 0 | 11 / 0 | 5 / 0 | 2 / 1 |
| 26 | 144 | 93 / 4 | 30 / 3 | 1 / 0 | 9 / 0 | 5 / 0 | 0 / 0 |
| 28 | 143 | 84 / 7 | 30 / 4 | 0 / 1 | 8 / 0 | 3 / 0 | 4 / 0 |
| 30 | 144 | 74 / 5 | 29 / 3 | 0 / 0 | 4 / 2 | 3 / 1 | 4 / 0 |
| 32 | 140 | 64 / 5 | 26 / 2 | 1 / 0 | 5 / 0 | 3 / 0 | 0 / 0 |
| 50 | 142 | 36 / 7 | 14 / 7 | not programmed | 2 / 0 | 0 / 0 | 2 / 3 |
| 100 | 141 | 22 / 5 | 10 / 3 | not programmed | 1 / 1 | 4 / 0 | 0 / 2 |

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
| australian | D-sub-R vs E0-G | - | 1 | 1 | 0 | 2 |
| australian | PORT vs E0-G | not programmed | - | - | - | - |
| australian | D-sub-R vs P3+ | 0.097 | 4 | 0 | 0 | 4 |
| australian | D-sub-R vs M-max | 0.222 | 1 | 0 | 0 | 1 |
| polish | D-sub-R vs E0-G | 0.900 | 1 | 7 | 0 | 8 |
| polish | PORT vs E0-G | 0.900 | 0 | 1 | 0 | 1 |
| polish | D-sub-R vs P3+ | 0.313 | 13 | 5 | 0 | 18 |
| polish | D-sub-R vs M-max | 0.513 | 4 | 2 | 0 | 6 |
| bank | D-sub-R vs E0-G | -0.246 | 3 | 2 | 4 | 9 |
| bank | PORT vs E0-G | -0.032 | 1 | 0 | 0 | 1 |
| bank | D-sub-R vs P3+ | 0.217 | 0 | 0 | 0 | 0 |
| bank | D-sub-R vs M-max | 0.217 | 0 | 5 | 0 | 5 |
| adult | D-sub-R vs E0-G | 0.255 | 0 | 2 | 1 | 3 |
| adult | PORT vs E0-G | not programmed | - | - | - | - |
| adult | D-sub-R vs P3+ | 0.313 | 0 | 3 | 0 | 3 |
| adult | D-sub-R vs M-max | 0.313 | 0 | 4 | 0 | 4 |
| spambase | D-sub-R vs E0-G | 0.250 | 2 | 1 | 0 | 3 |
| spambase | PORT vs E0-G | not programmed | - | - | - | - |
| spambase | D-sub-R vs P3+ | 0.250 | 2 | 1 | 0 | 3 |
| spambase | D-sub-R vs M-max | 0.000 | 4 | 0 | 0 | 4 |
| magic | D-sub-R vs E0-G | -0.257 | 0 | 0 | 4 | 4 |
| magic | PORT vs E0-G | not programmed | - | - | - | - |
| magic | D-sub-R vs P3+ | 0.115 | 0 | 0 | 0 | 0 |
| magic | D-sub-R vs M-max | 0.115 | 0 | 0 | 0 | 0 |
| aps | D-sub-R vs E0-G | not programmed | - | - | - | - |
| aps | PORT vs E0-G | not programmed | - | - | - | - |
| aps | D-sub-R vs P3+ | not programmed | - | - | - | - |
| aps | D-sub-R vs M-max | not programmed | - | - | - | - |
| shoppers | D-sub-R vs E0-G | 0.393 | 1 | 1 | 0 | 2 |
| shoppers | PORT vs E0-G | not programmed | - | - | - | - |
| shoppers | D-sub-R vs P3+ | 0.506 | 0 | 11 | 0 | 11 |
| shoppers | D-sub-R vs M-max | 0.506 | 0 | 10 | 0 | 10 |
| phishing | D-sub-R vs E0-G | not programmed | - | - | - | - |
| phishing | PORT vs E0-G | not programmed | - | - | - | - |
| phishing | D-sub-R vs P3+ | - | 2 | 1 | 0 | 3 |
| phishing | D-sub-R vs M-max | 0.548 | 0 | 0 | 0 | 0 |
| churn | D-sub-R vs E0-G | - | 0 | 1 | 0 | 1 |
| churn | PORT vs E0-G | not programmed | - | - | - | - |
| churn | D-sub-R vs P3+ | - | 0 | 4 | 0 | 4 |
| churn | D-sub-R vs M-max | - | 0 | 1 | 0 | 1 |
| htru2 | D-sub-R vs E0-G | not programmed | - | - | - | - |
| htru2 | PORT vs E0-G | not programmed | - | - | - | - |
| htru2 | D-sub-R vs P3+ | not programmed | - | - | - | - |
| htru2 | D-sub-R vs M-max | not programmed | - | - | - | - |
| nomao | D-sub-R vs E0-G | 0.312 | 2 | 3 | 0 | 5 |
| nomao | PORT vs E0-G | 0.625 | 1 | 0 | 0 | 1 |
| nomao | D-sub-R vs P3+ | 0.448 | 0 | 1 | 0 | 1 |
| nomao | D-sub-R vs M-max | 0.448 | 0 | 6 | 0 | 6 |

## Repetitions (Section 9.5)

| Method | Repeated | Same counted outcome | Median time ratio | PORT engine changed |
|---|---|---|---|---|

## Composition of the open queries by guarantee (Section 11.9)

- GO with a checked rule: 55
- NO-GO only by complete enumeration: 15
- NO-GO with a verified proof: 708
- unknown: 518

## Proof time against m (Section 11.10)

Fixed-effect slope of log2 T- on m, right-censored at 600 s; cohort: open P and R queries whose truth is NO-GO at the cut-off; interval from paired blocks (dataset, rho, cell seed), only with six blocks or more.

| Method | m range | Families | Queries | Censored | Slope | Decided only | Sensitivity | Interval | Blocks | Unknown truth / open |
|---|---|---|---|---|---|---|---|---|---|---|
| D-sub-R | all | 79 | 500 | 4 | 0.09 (descriptive only) | 0.09 | 0.13 | - | 53 | 443 / 995 |
| P3 | all | 31 | 233 | 36 | 0.11 (descriptive only) | 0.06 | 0.12 | - | 53 | 443 / 995 |
| PORT | all | 3 | 8 | 0 | 0.03 (descriptive only) | 0.03 | 0.04 | - | 33 | 443 / 995 |
| P3+ | all | 4 | 11 | 0 | 0.02 (descriptive only) | 0.02 | 0.02 | - | 24 | 443 / 995 |
| M-max | all | 1 | 2 | 0 | 0.82 (descriptive only) | 0.82 | 0.82 | - | 27 | 443 / 995 |
| D-sub-R | <= 32 | 79 | 452 | 3 | 0.31 (descriptive only) | 0.30 | 0.35 | - | 53 | 285 / 780 |
| E0-G | <= 32 | 3 | 6 | 0 | 1.05 (descriptive only) | 1.05 | 1.05 | - | 27 | 285 / 780 |

## Frontier of 600 s by group (Section 11.10)

| Dataset | Rep | rho | D-sub-R | P3 | E0-G | PORT | P3+ | M-max |
|---|---|---|---|---|---|---|---|---|
| adult | B | 1 | 28 (first failure 30) | below 20 (first failure 20) | complete coverage up to 24 | not programmed | below 24 (first failure 24) | below 22 (first failure 22) |
| adult | B | 5 | 24 (first failure 26) | below 20 (first failure 20) | 24 (first failure 30) | below 30 (first failure 30) | below 24 (first failure 24) | not programmed |
| adult | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| adult | P | 1 | below 20 (first failure 20) | below 20 (first failure 20) | below 30 (first failure 30) | 20 (first failure 28) | below 24 (first failure 24) | below 22 (first failure 22) |
| adult | P | 5 | below 20 (first failure 20) | below 20 (first failure 20) | 20 (first failure 26) | not programmed | below 20 (first failure 20) | below 26 (first failure 26) |
| adult | P | 20 | 50 (first failure 100) | below 20 (first failure 20) | below 26 (first failure 26) | complete coverage up to 24 | below 20 (first failure 20) | below 22 (first failure 22) |
| adult | R | 1 | below 20 (first failure 20) | below 20 (first failure 20) | not programmed | 22 (first failure 32) | not programmed | below 20 (first failure 20) |
| adult | R | 5 | below 20 (first failure 20) | below 20 (first failure 20) | below 24 (first failure 24) | below 100 (first failure 100) | below 20 (first failure 20) | below 24 (first failure 24) |
| adult | R | 20 | 50 (first failure 100) | below 20 (first failure 20) | below 32 (first failure 32) | complete coverage up to 20 | not programmed | below 20 (first failure 20) |
| aps | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | B | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | P | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | P | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | P | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| aps | R | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| australian | B | 1 | complete coverage up to 100 | complete coverage up to 100 | not programmed | complete coverage up to 30 | not programmed | complete coverage up to 50 |
| australian | B | 5 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 32 | complete coverage up to 100 | complete coverage up to 32 | complete coverage up to 50 |
| australian | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| australian | P | 1 | complete coverage up to 100 | 50 (first failure 100) | not programmed | not programmed | complete coverage up to 20 | complete coverage up to 100 |
| australian | P | 5 | complete coverage up to 28 | complete coverage up to 28 | not programmed | not programmed | not programmed | not programmed |
| australian | P | 20 | 32 (first failure 50) | 50 (first failure 100) | not programmed | complete coverage up to 24 | complete coverage up to 22 | not programmed |
| australian | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| australian | R | 5 | complete coverage up to 26 | complete coverage up to 26 | not programmed | not programmed | not programmed | not programmed |
| australian | R | 20 | 32 (first failure 50) | 32 (first failure 50) | 22 (first failure 30) | complete coverage up to 30 | 30 (first failure 100) | complete coverage up to 28 |
| bank | B | 1 | 50 (first failure 100) | 50 (first failure 100) | not programmed | not programmed | not programmed | below 100 (first failure 100) |
| bank | B | 5 | 26 (first failure 28) | below 20 (first failure 20) | not programmed | complete coverage up to 24 | not programmed | below 22 (first failure 22) |
| bank | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| bank | P | 1 | 30 (first failure 32) | below 20 (first failure 20) | below 26 (first failure 26) | 22 (first failure 100) | below 100 (first failure 100) | below 20 (first failure 20) |
| bank | P | 5 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 28) | 22 (first failure 26) | below 22 (first failure 22) | below 24 (first failure 24) |
| bank | P | 20 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 28) | below 32 (first failure 32) | below 20 (first failure 20) | below 20 (first failure 20) |
| bank | R | 1 | 28 (first failure 30) | below 20 (first failure 20) | 22 (first failure 30) | 24 (first failure 100) | not programmed | below 22 (first failure 22) |
| bank | R | 5 | below 20 (first failure 20) | below 20 (first failure 20) | not programmed | below 26 (first failure 26) | below 50 (first failure 50) | below 32 (first failure 32) |
| bank | R | 20 | below 20 (first failure 20) | below 20 (first failure 20) | 20 (first failure 30) | 22 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |
| churn | B | 1 | 32 (first failure 100) | complete coverage up to 100 | not programmed | below 100 (first failure 100) | not programmed | complete coverage up to 30 |
| churn | B | 5 | complete coverage up to 32 | 24 (first failure 26) | not programmed | not programmed | below 26 (first failure 26) | complete coverage up to 20 |
| churn | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| churn | P | 1 | below 30 (first failure 30) | below 30 (first failure 30) | not programmed | not programmed | not programmed | not programmed |
| churn | P | 5 | complete coverage up to 32 | below 20 (first failure 20) | not programmed | complete coverage up to 26 | below 22 (first failure 22) | not programmed |
| churn | P | 20 | 28 (first failure 30) | below 20 (first failure 20) | not programmed | complete coverage up to 22 | below 22 (first failure 22) | not programmed |
| churn | R | 1 | below 30 (first failure 30) | below 30 (first failure 30) | not programmed | not programmed | not programmed | below 30 (first failure 30) |
| churn | R | 5 | complete coverage up to 30 | below 20 (first failure 20) | below 28 (first failure 28) | not programmed | not programmed | not programmed |
| churn | R | 20 | 28 (first failure 30) | below 20 (first failure 20) | complete coverage up to 28 | not programmed | not programmed | below 24 (first failure 24) |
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
| magic | P | 20 | 20 (first failure 22) | below 20 (first failure 20) | 24 (first failure 28) | not programmed | below 22 (first failure 22) | below 100 (first failure 100) |
| magic | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| magic | R | 20 | 20 (first failure 22) | below 20 (first failure 20) | below 28 (first failure 28) | below 30 (first failure 30) | below 26 (first failure 26) | below 22 (first failure 22) |
| nomao | B | 1 | 24 (first failure 26) | below 20 (first failure 20) | complete coverage up to 26 | 26 (first failure 32) | below 20 (first failure 20) | below 24 (first failure 24) |
| nomao | B | 5 | 32 (first failure 50) | below 20 (first failure 20) | not programmed | 32 (first failure 100) | 24 (first failure 26) | below 22 (first failure 22) |
| nomao | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| nomao | P | 1 | below 20 (first failure 20) | below 20 (first failure 20) | not programmed | complete coverage up to 20 | not programmed | below 20 (first failure 20) |
| nomao | P | 5 | 24 (first failure 26) | below 20 (first failure 20) | below 32 (first failure 32) | 24 (first failure 50) | below 50 (first failure 50) | below 22 (first failure 22) |
| nomao | P | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| nomao | R | 1 | below 20 (first failure 20) | below 20 (first failure 20) | complete coverage up to 22 | 26 (first failure 32) | below 24 (first failure 24) | below 50 (first failure 50) |
| nomao | R | 5 | 30 (first failure 32) | below 20 (first failure 20) | 22 (first failure 30) | complete coverage up to 28 | below 50 (first failure 50) | below 20 (first failure 20) |
| nomao | R | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| phishing | B | 1 | 32 (first failure 50) | 22 (first failure 24) | not programmed | below 50 (first failure 50) | 20 (first failure 30) | complete coverage up to 24 |
| phishing | B | 5 | 32 (first failure 50) | below 20 (first failure 20) | complete coverage up to 20 | complete coverage up to 22 | 26 (first failure 30) | below 28 (first failure 28) |
| phishing | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| phishing | P | 1 | 24 (first failure 26) | below 20 (first failure 20) | not programmed | not programmed | not programmed | below 50 (first failure 50) |
| phishing | P | 5 | 26 (first failure 28) | below 20 (first failure 20) | not programmed | below 28 (first failure 28) | not programmed | not programmed |
| phishing | P | 20 | complete coverage up to 100 | complete coverage up to 100 | not programmed | not programmed | not programmed | not programmed |
| phishing | R | 1 | 50 (first failure 100) | below 20 (first failure 20) | not programmed | below 100 (first failure 100) | below 100 (first failure 100) | not programmed |
| phishing | R | 5 | 24 (first failure 26) | below 20 (first failure 20) | not programmed | below 50 (first failure 50) | below 32 (first failure 32) | below 20 (first failure 20) |
| phishing | R | 20 | complete coverage up to 100 | 24 (first failure 26) | not programmed | not programmed | complete coverage up to 100 | not programmed |
| polish | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| polish | B | 5 | complete coverage up to 100 | complete coverage up to 100 | complete coverage up to 20 | not programmed | complete coverage up to 100 | complete coverage up to 50 |
| polish | B | 20 | 50 (first failure 100) | 28 (first failure 30) | 22 (first failure 32) | complete coverage up to 28 | not programmed | complete coverage up to 50 |
| polish | P | 1 | complete coverage up to 100 | complete coverage up to 100 | below 32 (first failure 32) | complete coverage up to 28 | complete coverage up to 100 | not programmed |
| polish | P | 5 | 50 (first failure 100) | 24 (first failure 26) | complete coverage up to 24 | complete coverage up to 50 | below 50 (first failure 50) | below 22 (first failure 22) |
| polish | P | 20 | 32 (first failure 50) | 22 (first failure 24) | below 28 (first failure 28) | complete coverage up to 30 | 22 (first failure 50) | not programmed |
| polish | R | 1 | complete coverage up to 100 | 32 (first failure 50) | below 30 (first failure 30) | complete coverage up to 50 | complete coverage up to 30 | complete coverage up to 30 |
| polish | R | 5 | 32 (first failure 50) | 20 (first failure 22) | below 32 (first failure 32) | complete coverage up to 28 | below 28 (first failure 28) | below 50 (first failure 50) |
| polish | R | 20 | 32 (first failure 50) | below 20 (first failure 20) | not programmed | complete coverage up to 28 | 24 (first failure 50) | complete coverage up to 28 |
| shoppers | B | 1 | 30 (first failure 32) | below 20 (first failure 20) | 24 (first failure 32) | not programmed | not programmed | below 24 (first failure 24) |
| shoppers | B | 5 | 28 (first failure 30) | below 20 (first failure 20) | below 32 (first failure 32) | complete coverage up to 30 | 20 (first failure 22) | below 20 (first failure 20) |
| shoppers | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| shoppers | P | 1 | 20 (first failure 22) | below 20 (first failure 20) | complete coverage up to 24 | 22 (first failure 50) | below 24 (first failure 24) | below 24 (first failure 24) |
| shoppers | P | 5 | 24 (first failure 26) | below 20 (first failure 20) | below 26 (first failure 26) | 24 (first failure 100) | below 20 (first failure 20) | below 26 (first failure 26) |
| shoppers | P | 20 | 32 (first failure 50) | below 20 (first failure 20) | not programmed | 22 (first failure 50) | below 24 (first failure 24) | below 24 (first failure 24) |
| shoppers | R | 1 | 24 (first failure 26) | below 20 (first failure 20) | not programmed | complete coverage up to 22 | below 20 (first failure 20) | below 50 (first failure 50) |
| shoppers | R | 5 | 22 (first failure 24) | below 20 (first failure 20) | below 26 (first failure 26) | below 30 (first failure 30) | below 22 (first failure 22) | below 20 (first failure 20) |
| shoppers | R | 20 | 32 (first failure 50) | below 20 (first failure 20) | not programmed | complete coverage up to 24 | below 20 (first failure 20) | below 20 (first failure 20) |
| spambase | B | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | B | 5 | complete coverage up to 26 | complete coverage up to 26 | not programmed | not programmed | not programmed | not programmed |
| spambase | B | 20 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | P | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | P | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | P | 20 | complete coverage up to 100 | 32 (first failure 50) | complete coverage up to 20 | complete coverage up to 28 | complete coverage up to 24 | complete coverage up to 30 |
| spambase | R | 1 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | R | 5 | no open queries | no open queries | no open queries | no open queries | no open queries | no open queries |
| spambase | R | 20 | complete coverage up to 100 | 30 (first failure 32) | 24 (first failure 32) | complete coverage up to 100 | 28 (first failure 30) | complete coverage up to 24 |

## GO by representation, paired by grid cell (Section 11.12; descriptive)

Unit: grid cell (dataset, cell seed, m, rho) present in B, P and R with the same K. Truth reading: verdict established at the cut-off by any source (screening, checked GO rule, verified proof, complete enumeration). Operational reading: counted outcome within 600 s of any programmed method, plus the immediate classes of the screening. Not part of the confirmatory test; it says nothing about generalization outside the audit sample, and choosing the representation after seeing which one gives GO is a different decision rule from fixing one in advance.

### Reading: truth

Cells: 972 (K different across representations: 0; cells without the three representations: 0).

| Representation | GO | NO-GO | Unknown | GO share (bounds) |
|---|---|---|---|---|
| B | 219 | 678 | 75 | 22.5% to 30.2% |
| P | 265 | 489 | 218 | 27.3% to 49.7% |
| R | 276 | 471 | 225 | 28.4% to 51.5% |

| Pair | only first | only second | both | neither | some unknown |
|---|---|---|---|---|---|
| B x P | 0 | 43 | 216 | 488 | 225 |
| B x R | 0 | 54 | 217 | 471 | 230 |
| P x R | 3 | 12 | 256 | 454 | 247 |

GO in at least one representation: 286; GO in P or R but not in B: 67; NO-GO in all three: 454.

| Dataset | Cells | GO share B | GO share P | GO share R |
|---|---|---|---|---|
| australian | 81 | 43-43% | 67-67% | 74-75% |
| polish | 81 | 0-2% | 0-5% | 0-10% |
| bank | 81 | 0-16% | 1-72% | 0-74% |
| adult | 81 | 0-27% | 2-68% | 0-68% |
| spambase | 81 | 67-67% | 67-67% | 67-67% |
| magic | 81 | 67-67% | 68-91% | 68-96% |
| aps | 81 | 0-0% | 0-0% | 0-0% |
| shoppers | 81 | 0-19% | 0-48% | 0-49% |
| phishing | 81 | 35-42% | 32-47% | 48-58% |
| churn | 81 | 57-57% | 83-88% | 79-86% |
| htru2 | 81 | 0-0% | 0-0% | 0-0% |
| nomao | 81 | 2-23% | 7-44% | 5-35% |

### Reading: operational, 600 s

Cells: 972 (K different across representations: 0; cells without the three representations: 0).

| Representation | GO | NO-GO | Unknown | GO share (bounds) |
|---|---|---|---|---|
| B | 219 | 677 | 76 | 22.5% to 30.3% |
| P | 265 | 486 | 221 | 27.3% to 50.0% |
| R | 276 | 470 | 226 | 28.4% to 51.6% |

| Pair | only first | only second | both | neither | some unknown |
|---|---|---|---|---|---|
| B x P | 0 | 43 | 216 | 486 | 227 |
| B x R | 0 | 54 | 217 | 470 | 231 |
| P x R | 3 | 12 | 256 | 453 | 248 |

GO in at least one representation: 286; GO in P or R but not in B: 67; NO-GO in all three: 453.


## Solver diagnostics (Section 8.4)

| Method | Runs | Stop reasons | Median presolve (s) | Median root (s) | Median nodes |
|---|---|---|---|---|---|
| P3 | 1366 | {'TIME_LIMIT': 1060, 'INFEASIBLE': 270, 'OPTIMAL': 36} | 0.00 | 0.00 | 150 |
| P3+ | 120 | {'TIME_LIMIT': 88, 'INFEASIBLE': 29, 'OPTIMAL': 3} | 0.04 | 0.02 | 99 |
| M-max | 116 | {'TIME_LIMIT': 95, 'BestObjStop': 6, 'BestBdStop': 15} | 0.17 | 0.36 | 7082 |
