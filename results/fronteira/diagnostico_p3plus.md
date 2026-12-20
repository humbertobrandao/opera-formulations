# Diagnostic of the reference (specification 011, Section 10.9)

| Query | K | Method | Verdict | T (s) | Prep. (s) | Presolve (s) | Root (s) | Root value | Nodes | Rows -> presolved | Cuts | Stop | Failure | Our separation (s) | P3+ root rounds / covers / s / stop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| taiwan s0 m=20 P D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.2 | 0.23 | 0.31 | 1.73 | 0.0 | 1 | 108157 -> 108157 | 0 | TIME_LIMIT | limite_de_busca | 3.3 | 13 / 14829 / 5.0 / sem_cortes |
| taiwan s0 m=20 R D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.5 | 0.23 | 0.36 | 1.79 | 0.0 | 1 | 108657 -> 108657 | 0 | TIME_LIMIT | limite_de_busca | 4.1 | 17 / 15329 / 5.9 / sem_cortes |
| taiwan s0 m=26 P D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.5 | 0.16 | 0.27 | 0.97 | 0.0 | 1 | 82791 -> 82791 | 0 | TIME_LIMIT | limite_de_busca | 3.8 | 13 / 14302 / 4.0 / sem_cortes |
| taiwan s0 m=26 R D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.4 | 0.17 | 0.27 | 0.43 | 0.0 | 1 | 82807 -> 82807 | 0 | TIME_LIMIT | limite_de_busca | 3.8 | 14 / 14318 / 4.1 / sem_cortes |
| taiwan s0 m=32 P D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.4 | 0.17 | 0.24 | 0.58 | 0.0 | 1 | 65528 -> 65528 | 0 | TIME_LIMIT | limite_de_busca | 4.4 | 12 / 12487 / 4.2 / sem_cortes |
| taiwan s0 m=32 R D=1000 rho=20 FN | 28914 | P3+ | INCONCLUSIVO | 600.2 | 0.15 | 0.27 | 0.59 | 0.0 | 1 | 65790 -> 65790 | 0 | TIME_LIMIT | limite_de_busca | 3.4 | 14 / 12749 / 3.3 / sem_cortes |

Reading (Section 10.9): this diagnostic does not change the reference. A defect of implementation (a parameter, a model or a stop that differs from Section 8.4) goes back to Humberto before the screening.
