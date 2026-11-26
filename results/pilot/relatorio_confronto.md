# Pilot confrontation report

Open cells (weighted): german B: 5, german P: 7, german R: 8, taiwan B: 7, taiwan P: 14, taiwan R: 16

## Coverage at 600 s (fraction of the open collection closed as NO-GO)

| Method | german B | german P | german R | taiwan B | taiwan P | taiwan R | P/R summary |
|---|---|---|---|---|---|---|---|
| CP-SAT | 0.600 | 0.000 | 0.375 | 0.000 | 0.000 | 0.000 | 0.094 |
| D-sub | 0.600 | 0.571 | 0.375 | 0.429 | 0.214 | 0.188 | 0.337 |
| D-sub-BR0 | 0.600 | 0.571 | 0.375 | 0.429 | 0.214 | 0.188 | 0.337 |
| D-sub-sem-poda | 0.200 | 0.000 | 0.375 | 0.429 | 0.000 | 0.000 | 0.094 |
| M-max | 0.600 | 0.190 | 0.292 | 0.000 | 0.000 | 0.000 | 0.121 |
| P3 | 0.600 | 0.429 | 0.125 | 0.000 | 0.000 | 0.000 | 0.138 |
| P3+ | 0.600 | 0.429 | 0.125 | 0.000 | 0.000 | 0.000 | 0.138 |
| S0 | 0.600 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S1 | 0.600 | 0.048 | 0.083 | 0.000 | 0.000 | 0.000 | 0.033 |
| S1-agressivo | 0.600 | 0.000 | 0.042 | 0.000 | 0.000 | 0.000 | 0.010 |

## Bounded negative cost (mean of min(T-, 600) s; lower is better)

| Method | german B | german P | german R | taiwan B | taiwan P | taiwan R |
|---|---|---|---|---|---|---|
| CP-SAT | 240.7 | 600.0 | 481.7 | 600.0 | 600.0 | 600.0 |
| D-sub | 240.0 | 259.7 | 377.3 | 345.6 | 524.0 | 529.9 |
| D-sub-BR0 | 240.0 | 258.9 | 376.8 | 343.8 | 488.3 | 501.2 |
| D-sub-sem-poda | 480.0 | 600.0 | 492.3 | 503.4 | 600.0 | 600.0 |
| M-max | 240.1 | 535.5 | 517.2 | 600.0 | 600.0 | 600.0 |
| P3 | 240.1 | 444.2 | 562.5 | 600.0 | 600.0 | 600.0 |
| P3+ | 240.2 | 522.1 | 587.3 | 600.0 | 600.0 | 600.0 |
| S0 | 240.2 | 600.0 | 600.0 | 600.0 | 600.0 | 600.0 |
| S1 | 240.2 | 594.2 | 580.9 | 600.0 | 600.0 | 600.0 |
| S1-agressivo | 240.2 | 600.0 | 597.6 | 600.0 | 600.0 | 600.0 |

## Reference (Section 8.5)

S1 configuration kept: S1; candidates in order: P3, P3+, M-max, CP-SAT, S1, S0; **reference: P3**

## Gates (Section 10.6)

- Correctness: PASS (conflicts 0, certificates not VALIDO 0, correctness failures 0)
- Relevance: PASS (13 open P/R queries closed by some method; 13 of them with a checked proof)
- Viability: FAIL (0 open P/R queries with m >= 50 closed by the D-sub with a checked proof in 600 s)
- Advantage: PASS

| Candidate | german | taiwan |
|---|---|---|
| S0 | 0.473 | 0.201 |
| S1 | 0.408 | 0.201 |
| M-max | 0.232 | 0.201 |
| P3 | 0.196 | 0.201 |
| P3+ | 0.196 | 0.201 |
| CP-SAT | 0.286 | 0.201 |

## D-sub cost per node (Section 10.3)

57 runs; seconds per node: median 0.8302, max 1.8857; largest pair memory 39.0 MB; largest certificate 18125962 bytes
