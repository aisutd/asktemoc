# week4_revised2

`gpt-4o-mini`, k=5, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-11-29T10:39:22+00:00 (202 documents, 874 chunks). Cost $0.0352.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 52/56 | 18/21 | 1 | 6/6 | 136/156 | 5 / 14 / 1 | 0 | 0 | 3043 | 163 |

## Failures by question

**`revised`**
- citation_invalid: Q1, Q10, Q12, Q18, Q24, Q29, Q33, Q34, Q36, Q45, Q48, Q55
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54
