# Complementary pilot `fronteira` (specification 010, Section 10.7)

## Controls (run first)

| Query | Method | Expected | Verdict | Time (s) | Failed |
|---|---|---|---|---|---|
| taiwan s2 m=20 P D=1000 rho=20 FN | E0-G | NO-GO | NO-GO | 13.571397429332137 | no |
| taiwan s2 m=20 P D=1000 rho=20 FN | D-sub-R | NO-GO | NO-GO | 24.35475884657353 | no |
| taiwan s2 m=20 P D=1000 rho=20 FN | PORT | NO-GO | NO-GO | 23.089130686596036 | no |
| taiwan s0 m=20 R D=1000 rho=20 FN | E0-G | NO-GO | NO-GO | 40.423151918686926 | no |
| taiwan s0 m=20 R D=1000 rho=20 FN | D-sub-R | NO-GO | NO-GO | 16.1017822669819 | no |
| taiwan s0 m=20 R D=1000 rho=20 FN | PORT | NO-GO | NO-GO | 23.37550639733672 | no |
| german s2 m=20 R D=1000 rho=5 FN | E0-G | GO | GO | 0.07001122459769249 | no |
| german s2 m=20 R D=1000 rho=5 FN | D-sub-R | GO | GO | 2.7211453458294272 | no |
| german s2 m=20 R D=1000 rho=5 FN | PORT | GO | GO | 0.15262136328965425 | no |

Measured runs: 948. Conflicts: 0. Failures other than the time limit: 0.


## Decisions within 600 s by base, representation and m

Cell: distinct queries with a counted outcome (NO-GO with T- <= 600 s and, for the D-sub, a valid verifier; GO with T_any <= 600 s and a checked rule) / open queries, median time of those.

