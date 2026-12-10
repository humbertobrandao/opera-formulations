# CAMPAIGN.md: frozen settings of the final evaluation

Specification 010 (`plano_experimentos_010.md`) with the revision of 27/11/2026. Frozen on 27/11/2026, before any run on the evaluation datasets. Any deviation is appended at the end, with its reason.

## Code and images

- Branch `infra-frontier`; the commit is the one of the merge that carries this file (recorded in every run as `commit`).
- Images `opera-formulations:highs` and `opera-formulations:gurobi` built from that commit; the image id is recorded in every run.

## Datasets

- Development (pilot and frontier pilot; not in the test): German, Taiwan.
- Evaluation (one run each): Australian, Polish, Bank Marketing, Adult, Spambase, MAGIC, APS, Online Shoppers, Phishing, Telco Churn, HTRU2, Nomao. Expensive error: FP for Spambase, MAGIC and Nomao; FN for the others (decision PO-D36).

## Grid and queries

- Representations B, P, R; m in {20, 22, 24, 26, 28, 30, 32, 50, 100} (the first m trees of the nested pool); rho in {1, 5, 20}; cell seeds 0, 1, 2: 243 cells per dataset.
- Query: reference h0, margin 1/100, D = 1000.
- W2 budget in evaluations of F: 126,270 (m = 20), 117,415 (m = 50), 109,050 (m = 100), calibrated in the pilot; linear interpolation in m for the other values (specification 010, Section 3.4).

## Methods of the main block (600 s each, one seed)

| Code | Role | Settings |
|---|---|---|
| D-sub-R | Method (confirmatory test) | BR0 branching; positives of lowest mean score whose capacity reaches 1.4 tau; verified proof inside the 600 s |
| P3 | Reference (chosen in the pilot by the rule of Section 8.5) | Gurobi 14.0.0, one thread |
| P3+ | Mandatory candidate | Fractional separation up to 2,047 nodes |
| M-max | Candidate | Gurobi 14.0.0, BestObjStop K + 1, BestBdStop K + 1/2 |
| E0-G | Exact baseline, descriptive | Gray-code enumeration, m <= 32 |
| PORT | Selector, descriptive | Probe with 32 dives and a 4,096-selection E0-G sample; the engine of the smaller estimate runs with the time left |

One seed per solver (revision of 27/11/2026, in place of three).

## Order and controls

- Controls first: the three development controls of the frontier pilot (two NO-GO, one GO), with E0-G, D-sub-R and PORT; a failed control writes STOP and the campaign ends.
- Order of the main jobs drawn with the seed given to `final-plan` (recorded in campaign.json); the same seed draws the 5% repetition sample.
- Six timed slots on the performance cores, at most two Gurobi sessions per license; probes and screening on the efficiency cores.

## Cut order, if the calendar does not fit before the licenses expire

Replaced by the contingency rule of the addendum below (PO-D44): no value of m leaves the main block.

## Addendum of 27/11/2026 (specification 011 revised after the external review, PO-D44, approved in PO-D45)

