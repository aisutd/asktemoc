# Significance tests: models_neon_2026-12-01.csv

- Source: `eval/results/models_neon_2026-12-01.csv`
- 3 configs, 102 questions; baseline 512/64 small
- Headline metrics (decisions rest on these): nDCG@10, R@1536tok
- Paired bootstrap 95% interval and two-sided paired randomization test, 10,000 resamples each, seed 42
- Holm adjustment within each family (vs baseline: 2 tests; all pairs: 3 tests), per metric. * = Holm-adjusted p < 0.05.
- Difference = row config minus the other config; q = difference x number of questions.

## Against the baseline: headline metrics

### nDCG@10

| config | difference | 95% interval | p | Holm p | W / L / T |
|---|---:|---:|---:|---:|---:|
| 512/64 large | +0.037 (+3.8 q) | [-0.006, +0.080] | 0.106 | 0.106 | 27 / 17 / 58 |
| 512/64 bm25 * | -0.207 (-21.2 q) | [-0.281, -0.135] | 0.000 | 0.000 | 13 / 50 / 39 |

### R@1536tok

| config | difference | 95% interval | p | Holm p | W / L / T |
|---|---:|---:|---:|---:|---:|
| 512/64 large | +0.008 (+0.8 q) | [-0.060, +0.080] | 0.835 | 0.835 | 8 / 9 / 85 |
| 512/64 bm25 * | -0.180 (-18.3 q) | [-0.278, -0.082] | 0.001 | 0.002 | 7 / 29 / 66 |

## All pairs: headline metrics

Cell = row minus column, mean difference; * = Holm-adjusted p < 0.05 within the 3-pair family. Full statistics for every pair follow the grids.

### nDCG@10

| | 512/64 small | 512/64 large | 512/64 bm25 |
|---|---:|---:|---:|
| **512/64 small** |  | -0.037 | +0.207* |
| **512/64 large** | +0.037 |  | +0.245* |
| **512/64 bm25** | -0.207* | -0.245* |  |

### R@1536tok

| | 512/64 small | 512/64 large | 512/64 bm25 |
|---|---:|---:|---:|
| **512/64 small** |  | -0.008 | +0.180* |
| **512/64 large** | +0.008 |  | +0.188* |
| **512/64 bm25** | -0.180* | -0.188* |  |

#### Every pair, nDCG@10

| A | B | A minus B, interval, p, Holm p | W / L / T |
|---|---|---|---:|
| 512/64 small | 512/64 bm25 | +0.207 (+21.2 q) [+0.135, +0.281] p=0.000 holm=0.000 * | 50 / 13 / 39 |
| 512/64 large | 512/64 bm25 | +0.245 (+24.9 q) [+0.171, +0.321] p=0.000 holm=0.000 * | 56 / 14 / 32 |
| 512/64 small | 512/64 large | -0.037 (-3.8 q) [-0.080, +0.006] p=0.106 holm=0.106 | 17 / 27 / 58 |

#### Every pair, R@1536tok

| A | B | A minus B, interval, p, Holm p | W / L / T |
|---|---|---|---:|
| 512/64 large | 512/64 bm25 | +0.188 (+19.2 q) [+0.087, +0.289] p=0.001 holm=0.002 * | 29 / 7 / 66 |
| 512/64 small | 512/64 bm25 | +0.180 (+18.3 q) [+0.082, +0.278] p=0.001 holm=0.002 * | 29 / 7 / 66 |
| 512/64 small | 512/64 large | -0.008 (-0.8 q) [-0.080, +0.060] p=0.835 holm=0.835 | 9 / 8 / 85 |

## Questions behind the wins and losses (vs baseline, headline metrics)

### nDCG@10

- **512/64 large**: wins W1, Q3, Q4, Q5, Q10, Q12, Q14, Q17, Q18, Q21, Q22, W22, W23, Q26, Q27, W29, Q36, Q38, W38, W40, W46, Q47, Q48, W48, Q50, Q51, Q55; losses Q1, W14, W15, Q16, W16, W17, W24, Q25, W26, W28, Q30, Q33, Q34, Q41, Q42, W45, Q53
- **512/64 bm25**: wins Q4, Q10, W15, Q17, Q18, W22, Q36, W40, W41, Q46, W47, W48, Q54; losses Q1, W2, Q5, W8, W10, Q11, W11, W12, Q13, W13, Q14, W14, Q16, W16, Q19, W19, Q20, Q21, Q22, Q23, W23, Q25, Q26, W26, Q27, W27, W28, Q29, W29, Q30, W30, Q32, W32, W33, Q35, W36, Q37, Q38, Q41, W42, Q43, W43, Q44, W45, W46, Q48, Q50, Q51, Q52, Q55

