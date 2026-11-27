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

Supplement; sensitivity; synthetic scale study; heterogeneous pool; then m in {22, 26, 30} of the main block.

## Deviations

(none yet)