| Base | Rep | m | Open | D-sub-BR0 | D-sub-R | E0-G | PORT | P3 | CP-SAT |
|---|---|---|---|---|---|---|---|---|---|
| german | B | 20 | 1 | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) | 1/1 (1 s) | 1/1 (0 s) |
| german | B | 22 | 1 | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) |
| german | B | 24 | 1 | 1/1 (0 s) | 1/1 (0 s) | 1/1 (1 s) | 1/1 (0 s) | 1/1 (1 s) | 1/1 (0 s) |
| german | B | 26 | 1 | 1/1 (0 s) | 1/1 (0 s) | 1/1 (2 s) | 1/1 (0 s) | 1/1 (1 s) | 1/1 (0 s) |
| german | B | 28 | 1 | 1/1 (0 s) | 1/1 (0 s) | 1/1 (11 s) | 1/1 (0 s) | 1/1 (0 s) | 1/1 (0 s) |
| german | B | 30 | 2 | 2/2 (0 s) | 2/2 (0 s) | 2/2 (98 s) | 2/2 (0 s) | 2/2 (0 s) | 2/2 (0 s) |
| german | B | 32 | 2 | 2/2 (0 s) | 2/2 (0 s) | 1/2 (198 s) | 2/2 (0 s) | 2/2 (0 s) | 2/2 (0 s) |
| german | P | 20 | 4 | 4/4 (2 s) | 4/4 (1 s) | 4/4 (2 s) | 4/4 (1 s) | 3/4 (175 s) | 0/4 |
| german | P | 22 | 4 | 4/4 (3 s) | 4/4 (1 s) | 4/4 (8 s) | 4/4 (1 s) | 2/4 (425 s) | 0/4 |
| german | P | 24 | 4 | 4/4 (7 s) | 4/4 (3 s) | 4/4 (34 s) | 4/4 (3 s) | 0/4 | 0/4 |
| german | P | 26 | 3 | 3/3 (24 s) | 3/3 (14 s) | 3/3 (145 s) | 3/3 (11 s) | 0/3 | 0/3 |
| german | P | 28 | 3 | 3/3 (38 s) | 3/3 (21 s) | 1/3 (306 s) | 3/3 (21 s) | 0/3 | 0/3 |
| german | P | 30 | 3 | 3/3 (44 s) | 3/3 (25 s) | 1/3 (323 s) | 3/3 (18 s) | 0/3 | 0/3 |
| german | P | 32 | 3 | 3/3 (46 s) | 3/3 (20 s) | 1/3 (318 s) | 3/3 (30 s) | 0/3 | 0/3 |
| german | R | 20 | 4 | 4/4 (6 s) | 4/4 (3 s) | 4/4 (1 s) | 4/4 (2 s) | 1/4 (323 s) | 3/4 (294 s) |
| german | R | 22 | 4 | 4/4 (9 s) | 4/4 (5 s) | 4/4 (6 s) | 4/4 (2 s) | 0/4 | 1/4 (336 s) |
| german | R | 24 | 4 | 4/4 (14 s) | 4/4 (7 s) | 4/4 (26 s) | 4/4 (3 s) | 0/4 | 0/4 |
| german | R | 26 | 3 | 3/3 (69 s) | 3/3 (11 s) | 3/3 (111 s) | 3/3 (13 s) | 0/3 | 0/3 |
| german | R | 28 | 3 | 3/3 (187 s) | 3/3 (52 s) | 3/3 (477 s) | 3/3 (48 s) | 0/3 | 0/3 |
| german | R | 30 | 3 | 3/3 (308 s) | 3/3 (73 s) | 1/3 (456 s) | 3/3 (110 s) | 0/3 | 0/3 |
| german | R | 32 | 2 | 1/2 (406 s) | 2/2 (275 s) | 0/2 | 2/2 (271 s) | 0/2 | 0/2 |
| taiwan | B | 20 | 3 | 3/3 (2 s) | 3/3 (1 s) | 3/3 (1 s) | 3/3 (2 s) | 0/3 | 0/3 |
| taiwan | B | 22 | 3 | 3/3 (7 s) | 3/3 (7 s) | 3/3 (5 s) | 3/3 (8 s) | 0/3 | 0/3 |
| taiwan | B | 24 | 3 | 3/3 (30 s) | 3/3 (26 s) | 3/3 (19 s) | 3/3 (20 s) | 0/3 | 0/3 |
| taiwan | B | 26 | 3 | 3/3 (126 s) | 3/3 (111 s) | 3/3 (79 s) | 3/3 (110 s) | 0/3 | 0/3 |
| taiwan | B | 28 | 3 | 2/3 (314 s) | 3/3 (367 s) | 3/3 (336 s) | 3/3 (389 s) | 0/3 | 0/3 |
| taiwan | B | 30 | 3 | 1/3 (577 s) | 1/3 (461 s) | 0/3 | 1/3 (484 s) | 0/3 | 0/3 |
| taiwan | B | 32 | 3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| taiwan | P | 20 | 6 | 3/6 (62 s) | 3/6 (30 s) | 6/6 (14 s) | 6/6 (53 s) | 0/6 | 0/6 |
| taiwan | P | 22 | 6 | 3/6 (183 s) | 3/6 (59 s) | 6/6 (58 s) | 6/6 (102 s) | 0/6 | 0/6 |
| taiwan | P | 24 | 6 | 2/6 (316 s) | 3/6 (132 s) | 6/6 (241 s) | 6/6 (240 s) | 0/6 | 0/6 |
| taiwan | P | 26 | 6 | 1/6 (484 s) | 3/6 (380 s) | 1/6 (202 s) | 3/6 (330 s) | 0/6 | 0/6 |
| taiwan | P | 28 | 5 | 0/5 | 1/5 (372 s) | 1/5 (209 s) | 1/5 (307 s) | 0/5 | 0/5 |
| taiwan | P | 30 | 6 | 0/6 | 0/6 | 1/6 (200 s) | 0/6 | 0/6 | 0/6 |
| taiwan | P | 32 | 4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| taiwan | R | 20 | 6 | 3/6 (68 s) | 3/6 (30 s) | 6/6 (45 s) | 6/6 (70 s) | 0/6 | 0/6 |
| taiwan | R | 22 | 6 | 3/6 (170 s) | 3/6 (62 s) | 6/6 (190 s) | 6/6 (163 s) | 0/6 | 0/6 |
| taiwan | R | 24 | 6 | 2/6 (336 s) | 3/6 (210 s) | 0/6 | 3/6 (200 s) | 0/6 | 0/6 |
| taiwan | R | 26 | 6 | 1/6 (449 s) | 3/6 (339 s) | 0/6 | 3/6 (426 s) | 0/6 | 0/6 |
| taiwan | R | 28 | 6 | 0/6 | 1/6 (471 s) | 0/6 | 1/6 (354 s) | 0/6 | 0/6 |
| taiwan | R | 30 | 6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| taiwan | R | 32 | 6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |

