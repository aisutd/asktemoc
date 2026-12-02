# Week 5: ablation and recall vs. precision (2026-11-29)

> **Correction, added in Week 7.** The judge is not reliable enough to certify grounding. It marked
> "BS Computer Science requires 120 hours" as supported in 6 of 7 runs, although 120 appears in none of the
> retrieved chunks (the catalog says 124). Read "claims supported" as an upper bound. Some "facts found"
> are also unsupported guesses (Q46 states 120 and 42 with neither number in its chunks).

61 questions, `gpt-4o-mini`, temperature 0. Judge: `week5_faithfulness.md`.

## Prompt ablation (k=5)

| Variant | Facts found (of 56) | Verbatim citations | Wrong source + no source | Claims supported | Answers with an unsupported claim | Declined unanswerable (of 6) |
| --- | --- | --- | --- | --- | --- | --- |
| `current` | 51 | 77% | 15 | 94.6% | 12/54 | 6 |
| `direct` | 52 | 82% | 20 | 94.6% | 12/55 | 5 |
| `few_shot` | 51 | 75% | 43 | 94.9% | 10/54 | 6 |
| `chain_of_thought` | 52 | 71% | 17 | 96.7% | 4/55 | 6 |
| `revised` | 52 | 87% | 15 | 94.6% | 8/54 | 6 |

- `revised` is ahead on verbatim citations and level elsewhere. It stays in the app.
- `chain_of_thought` has the fewest unsupported claims but makes about half as many claims, has the
  worst verbatim rate, left out its answer marker 5 times, and is the slowest.
- `revised` vs. `current` on unsupported claims is not significant (6 vs. 2 discordant questions, p=0.29).

## Recall vs. precision (`revised`, k = 3, 5, 8)

| | k=3 | k=5 | k=8 |
| --- | --- | --- | --- |
| Facts found (of 56) | 52 | 52 | 52 |
| Questions with no target document retrieved | 4 | 4 | 2 |
| Questions missing a needed fact in context | 3 | 3 | 2 |
| Wrong refusals | 1 | 1 | 1 |
| Declined unanswerable | 6/6 | 6/6 | 6/6 |
| Claims supported | 95.3% | 94.6% | 99.1% |
| Answers with an unsupported claim | 9/53 | 8/54 | 3/54 |
| Verbatim citations | 92% | 87% | 81% |
| Questions stating a credit-hour figure not in their chunks | 5 | 3 | 2 |
| Cost for 61 answers | $0.025 | $0.035 | $0.050 |

- **Extra noise did not make answers worse here.** Facts found were identical question by question.
- With fewer chunks the model more often supplied a credit-hour figure its chunks did not contain
  (`check_numbers.py`). The counts are small.
- k=8 had fewer unsupported claims (p about 0.11, not significant) and more citation mistakes.
- The judge sees the same chunks as the model, so with more chunks it may find support more easily,
  including from a different program's page. This can flatter k=8.

## Judge check

I (the AI assistant, not a team member) checked 15 sampled verdicts against the chunk text: 13 agreed.
Both disagreements were the same claim (120 hours for BS Education 4-8 Science) marked unsupported
although a retrieved chunk states it. Treat the percentages as approximate.