### R@1536tok

- **512/64 large**: wins W1, Q16, Q17, Q18, Q27, W40, Q50, Q51; losses Q13, W24, W26, Q30, Q36, Q41, W45, W47, Q53
- **512/64 bm25**: wins W15, Q17, Q18, W22, W40, W48, Q54; losses Q1, Q5, W8, W10, Q13, W13, W19, Q20, Q21, Q22, Q23, W23, Q25, Q26, W26, W27, W28, Q30, Q32, Q35, Q36, W36, Q37, Q38, Q41, Q43, Q44, W45, Q48

## Against the baseline: every metric

### nDCG@10 (headline)

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.037 (+3.8 q) [-0.006, +0.080] p=0.106 holm=0.106 | 27 / 17 / 58 |
| 512/64 bm25 | -0.207 (-21.2 q) [-0.281, -0.135] p=0.000 holm=0.000 * | 13 / 50 / 39 |

### MRR@10

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.042 (+4.3 q) [-0.014, +0.098] p=0.159 holm=0.159 | 23 / 16 / 63 |
| 512/64 bm25 | -0.223 (-22.8 q) [-0.302, -0.146] p=0.000 holm=0.000 * | 12 / 49 / 41 |

### R@5

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.074 (+7.5 q) [+0.029, +0.127] p=0.006 holm=0.006 * | 10 / 1 / 91 |
| 512/64 bm25 | -0.199 (-20.3 q) [-0.294, -0.105] p=0.000 holm=0.000 * | 5 / 28 / 69 |

### R@10

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.028 (+2.8 q) [-0.003, +0.067] p=0.151 holm=0.151 | 4 / 2 / 96 |
| 512/64 bm25 | -0.159 (-16.2 q) [-0.243, -0.078] p=0.000 holm=0.001 * | 3 / 22 / 77 |

### R@1536tok (headline)

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.008 (+0.8 q) [-0.060, +0.080] p=0.835 holm=0.835 | 8 / 9 / 85 |
| 512/64 bm25 | -0.180 (-18.3 q) [-0.278, -0.082] p=0.001 holm=0.002 * | 7 / 29 / 66 |

### CP@1536tok

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.009 (+0.9 q) [-0.035, +0.052] p=0.694 holm=0.694 | 26 / 24 / 52 |
| 512/64 bm25 | -0.153 (-15.6 q) [-0.203, -0.103] p=0.000 holm=0.000 * | 15 / 49 / 38 |

### R@3072tok

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.056 (+5.7 q) [+0.005, +0.109] p=0.048 holm=0.048 * | 9 / 3 / 90 |
| 512/64 bm25 | -0.185 (-18.8 q) [-0.281, -0.093] p=0.000 holm=0.001 * | 6 / 27 / 69 |

### CP@3072tok

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.029 (+3.0 q) [+0.003, +0.055] p=0.030 holm=0.030 * | 39 / 22 / 41 |
| 512/64 bm25 | -0.117 (-11.9 q) [-0.151, -0.083] p=0.000 holm=0.000 * | 21 / 57 / 24 |

### R@3chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.016 (+1.7 q) [-0.052, +0.088] p=0.686 holm=0.686 | 9 / 8 / 85 |
| 512/64 bm25 | -0.181 (-18.5 q) [-0.279, -0.082] p=0.001 holm=0.001 * | 7 / 29 / 66 |

### CP@3chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.010 (+1.0 q) [-0.036, +0.052] p=0.732 holm=0.732 | 20 / 16 / 66 |
| 512/64 bm25 | -0.163 (-16.7 q) [-0.213, -0.114] p=0.000 holm=0.000 * | 7 / 47 / 48 |

### R@5chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.038 (+3.8 q) [-0.016, +0.095] p=0.194 holm=0.194 | 9 / 5 / 88 |
| 512/64 bm25 | -0.190 (-19.3 q) [-0.283, -0.098] p=0.000 holm=0.000 * | 5 / 27 / 70 |

### CP@5chunks

| config | difference, interval, p, Holm p | W / L / T |
|---|---|---:|
| 512/64 large | +0.029 (+3.0 q) [-0.002, +0.061] p=0.094 holm=0.094 | 28 / 14 / 60 |
| 512/64 bm25 | -0.137 (-14.0 q) [-0.176, -0.100] p=0.000 holm=0.000 * | 7 / 50 / 45 |