## Frontier by group (Section 11.10)

| Base | Rep | rho | D-sub-BR0 | D-sub-R | E0-G | PORT | P3 | CP-SAT |
|---|---|---|---|---|---|---|---|---|
| german | B | 1 | complete coverage up to 32 | complete coverage up to 32 | complete coverage up to 32 | complete coverage up to 32 | complete coverage up to 32 | complete coverage up to 32 |
| german | B | 5 | complete coverage up to 32 | complete coverage up to 32 | 30 (first failure 32) | complete coverage up to 32 | complete coverage up to 32 | complete coverage up to 32 |
| german | P | 5 | complete coverage up to 24 | complete coverage up to 24 | complete coverage up to 24 | complete coverage up to 24 | below 20 (first failure 20) | below 20 (first failure 20) |
| german | P | 20 | complete coverage up to 32 | complete coverage up to 32 | 26 (first failure 28) | complete coverage up to 32 | 20 (first failure 22) | below 20 (first failure 20) |
| german | R | 5 | complete coverage up to 24 | complete coverage up to 24 | complete coverage up to 24 | complete coverage up to 24 | below 20 (first failure 20) | below 20 (first failure 20) |
| german | R | 20 | 30 (first failure 32) | complete coverage up to 32 | 28 (first failure 30) | complete coverage up to 32 | below 20 (first failure 20) | 20 (first failure 22) |
| taiwan | B | 1 | 26 (first failure 28) | 28 (first failure 30) | 28 (first failure 30) | 28 (first failure 30) | below 20 (first failure 20) | below 20 (first failure 20) |
| taiwan | P | 1 | below 20 (first failure 20) | below 20 (first failure 20) | 24 (first failure 26) | 24 (first failure 26) | below 20 (first failure 20) | below 20 (first failure 20) |
| taiwan | P | 20 | 22 (first failure 24) | 26 (first failure 28) | 24 (first failure 26) | 26 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |
| taiwan | R | 1 | below 20 (first failure 20) | below 20 (first failure 20) | 22 (first failure 24) | 22 (first failure 24) | below 20 (first failure 20) | below 20 (first failure 20) |
| taiwan | R | 20 | 22 (first failure 24) | 26 (first failure 28) | 22 (first failure 24) | 26 (first failure 28) | below 20 (first failure 20) | below 20 (first failure 20) |

## Growth of the decision time with m (Taiwan P/R, rho = 20)

Fixed-effect slope of log2(T-) on m (families: base, representation, rho, cell seed), right-censored at 600 s, on the cohort of queries whose truth is NO-GO; the decided-only slope and the sensitivity with the queries of unknown truth beside it (Section 11.9).

| Method | Cohort queries | Censored | Families | Slope | Decided only | Sensitivity |
|---|---|---|---|---|---|---|
| D-sub-BR0 | 26 | 8 | 6 | 0.59 | 0.56 | 0.59 |
| D-sub-R | 26 | 0 | 6 | 0.55 | 0.55 | 0.56 |
| E0-G | 26 | 11 | 6 | 1.03 | 1.03 | 1.03 |
| PORT | 26 | 0 | 6 | 0.52 | 0.52 | 0.53 |
| P3 | 0 | 0 | 0 | - | - | - |
| CP-SAT | 0 | 0 | 0 | - | - | - |

## Tree-size probe against the real tree

