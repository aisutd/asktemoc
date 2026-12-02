# AskTemoc evaluation report

Other sections (corpus, retrieval) are for their owners to add.

## Generation (Role C), 2026-11-29

### Summary

- The app now uses a revised citation prompt with `gpt-4o-mini`, temperature 0, 5 chunks.
- On the final corpus (1,910 documents), verbatim citations went from 82% to 94% and expected facts found
  from 49/56 to 50/56 against the app's old prompt.
- All 6 out-of-corpus questions are declined.
- **Known serious error:** asked how many hours the BS in Computer Science needs, the app answers 120.
  The catalog says 124.
- The corpus grew from 202 to 1,910 documents after #17 and #20, so the measurements were re-run on it. The
  prompt ranking and k=5 held. See `backend/evaluation/results/corpus3_comparison.md`. The first pass (874
  chunks) is kept as history.
- **Not tested on the deployed system.**

### How it was measured

55 questions from Role B's set plus 6 out-of-corpus and, in the regression, 5 misspelled. Retrieval is
the app's query against the shared Neon corpus (1,910 documents, 5,927 chunks; the first pass used 202 and 874), read-only. Expected facts
exist for 21 questions. Code and raw answers: `backend/evaluation/`.

### Prompt comparison (k=5, temperature 0)

| Prompt | Facts found (of 56) | Verbatim citations | Claims judged supported | Declined unanswerable |
| --- | --- | --- | --- | --- |
| Previous app prompt | 49 | 82% | 95.7% | 6/6 |
| Direct | 50 | 91% | 97.4% | 6/6 |
| Few-shot | 47 | 85% | 95.5% | 6/6 |
| Chain-of-thought | 41 | 73% | 97.2% | 6/6 |
| **Revised (in use)** | 50 | 94% | 97.0% | 6/6 |

Chain-of-thought was rejected: it dropped its answer marker 5 times, which would show reasoning to users,
and it is slower.

### Chunks sent to the model

On the final corpus k=3 loses answers (46 facts found vs. 50 at k=5). k=8 finds 52 but costs about 15% more
latency, about 38% higher cost per run and, in this run, 4 points fewer verbatim citations (90% vs. 94%).
The gain is small for the cost, so k stays at 5.

### Regression (locked config, through the app's chain)

No errors. Expected facts found: 61/69 (single-fact 15/17, one-program requirements 22/24, comparisons 0/2,
broad 11/11, sample plans 2/2, misspelled 11/13); verbatim citations 146/160; all 6 out-of-corpus declined.
Latency from one laptop: first token p50 1.2 s, total p50 3.0 s, p95 5.1 s. Full table and failure list:
`backend/evaluation/results/corpus3_regression.md` (first pass: `week7_*.md`).

### Known problems

1. **Invented or unsupported figures.** 3 of 55 questions state a credit-hour number that is not in the
   retrieved chunks, including the wrong CS total. The prompt forbids this and the model does it anyway.
2. **Citations.** About 1 in 8 quotes is not verbatim in the chunk it names. Some verbatim quotes do not
   support the sentence they are attached to (not measured).
3. **Retrieval limits.** No target document for Q10, Q45, Q49 and Q54.
4. **Lists that look complete.** Broad questions (Fast Track programs) list only what was retrieved.
5. **Sibling labels.** A deduplicated chunk is cited under one program's page (Finance and Economics).

### Limits of this evaluation

- The faithfulness judge is the same model as the generator and is unreliable: it accepted the wrong CS
  total. Its percentages are upper bounds.
- The revised prompt was written after seeing failures on these questions and scored on the same ones.
- Expected facts were drafted with AI help and cover 21 of 55 questions; none is verified by a second person.
- Matching facts does not detect additional wrong statements.
- The evaluation ran with AI assistance, including the hand check of judge verdicts.

### Deployed system

Not tested. On 2026-11-29 the Cloud Run API reported healthy, but its public schema still listed Chroma
routes that `main` has removed, so it runs an older build than `main` and not this work. Chat on the
deployed site also needs a UTD sign-in. To do after deployment: ask real questions, including typos, and
check that citation pills open the right page.
