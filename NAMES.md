# Method names: campaign labels and paper names

The code, the tests, `CAMPAIGN.md`, the run records and the certificates use
the campaign labels below. They are the values of the field `metodo` in every
run record, and they do not change. The paper (text, appendices,
supplementary material, tables and figures) uses only the paper names. This
file is the single equivalence between the two. Reports produced by this
repository keep the campaign labels and print this table at the top.

## Methods of the final evaluation

| `metodo` in the records | Name in the paper | What it is |
|---|---|---|
| `D-sub-R` | REBOUND | The proposed algorithm (REgional-order Branch-and-bOUND) in its working configuration: BR0 branching and the restriction of positives with lambda = 1.4. Earlier configurations of the same algorithm carry the label `D-sub` and its variants (see the pilot labels below) |
| `P3` | MIP-FEAS | Integer feasibility formulation with covering inequalities generated at each integer candidate; reference of the confirmatory test |
| `P3+` | MIP-FEAS-CUT | The same formulation with cuts also separated at fractional points (root round before the search and separation during it) |
| `M-max` | MIP-MAX | Compact integer formulation that maximizes the utility, with stopping rules |
| `E0-G` | ENUM | Complete enumeration of the selections in Gray-code order, timed (run only with m <= 32) |
| `PORT` | SELECT | Selector: estimates the time of ENUM and of REBOUND and runs only the engine with the smaller estimate. The field `motor` of its records holds `E0-G`, `D-sub-R` or `amostra E0-G` (GO found by the estimation sample) |
| `SCREEN` | screening (no acronym) | Common query screening: immediate GO, immediate NO-GO or open query |

Symbol: the field and procedure names `LP3` and `H_LP3` in the code correspond
to H_LP in the paper (optimum of the linear relaxation of MIP-FEAS with all
covering inequalities, without the threshold constraint).

## Other labels of the final evaluation

| Label in the records | Where | Name in the paper | What it is |
|---|---|---|---|
| `E0-G-V` | campaign `verdade-avaliacao` | ENUM, untimed truth pass | The Gray-code enumeration without the 600 s limit, run only to establish the truth of open P and R queries with m <= 28; it enters no coverage |
| `SONDA` | timed campaigns | not reported | Load probe of a worker; it is not a method and enters no result |
| `bloco` = `principal` / `repeticao` | `plan.jsonl` of campaign `avaliacao` | main block / repetition sample | Block of a job; the run records collected before commit `3416f8a` do not carry it, so it is read from the plan by `job_id` |
| `papel` = `controle` / `medida` | plans and records | control / measured run | Control runs have a known expected verdict and gate the campaign |
| campaigns `triagem-avaliacao`, `avaliacao`, `avaliacao-orfaos`, `desenvolvimento`, `verdade-avaliacao` | `results/campaigns/` | screening, main block, reruns, development block, truth pass | Campaign names stay in the repository; the paper names the block, not the campaign |

The development block (`desenvolvimento`), the scale study, the heterogeneous
pool and the sensitivity study run the same labels as the main block
(`D-sub-R`, `P3`, `P3+`, `M-max`, `E0-G`, `PORT`) on other queries; their
paper names are the ones in the first table.

**Ablations (specification 011, Sections 5.6 and 11.2).** Each one changes
one component of `D-sub-R` (REBOUND); in the paper they are named by the
change, as variants of REBOUND.

| `metodo` in the records | In the paper | What changes |
|---|---|---|
| `D-sub-R-sem-poda` | REBOUND without regional pair pruning | No region is closed by the pair bound and no regional flow is computed |
| `D-sub-R-fluxo-zero` | REBOUND with flows from zero | Every regional flow starts from the zero flow instead of the flow inherited from the parent |
| `D-sub-BR0` | REBOUND without the restriction of positives | The same search with every positive profile |
| `D-sub-R-BR1` | REBOUND with strong branching (BR1) | BR1 branching instead of BR0, with the restriction |

| Label in the records | Where | In the paper | What it is |
|---|---|---|---|
| `CERT-RAIZ` | campaign of root certificates | certificate of an immediate NO-GO | The D-sub without the restriction of positives on an immediate NO-GO query, outside the clock; it closes at the root with one pair leaf checked by the verifier |

**Mechanism sample and support blocks (Sections 11.3 to 11.8).**

| Label in the records | Where | In the paper | What it is |
|---|---|---|---|
| `MECANISMO` | campaign `mecanismo` | mechanism sample | Bounds of one region of one matrix (H_int, pair bound on the restricted and on the complete network, H_LP, region maximum); no verdict |
| `bloco_apoio` = `escala` | queries of `results/apoio/queries.jsonl` | synthetic scale study | Pools `tipo_pool` = `sintetico`, datasets `sint_n<n>_c<c>` (for example `sint_n4000_c08`: n = 4,000, c = 0.8), generated and never stored |
| `bloco_apoio` = `pool_heterogeneo` | same | heterogeneous pool | `tipo_pool` = `heterogeneo`, 20 models of different families |
| `bloco_apoio` = `sensibilidade` | same | sensitivity | Labels end with `margem=0`, `margem=5/100`, `ref=pool` (V_pool = F(1) on the audited representation), or carry `D=10` or `D=100` |
| `bloco_apoio` = `suplemento` | same | supplement (proof of optimality) | Labels end with `K=U*`: K is the optimum found by the complete ENUM of the main block, so the answer is NO-GO |

These blocks run `D-sub-R` (REBOUND) and `P3` (MIP-FEAS).

## Labels of the pilots and earlier studies

`D-sub` (BR1, no restriction), `D-sub-sem-poda` (BR0 without regional
pruning and without the restriction; the pilot ablation), `D-sub-SPARSE`, `E0`, `E0-T`, `S0`,
`S1`, `S1-agressivo`, `CP-SAT`, `P3A`, `MX`, `PRIMAL-H6`, `SMOOTH`,
`SMOOTH-OPF`, `CORE-DIRECT`, `CORE-CERT`, `M1-*` to `M5-*`, `T-DANO-*`,
`T-FNI`, `T-MMAX`, `POOL-arvores`, `POOL-heterogeneo`, `DIAG-RAIZ` and
`DIAG-ESTRUTURA` belong to pilots, earlier studies, pool construction or
diagnostics. They do not appear in the paper and have no paper name.
