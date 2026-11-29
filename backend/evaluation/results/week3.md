# week3

`gpt-4o-mini`, k=5, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-11-29T10:39:22+00:00 (202 documents, 874 chunks). Cost $0.1451.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `current` | 51/56 | 17/21 | 1 | 6/6 | 119/154 | 20 / 8 / 7 | 0 | 0 | 3114 | 210 |
| `direct` | 52/56 | 18/21 | 1 | 5/6 | 132/161 | 9 / 13 / 7 | 0 | 0 | 3030 | 179 |
| `few_shot` | 51/56 | 18/21 | 1 | 6/6 | 143/191 | 5 / 23 / 20 | 0 | 0 | 2711 | 156 |
| `chain_of_thought` | 52/56 | 18/21 | 0 | 6/6 | 106/149 | 26 / 11 / 6 | 0 | 0 | 4115 | 253 |

## Failures by question

**`current`**
- citation_invalid: Q1, Q4, Q10, Q12, Q13, Q18, Q22, Q23, Q24, Q25, Q27, Q29, Q32, Q36, Q38, Q42, Q45, Q48, Q49, Q50, Q54, Q55
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q4, Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54

**`direct`**
- answered_unanswerable: X6
- citation_invalid: Q1, Q4, Q9, Q10, Q12, Q18, Q22, Q24, Q32, Q33, Q34, Q35, Q38, Q42, Q45, Q48, Q50, Q54, Q55
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54

**`few_shot`**
- citation_invalid: Q1, Q2, Q3, Q4, Q9, Q10, Q12, Q16, Q18, Q24, Q26, Q29, Q30, Q32, Q34, Q35, Q43, Q46, Q48, Q49, Q50, Q55
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q7, Q14
- over_abstention: Q14
- retrieval_miss: Q10, Q45, Q49, Q54

**`chain_of_thought`**
- citation_invalid: Q2, Q3, Q4, Q7, Q9, Q10, Q13, Q18, Q19, Q24, Q25, Q27, Q28, Q30, Q32, Q33, Q34, Q35, Q40, Q41, Q42, Q43, Q45, Q46, Q48, Q55
- context_incomplete: Q2, Q14, Q46
- missed_facts: Q4, Q14
- output_format: Q34, X1, X2, X4, X5
- retrieval_miss: Q10, Q45, Q49, Q54
