# corpus3_k5

`gpt-4o-mini`, k=5, temperature=0.0, top_p=1.0, seed 42. Retrieval taken 2026-12-02T08:18:21+00:00 (1910 documents, 5927 chunks). Cost $0.1802.

| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `current` | 49/56 | 17/21 | 1 | 6/6 | 127/155 | 16 / 8 / 4 | 0 | 0 | 3387 | 216 |
| `direct` | 50/56 | 16/21 | 1 | 6/6 | 147/161 | 5 / 6 / 3 | 0 | 0 | 2627 | 162 |
| `few_shot` | 47/56 | 16/21 | 1 | 6/6 | 155/183 | 6 / 10 / 12 | 0 | 0 | 2526 | 149 |
| `chain_of_thought` | 41/56 | 13/21 | 0 | 6/6 | 99/135 | 28 / 4 / 4 | 0 | 0 | 3999 | 262 |
| `revised` | 50/56 | 16/21 | 1 | 6/6 | 142/151 | 2 / 6 / 1 | 0 | 0 | 2519 | 157 |

## Failures by question

**`current`**
- citation_invalid: Q3, Q4, Q7, Q12, Q13, Q18, Q21, Q24, Q25, Q26, Q27, Q29, Q35, Q36, Q42, Q45, Q49, Q50, Q52, Q54, Q55
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q14, Q27, Q55
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`direct`**
- citation_invalid: Q1, Q12, Q29, Q32, Q33, Q34, Q35, Q36, Q38, Q46, Q47, Q50
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`few_shot`**
- citation_invalid: Q1, Q2, Q3, Q4, Q5, Q10, Q16, Q18, Q19, Q22, Q24, Q25, Q26, Q29, Q34, Q43, Q46, Q49, Q50, Q54
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27, Q55
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`chain_of_thought`**
- citation_invalid: Q1, Q3, Q4, Q5, Q7, Q9, Q18, Q21, Q25, Q26, Q27, Q32, Q33, Q34, Q35, Q37, Q38, Q40, Q41, Q42, Q45, Q48, Q49, Q54, Q55
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q4, Q14, Q27, Q33, Q43, Q49, Q55
- output_format: X1, X2, X3, X4, X5, X6
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55

**`revised`**
- citation_invalid: Q1, Q9, Q12, Q22, Q25, Q34, Q35, Q45, Q46
- context_incomplete: Q2, Q14, Q46, Q55
- missed_facts: Q7, Q14, Q27
- over_abstention: Q14
- retrieval_miss: Q10, Q27, Q28, Q45, Q49, Q54, Q55
