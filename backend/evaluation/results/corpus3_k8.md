# corpus3_k8

`gpt-4o-mini`, k=8, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-12-02T08:18:21+00:00 (1910 documents, 5927 chunks). Cost $0.0498.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `revised` | 52/56 | 18/21 | 1 | 6/6 | 130/144 | 5 / 7 / 2 | 0 | 0 | 2911 | 175 |

## Failures by question

**`revised`**
- citation_invalid: Q1, Q3, Q9, Q12, Q22, Q25, Q26, Q32, Q34, Q36, Q45, Q51, Q55
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q28, Q45, Q49, Q54, Q55
