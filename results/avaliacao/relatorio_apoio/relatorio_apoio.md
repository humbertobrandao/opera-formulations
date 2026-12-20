# Support blocks of the final evaluation (specification 011)

_Campaign `ablacoes`: controle/cronometrada 12/12, medida/cronometrada 1336/1336._

## Ablations (Section 11.2)

Open P and R queries of the evaluation datasets with m in {20, 26, 32}; D-sub-R is the run of the main block on the same queries. NO-GO within 600 s with a VALIDO proof.

| Configuration | m = 20 | m = 26 | m = 32 | Total | GO | Lost vs D-sub-R | Gained vs D-sub-R | Median nodes (both NO-GO) | Median T- ratio (both NO-GO) |
|---|---|---|---|---|---|---|---|---|---|
| D-sub-R (main block) | 87/115 | 65/111 | 45/108 | 197/334 | 8 | - | - | - | - |
| D-sub-R-sem-poda | 21/115 | 9/111 | 3/108 | 33/334 | 4 | 164 | 0 | 12925 | 616.95 |
| D-sub-R-fluxo-zero | 87/115 | 65/111 | 45/108 | 197/334 | 8 | 0 | 0 | 196 | 0.90 |
| D-sub-BR0 | 86/115 | 62/111 | 37/108 | 185/334 | 8 | 12 | 0 | 293 | 1.42 |
| D-sub-R-BR1 | 77/115 | 62/111 | 43/108 | 182/334 | 9 | 15 | 0 | 94 | 1.48 |

Controls: D-sub-BR0 NO-GO (expected NO-GO); D-sub-R-BR1 NO-GO (expected NO-GO); D-sub-R-fluxo-zero NO-GO (expected NO-GO); D-sub-R-sem-poda INCONCLUSIVO (expected NO-GO); D-sub-BR0 NO-GO (expected NO-GO); D-sub-R-BR1 NO-GO (expected NO-GO); D-sub-R-fluxo-zero NO-GO (expected NO-GO); D-sub-R-sem-poda INCONCLUSIVO (expected NO-GO); D-sub-BR0 GO (expected GO); D-sub-R-BR1 GO (expected GO); D-sub-R-fluxo-zero GO (expected GO); D-sub-R-sem-poda GO (expected GO)
Test 16 on the records: no violation. Conflicts GO against NO-GO: 0.

_Campaign `certificados-raiz`: medida/nao_cronometrada 897/897._

## Root certificates of the immediate NO-GO (Section 11.9)

Planned: 897 queries; records: 897; VALIDO: 897; outcomes {('NO-GO', 'VALIDO', None): 897}.
Time to the checked proof: median 0.05 s, maximum 1.509594477713108 s; leaves per certificate: {1: 897} pair leaves.

_Campaign `mecanismo`: medida/cronometrada 720/720._

## Mechanism sample (Section 11.3)

Regions with a record: 720; concluded within 7200 s: 664; not concluded: 56 (step: {'tempo_total': 52, 'max_regiao': 4}; dataset: {'adult': 17, 'nomao': 16, 'magic': 9, 'bank': 14}). The same rule applies to the regions measured before the limit (PO-D64): total time above 7200 s means not concluded. Median region time among the concluded: 660.7 s. Everything below uses the concluded regions only.

Concluded regions: 664. Closed: bound <= K. The flow stops at the target for 'closed'; its value is attributed only when taken to the maximum. LP: cutting planes with Gurobi, 600 s; the comparison of values is conditioned on the LP ending within its 600 s.

| Rep | Bound | Regions | Closed | Median time (s) |
|---|---|---|---|---|
| P | H_int | 354 | 150 | 0.000 |
| P | H_par restricted | 354 | 241 | 0.002 |
| P | H_par complete | 354 | 242 | 0.007 |
| P | H_LP3 | 354 | 211 | 600.825 |
| R | H_int | 310 | 91 | 0.000 |
| R | H_par restricted | 310 | 209 | 0.001 |
| R | H_par complete | 310 | 211 | 0.006 |
| R | H_LP3 | 310 | 180 | 601.490 |

LP ended in 194 of 664 regions. In those: closed by both 94, only by the LP 16, only by the pair bound (complete network) 0; median H_par - H_LP3 16.2; time LP / pair bound: ratio of medians 75187.11135530002, median of paired ratios 112970.37 (n = 194).
Restricted against complete network: closed only by the restricted 0, only by the complete 3 (strength lost by the restriction); median time saved per region 0.001 s.
Inherited path: median cost 0.004 s; median marginal cost of the last child 0.0004 s.
Region maximum by the sub-MIP (60 s): optimal in 258 of 664.

