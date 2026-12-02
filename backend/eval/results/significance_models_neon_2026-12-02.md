# Significance tests: models_neon_2026-12-02.csv

- Source: `eval/results/models_neon_2026-12-02.csv`
- 3 configs, 102 questions; baseline 512/64 small
- Headline metrics (decisions rest on these): nDCG@10, R@1536tok
- Paired bootstrap 95% interval and two-sided paired randomization test, 10,000 resamples each, seed 42
- Holm adjustment within each family (vs baseline: 2 tests; all pairs: 3 tests), per metric. * = Holm-adjusted p < 0.05.
- Difference = row config minus the other config; q = difference x number of questions.

## Against the baseline: headline metrics

### nDCG@10

| config | difference | 95% interval | p | Holm p | W / L / T |
|---|---:|---:|---:|---:|---:|
| 512/64 large | +0.034 (+3.5 q) | [-0.008, +0.077] | 0.131 | 0.131 | 26 / 18 / 58 |
| 512/64 bm25 * | -0.206 (-21.0 q) | [-0.279, -0.134] | 0.000 | 0.000 | 13 / 52 / 37 |

### R@1536tok

| config | difference | 95% interval | p | Holm p | W / L / T |
|---|---:|---:|---:|---:|---:|
| 512/64 large | +0.003 (+0.3 q) | [-0.062, +0.072] | 0.944 | 0.944 | 8 / 9 / 85 |
| 512/64 bm25 * | -0.190 (-19.3 q) | [-0.292, -0.088] | 0.001 | 0.002 | 8 / 31 / 63 |

## All pairs: headline metrics

Cell = row minus column, mean difference; * = Holm-adjusted p < 0.05 within the 3-pair family. Full statistics for every pair follow the grids.

### nDCG@10

| | 512/64 small | 512/64 large | 512/64 bm25 |
|---|---:|---:|---:|
| **512/64 small** |  | -0.034 | +0.206* |
| **512/64 large** | +0.034 |  | +0.240* |
| **512/64 bm25** | -0.206* | -0.240* |  |

### R@1536tok

| | 512/64 small | 512/64 large | 512/64 bm25 |
|---|---:|---:|---:|
| **512/64 small** |  | -0.003 | +0.190* |
| **512/64 large** | +0.003 |  | +0.193* |
| **512/64 bm25** | -0.190* | -0.193* |  |

#### Every pair, nDCG@10

| A | B | A minus B, interval, p, Holm p | W / L / T |
|---|---|---|---:|
| 512/64 small | 512/64 bm25 | +0.206 (+21.0 q) [+0.134, +0.279] p=0.000 holm=0.000 * | 52 / 13 / 37 |
| 512/64 large | 512/64 bm25 | +0.240 (+24.4 q) [+0.167, +0.315] p=0.000 holm=0.000 * | 56 / 14 / 32 |
| 512/64 small | 512/64 large | -0.034 (-3.5 q) [-0.077, +0.008] p=0.131 holm=0.131 | 18 / 26 / 58 |

#### Every pair, R@1536tok

| A | B | A minus B, interval, p, Holm p | W / L / T |
|---|---|---|---:|
| 512/64 large | 512/64 bm25 | +0.193 (+19.7 q) [+0.090, +0.296] p=0.001 holm=0.002 * | 30 / 8 / 64 |
| 512/64 small | 512/64 bm25 | +0.190 (+19.3 q) [+0.088, +0.292] p=0.001 holm=0.002 * | 31 / 8 / 63 |
| 512/64 small | 512/64 large | -0.003 (-0.3 q) [-0.072, +0.062] p=0.944 holm=0.944 | 9 / 8 / 85 |

## Questions behind the wins and losses (vs baseline, headline metrics)

### nDCG@10

- **512/64 large**: wins W1, Q3, Q4, Q5, Q10, Q12, Q14, Q17, Q18, Q21, Q22, W22, W23, Q26, Q27, W29, Q38, W38, W40, Q46, W46, Q48, W48, Q50, Q51, Q55; losses Q1, W14, W15, Q16, W16, W17, W24, Q25, W26, W28, Q30, Q33, Q36, Q41, Q42, W45, Q47, Q53
- **512/64 bm25**: wins Q4, Q10, W15, Q17, Q18, W22, Q36, W40, W41, Q46, W47, W48, Q54; losses Q1, Q2, W2, Q5, W8, W10, Q11, W11, W12, Q13, W13, Q14, W14, Q16, W16, Q19, W19, Q20, Q21, Q22, Q23, W23, Q25, Q26, W26, Q27, W27, W28, Q29, W29, Q30, W30, Q32, W32, W33, Q35, W36, Q37, Q38, Q41, W42, Q43, W43, Q44, W45, W46, Q47, Q48, Q50, Q51, Q52, Q55

