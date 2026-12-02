# corpus3_regression

Corpus: 1910 documents, 5927 chunks. Errors: 0.

| Question type | Questions | Facts found | No failures | Verbatim citations |
| --- | --- | --- | --- | --- |
| single fact | 8 | 15/17 | 3 | 9/11 |
| requirements of one program | 27 | 22/24 | 20 | 84/90 |
| comparison | 7 | 0/2 | 4 | 16/20 |
| broad or multi-program | 10 | 11/11 | 5 | 23/25 |
| sample degree plan | 3 | 2/2 | 3 | 6/6 |
| out of corpus | 6 | 0/0 | 6 | 0/0 |
| typos | 5 | 11/13 | 3 | 8/8 |

Latency: first token p50 1184 ms, p95 1822 ms; total p50 3031 ms, p95 5143 ms.

## Failures

- citation_invalid: Q1, Q9, Q22, Q26, Q33, Q34, Q35, Q36, Q41, Q46, Q49
- context_incomplete: Q2, Q14, Q46, Q55, T-Q2, T-Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55, T-Q55