_Campaign `apoio`: controle/cronometrada 6/6, medida/cronometrada 810/810._

_Records closed by a crashed worker before the run (`processo_encerrado`): 36; replaced by the rerun of the same job in campaign `apoio-orfaos`: 36._

## Support blocks: D-sub-R and P3, 600 s (Sections 11.4, 11.6, 11.7, 11.8)

### escala

| Group | Queries | GO imm. | NO-GO imm. | Open | Incomplete | D-sub-R NO-GO / GO | P3 NO-GO / GO |
|---|---|---|---|---|---|---|---|
| sint_n1000_c02 20 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n1000_c02 50 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n1000_c02 100 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n1000_c02 200 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n1000_c08 20 | 6 | 0 | 0 | 6 | 0 | 6 / 0 | 6 / 0 |
| sint_n1000_c08 50 | 6 | 0 | 0 | 6 | 0 | 6 / 0 | 0 / 0 |
| sint_n1000_c08 100 | 6 | 1 | 0 | 5 | 0 | 2 / 0 | 0 / 0 |
| sint_n1000_c08 200 | 6 | 0 | 0 | 6 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c02 20 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c02 50 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c02 100 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c02 200 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c08 20 | 6 | 0 | 0 | 6 | 0 | 6 / 0 | 0 / 0 |
| sint_n16000_c08 50 | 6 | 0 | 0 | 6 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c08 100 | 6 | 0 | 0 | 6 | 0 | 0 / 0 | 0 / 0 |
| sint_n16000_c08 200 | 6 | 0 | 0 | 6 | 0 | 0 / 0 | 0 / 0 |
| sint_n4000_c02 20 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n4000_c02 50 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n4000_c02 100 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n4000_c02 200 | 6 | 6 | 0 | 0 | 0 | 0 / 0 | 0 / 0 |
| sint_n4000_c08 20 | 6 | 0 | 0 | 6 | 0 | 6 / 0 | 0 / 0 |
| sint_n4000_c08 50 | 6 | 0 | 0 | 6 | 0 | 6 / 0 | 0 / 0 |
| sint_n4000_c08 100 | 6 | 0 | 0 | 6 | 0 | 0 / 0 | 0 / 0 |
| sint_n4000_c08 200 | 6 | 0 | 0 | 6 | 0 | 0 / 0 | 0 / 0 |

### pool_heterogeneo

| Group | Queries | GO imm. | NO-GO imm. | Open | Incomplete | D-sub-R NO-GO / GO | P3 NO-GO / GO |
|---|---|---|---|---|---|---|---|
| adult B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| adult P | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 0 / 0 |
| adult R | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 0 / 0 |
| aps B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| aps P | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| aps R | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| australian B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| australian P | 3 | 0 | 0 | 3 | 0 | 3 / 0 | 3 / 0 |
| australian R | 3 | 0 | 0 | 3 | 0 | 3 / 0 | 3 / 0 |
| bank B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| bank P | 3 | 0 | 0 | 3 | 0 | 3 / 0 | 0 / 0 |
| bank R | 3 | 0 | 0 | 3 | 0 | 3 / 0 | 0 / 0 |
| churn B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| churn P | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 2 / 0 |
| churn R | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 2 / 0 |
| htru2 B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| htru2 P | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| htru2 R | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| magic B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| magic P | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 0 / 0 |
| magic R | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 0 / 0 |
| nomao B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| nomao P | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| nomao R | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| phishing B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| phishing P | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| phishing R | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| polish B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| polish P | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| polish R | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| shoppers B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| shoppers P | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 0 / 0 |
| shoppers R | 3 | 0 | 1 | 2 | 0 | 2 / 0 | 1 / 0 |
| spambase B | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| spambase P | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |
| spambase R | 3 | 0 | 3 | 0 | 0 | 0 / 0 | 0 / 0 |

### sensibilidade