| Query | Config | Probe leaves | Real leaves | Ratio |
|---|---|---|---|---|
| german s2 m=22 R D=1000 rho=20 FN | D-sub-R | 926 | 1544 | 0.60 |
| german s1 m=22 R D=1000 rho=20 FN | BR0 | 2093 | 4357 | 0.48 |
| german s2 m=22 R D=1000 rho=20 FN | BR0 | 4448 | 5728 | 0.78 |
| german s0 m=22 R D=1000 rho=20 FN | D-sub-R | 9158 | 10372 | 0.88 |
| german s2 m=26 P D=1000 rho=20 FN | D-sub-R | 6294 | 11015 | 0.57 |
| german s0 m=20 R D=1000 rho=20 FN | D-sub-R | 2445 | 4068 | 0.60 |
| german s2 m=28 B D=1000 rho=1 FN | D-sub-R | 3 | 3 | 1.02 |
| taiwan s2 m=26 B D=1000 rho=1 FN | D-sub-R | 12595 | 15821 | 0.80 |
| taiwan s0 m=22 R D=1000 rho=20 FN | D-sub-R | 287 | 364 | 0.79 |
| taiwan s0 m=20 R D=1000 rho=20 FN | D-sub-R | 189 | 178 | 1.06 |
| taiwan s2 m=24 R D=1000 rho=20 FN | D-sub-R | 1021 | 1454 | 0.70 |
| german s1 m=30 R D=1000 rho=20 FN | BR0 | 134656 | 190157 | 0.71 |
| german s2 m=26 P D=1000 rho=20 FN | BR0 | 8627 | 28640 | 0.30 |
| taiwan s0 m=20 P D=1000 rho=20 FN | D-sub-R | 186 | 190 | 0.98 |
| taiwan s0 m=24 B D=1000 rho=1 FN | D-sub-R | 2355 | 2872 | 0.82 |
| taiwan s0 m=28 R D=1000 rho=20 FN | D-sub-R | 2256 | 3811 | 0.59 |
| taiwan s0 m=28 P D=1000 rho=20 FN | D-sub-R | 2477 | 2930 | 0.85 |
| german s1 m=26 R D=1000 rho=20 FN | D-sub-R | 4614 | 10991 | 0.42 |
| taiwan s2 m=24 R D=1000 rho=20 FN | BR0 | 1110 | 1526 | 0.73 |
| german s1 m=26 P D=1000 rho=20 FN | D-sub-R | 2387 | 5036 | 0.47 |
| taiwan s1 m=22 P D=1000 rho=20 FN | D-sub-R | 515 | 623 | 0.83 |
| german s1 m=24 R D=1000 rho=20 FN | BR0 | 6362 | 13958 | 0.46 |
| german s0 m=26 P D=1000 rho=20 FN | D-sub-R | 8725 | 31299 | 0.28 |
| german s2 m=30 B D=1000 rho=1 FN | D-sub-R | 5 | 6 | 0.85 |
| german s1 m=20 R D=1000 rho=20 FN | BR0 | 4544 | 6563 | 0.69 |
| german s1 m=22 P D=1000 rho=20 FN | D-sub-R | 571 | 773 | 0.74 |
| german s1 m=28 R D=1000 rho=20 FN | BR0 | 49997 | 98823 | 0.51 |
| german s0 m=20 B D=1000 rho=1 FN | BR0 | 8 | 6 | 1.32 |
| taiwan s0 m=22 R D=1000 rho=20 FN | BR0 | 458 | 423 | 1.08 |
| taiwan s0 m=26 R D=1000 rho=20 FN | D-sub-R | 1139 | 1652 | 0.69 |
| german s0 m=32 P D=1000 rho=20 FN | D-sub-R | 22554 | 82434 | 0.27 |
| german s1 m=20 P D=1000 rho=20 FN | BR0 | 965 | 1511 | 0.64 |
| german s2 m=24 B D=1000 rho=1 FN | BR0 | 3 | 3 | 1.02 |
| taiwan s2 m=26 P D=1000 rho=20 FN | D-sub-R | 2112 | 2993 | 0.71 |
| german s0 m=28 P D=1000 rho=20 FN | D-sub-R | 3821 | 21368 | 0.18 |
| taiwan s1 m=24 R D=1000 rho=20 FN | D-sub-R | 1280 | 1730 | 0.74 |
| german s2 m=20 P D=1000 rho=5 FN | BR0 | 3347 | 5966 | 0.56 |
| german s0 m=22 P D=1000 rho=20 FN | D-sub-R | 2325 | 6731 | 0.35 |
| german s2 m=24 P D=1000 rho=20 FN | D-sub-R | 2414 | 3332 | 0.72 |
| german s1 m=28 P D=1000 rho=20 FN | D-sub-R | 14714 | 10816 | 1.36 |
| german s1 m=22 R D=1000 rho=20 FN | D-sub-R | 1318 | 1601 | 0.82 |
| german s1 m=20 R D=1000 rho=20 FN | D-sub-R | 1926 | 2697 | 0.71 |
| taiwan s0 m=22 B D=1000 rho=1 FN | D-sub-R | 755 | 774 | 0.98 |
| german s0 m=22 P D=1000 rho=20 FN | BR0 | 1606 | 4548 | 0.35 |
| taiwan s1 m=22 P D=1000 rho=20 FN | BR0 | 763 | 844 | 0.90 |
| taiwan s1 m=24 P D=1000 rho=20 FN | D-sub-R | 976 | 1474 | 0.66 |
| german s0 m=30 B D=1000 rho=5 FN | BR0 | 2 | 2 | 1.00 |
| german s2 m=24 B D=1000 rho=1 FN | D-sub-R | 3 | 3 | 0.92 |
| german s0 m=20 B D=1000 rho=1 FN | D-sub-R | 22 | 10 | 2.19 |
| german s2 m=24 R D=1000 rho=20 FN | BR0 | 15309 | 9892 | 1.55 |
| taiwan s2 m=22 B D=1000 rho=1 FN | D-sub-R | 1062 | 1161 | 0.92 |
| german s0 m=24 R D=1000 rho=20 FN | BR0 | 16890 | 37428 | 0.45 |
| taiwan s0 m=22 P D=1000 rho=20 FN | BR0 | 366 | 436 | 0.84 |
| german s2 m=22 P D=1000 rho=20 FN | D-sub-R | 2627 | 2143 | 1.23 |
| german s0 m=20 R D=1000 rho=20 FN | BR0 | 2432 | 4193 | 0.58 |
| german s2 m=26 B D=1000 rho=1 FN | D-sub-R | 3 | 3 | 1.02 |
| taiwan s0 m=26 R D=1000 rho=20 FN | BR0 | 1571 | 1888 | 0.83 |
| german s0 m=32 B D=1000 rho=5 FN | BR0 | 2 | 2 | 1.00 |
| german s0 m=26 R D=1000 rho=20 FN | BR0 | 56794 | 90017 | 0.63 |
| german s2 m=26 B D=1000 rho=1 FN | BR0 | 2 | 2 | 1.00 |
| taiwan s0 m=22 P D=1000 rho=20 FN | D-sub-R | 282 | 354 | 0.80 |
| taiwan s2 m=24 B D=1000 rho=1 FN | BR0 | 6810 | 5530 | 1.23 |
| german s0 m=28 P D=1000 rho=20 FN | BR0 | 22238 | 33271 | 0.67 |
| taiwan s0 m=24 R D=1000 rho=20 FN | BR0 | 776 | 861 | 0.90 |
| taiwan s0 m=26 B D=1000 rho=1 FN | D-sub-R | 9626 | 10733 | 0.90 |
| taiwan s0 m=28 B D=1000 rho=1 FN | BR0 | 25190 | 35405 | 0.71 |
| taiwan s2 m=22 P D=1000 rho=20 FN | D-sub-R | 699 | 580 | 1.21 |
| german s1 m=28 P D=1000 rho=20 FN | BR0 | 20928 | 17161 | 1.22 |
| german s2 m=24 R D=1000 rho=20 FN | D-sub-R | 1125 | 2494 | 0.45 |
| german s2 m=32 B D=1000 rho=1 FN | D-sub-R | 8 | 12 | 0.65 |
| german s0 m=28 R D=1000 rho=20 FN | D-sub-R | 85658 | 111420 | 0.77 |
| taiwan s1 m=20 B D=1000 rho=1 FN | BR0 | 182 | 203 | 0.90 |
| german s2 m=20 P D=1000 rho=20 FN | D-sub-R | 871 | 648 | 1.34 |
| german s0 m=30 R D=1000 rho=20 FN | BR0 | 66944 | 348431 | 0.19 |
| taiwan s2 m=20 R D=1000 rho=20 FN | D-sub-R | 195 | 234 | 0.83 |
| taiwan s0 m=24 R D=1000 rho=20 FN | D-sub-R | 616 | 737 | 0.84 |
| taiwan s2 m=20 B D=1000 rho=1 FN | D-sub-R | 454 | 479 | 0.95 |
| german s1 m=20 P D=1000 rho=20 FN | D-sub-R | 618 | 1096 | 0.56 |
| taiwan s2 m=26 R D=1000 rho=20 FN | D-sub-R | 2758 | 3206 | 0.86 |
| taiwan s0 m=24 P D=1000 rho=20 FN | BR0 | 1102 | 890 | 1.24 |
| taiwan s1 m=22 R D=1000 rho=20 FN | D-sub-R | 715 | 692 | 1.03 |
| german s0 m=32 P D=1000 rho=20 FN | BR0 | 81411 | 106688 | 0.76 |
| taiwan s0 m=20 R D=1000 rho=20 FN | BR0 | 168 | 205 | 0.82 |
| taiwan s1 m=26 R D=1000 rho=20 FN | D-sub-R | 3469 | 3936 | 0.88 |
| taiwan s2 m=20 R D=1000 rho=20 FN | BR0 | 237 | 255 | 0.93 |
| german s0 m=32 R D=1000 rho=20 FN | D-sub-R | 163174 | 432532 | 0.38 |
| german s0 m=32 R D=1000 rho=20 FN | BR0 | 197888 | 570109 | 0.35 |
| taiwan s2 m=22 R D=1000 rho=20 FN | BR0 | 464 | 607 | 0.76 |
| german s2 m=32 B D=1000 rho=1 FN | BR0 | 9 | 7 | 1.31 |
| german s1 m=30 R D=1000 rho=20 FN | D-sub-R | 33229 | 75766 | 0.44 |
| german s0 m=32 B D=1000 rho=5 FN | D-sub-R | 2 | 2 | 1.00 |
| taiwan s2 m=26 B D=1000 rho=1 FN | BR0 | 15872 | 18038 | 0.88 |
| taiwan s2 m=24 P D=1000 rho=20 FN | BR0 | 1312 | 1493 | 0.88 |
| taiwan s1 m=20 P D=1000 rho=20 FN | BR0 | 277 | 375 | 0.74 |
| taiwan s2 m=20 P D=1000 rho=20 FN | D-sub-R | 187 | 252 | 0.74 |
| german s0 m=30 P D=1000 rho=20 FN | D-sub-R | 17976 | 67059 | 0.27 |
| german s2 m=22 P D=1000 rho=20 FN | BR0 | 4218 | 4558 | 0.93 |
| taiwan s0 m=20 P D=1000 rho=20 FN | BR0 | 158 | 234 | 0.68 |
| german s0 m=20 P D=1000 rho=20 FN | D-sub-R | 615 | 1102 | 0.56 |
| german s1 m=30 P D=1000 rho=20 FN | D-sub-R | 5709 | 14118 | 0.40 |
| german s1 m=22 B D=1000 rho=1 FN | BR0 | 9 | 7 | 1.31 |
| german s0 m=24 R D=1000 rho=20 FN | D-sub-R | 48576 | 37607 | 1.29 |
| german s0 m=26 R D=1000 rho=20 FN | D-sub-R | 40966 | 84860 | 0.48 |
| taiwan s2 m=24 B D=1000 rho=1 FN | D-sub-R | 4966 | 4934 | 1.01 |
| german s2 m=24 P D=1000 rho=20 FN | BR0 | 5555 | 7920 | 0.70 |
| taiwan s1 m=20 B D=1000 rho=1 FN | D-sub-R | 147 | 171 | 0.86 |
| taiwan s1 m=24 B D=1000 rho=1 FN | D-sub-R | 2010 | 2167 | 0.93 |
| german s0 m=30 P D=1000 rho=20 FN | BR0 | 53802 | 73632 | 0.73 |
| taiwan s1 m=30 B D=1000 rho=1 FN | D-sub-R | 43418 | 50417 | 0.86 |
| taiwan s2 m=20 B D=1000 rho=1 FN | BR0 | 422 | 475 | 0.89 |
| taiwan s2 m=22 B D=1000 rho=1 FN | BR0 | 1293 | 1283 | 1.01 |
| taiwan s0 m=24 B D=1000 rho=1 FN | BR0 | 2854 | 3055 | 0.93 |
| german s2 m=20 P D=1000 rho=5 FN | D-sub-R | 3213 | 5113 | 0.63 |
| german s0 m=30 R D=1000 rho=20 FN | D-sub-R | 98355 | 282431 | 0.35 |
| german s1 m=24 R D=1000 rho=20 FN | D-sub-R | 2909 | 4677 | 0.62 |
| taiwan s1 m=20 R D=1000 rho=20 FN | D-sub-R | 323 | 327 | 0.99 |
| taiwan s1 m=22 B D=1000 rho=1 FN | BR0 | 806 | 872 | 0.92 |
| taiwan s0 m=24 P D=1000 rho=20 FN | D-sub-R | 608 | 699 | 0.87 |
| german s2 m=30 B D=1000 rho=1 FN | BR0 | 5 | 5 | 1.07 |
| taiwan s1 m=28 B D=1000 rho=1 FN | BR0 | 17510 | 21697 | 0.81 |
| taiwan s1 m=22 B D=1000 rho=1 FN | D-sub-R | 595 | 687 | 0.87 |
| german s2 m=20 R D=1000 rho=20 FN | D-sub-R | 368 | 470 | 0.78 |
| taiwan s1 m=30 B D=1000 rho=1 FN | BR0 | 45875 | 60024 | 0.76 |
| german s1 m=26 P D=1000 rho=20 FN | BR0 | 3523 | 7246 | 0.49 |
| taiwan s1 m=26 B D=1000 rho=1 FN | D-sub-R | 5990 | 6530 | 0.92 |
| taiwan s1 m=22 R D=1000 rho=20 FN | BR0 | 690 | 815 | 0.85 |
| taiwan s1 m=26 B D=1000 rho=1 FN | BR0 | 8090 | 7362 | 1.10 |
| taiwan s1 m=26 P D=1000 rho=20 FN | D-sub-R | 1978 | 3155 | 0.63 |
| german s2 m=26 R D=1000 rho=20 FN | BR0 | 58675 | 60370 | 0.97 |
| taiwan s1 m=20 P D=1000 rho=20 FN | D-sub-R | 201 | 298 | 0.67 |
| taiwan s2 m=22 R D=1000 rho=20 FN | D-sub-R | 574 | 572 | 1.00 |
| german s2 m=28 R D=1000 rho=20 FN | D-sub-R | 16000 | 51211 | 0.31 |
| german s1 m=22 P D=1000 rho=20 FN | BR0 | 2403 | 1227 | 1.96 |
| german s0 m=28 R D=1000 rho=20 FN | BR0 | 84250 | 158079 | 0.53 |
| german s2 m=28 R D=1000 rho=20 FN | BR0 | 177357 | 294403 | 0.60 |
| german s0 m=24 P D=1000 rho=20 FN | D-sub-R | 27405 | 10072 | 2.72 |
| taiwan s0 m=20 B D=1000 rho=1 FN | BR0 | 218 | 212 | 1.03 |
| german s1 m=26 R D=1000 rho=20 FN | BR0 | 19520 | 32855 | 0.59 |
| german s1 m=32 P D=1000 rho=20 FN | D-sub-R | 6832 | 20206 | 0.34 |
| german s1 m=32 R D=1000 rho=20 FN | BR0 | 205619 | 348529 | 0.59 |
| german s0 m=20 P D=1000 rho=20 FN | BR0 | 992 | 1124 | 0.88 |
| german s1 m=22 B D=1000 rho=1 FN | D-sub-R | 5 | 11 | 0.48 |
| taiwan s2 m=28 B D=1000 rho=1 FN | BR0 | 54067 | 58533 | 0.92 |
| taiwan s1 m=28 B D=1000 rho=1 FN | D-sub-R | 12390 | 17722 | 0.70 |
| german s1 m=32 P D=1000 rho=20 FN | BR0 | 15674 | 40197 | 0.39 |
| taiwan s0 m=26 P D=1000 rho=20 FN | D-sub-R | 971 | 1362 | 0.71 |
| german s2 m=26 R D=1000 rho=20 FN | D-sub-R | 4707 | 9617 | 0.49 |
| german s1 m=28 R D=1000 rho=20 FN | D-sub-R | 14477 | 35812 | 0.40 |
| german s2 m=20 R D=1000 rho=20 FN | BR0 | 1178 | 1596 | 0.74 |
| german s0 m=26 P D=1000 rho=20 FN | BR0 | 4722 | 21019 | 0.22 |
| taiwan s0 m=26 P D=1000 rho=20 FN | BR0 | 1539 | 1904 | 0.81 |
| taiwan s0 m=22 B D=1000 rho=1 FN | BR0 | 755 | 783 | 0.96 |
| taiwan s1 m=24 B D=1000 rho=1 FN | BR0 | 2330 | 2659 | 0.88 |
| taiwan s0 m=28 B D=1000 rho=1 FN | D-sub-R | 23142 | 33753 | 0.69 |
| german s1 m=24 P D=1000 rho=20 FN | D-sub-R | 1706 | 2102 | 0.81 |
| german s0 m=22 R D=1000 rho=20 FN | BR0 | 10317 | 17702 | 0.58 |
| taiwan s2 m=28 B D=1000 rho=1 FN | D-sub-R | 47104 | 52214 | 0.90 |
| taiwan s1 m=20 R D=1000 rho=20 FN | BR0 | 334 | 390 | 0.86 |
| taiwan s2 m=22 P D=1000 rho=20 FN | BR0 | 646 | 652 | 0.99 |
| german s1 m=30 P D=1000 rho=20 FN | BR0 | 35939 | 21972 | 1.64 |
| german s2 m=28 B D=1000 rho=1 FN | BR0 | 2 | 2 | 1.00 |
| german s2 m=20 P D=1000 rho=20 FN | BR0 | 1126 | 1586 | 0.71 |
| german s1 m=24 P D=1000 rho=20 FN | BR0 | 3187 | 3841 | 0.83 |
| german s0 m=30 B D=1000 rho=5 FN | D-sub-R | 2 | 2 | 1.00 |
| german s0 m=24 P D=1000 rho=20 FN | BR0 | 3416 | 8090 | 0.42 |
| german s1 m=32 R D=1000 rho=20 FN | D-sub-R | 32589 | 109426 | 0.30 |
| taiwan s2 m=20 P D=1000 rho=20 FN | BR0 | 331 | 289 | 1.15 |
| taiwan s0 m=20 B D=1000 rho=1 FN | D-sub-R | 182 | 202 | 0.90 |
| taiwan s0 m=26 B D=1000 rho=1 FN | BR0 | 8499 | 11895 | 0.71 |
| taiwan s2 m=24 P D=1000 rho=20 FN | D-sub-R | 1174 | 1349 | 0.87 |

## Viability gate (specification 010, Section 10.6)

PASS: 21 distinct P/R open quer(ies) closed by the D-sub with a verified proof within 600 s where E0-G did not decide within 600 s.
- german s0 m=28 P D=1000 rho=20 FN
- taiwan s0 m=28 P D=1000 rho=20 FN
- german s1 m=32 P D=1000 rho=20 FN
- german s1 m=30 R D=1000 rho=20 FN
- taiwan s0 m=24 R D=1000 rho=20 FN
- taiwan s0 m=26 P D=1000 rho=20 FN
- taiwan s0 m=26 R D=1000 rho=20 FN
- german s1 m=30 P D=1000 rho=20 FN
- taiwan s1 m=24 R D=1000 rho=20 FN
- german s0 m=30 P D=1000 rho=20 FN
- taiwan s1 m=26 P D=1000 rho=20 FN
- german s0 m=30 R D=1000 rho=20 FN
