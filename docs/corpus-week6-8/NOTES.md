# Notes, 2026-12-01

## What was done
- Crawler for about 32 `*.utdallas.edu` hosts (sitemaps, robots.txt and crawl delay obeyed, honest user agent, resumable);
  1,925 URLs fetched, 1,700 pages kept.
- Duplicate control at every stage plus a standing database audit (`dedupe_audit`). Last ingest: 0 hard failures, 32 pages
  dropped before ingest, 2 refused at ingest.
- Weekly re-scrape job (hash-based change detection, guards on large changes), git-vs-Neon export and check scripts.
- Quality gates and reports (this folder), 48 verified questions about crawled pages (`backend/eval/web_questions.json`).
- Merged to main: PRs 25, 18, 27, 24, 29 (degree split, see [degree_split.md](degree_split.md)), 26 (EVAL_REPORT corpus
  section, together with the retrieval section) and 38 (this folder). Teammates' PRs 16 (deploy) and 21
  (generation) are merged too.
- 2026-12-02: nine catalog pages that held two degrees were split into one document per degree; Neon now holds 1,909
  live documents.

## Problems found
- Deployed API could not answer on 2026-12-01: the build embedded queries at 3072 dimensions and Neon holds 1536.
  2026-12-02: PRs 16 and 21 are merged and the API was redeployed from main. Chat now requires a UTD sign-in (HTTP 401
  without one), so the fix still has to be confirmed with a signed-in smoke test (`smoke_deployed.py --token`).
- Do not move to the large embedding model before the demo (column size, re-ingest, invalid eval numbers).
- Retrieval rank fell as the corpus grew nine times; answers lost almost nothing. Next step is re-ranking.
- Three questions still fail in the chain: two catalog credit-hour questions (expected fact does not match) and "What is the
  Bursar's Office email address?" (wrong page retrieved).
- Source-site content problems the corpus copies: a January 2026 financial-aid deadline still posted, two pages that disagree
  on a refund rule, a tuition table cell ($5,222) that differs from the text ($5,522), an old crisis hotline number.
  Crisis, medical and legal pages are in the corpus; answers about them need care.

## Not covered
Parking and transit (the host is unreachable off campus), dining, the business school's pages, a refresh of the
undergraduate catalog. Seven short or navigation pages (for example `site/utdallas.edu/hero8`) could be retired.

## Not tested
The weekly Cloud Run Job and Scheduler deploy files have never been run. Quality checks were done with AI assistance and
have not been repeated by a second person.
