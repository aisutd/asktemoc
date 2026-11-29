# week4_revised

`gpt-4o-mini`, k=5, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-11-29T10:39:22+00:00 (202 documents, 874 chunks). Cost $0.0349.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 52/56 | 18/21 | 1 | 5/6 | 139/157 | 6 / 11 / 1 | 0 | 1 | 2819 | 165 |

## Failures by question

**`revised`**
- answered_unanswerable: X6
- citation_invalid: Q1, Q10, Q12, Q18, Q24, Q34, Q36, Q38, Q45, Q48, Q50, Q55
- citation_malformed: Q10
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54
