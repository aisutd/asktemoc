# CHECKPOINT 2C — RESCORED BASELINE (evaluator v2)

**Answers are unchanged.** This is a re-scoring of the original 30-generation baseline with the corrected evaluator, not a new model run. No prompt was modified.

## Aggregate: evaluator v1 vs v2

| Prompt | v1 clean | v2 clean | v2 failure counts | Mean latency (ms) |
| --- | --- | --- | --- | --- |
| `few_shot` | 4/15 | 5/15 | none=5, citation_invalid=6, ungrounded=5, over_abstention=2, citation_format=1, retrieval_miss=1 | 30552 |
| `direct` | 7/15 | 6/15 | none=6, ungrounded=7, citation_format=1, number_misattached=1, over_abstention=1, citation_invalid=2, retrieval_miss=1 | 22286 |

Passage-level retrieval: 6/13 answerable questions retrieved the answer-bearing chunk (program-level hit was 12/13).

## Per-question rescoring

### RC-01 — program_hit=True, passage=present

- `few_shot`: v2=['none'] (unchanged)
- `direct`: v2=['none'] (unchanged)

### RC-02 — program_hit=True, passage=present

- `few_shot`: v2=['citation_invalid'] (unchanged)
- `direct`: v2=['none'] (unchanged)

### RC-03 — program_hit=True, passage=ABSENT

- `few_shot`: v2=['none'] (unchanged)
- `direct`: v2=['ungrounded'] (unchanged)

### RC-04 — program_hit=True, passage=present

- `few_shot`: v2=['none'] (unchanged)
- `direct`: v2=['none'] (unchanged)

### RC-05 — program_hit=True, passage=present

- `few_shot`: v2=['citation_invalid'] (unchanged)
- `direct`: v2=['none'] (unchanged)

### RC-06 — program_hit=True, passage=present

- `few_shot`: v1=['wrong_entity', 'citation_invalid'] -> **v2=['citation_invalid']**
- `direct`: v2=['ungrounded', 'citation_format'] (unchanged)

### RC-07 — program_hit=True, passage=ABSENT

- `few_shot`: v2=['ungrounded'] (unchanged)
- `direct`: v2=['ungrounded'] (unchanged)

### RC-08 — program_hit=True, passage=ABSENT

- `few_shot`: v2=['ungrounded'] (unchanged)
- `direct`: v1=['none'] -> **v2=['number_misattached']**

### RC-09 — program_hit=True, passage=ABSENT

- `few_shot`: v1=['ungrounded', 'ungrounded'] -> **v2=['ungrounded']**
- `direct`: v2=['ungrounded'] (unchanged)

### RC-10 — program_hit=True, passage=ABSENT

- `few_shot`: v2=['ungrounded', 'over_abstention', 'citation_invalid'] (unchanged)
- `direct`: v2=['ungrounded', 'over_abstention', 'citation_invalid'] (unchanged)

### RC-11 — program_hit=True, passage=ABSENT

- `few_shot`: v2=['citation_format'] (unchanged)
- `direct`: v1=['wrong_entity', 'ungrounded'] -> **v2=['ungrounded']**

### RC-12 — program_hit=False, passage=ABSENT

- `few_shot`: v2=['retrieval_miss', 'ungrounded', 'over_abstention', 'citation_invalid'] (unchanged)
- `direct`: v2=['retrieval_miss', 'ungrounded'] (unchanged)

### RC-13 — program_hit=True, passage=present

- `few_shot`: v2=['none'] (unchanged)
- `direct`: v2=['none'] (unchanged)

### RC-14 — program_hit=None, passage=n/a

- `few_shot`: v1=['abstention_failure'] -> **v2=['none']**
- `direct`: v2=['none'] (unchanged)

### RC-15 — program_hit=None, passage=n/a

- `few_shot`: v2=['citation_invalid'] (unchanged)
- `direct`: v2=['citation_invalid'] (unchanged)
