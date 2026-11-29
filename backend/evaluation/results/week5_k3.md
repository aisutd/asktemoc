# week5_k3

`gpt-4o-mini`, k=3, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-11-29T10:39:22+00:00 (202 documents, 874 chunks). Cost $0.0254.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 52/56 | 18/21 | 1 | 6/6 | 135/147 | 2 / 7 / 3 | 0 | 0 | 2785 | 149 |

## Failures by question

**`revised`**
- citation_invalid: Q4, Q10, Q12, Q16, Q18, Q29, Q32, Q34, Q35, Q45, Q46, Q55
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54
