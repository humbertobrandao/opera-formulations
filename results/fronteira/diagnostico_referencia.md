# Diagnostic of the reference (specification 011, Section 10.9)

| Query | K | Method | Verdict | T (s) | Prep. (s) | Presolve (s) | Root (s) | Root value | Nodes | Rows -> presolved | Cuts | Stop | Failure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| german s0 m=20 P D=1000 rho=20 FN | 1389 | P3 | NO-GO | 215.6 | 0.00 | 0.00 | 0.00 | 0.0 | 7747 | 29 -> 29 | 18 | INFEASIBLE |  |
| german s0 m=20 P D=1000 rho=20 FN | 1389 | P3+ | NO-GO | 436.1 | 0.00 | 0.00 | 0.00 | 0.0 | 10812 | 29 -> 29 | 40 | INFEASIBLE |  |
| german s0 m=20 P D=1000 rho=20 FN | 1389 | M-max | INCONCLUSIVO | 600.0 | 0.01 | 0.01 | 0.00 | 1499.968 | 371968 | 0 -> 249 | 2047 | TIME_LIMIT | limite_de_busca |
| german s0 m=20 R D=1000 rho=20 FN | 1389 | P3 | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 17840 | 29 -> 29 | 5 | TIME_LIMIT | limite_de_busca |
| german s0 m=20 R D=1000 rho=20 FN | 1389 | P3+ | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 11863 | 29 -> 29 | 3730 | TIME_LIMIT | limite_de_busca |
| german s0 m=20 R D=1000 rho=20 FN | 1389 | M-max | NO-GO | 265.3 | 0.00 | 0.01 | 0.00 | 1499.934 | 140068 | 0 -> 249 | 2346 | BestBdStop |  |
| german s0 m=26 P D=1000 rho=20 FN | 1391 | P3 | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 14555 | 15 -> 15 | 12 | TIME_LIMIT | limite_de_busca |
| german s0 m=26 P D=1000 rho=20 FN | 1391 | P3+ | INCONCLUSIVO | 600.0 | 0.01 | 0.00 | 0.00 | 0.0 | 8197 | 15 -> 15 | 32 | TIME_LIMIT | limite_de_busca |
| german s0 m=26 P D=1000 rho=20 FN | 1391 | M-max | INCONCLUSIVO | 600.0 | 0.01 | 0.01 | 0.00 | 1499.976 | 349030 | 0 -> 250 | 2809 | TIME_LIMIT | limite_de_busca |
| german s0 m=26 R D=1000 rho=20 FN | 1391 | P3 | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 11281 | 15 -> 15 | 9 | TIME_LIMIT | limite_de_busca |
| german s0 m=26 R D=1000 rho=20 FN | 1391 | P3+ | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 8795 | 15 -> 15 | 2774 | TIME_LIMIT | limite_de_busca |
| german s0 m=26 R D=1000 rho=20 FN | 1391 | M-max | INCONCLUSIVO | 600.0 | 0.00 | 0.01 | 0.00 | 1499.951 | 337936 | 0 -> 250 | 2284 | TIME_LIMIT | limite_de_busca |
| german s0 m=32 P D=1000 rho=20 FN | 1391 | P3 | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 11396 | 12 -> 12 | 5 | TIME_LIMIT | limite_de_busca |
| german s0 m=32 P D=1000 rho=20 FN | 1391 | P3+ | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 4475 | 12 -> 12 | 2772 | TIME_LIMIT | limite_de_busca |
| german s0 m=32 P D=1000 rho=20 FN | 1391 | M-max | INCONCLUSIVO | 600.0 | 0.01 | 0.01 | 0.00 | 1499.98 | 356844 | 0 -> 250 | 2642 | TIME_LIMIT | limite_de_busca |
| german s0 m=32 R D=1000 rho=20 FN | 1391 | P3 | INCONCLUSIVO | 600.4 | 0.00 | 0.00 | 0.00 | 0.0 | 9787 | 12 -> 12 | 1 | TIME_LIMIT | limite_de_busca |
| german s0 m=32 R D=1000 rho=20 FN | 1391 | P3+ | INCONCLUSIVO | 600.0 | 0.00 | 0.00 | 0.00 | 0.0 | 4022 | 12 -> 12 | 2227 | TIME_LIMIT | limite_de_busca |
| german s0 m=32 R D=1000 rho=20 FN | 1391 | M-max | INCONCLUSIVO | 600.0 | 0.00 | 0.01 | 0.00 | 1499.96 | 358905 | 0 -> 250 | 2583 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=20 P D=1000 rho=20 FN | 28914 | P3 | INCONCLUSIVO | 600.3 | 0.21 | 0.14 | 1.05 | 0.0 | 1 | 93328 -> 93328 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=20 P D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.3 | 0.22 | 0.14 | 1.08 | 0.0 | 1 | 93328 -> 93328 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=20 P D=1000 rho=20 FN | 28914 | M-max | INCONCLUSIVO | 600.0 | 0.08 | 0.43 | 3.69 | 33173.78 | 4014 | 0 -> 7485 | 5710 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=20 R D=1000 rho=20 FN | 28914 | P3 | INCONCLUSIVO | 600.1 | 0.24 | 0.16 | 1.12 | 0.0 | 1 | 93328 -> 93328 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=20 R D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.2 | 0.25 | 0.16 | 1.14 | 0.0 | 1 | 93328 -> 93328 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=20 R D=1000 rho=20 FN | 28914 | M-max | INCONCLUSIVO | 600.0 | 0.08 | 0.33 | 3.82 | 33174.92 | 5815 | 0 -> 7485 | 5642 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=26 P D=1000 rho=20 FN | 28914 | P3 | INCONCLUSIVO | 600.2 | 0.15 | 0.08 | 0.62 | 0.0 | 1 | 68489 -> 68489 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=26 P D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.3 | 0.15 | 0.07 | 0.62 | 0.0 | 1 | 68489 -> 68489 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=26 P D=1000 rho=20 FN | 28914 | M-max | INCONCLUSIVO | 600.0 | 0.08 | 0.43 | 4.99 | 33177.06 | 5821 | 0 -> 7493 | 3177 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=26 R D=1000 rho=20 FN | 28914 | P3 | INCONCLUSIVO | 600.4 | 0.20 | 0.10 | 0.71 | 0.0 | 1 | 68489 -> 68489 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=26 R D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.0 | 0.25 | 0.10 | 0.65 | 0.0 | 1 | 68489 -> 68489 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=26 R D=1000 rho=20 FN | 28914 | M-max | INCONCLUSIVO | 600.0 | 0.09 | 0.42 | 4.24 | 33177.94 | 3017 | 0 -> 7493 | 4566 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=32 P D=1000 rho=20 FN | 28914 | P3 | INCONCLUSIVO | 600.2 | 0.19 | 0.07 | 0.25 | 0.0 | 1 | 53041 -> 53041 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=32 P D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.1 | 0.23 | 0.07 | 0.26 | 0.0 | 1 | 53041 -> 53041 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=32 P D=1000 rho=20 FN | 28914 | M-max | INCONCLUSIVO | 600.0 | 0.19 | 0.82 | 5.67 | 33177.24 | 3267 | 0 -> 7516 | 3331 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=32 R D=1000 rho=20 FN | 28914 | P3 | INCONCLUSIVO | 600.9 | 0.30 | 0.07 | 0.23 | 0.0 | 1 | 53041 -> 53041 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=32 R D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.1 | 0.17 | 0.07 | 0.27 | 0.0 | 1 | 53041 -> 53041 | 0 | TIME_LIMIT | limite_de_busca |
| taiwan s0 m=32 R D=1000 rho=20 FN | 28914 | M-max | INCONCLUSIVO | 600.0 | 0.11 | 0.96 | 5.22 | 33177.95 | 2721 | 0 -> 7494 | 4858 | TIME_LIMIT | limite_de_busca |

Reading (Section 10.9): this diagnostic does not change the reference. A defect of implementation (a parameter, a model or a stop that differs from Section 8.4) goes back to Humberto before the screening.