1. **Two phases.** Phase A, the confirmatory core: D-sub-R and P3 on every open query, every m, every dataset; never cut; it ends before phase B starts (the workers hold phase B until every phase A job is done). Phase B: E0-G (m <= 32), PORT, P3+, M-max. The order is drawn inside each phase; 5% of each phase is repeated inside the same phase, the solvers with seed 1. A repetition never replaces the original result; the PORT engine is recorded in both runs.
2. **Contingency rule.** The trigger is evaluated once, by `final-plan --start`, before the first timed run, from planned runs only: every planned run of the main block times 600 s (counted whole, a conservative reading of "the planned runs of the blocks that depend on Gurobi"), plus the ceilings of the other Gurobi blocks (development 186 h, mechanism 132 h, scale 48 h, heterogeneous pool 36 h, sensitivity 180 h, supplement 108 h), over 6 slots, plus 3 days, against 10/02/2027. Whole blocks are cut in the order supplement, sensitivity, scale, heterogeneous pool, development, M-max of the main block; beyond that the case goes back to Humberto. The truth pass uses no timed slot and leaves first if the efficiency cores cannot finish it. A run not programmed has no result: it is not INCONCLUSIVO, gets no 600 s and enters no coverage.
3. **Outcome and counting rules (Sections 9.2 and 9.3, `opf.analysis`).** A NO-GO counts when T- <= 600 s, with a valid verifier for the D-sub; a GO counts when T_any <= 600 s with a checked rule; the field `veredito` alone is never read. Every count, exclusivity and union is by distinct query_id; inside a stratum a query weighs the number of its labels (cells) in the stratum. Each report records the SHA-256 of `queries.jsonl` and of `truth_events.jsonl` and the cut-off date. A NO-GO only reported by a solver gives no truth event.
4. **Estimand of the confirmatory test.** Per dataset, the paired effect 1/2 sum over P and R of (C_D-sub-R - C_P3) of NO-GO coverage within 600 s; the signed-rank test reads the symmetry of these effects around zero over the panel of twelve datasets chosen by criteria; it is neither a test of the mean nor a count of wins. Ineligible datasets are reported with the reason.
5. **Proof time against m (Section 11.10).** Fixed-effect slope of log2 T- on m (families: dataset, representation, rho, cell seed), right-censored at 600 s, by maximum likelihood, on the open P and R queries whose truth is NO-GO at the cut-off (end of the main block, the repetition, the ablations and the truth pass); the decided-only slope and the sensitivity with the unknown-truth queries beside it. Interval by resampling paired blocks (dataset, rho, cell seed: both representations and every m), only with six blocks or more; descriptive only when more than a third of the queries has unknown truth.
6. **Frontier.** Per method and group (dataset, representation, rho), on the levels where the method was programmed: first level with a failure, frontier, levels without open queries; "below" for a failure at the first eligible level; "complete coverage up to the last level" when nothing fails.
7. **Truth pass.** E0-G without the 600 s limit, outside the clock, on the efficiency cores, in increasing m, on the P and R queries with m <= 28 that nobody decided (also for the development block).
8. **W2 above m = 100.** The budget of m = 100, 109,050 evaluations, without extrapolation.
9. **Restriction of positives.** Integer test 5 c >= 7 tau (1.4 = 7/5); total rule: every positive is kept when their capacity stays below. The commit 49a5806 compared in floating point (`cum >= factor * tau`); the integer test replaces it in this commit. Certificates use the indices of the whole problem; every GO is recomputed on every profile.
10. **Solver diagnostics.** Every P3, P3+ and M-max run writes the solver log (campaign folder `solver_logs/`) and records in `diagnostico`: parameters out of default, model size before and after presolve, initial pair constraints (P3), presolve and root times, root value, nodes, cuts and stop reason (BestObjStop, BestBdStop, TIME_LIMIT ...).
11. **Diagnostic of the reference (Section 10.9).** German and Taiwan, cell seed 0, P and R, rho = 20, m in {20, 26, 32}: 12 development queries, P3, P3+ and M-max at 600 s, 36 runs (`reference-diagnostic-plan` / `reference-diagnostic-report`), before the screening; it does not change the reference.
12. **Support blocks.** Ablations and mechanism sample on m in {20, 26, 32}; mechanism at rho = 20, also measuring the flow of the restricted network; sensitivity at m = 26; development block on German and Taiwan with the main-block methods.
13. **Repetitions.** Seed 1 for the solvers, seed 0 for the D-sub, E0-G and PORT (deterministic).
14. **Noise measurement waived (PO-D34).** No prior measurement of the time variation with the six slots busy; the 5% repetition is the only measure of variation. Recorded under Deviations.

15. **P3+ separates at the root always (diagnostic of the reference, PO-D47).** The diagnostic of 28/11/2026 showed zero fractional rounds of P3+ in the six Taiwan runs: the fractional separation ran only when Gurobi handed a node relaxation solved to optimality to the callback, which it never did while it stayed in the lazy loop of the root. Correction, P3+ only: before the branch-and-bound, the linear relaxation of the initial model is solved and the fractional separation of Section 8.4 (at most 2,000 pairs per round, dynamic program when q+ <= 10^4) is applied until it finds no violated cover, the relaxation is not optimal, or 10% of the budget is spent; the covers found become constraints of the model; everything runs inside the clock and the solver gets the time left. The rest of P3+ (lazy integer separation at every candidate, fractional separation at the first 2,047 nodes) does not change. P3, M-max and the D-sub do not change. Recorded per run: `rodadas_raiz`, `cortes_raiz`, `t_raiz_p3plus_s`, `parada_raiz`.

## Definitive commit (Section 9.7)

