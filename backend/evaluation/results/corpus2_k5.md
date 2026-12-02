# corpus2_k5

`gpt-4o-mini`, k=5, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-12-02T06:10:31+00:00 (1901 documents, 5922 chunks). Cost $0.1804.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `current` | 50/56 | 16/21 | 1 | 4/6 | 129/160 | 14 / 10 / 7 | 0 | 0 | 3302 | 220 |
| `direct` | 50/56 | 16/21 | 1 | 4/6 | 146/161 | 4 / 6 / 5 | 0 | 0 | 3007 | 162 |
| `few_shot` | 47/56 | 16/21 | 1 | 4/6 | 158/204 | 7 / 11 / 28 | 0 | 1 | 2638 | 157 |
| `chain_of_thought` | 48/56 | 14/21 | 0 | 3/6 | 113/143 | 16 / 8 / 6 | 0 | 0 | 4252 | 284 |
| `revised` | 50/56 | 16/21 | 1 | 6/6 | 134/148 | 4 / 7 / 3 | 0 | 0 | 2564 | 154 |

## Failures by question

**`current`**
- answered_unanswerable: X1, X6
- citation_invalid: Q4, Q7, Q12, Q13, Q18, Q21, Q22, Q23, Q24, Q25, Q29, Q35, Q38, Q45, Q47, Q49, Q50, Q52, Q54, Q55, X1
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`direct`**
- answered_unanswerable: X1, X6
- citation_invalid: Q1, Q9, Q12, Q25, Q32, Q34, Q35, Q38, Q46, Q49, Q50
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`few_shot`**
- answered_unanswerable: X1, X6
- citation_invalid: Q1, Q2, Q3, Q5, Q16, Q18, Q24, Q25, Q26, Q28, Q29, Q32, Q34, Q43, Q44, Q45, Q46, Q49, Q50, Q54, X1
- citation_malformed: Q15
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27, Q55
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`chain_of_thought`**
- answered_unanswerable: X1, X4, X6
- citation_invalid: Q3, Q4, Q7, Q9, Q18, Q22, Q25, Q26, Q27, Q32, Q34, Q35, Q38, Q39, Q40, Q41, Q42, Q45, Q46, Q47, Q49, Q54, Q55
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q4, Q14, Q27, Q43
- output_format: X3, X5
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`revised`**
- citation_invalid: Q1, Q9, Q25, Q26, Q27, Q32, Q34, Q35, Q41, Q45, Q46, Q47, Q49
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55
