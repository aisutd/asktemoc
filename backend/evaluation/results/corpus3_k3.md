# corpus3_k3

`gpt-4o-mini`, k=3, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-12-02T08:18:21+00:00 (1910 documents, 5927 chunks). Cost $0.0247.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 46/56 | 15/21 | 2 | 6/6 | 113/122 | 4 / 4 / 1 | 0 | 0 | 2325 | 135 |

## Failures by question

**`revised`**
- citation_invalid: Q9, Q12, Q25, Q27, Q29, Q34, Q41
- context_incomplete: Q2, Q14, Q27, Q46, Q55
- missed_facts: Q7, Q14, Q55
- over_abstention: Q14, Q55
- retrieval_miss: Q10, Q16, Q17, Q27, Q28, Q45, Q46, Q48, Q49, Q54, Q55
