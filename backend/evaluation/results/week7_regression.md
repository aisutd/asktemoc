# week7_regression

Corpus: 202 documents, 874 chunks. Errors: 0.

| Question type | Questions | Facts found | No failures | Verbatim citations |
| --- | --- | --- | --- | --- |
| single fact | 8 | 16/17 | 4 | 8/12 |
| requirements of one program | 27 | 23/24 | 19 | 80/89 |
| comparison | 7 | 0/2 | 3 | 17/22 |
| broad or multi-program | 10 | 11/11 | 7 | 23/25 |
| sample degree plan | 3 | 2/2 | 3 | 6/6 |
| out of corpus | 6 | 0/0 | 6 | 0/0 |
| typos | 5 | 12/13 | 3 | 5/6 |

Latency: first token p50 976 ms, p95 1302 ms; total p50 3176 ms, p95 5280 ms.

## Failures

- citation_invalid: Q1, Q9, Q10, Q12, Q18, Q19, Q24, Q26, Q34, Q38, Q45, Q46, Q48, Q55, T-Q55
- context_incomplete: Q2, Q14, Q46, T-Q2
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54