### R@1536tok

- **512/64 large**: wins W1, Q16, Q17, Q18, Q27, W40, Q46, Q51; losses Q13, W24, W26, Q30, Q36, Q41, W45, W47, Q53
- **512/64 bm25**: wins W15, Q17, Q18, W22, W40, Q46, W48, Q54; losses Q1, Q2, Q5, W8, W10, Q13, W13, W19, Q20, Q21, Q22, Q23, W23, Q25, Q26, W26, W27, W28, Q30, Q32, Q35, W36, Q37, Q38, Q41, Q43, Q44, W45, Q48, Q50, Q51

## Against the baseline: every metric

### nDCG@10 (headline)

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.034 (+3.5 q) [-0.008, +0.077] p=0.131 holm=0.131 | 26 / 18 / 58 |
| 512/64 bm25 | -0.206 (-21.0 q) [-0.279, -0.134] p=0.000 holm=0.000 * | 13 / 52 / 37 |

### MRR@10

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.035 (+3.5 q) [-0.019, +0.089] p=0.231 holm=0.231 | 22 / 17 / 63 |
| 512/64 bm25 | -0.225 (-22.9 q) [-0.303, -0.148] p=0.000 holm=0.000 * | 12 / 51 / 39 |

### R@5

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.069 (+7.0 q) [+0.020, +0.123] p=0.014 holm=0.014 * | 10 / 2 / 90 |
| 512/64 bm25 | -0.199 (-20.3 q) [-0.294, -0.105] p=0.000 holm=0.000 * | 5 / 28 / 69 |

### R@10

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.028 (+2.8 q) [-0.003, +0.067] p=0.151 holm=0.151 | 4 / 2 / 96 |
| 512/64 bm25 | -0.149 (-15.2 q) [-0.232, -0.070] p=0.000 holm=0.001 * | 3 / 21 / 78 |

### R@1536tok (headline)

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.003 (+0.3 q) [-0.062, +0.072] p=0.944 holm=0.944 | 8 / 9 / 85 |
| 512/64 bm25 | -0.190 (-19.3 q) [-0.292, -0.088] p=0.001 holm=0.002 * | 8 / 31 / 63 |

### CP@1536tok

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.002 (+0.3 q) [-0.041, +0.044] p=0.909 holm=0.909 | 26 / 25 / 51 |
| 512/64 bm25 | -0.153 (-15.6 q) [-0.203, -0.102] p=0.000 holm=0.000 * | 16 / 50 / 36 |

### R@3072tok

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.056 (+5.7 q) [+0.002, +0.113] p=0.054 holm=0.054 | 10 / 4 / 88 |
| 512/64 bm25 | -0.180 (-18.3 q) [-0.276, -0.087] p=0.001 holm=0.002 * | 7 / 27 / 68 |

### CP@3072tok

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.029 (+2.9 q) [+0.002, +0.056] p=0.040 holm=0.040 * | 40 / 22 / 40 |
| 512/64 bm25 | -0.111 (-11.3 q) [-0.145, -0.077] p=0.000 holm=0.000 * | 24 / 57 / 21 |

### R@3chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.011 (+1.2 q) [-0.054, +0.080] p=0.775 holm=0.775 | 9 / 8 / 85 |
| 512/64 bm25 | -0.191 (-19.5 q) [-0.294, -0.087] p=0.001 holm=0.002 * | 8 / 31 / 63 |

### CP@3chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.003 (+0.3 q) [-0.039, +0.046] p=0.928 holm=0.928 | 20 / 17 / 65 |
| 512/64 bm25 | -0.163 (-16.7 q) [-0.213, -0.111] p=0.000 holm=0.000 * | 8 / 48 / 46 |

### R@5chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.038 (+3.8 q) [-0.016, +0.095] p=0.194 holm=0.194 | 9 / 5 / 88 |
| 512/64 bm25 | -0.190 (-19.3 q) [-0.283, -0.098] p=0.000 holm=0.000 * | 5 / 27 / 70 |

### CP@5chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.027 (+2.8 q) [-0.004, +0.059] p=0.119 holm=0.119 | 27 / 14 / 61 |
| 512/64 bm25 | -0.133 (-13.6 q) [-0.171, -0.096] p=0.000 holm=0.000 * | 7 / 50 / 45 |

