# week7_recheck

Corpus: 1901 documents, 5922 chunks. Errors: 0.

| Question type | Questions | Facts found | No failures | Verbatim citations |
| --- | --- | --- | --- | --- |
| single fact | 8 | 15/17 | 4 | 11/12 |
| requirements of one program | 27 | 22/24 | 18 | 75/85 |
| comparison | 7 | 0/2 | 5 | 17/20 |
| broad or multi-program | 10 | 11/11 | 5 | 23/27 |
| sample degree plan | 3 | 2/2 | 3 | 15/15 |
| out of corpus | 6 | 0/0 | 2 | 8/9 |
| typos | 5 | 11/13 | 3 | 5/6 |

Latency: first token p50 1210 ms, p95 1895 ms; total p50 3219 ms, p95 5939 ms.

## Failures

- answered_unanswerable: X3, X4, X5, X6
- citation_invalid: Q1, Q9, Q12, Q18, Q25, Q32, Q34, Q35, Q45, Q46, Q47, Q49, X3, T-Q55
- context_incomplete: Q2, Q14, Q46, Q55, T-Q2, T-Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55, T-Q55