| Group | Queries | GO imm. | NO-GO imm. | Open | Incomplete | D-sub-R NO-GO / GO | P3 NO-GO / GO |
|---|---|---|---|---|---|---|---|
| margem=0 ref=h0 D=1000 | 108 | 102 | 6 | 0 | 0 | 0 / 0 | 0 / 0 |
| margem=1/100 ref=h0 D=10 | 103 | 31 | 24 | 48 | 0 | 29 / 4 | 6 / 3 |
| margem=1/100 ref=h0 D=100 | 102 | 26 | 29 | 47 | 0 | 31 / 1 | 9 / 1 |
| margem=1/100 ref=pool D=1000 | 106 | 9 | 36 | 61 | 0 | 47 / 1 | 14 / 1 |
| margem=1/20 ref=h0 D=1000 | 108 | 0 | 100 | 8 | 0 | 8 / 0 | 4 / 0 |

### suplemento

| Group | Queries | GO imm. | NO-GO imm. | Open | Incomplete | D-sub-R NO-GO / GO | P3 NO-GO / GO |
|---|---|---|---|---|---|---|---|
| B | 32 | 0 | 0 | 32 | 0 | 31 / 0 | 5 / 0 |
| P | 56 | 0 | 0 | 56 | 0 | 26 / 0 | 10 / 0 |
| R | 54 | 0 | 0 | 54 | 0 | 25 / 0 | 5 / 0 |

Controls: D-sub-R NO-GO (expected NO-GO); P3 INCONCLUSIVO (expected NO-GO); D-sub-R NO-GO (expected NO-GO); P3 INCONCLUSIVO (expected NO-GO); D-sub-R GO (expected GO); P3 INCONCLUSIVO (expected GO)

_Campaign `desenvolvimento`: controle/cronometrada 9/9, medida/cronometrada 1113/1113._

## Development block, frozen configuration (Section 11.11; descriptive)

| Dataset | Rep | Open | D-sub-R | P3 | E0-G | PORT | P3+ | M-max |
|---|---|---|---|---|---|---|---|---|
| german | B | 13 | 76.9% | 84.6% | 88.9% | 76.9% | 84.6% | 84.6% |
| german | P | 27 | 70.4% | 14.8% | 54.2% | 70.4% | 14.8% | 3.7% |
| german | R | 27 | 70.4% | 3.7% | 60.9% | 70.4% | 0.0% | 7.4% |
| taiwan | B | 25 | 56.0% | 0.0% | 71.4% | 56.0% | 0.0% | 0.0% |
| taiwan | P | 47 | 21.3% | 0.0% | 43.6% | 44.7% | 0.0% | 0.0% |
| taiwan | R | 52 | 19.2% | 0.0% | 28.6% | 32.7% | 0.0% | 0.0% |

| m | Open | D-sub-R NO-GO / GO | P3 NO-GO / GO | E0-G NO-GO / GO | PORT NO-GO / GO | P3+ NO-GO / GO | M-max NO-GO / GO |
|---|---|---|---|---|---|---|---|
| 20 | 24 | 17 / 1 | 5 / 0 | 23 / 1 | 23 / 1 | 4 / 1 | 4 / 1 |
| 22 | 24 | 16 / 2 | 2 / 0 | 22 / 2 | 22 / 2 | 2 / 0 | 1 / 1 |
| 24 | 24 | 16 / 2 | 1 / 0 | 15 / 3 | 18 / 3 | 1 / 0 | 1 / 2 |
| 26 | 22 | 12 / 0 | 1 / 0 | 10 / 1 | 15 / 1 | 1 / 0 | 1 / 0 |
| 28 | 21 | 8 / 1 | 1 / 0 | 6 / 2 | 9 / 2 | 1 / 0 | 1 / 1 |
| 30 | 23 | 6 / 2 | 2 / 0 | 2 / 3 | 6 / 3 | 2 / 1 | 2 / 1 |
| 32 | 20 | 6 / 1 | 2 / 0 | 1 / 1 | 6 / 1 | 2 / 0 | 2 / 1 |
| 50 | 16 | 1 / 1 | 2 / 0 | 0 / 0 | 1 / 1 | 2 / 1 | 2 / 3 |
| 100 | 17 | 0 / 0 | 0 / 2 | 0 / 0 | 0 / 0 | 0 / 2 | 0 / 6 |

Controls: E0-G NO-GO (expected NO-GO); D-sub-R NO-GO (expected NO-GO); PORT NO-GO (expected NO-GO); E0-G NO-GO (expected NO-GO); D-sub-R NO-GO (expected NO-GO); PORT NO-GO (expected NO-GO); E0-G GO (expected GO); D-sub-R GO (expected GO); PORT GO (expected GO)
Failures other than the time limit: none.

