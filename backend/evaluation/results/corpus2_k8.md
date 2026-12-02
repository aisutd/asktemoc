# corpus2_k8

`gpt-4o-mini`, k=8, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-12-02T06:10:31+00:00 (1901 documents, 5922 chunks). Cost $0.0495.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 51/56 | 17/21 | 1 | 5/6 | 145/159 | 7 / 7 / 0 | 0 | 0 | 2744 | 171 |

## Failures by question

**`revised`**
- answered_unanswerable: X1
- citation_invalid: Q1, Q3, Q9, Q12, Q20, Q25, Q26, Q32, Q33, Q34, Q42, Q45, Q46, Q55
- context_incomplete: Q2, Q14, Q55
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q28, Q45, Q49, Q54, Q55