- **Code of the evaluation:** commit `510414b` (branch `infra-frontier`; on work-01 inside the merge `7986cc0`). After it, no code that runs inside the clock changes. Later commits may change only documentation, run plans and reports; every run record carries the commit of the clone and the image it ran in.
- **Tests (local bench, Linux VM, Python 3.11, gurobipy 14.0.0 size-limited):** every test file passes; the Docker build on work-01 runs the whole suite inside both images and passed. Specification 011 gate tests: 8 (doubled example); 17, new part (M-max stops by BestObjStop exactly on the GO and by BestBdStop exactly on the NO-GO; the diagnostic capture changes neither verdict nor nodes); 28, redone (choice by injected estimates with the tie to E0-G; probes charged; early return; validity; m = 64 and 100 end INCONCLUSIVO, never NO-GO; constructed loss of a decision); 30; 31 (pilot records: D-sub-R 0.552, D-sub-BR0 0.587, E0-G 1.030 on the cohort of 26 NO-GO queries; sensitivity 0.564, 0.587, 1.030); 32; 33 (a to d in the suite; e by `opf restriction-check` on work-01: 161 D-sub-R records of the frontier pilot, German and Taiwan, 0 differences).
- **Frontier pilot recomputed with the analysis rules** (`frontier-report`, work-01, 28/11/2026): viability gate PASS with 21 distinct queries; slopes on Taiwan P/R at 20:1 as above.
- **Diagnostic of the reference (Section 10.9; work-01, 28/11/2026):** 36 runs (P3, P3+, M-max; German and Taiwan, seed 0, P and R, rho = 20, m in {20, 26, 32}). P3: our separation takes at most 1.3 s of the 600 s; in Taiwan the rest is Gurobi re-solving the root under 575 to 640 thousand lazy covers, at 1 node; German P m = 20 NO-GO with the same 7,747 nodes as in the frontier pilot. Parameters as in Section 8.4; stops consistent (INFEASIBLE for the P3 and P3+ NO-GO, BestBdStop for the M-max NO-GO, TIME_LIMIT otherwise); no failure. Finding: zero fractional rounds of P3+ in Taiwan, corrected in `510414b` (item 15, PO-D47). Short diagnostic after the correction (6 P3+ runs on Taiwan): 12 to 17 root rounds, 12.5 to 15.3 thousand covers in 3 to 6 s, root round stopped with no violated cover found; still 1 node and no decision in 600 s.
- **Author's review (Section 9.6), 28/11/2026:** T1(a-f), the proposition of the restriction of positives and its choice rule (lambda = 7/5, integer test, total rule) approved after an independent external review that rechecked the proofs by enumeration (6,001 instances, no violation). No code change. The screening of the twelve evaluation datasets is authorized with the frozen configuration.

## Deviations

- Noise measurement of the slots waived (PO-D34; item 14 of the addendum).
- P3+ root round added after the diagnostic of the reference, before the screening (PO-D47; item 15 of the addendum).
- 28/11/2026, main block, control j00001 (D-sub-R on taiwan s2 m=20 P rho=20): the container of worker t3 ended with exit code 1 in the first minute (FileNotFoundError when two workers rebuilt the same instance file: every container runs its worker as PID 1, so the temporary name `.tmp1` was shared). The supervisor closed the control as INCONCLUSIVO (`processo_encerrado`) and, because a record closed after a crash skipped the control check, the campaign did not stop. The other eight controls gave the expected verdict, including D-sub-R on the second NO-GO control; the measured runs of the main block had no failure other than the time limit at the interim reading. The identical bytes written by the two workers cannot corrupt the file, and every certificate is verified against the instance hash. Fixed for the later blocks (commit after 510414b, orchestration code only, outside the clock): unique temporary names, a concurrent replace of identical bytes tolerated, and a control closed after a crash writes STOP. The control is rerun alone after the main block.
- 02/12/2026, second interim reading (about 70% of phase B), same procedure. It showed that the run records of this main block do not carry the fields `bloco` and `fase` of their jobs, so the report read the 5% repetitions as original runs (the last record of a query and method in plan order was kept). Fixed in the report code only (`Campaign.collect_with_plan` copies the fields from the plan by job id; `analysis.by_query` refuses two main-block runs of the same query and method; the worker now writes both fields). The interim numbers are recomputed with the fix; the data are unchanged.
- 30/11/2026, interim reading of phase A (complete, 2,722 runs) with `final-report` on a separate folder, at the author's request; nothing that runs or any analysis rule changed because of it.
- 04/12/2026, reruns after the main block (campaign `avaliacao-orfaos`, same images): control j00001 (D-sub-R on taiwan s2 m=20 P rho=20) gave NO-GO with a VALIDO proof in 19.0 s; j06053 (M-max on adult s0 m=32 B rho=1, crashed with `processo_encerrado`) gave INCONCLUSIVO at the 600 s limit, so its counted outcome does not change. The report of the main block keeps the original records and lists both reruns.
- 04/12/2026, truth pass (campaign `verdade-avaliacao`): the selection took the open P and R queries with unknown truth from the whole registry of the main block, which also holds the three control queries of German and Taiwan; 3 of the 105 queries are of the development datasets. The report of the evaluation ignores them. Fixed in delivery 14 (`truth_pass_jobs` takes only the evaluation datasets).

