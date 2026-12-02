# ADR 0001: send 5 chunks to the model (k=5), not 8

- Status: accepted, 2026-12-02
- Owner: Role C (generation), `NextDev65`
- Applies to: `RETRIEVAL_K` in `backend/app/services/rag_chain_service.py`

## Context

The app retrieves `k` chunks from Neon and puts them in the prompt. Role B's retrieval numbers (#20) show
recall rising and context precision falling as k grows. Generation needed its own answer: does a fuller,
noisier context give better answers than a cleaner one that sometimes misses?

The corpus changed during the evaluation, from 202 documents / 874 chunks to 1,910 / 5,927 after #17 and
#20 merged, so k was measured on both. Settings: `revised` prompt, `gpt-4o-mini`, temperature 0, 61
questions (21 with expected facts, 6 out-of-corpus), read-only retrieval.

## Results (final corpus, `corpus3_*`)

| | k=3 | k=5 | k=8 |
| --- | --- | --- | --- |
| Facts found (of 56) | 46 | 50 | 52 |
| Questions with all facts (of 21) | 15 | 16 | 18 |
| Questions with a retrieval miss | 11 | 7 | 6 |
| Valid citations | 113/122 (92.6%) | 142/151 (94.0%) | 130/144 (90.3%) |
| Judge: supported claims | 97.2% | 97.0% | 98.3% |
| Out-of-corpus declined | 6/6 | 6/6 | 6/6 |
| Mean latency | 2325 ms | 2519 ms | 2911 ms |
| Cost per run (61 questions) | $0.025 | about $0.036 | $0.050 |

Earlier runs, for context (one fact is one question's worth of noise):

| Run | Facts k=5 / k=8 | Valid citations k=5 / k=8 |
| --- | --- | --- |
| Old corpus (874 chunks) | 52 / 52 | 87% / 81% |
| Interim run, corpus still being ingested (`corpus2`) | 50 / 51 | 90.5% / 91.2% |
| Final corpus (`corpus3`) | 50 / 52 | 94.0% / 90.3% |

## Decision

Keep **k=5**.

- k=3 loses answers (46 facts vs 50) and has the most retrieval misses.
- k=8 finds two more questions' facts (Q7, Q27) and scores equal or slightly higher on the judge, but
  costs about 15% more latency and 38% more per run. Its verbatim-citation rate was lower in two of three
  runs, with no consistent direction overall.
- The gain is small for the cost, and each figure is a single run.

## Consequences

- Questions that fail because the right chunk is never retrieved (CS total hours Q2/Q14/Q46, Q10, Q28, Q45,
  Q49, Q54, Q55) are not fixed by a larger k; they need chunking or retrieval changes.
- Revisit if the corpus changes substantially again, or if retrieval ranking improves enough that the
  extra chunks stop adding noise. Re-run `python -m evaluation.run_eval --variants revised --k 5` and
  `--k 8`, and `evaluation.judge`, before changing the setting.

## Evidence

`backend/evaluation/results/corpus3_comparison.md`, `corpus3_k3.md`, `corpus3_k5.md`, `corpus3_k8.md`,
`corpus3_faithfulness.md`; earlier runs `week5_k3.md`, `week5_k8.md`, `corpus2_*`. The judge is the same
model that wrote the answers, so treat its figures as relative.
