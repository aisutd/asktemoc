# AskTemoc evaluation report

Other sections (retrieval) are for their owners to add. The corpus section below was written 2026-12-01.

## Corpus (2026-12-01, final state before the demo)

### Summary

The corpus grew from 199 undergraduate catalog documents (plus 3 web pages) to 1,900 live documents and 5,875 chunks: 80 graduate
catalog pages and 1,618 pages from 32 `*.utdallas.edu` hosts, found from the sites' own sitemaps and fetched with an honest user
agent that obeys `robots.txt` and crawl delays. Every document is embedded with one model (text-embedding-3-small, 1536). Design
and reasons: `ARCHITECTURE_DECISIONS.md`.

| Measure | Before | After |
|---|---:|---:|
| Documents / chunks | 202 / ~870 | 1,900 / 5,875 |
| 25 real student questions, answer chain run locally | 11 pass | 22 pass |
| Retrieval on the 55 labelled questions, dense strict Recall@1 / @5 | 0.639 / n.a. | 0.448 / 0.836 |
| Expected facts found in the app's answers (56 facts, 21 questions) | 52 | 51 |
| Duplicate audit | 3 identical overview copies (issue #13, fixed) | 0 hard failures |

### Duplicate control

Nine layers: URL canonicalization, redirect and canonical-link handling, noindex and draft pages, site boilerplate removal, thin
pages, exact content hash, near-duplicate detection (simhash then Jaccard 0.85), ingest-time guards (hash, URL owner, pending
batch), and `dedupe_audit`, which fails on identical documents, empty documents, missing embeddings and mixed vector sizes. The
last ingest dropped 32 pages in these checks and the audit found no identical content. Three warnings are pairs of double-major
programs whose titles are the same words reversed (Jaccard about 0.96); they are different catalog pages and were kept.

### Spot check

Ten chunks drawn at random (seed 20261201) were compared with their source pages by the share of each chunk's text found on the
page. Eight were at 98% or more. Two were not: `web/utd_home` (0%: the news block on the home page changed since week 2) and a
club-sports page (80%). A separate reading of earlier draws by a language model found one error in the reading, not in the
corpus. The home-page news chunk is stale by design; news is excluded from crawls from now on.

### Eval set

54 of 55 questions have their target documents present and their expected facts in both the stored text and the live page. Q55
(Bursar email and hours) is on the live site but the crawler's copy of the tuition page has no footer; the footer text was fetched
separately and matches. Source-site issues found (the corpus copies them): a financial-aid deadline from January 2026 still
posted, two pages that disagree on a refund rule, a tuition table cell that differs from the surrounding text, a crisis page with
a phone number that has changed.

### What this does not show

- Recall on the labelled set fell as the corpus grew nine times; the labels name one page per question and many near-topic pages
  now compete. The answer check, not rank, is the measure used.
- Two catalog credit-hour questions and "What is the Bursar's Office email address?" still fail in the chain; the first two do not
  match their expected fact, the third retrieves the wrong page.
- Parking, dining, the business school's pages and a refresh of the undergraduate catalog are not in the corpus.
- The quality checks were run with AI assistance and have not been repeated by a second person.

## Generation (Role C), 2026-11-29

### Summary

- The app now uses a revised citation prompt with `gpt-4o-mini`, temperature 0, 5 chunks.
- Verbatim citations went from 77% to 87%; expected facts found from 51/56 to 52/56.
- All 6 out-of-corpus questions are declined.
- **Known serious error:** asked how many hours the BS in Computer Science needs, the app answers 120.
  The catalog says 124.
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