## Delivery 14, first part (09/12/2026)

Code outside the main block, frozen before the runs below; the clocked code of the D-sub-R, the solvers, E0-G and PORT does not change.

1. **Ablations (Section 11.2).** The four of Section 5.6, each one change from D-sub-R (BR0, lambda = 1.4), on the open P and R queries of the twelve evaluation datasets with m in {20, 26, 32}, 600 s each, one run: `D-sub-R-sem-poda` (no regional pair pruning; the restriction of positives acts only on the branching score), `D-sub-R-fluxo-zero` (every regional flow starts from the zero flow; the root still computes the flow of the cube), `D-sub-BR0` (every positive kept) and `D-sub-R-BR1` (BR1 branching with the restriction). The D-sub-R of comparison is the main-block run. Controls: each ablation on the three control queries of the main block, without the duty to decide; a control fails only on a wrong verdict or a failure. Records add `fluxos_herdados`. Test 16 covers the four.
2. **Root certificates (Section 11.9).** `CERT-RAIZ`: the D-sub without the restriction of positives (BR0) on every `NO-GO_imediato` query of the evaluation datasets, outside the clock, on the efficiency cores, 3,600 s each; the global flow closes the root, the certificate holds one `par` leaf and goes through the verifier. A VALIDO certificate turns the query into NO-GO with `prova_conferida`.
3. **Order.** Ablations on the six timed slots and root certificates on the efficiency cores, at the same time; the Gurobi blocks (mechanism, scale, heterogeneous pool, sensitivity, supplement) come in the second part of delivery 14, after the ablations, with a new build.


## Delivery 14, second part (10/12/2026)

Code outside the clock of the main block; the clocked code of D-sub-R and P3 does not change. Built after the ablations end (no build with timed runs active).

1. **Mechanism sample (Section 11.3).** `MECANISMO`, one job per region: twelve evaluation datasets, cell seed 0, rho = 20, m in {20, 26, 32}, P and R (72 matrices) and ten regions each (the root and three subcubes at depths ceil(0.2 m), ceil(0.5 m), ceil(0.8 m)), 720 regions. The subcubes come from a seed of the dataset and m only (`mechanism.region_seed`), so P and R get the same ones. Measured in each region: H_int; on the restricted network (positives of Section 5.7, the network of the timed method) and on the complete network: forced pairs, time to build them, flow from zero stopped at tau ("closed" and its time) and flow to the maximum (H_free - v_max attributed only then); the cumulative cost of reaching the region with the inherited flow and the marginal cost of its last child; H_LP3 by cutting planes with Gurobi (600 s) and whether the LP ended; the region maximum by S1 maximizing with the columns fixed (60 s). The time to verify the leaf is not measured separately: the cost of the verifier per proof is in Table 9 (Section 11.5).
2. **Support blocks.** Screening campaign `triagem-apoio` (untimed) of: sensitivity (Section 11.6; each evaluation dataset, cell seed 0, m = 26, rho 1, 5, 20, B, P, R, five variants: margin 0, margin 5/100, reference V_pool = F(1) on the audited representation, D = 10, D = 100; 540 cells); heterogeneous pool (Section 11.8; m = 20, cell seed 0, rho 1, 5, 20, B, P, R, every dataset whose heterogeneous pool was built; up to 108 cells); synthetic scale (Section 11.4; generator of `opf/synthetic.py`, n in {1,000, 4,000, 16,000}, m in {20, 50, 100, 200}, c in {0.2, 0.8}, three seeds, P and R, rho = 5, D = 1000; 144 cells; W2 budget of m = 100 for m = 200); supplement (Section 11.7; every open m = 20 query of the main block whose E0-G completed, with K = U*; 142 cells). Registry `results/apoio/queries.jsonl` = the screened queries plus the three control queries of the main block. Campaign `apoio`: D-sub-R and P3, 600 s, one run, on every open query, with the controls (D-sub-R must decide the NO-GO controls).
3. **Reports.** `support-report` (ablations, root certificates, mechanism, support blocks, development block; campaign labels with the table of NAMES.md at the top). `final-report` adds the seven-line composition table with the NO-GO interval (Section 11.9), the open queries without decision with their distances K + 1 - L and U - K (`inconclusivas.jsonl`), and the slopes of D-sub-R and E0-G on their common support with the ratio and its paired-block interval (Section 11.10).
4. **Order.** `tools/final_part2.sh`: plans, then `mecanismo` (six timed slots) and `triagem-apoio` (eight untimed workers) at the same time, then the registry, the plan and `apoio`, then the reports. Cut order of Section 12 if the calendar does not fit: supplement, sensitivity, scale.
