# Retrieval (Role B): week by week

Owner: Sal Fakoya. This page is the map of the retrieval and router work on
AskTemoc: what was done each week, where the code and results are, and where
to read more. Code is organized by what it does, not by week, so it stays
where the rest of the app imports it from.

- Full lab notebook (every step, command and number): `backend/eval/README.md`
- Final report section: "Retrieval (Role B)" in `EVAL_REPORT.md`
- Locked demo config: `backend/eval/results/week6_final_config.md`

## Where things are

| Kind | Folder | What it holds |
|---|---|---|
| Source | `backend/retrieval/` | dense search, BM25, metrics, statistics |
| Experiments | `backend/scripts/` | runnable scripts that produce the results |
| Data | `backend/eval/eval_set.json`, `backend/eval/web_questions.json` | the 55 catalog and 48 web test questions |
| Data | `backend/router/data/` | labeled router questions |
| Outputs | `backend/eval/results/` | every result file, dated |
| Docs | `backend/eval/README.md`, `backend/router/README.md` | notebook and router labeling rules |

Run everything from `backend` with the virtual environment active. Keys go in
`backend/.env` (never committed). Embeddings are cached in `backend/.cache/`
(never committed), so reruns are nearly free.

## Weeks 2 and 3: baseline retrieval and the eval harness

**What:** dense search and BM25 over Neon, an eval harness with MRR, recall
and precision, and a first small vs large embedding comparison (no
difference at the time).

- Source: `retrieval/dense.py`, `retrieval/bm25.py`, `retrieval/db.py`,
  `retrieval/evaluate.py`
- Scripts: `scripts/eval_retrieval.py`; for small vs large,
  `scripts/compare_retrieval.py`, `scripts/embed_chunks_large.py` and
  `retrieval/local_dense.py` (CHECK: confirm these three are yours)
- Results: `eval/results/retrieval_eval_2026-10-21.md`,
  `retrieval_eval_2026-10-21_small-vs-large.md`, `week3_review.md`
- PR: #7 (closed; ported into #20)

## Week 4: metrics review and router batch 1

**What:** reviewed which metrics matter; labeled 90 router questions
(academics, housing, general), 18 frozen as a test set.

- Router: `router/build_batch1.py`, `router/README.md`,
  `router/data/labels_batch1.csv`, `seed_synthetic.csv`,
  `corpus_grounded.csv`, `eval_set_check.csv`
- Read more: `eval/README.md` sections 6 to 8
- PR: #10 (closed; ported into #20)

## Week 4 to 5 (Nov 18): the dedupe merge and context precision

**What:** merged Sahil's corpus dedupe, fixed two bugs it exposed (Windows
paths, `.md` targets), set a baseline, found that Neon changed between two
runs, and added context precision: the share of the context that comes from
a correct document.

- Scripts: `scripts/compare_runs.py`
- Results: `retrieval_eval_2026-11-18.md`, `retrieval_eval_2026-11-18_run2.md`,
  `chunk_budget_2026-11-18.csv`
- Read more: `eval/README.md` sections 3 to 8; issue #19

## Week 5: chunk-size and embedding sweep

**What:** 5 chunk sizes × 2 embedding models on the catalog, compared at
equal token budgets, with significance tests. Inspecting Q34 found catalog
pages that held two degrees; Sahil split them (#29) and the sweep was rerun.
No configuration beats 512/64 significantly; 384/48 large leads after the
split.

- Source: `retrieval/stats.py` (paired bootstrap, randomization test, Holm)
- Scripts: `scripts/sweep_chunking.py`, `scripts/significance.py`,
  `scripts/inspect_question.py`
- Results: `sweep_2026-11-29.md`, `significance_sweep_2026-11-29.md`, and
  after the split `sweep_2026-12-02.md`, `significance_sweep_2026-12-02.md`
- Read more: `eval/README.md` section 9
- PRs: #20 (merged)

## Week 6: full-corpus model comparison, router comparison, locked config

**What:** small vs large vs BM25 on Neon's full corpus (5,880 chunks, 102
questions): large leads on every metric but not significantly; BM25 is
significantly worse. Router: TF-IDF vs embeddings + logistic regression vs
zero-shot `gpt-4o-mini`; both beat TF-IDF on new questions, and the gap
between them (75% vs 83%) is not significant. The team locked 512/64 with
`text-embedding-3-small` for the demo.

- Scripts: `scripts/compare_models.py`, `scripts/compare_router.py`
- Results: `models_neon_2026-12-01.md`, `significance_models_neon_2026-12-01.md`,
  `router_compare_2026-12-02.md`, `router_predictions_2026-12-02.csv`,
  `week6_final_config.md`
- Read more: `eval/README.md` sections 10 and 11
- PRs: #28 (merged), `feat/router-week6` (merged), `docs/week6-final-config` (merged)

## Week 7: regression test and write-ups

**What:** reran the model comparison after the degree split on the corpus
the demo uses (final retrieval regression test); wrote up BM25 vs dense and
classifier vs prompted router.

- Results: `models_neon_2026-12-02.md`, `significance_models_neon_2026-12-02.md`
- Read more: `eval/README.md` sections 10 and 11

## Week 8: evaluation report and deployed system

**What:** the Retrieval section of `EVAL_REPORT.md` (merged into Sahil's
report branch). Testing the deployed system happens at integration, after
Cloud Run embeds questions with `text-embedding-3-small`.

## How to reproduce the final numbers

From `backend` (needs `OPENAI_API_KEY`, plus `NEON_DATABASE_URL` for anything
that reads Neon):

	python scripts/compare_models.py
	python scripts/significance.py eval/results/models_neon_2026-12-02.csv
	python scripts/sweep_chunking.py --large-configs all
	python scripts/significance.py eval/results/sweep_2026-12-02.csv
	python scripts/compare_router.py

## After the demo

The open items (router batch 2 and a hybrid router, 384/48 large on the full
corpus, a reranker, label fixes) are listed in `backend/eval/README.md`,
section 14.