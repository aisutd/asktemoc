# Model comparison on Neon's chunks: 2026-12-01

- corpus: Neon, 5,875 chunks, 1,900 documents
- chunking: 512/64 (as stored)
- questions: 102
- left out (target not in Neon): W25
- pool: top 50 chunks per question
- Changes are against small; q = change in questions (change x group size).
- Significance: `python scripts/significance.py eval/results/models_neon_2026-12-01.csv`

## Results by question group

| group | n | run | nDCG@10 | MRR@10 | R@1536tok | CP@1536tok | R@3072tok |
|---|---:|---|---:|---:|---:|---:|---:|
| all | 102 | small | 0.752 | 0.707 | 0.779 | 0.389 | 0.843 |
| all | 102 | large | 0.789 (+3.8 q) | 0.749 (+4.3 q) | 0.788 (+0.8 q) | 0.398 (+0.9 q) | 0.899 (+5.7 q) |
| all | 102 | bm25 | 0.544 (-21.2 q) | 0.484 (-22.8 q) | 0.600 (-18.3 q) | 0.237 (-15.6 q) | 0.658 (-18.8 q) |
| catalog | 55 | small | 0.718 | 0.675 | 0.736 | 0.401 | 0.836 |
| catalog | 55 | large | 0.777 (+3.3 q) | 0.752 (+4.2 q) | 0.788 (+2.8 q) | 0.438 (+2.1 q) | 0.885 (+2.7 q) |
| catalog | 55 | bm25 | 0.516 (-11.1 q) | 0.474 (-11.1 q) | 0.512 (-12.3 q) | 0.212 (-10.4 q) | 0.585 (-13.8 q) |
| graduate | 12 | small | 0.886 | 0.875 | 0.917 | 0.667 | 0.917 |
| graduate | 12 | large | 0.938 (+0.6 q) | 0.917 (+0.5 q) | 1.000 (+1.0 q) | 0.660 (-0.1 q) | 1.000 (+1.0 q) |
| graduate | 12 | bm25 | 0.652 (-2.8 q) | 0.590 (-3.4 q) | 0.750 (-2.0 q) | 0.361 (-3.7 q) | 0.833 (-1.0 q) |
| housing | 12 | small | 0.744 | 0.663 | 0.750 | 0.283 | 0.833 |
| housing | 12 | large | 0.715 (-0.4 q) | 0.626 (-0.4 q) | 0.667 (-1.0 q) | 0.294 (+0.1 q) | 0.833 (+0.0 q) |
| housing | 12 | bm25 | 0.551 (-2.3 q) | 0.460 (-2.4 q) | 0.667 (-1.0 q) | 0.271 (-0.2 q) | 0.750 (-1.0 q) |
| money | 11 | small | 0.903 | 0.874 | 0.909 | 0.336 | 0.909 |
| money | 11 | large | 0.869 (-0.4 q) | 0.826 (-0.5 q) | 0.818 (-1.0 q) | 0.276 (-0.7 q) | 1.000 (+1.0 q) |
| money | 11 | bm25 | 0.532 (-4.1 q) | 0.444 (-4.7 q) | 0.545 (-4.0 q) | 0.174 (-1.8 q) | 0.545 (-4.0 q) |
| services | 12 | small | 0.641 | 0.579 | 0.750 | 0.214 | 0.750 |
| services | 12 | large | 0.693 (+0.6 q) | 0.623 (+0.5 q) | 0.667 (-1.0 q) | 0.169 (-0.5 q) | 0.833 (+1.0 q) |
| services | 12 | bm25 | 0.574 (-0.8 q) | 0.486 (-1.1 q) | 0.833 (+1.0 q) | 0.250 (+0.4 q) | 0.833 (+1.0 q) |

## Rank-1 changes against the baseline

- large: newly rank 1 (15): Q3, Q4, Q5, Q12, Q17, Q21, Q26, Q27, Q36, Q47, Q48, Q51, W23, W38, W46; lost rank 1 (9): Q1 (to 2), Q25 (to 2), Q33 (to 2), Q34 (to 2), Q42 (to 2), Q53 (to 3), W16 (to 3), W28 (to 2), W45 (to 5)
- bm25: newly rank 1 (5): Q4, Q36, Q46, Q54, W47; lost rank 1 (30): Q1 (to 9), Q11 (to 2), Q14 (to 3), Q20 (to 6), Q22 (to 3), Q23 (to -), Q25 (to 2), Q29 (to 2), Q35 (to -), Q41 (to 2), Q43 (to -), Q44 (to -), Q52 (to 2), W2 (to 2), W8 (to -), W10 (to 4), W11 (to 3), W12 (to 2), W13 (to 4), W16 (to 3), W19 (to -), W27 (to 7), W28 (to -), W30 (to 2), W32 (to 2), W33 (to 2), W36 (to 7), W42 (to 3), W43 (to 2), W45 (to -)
