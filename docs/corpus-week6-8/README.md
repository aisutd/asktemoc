# Corpus work, weeks 6 to 8 (2026-12-01)

What this folder is: the notes, summaries and reports from widening the corpus, checking it, and preparing for the demo.
Design and reasons are in [`ARCHITECTURE_DECISIONS.md`](../../ARCHITECTURE_DECISIONS.md); this folder holds the outputs
behind it. Reports are copies of runs; the scripts that produce them are in `backend/scripts/` and `backend/app/services/scrapers/`.

## Result in one table

| Measure | Before the crawl | Final |
|---|---:|---:|
| Live documents / chunks | 202 / ~870 | 1,900 / 5,875 |
| 25 real questions, answer chain run locally | 11 pass | 22 pass |
| Retrieval, 55 labelled questions, dense strict Recall@1 / @5 | 0.639 / n.a. | 0.448 / 0.836 |
| Expected facts in the app's answers | 52 of 56 | 51 of 56 |
| Duplicate audit | 3 identical copies (issue #13) | 0 hard failures |
| Deployed API, 25 real questions | 0 | redeployed 2026-12-02; needs sign-in, not yet confirmed |

## Reports

| File | What it is |
|---|---|
| `reports/chain_smoke_before_crawl_2026-12-01.md`, `..._after_wave1_...` | 25 real questions through the answer chain, before and after the first crawl wave |
| `reports/smoke_local_final.md` | the same 25 questions on the final corpus |
| `reports/deployed_smoke_baseline_2026-12-01.md` | the deployed API: 0 of 25 |
| `reports/deployed_smoke_2026-12-02.md` | the redeployed API without a sign-in: HTTP 401 on every question (auth now required) |
| `reports/retrieval_eval_2026-12-01_{before_crawl,after_wave1,final}.md` | recall and MRR on the 55 labelled questions |
| `reports/answer_facts_*.md` | expected facts found in the app's answers (pre crawl, wave 1, final) |
| `reports/eval_facts_final.md` | each eval question's target documents and facts, in the database and on the live page |
| `reports/corpus_qa_final.md` | 10 random chunks against their source pages (seed 20261201) |
| `reports/web_recall_final.md` | 48 questions about crawled pages: is the right page retrieved |
| [`degree_split.md`](degree_split.md) | 2026-12-02: pages that held two degrees, split into one document each (1,909 documents after) |

## Re-running everything (from `backend/`, after any ingest)

```
python -m app.services.scrapers.dedupe_audit
python scripts/check_git_matches_neon.py
python scripts/check_eval_facts.py --expected <expected.json> --live --crawl-dir <crawl dir>
python scripts/corpus_qa.py --crawl-dir <crawl dir>
python scripts/eval_retrieval.py --questions-file eval_questions.md --refresh-bm25
python scripts/answer_facts.py --expected <expected.json>
python scripts/smoke_deployed.py --local        # or --base-url <api>
python scripts/web_questions.py recall
```

## Open items

See [`NOTES.md`](NOTES.md).
