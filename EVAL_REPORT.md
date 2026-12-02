# AskTemoc evaluation report

Other sections (corpus, retrieval) are for their owners to add.

## Generation (Role C), 2026-11-29

### Summary

- The app now uses a revised citation prompt with `gpt-4o-mini`, temperature 0, 5 chunks.
- Verbatim citations went from 77% to 87%; expected facts found from 51/56 to 52/56.
- All 6 out-of-corpus questions are declined.
- **Known serious error:** asked how many hours the BS in Computer Science needs, the app answers 120.
  The catalog says 124.
- **Corpus changed after these measurements.** The numbers below are on 202 documents / 874 chunks. On
  1,901 documents / 5,922 chunks (2026-12-02) the prompt ranking holds (`revised` leads on citations and
  faithfulness), but k=3 now loses answers and k=8 edges out k=5. Four of the six out-of-corpus questions
  became answerable because the corpus grew. See `backend/evaluation/results/corpus2_comparison.md`.
- **Not tested on the deployed system.**

### How it was measured

55 questions from Role B's set plus 6 out-of-corpus and, in the regression, 5 misspelled. Retrieval is
the app's query against the shared Neon corpus (202 documents, 874 chunks), read-only. Expected facts
exist for 21 questions. Code and raw answers: `backend/evaluation/`.

### Prompt comparison (k=5, temperature 0)

| Prompt | Facts found (of 56) | Verbatim citations | Claims judged supported | Declined unanswerable |
| --- | --- | --- | --- | --- |
| Previous app prompt | 51 | 77% | 94.6% | 6/6 |
| Direct | 52 | 82% | 94.6% | 5/6 |
| Few-shot | 51 | 75% | 94.9% | 6/6 |
| Chain-of-thought | 52 | 71% | 96.7% | 6/6 |
| **Revised (in use)** | 52 | 87% | 94.6% | 6/6 |

Chain-of-thought was rejected: it dropped its answer marker 5 times, which would show reasoning to users,
and it is slower.

### Chunks sent to the model

k = 3, 5 and 8 scored the same on expected facts. Smaller k gave more unsupported credit-hour figures
(5, 3, 2 questions); larger k gave worse citations (92%, 87%, 81% verbatim) and higher cost. None of
these differences is established as significant. k stays at 5.

### Regression (locked config, through the app's chain)

No errors. Expected facts found: single-fact 16/17, one-program requirements 23/24, comparisons 0/2,
broad 11/11, sample plans 2/2, misspelled 12/13. Latency from one laptop: first token p50 1.0 s,
total p50 3.2 s, p95 5.3 s. Full table and failure list: `backend/evaluation/results/week7_*.md`.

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
