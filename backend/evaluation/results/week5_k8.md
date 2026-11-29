# week5_k8

`gpt-4o-mini`, k=8, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-11-29T10:39:22+00:00 (202 documents, 874 chunks). Cost $0.0502.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 52/56 | 18/21 | 1 | 6/6 | 132/162 | 7 / 19 / 4 | 0 | 0 | 3393 | 181 |

## Failures by question

**`revised`**
- citation_invalid: Q1, Q3, Q4, Q5, Q10, Q12, Q13, Q15, Q18, Q22, Q24, Q26, Q32, Q34, Q35, Q36, Q38, Q45, Q46, Q47, Q50, Q55
- context_incomplete: Q2, Q14
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q45, Q54
