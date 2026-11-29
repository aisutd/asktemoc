# Week 2: mock retrieval on OpenAI (2026-11-29)

Two mock sources, one question, 3 repeats per variant. `gpt-4o-mini`, temperature 0, seed 42.
Raw outputs: `week2_mock.json`. Reproduce: `python -m evaluation.run_mock`.

| Variant | Citations per run | Verbatim | Mean latency | Mean output tokens |
| --- | --- | --- | --- | --- |
| `current` (main's prompt) | 2, 2, 2 | all | 2.1 s | 90 |
| `direct` | 2, 2, 2 | all | 2.0 s | 90 |
| `few_shot` | 2, 2, 2 | all | 1.6 s | 85 |
| `chain_of_thought` | 2, 2, 2 | all | 3.6 s | 204 |

- All four gave the same correct answer with valid citations.
- `chain_of_thought` shows its reasoning before `FINAL ANSWER:` and takes more tokens and time.
- This is a smoke test: one easy question cannot rank the variants, so all four go on to Week 3.

The Week 2 numbers from `llama3.1:8b` are on `feat/prompt-design` and are not comparable.
