# Architecture decisions: corpus, scraping and chunking

Owner: data role. Written 2026-12-01. Each decision says what was chosen, why, the evidence, and what it costs.
Where a decision is open, it says so and who has to make it. Code that exists only in an open pull request is marked.

## Contents

1. [What is in the corpus and why](#1-what-is-in-the-corpus-and-why)
2. [How pages are fetched](#2-how-pages-are-fetched)
3. [How text is extracted](#3-how-text-is-extracted)
4. [How duplicates are kept out](#4-how-duplicates-are-kept-out)
5. [How documents are identified and stored](#5-how-documents-are-identified-and-stored)
6. [Chunking](#6-chunking)
7. [Embedding model and vector size (open)](#7-embedding-model-and-vector-size-open)
8. [Keeping the corpus fresh: the re-scrape design](#8-keeping-the-corpus-fresh-the-re-scrape-design)
9. [Quality gates](#9-quality-gates)
10. [Known problems and open decisions](#10-known-problems-and-open-decisions)

---

## 1. What is in the corpus and why

**Decision.** Four kinds of document, all in the same three tables (`documents`, `chunks`, `embeddings`):

| Kind | Title form | Source | Notes |
|---|---|---|---|
| Undergraduate catalog | `<program>/requirements`, `<program>/example` | catalog.utdallas.edu, one page per program plus its sample four-year plan | the original corpus; 199 documents |
| Catalog overview | `undergraduate_catalog_overview/requirements` | the catalog's program index page | replaces three identical copies (issue #13) |
| Graduate catalog | `site/catalog.utdallas.edu/<slug>` | graduate program pages, found from the graduate programs index | 80 documents; added 2026-12-01 |
| Student-facing sites | `site/<host>/<slug>` | about 30 `*.utdallas.edu` sites (bursar, financial aid, registrar, admissions, housing, counseling, health center, wellness, insurance, Comet Card, police, career, library, IT, international students, orientation, ...) | 1,618 documents from 32 hosts; added 2026-12-01 |
| Web pages | `web/utd_home`, `web/utd_academics`, `web/utd_tuition_rates` | three Crawl4AI pages | from week 2; referenced by eval questions Q52-Q55 |

**Why.** The catalog answers "what does this degree require" and nothing else. The query router (`backend/router/README.md`) sends
questions to housing, academics or general, and before this work retrieval had nothing for housing or general. A test of 25
real questions answered 11 from the catalog-only corpus; the 12 housing, graduate and student-services questions all failed
because the content was absent (`backend/analysis/chain_smoke_before_crawl_2026-12-01.md`).

**Chosen from the sitemaps, not by link-following.** Every UTD WordPress site publishes `wp-sitemap.xml`. All the sitemaps
together list about 2,100 static pages, so the sites can be covered in hours rather than weeks, and the sitemap is the site
owner's own statement of which pages are pages. A site with no sitemap (the graduate catalog) is read from the links on an
index page, and any other host without one from the links on its home page, always only to pages on the same host.

**How the student-service hosts were found.** They were not guessed: after the first crawl, the saved HTML was searched for
links whose visible text mentions parking, dining, Comet Card, orientation, health center and similar. That found
`studenthealthcenter`, `studentwellness`, `insurance`, `cometcard`, `transferservices`, `transition` and `icp`. Parking and
transit are published on `services.utdallas.edu`, which does not resolve from outside the campus network, so they are not in
the corpus; the main site's visitor-parking page is the only parking content reachable. No dining site was found.

**Left out on purpose.** News, events and calendar pages (time-sensitive and numerous), people and directory pages, anything
with a query string (search, pagination), file downloads (PDF, Word, images), login pages, `coursebook.utdallas.edu`
(dynamic), pages marked `noindex`, pages whose address contains `draft`, and the 2027 catalog (its `robots.txt` disallows it).
Department sites (engineering, natural sciences, behavioral sciences, social sciences) are sampled, not exhausted: the most
relevant pages first, capped per host.

**Cost.** Student-services pages change often and some carry dates that are already past (a financial-aid deadline from
January 2026 is still on the site). The corpus copies what the site says. See section 10.

## 2. How pages are fetched

**Decision.** A crawler that identifies itself and obeys the sites' rules (`backend/app/services/scrapers/sitecrawl.py`, PR #18):

- User agent `AskTemocBot/1.0 (+https://github.com/aisutd/asktemoc; UT Dallas student AI assistant)`. It never pretends to be
  a browser.
- `robots.txt` is read per host. Several UTD sites publish two `User-agent: *` groups, and Python's standard parser reads only
  the first, which on the main site is the group without the delay. The crawler merges every group that applies and takes the
  most specific rule, so a `Disallow` is never beaten by an earlier `Allow: /`. (Both cases are covered by tests.)
- `Crawl-delay`: UTD asks for **30 seconds** between requests on every WordPress site. Hosts are crawled in parallel, one
  request at a time each, so the delay is per host. A site with no stated delay gets 10 seconds.
- A host that answers 403, 429 or 5xx five times in a row is dropped for the run. The crawler does not retry harder or change
  how it presents itself.
- Every request is recorded in `manifest.jsonl`, so a stopped crawl resumes. Raw HTML is saved (gzipped) so the text extractor
  can change without asking the sites again.

**Why not a headless browser.** The undergraduate catalog was scraped with Playwright. Since the evening of 2026-11-18 the catalog's
load balancer answers HTTP 403 to that browser, and it answers 200 to a request that identifies itself, with `robots.txt`
permitting the page. The block is aimed at headless browsers, so the honest route is the one that works and the one that
respects the site. The re-scrape (`rescrape.py`) still uses Playwright for the undergraduate catalog and is therefore blocked
today; its guard stops the run instead of recording an empty catalog (section 8).

**Evidence.** In one afternoon the crawler fetched about 1,750 pages from 25 hosts with 7 errors; a smaller second pass
re-fetched the demo-relevant pages with the improved extractor.

**Cost.** At 30 seconds per page per host, the largest site (about 320 pages) needs about 2.7 hours for a full pass. That is
why a per-host cap and priority order exist (pages whose address mentions admission, tuition, aid, housing, registration,
health, safety, career, hours, contact, FAQ and similar come first).

## 3. How text is extracted

**Decision.** Take everything inside the page's `<main>` region and keep its structure: headings as `#`, list items as `-`,
table rows joined with ` | `, and the target of `mailto:` and `tel:` links written out when it is not already the link text.
Menus are removed by deleting repeated lines per site (section 4). Footer contact blocks (email, phone, address, hours) are read
separately, once per host, and attached to the host's home page. `trafilatura` is only a fallback for pages with no usable
main region.

**Why not `trafilatura` alone.** It was the first choice and it silently dropped contact information. On the Bursar's Contact
Us page the raw HTML shows 20 email addresses; `trafilatura` kept 1, the new extractor keeps all 20. The same loss removed the
Bursar's own footer (email, phone, hours), and a question that passed before the crawl ("What is the Bursar's email?") failed
after it. The new extractor adds 6 to 22 percent more text on the pages compared; on the one checked line by line the extra
lines were section headings and a social-media list, not navigation.

**Cleaning.** After extraction, `finalize` removes the catalog's stray `bugz` and `FACG>` lines and `Updated:` stamps,
`(text with tooltip)` placeholders, a sample table's fake `555-555-5555` phone, and personal email addresses
(`@gmail.com`, `@yahoo.com`, ...) that appear on student-organization pages. UTD addresses and office phone numbers are kept.

## 4. How duplicates are kept out

Duplicates hurt retrieval directly: in the Week 3 review, exact copies of the same text took the top results and made strict
Recall@5 0.761 against 0.889 once copies were allowed to count. Fixing them (issues #11-#15) raised strict Recall@5 to 0.928.
The checks now sit at every stage, from cheap to loose:

| Stage | Check | Catches |
|---|---|---|
| Discovery | canonical URL (https, lower-case host, no fragment or tracking parameters, directory slash); `www.` folded into the same key | the same page listed twice |
| Fetch | redirect target, `<link rel="canonical">`, `noindex` | aliases and pages that ask not to be indexed |
| Crawl | the same canonical page reached by two requests | |
| Clean | lines that appear on at least a quarter of a site's pages are removed; pages that are thin afterwards are dropped | menus, footers, cookie notices |
| Finalize | exact content hash; near-duplicate (word 3-gram simhash to find candidates, Jaccard of at least 0.85 to confirm) | the same program listed under two schools (4 pairs in the graduate catalog) |
| Ingest | content hash already stored; **URL already stored under another document**; the same document twice in one run | a page an earlier pipeline stored with different text |
| Embed | chunk text already stored: store once, record every source in `chunk_metadata.also_in` | shared paragraphs |
| After every ingest | `dedupe_audit`: identical documents, a crawled page sharing a URL with another document, documents without chunks, chunks without embeddings, mixed vector sizes (all hard failures); near-duplicates and short documents (warnings) | everything above, in the database itself |

The "URL already stored" rule exists because the audit found a miss: the crawl re-fetched the Bursar tuition-rates page,
already stored as `web/utd_tuition_rates`, and the two extractions differed enough (88 percent similar) to pass the
hash check. The copy was retired (soft-deleted, logged) and the rule added.

**Accepted near-duplicates.** Three reversed-name double majors ("Biology and Criminology" and "Criminology and Biology") are
96 percent similar and both are kept, so a question under either name finds a document with that name in its title.

**Cost.** A near-duplicate check can discard a page that is only similar. All four pairs it removed were the same program under
two schools at 98 to 99.5 percent, and the kept copy stays retrievable.

## 5. How documents are identified and stored

- Document id: `sha256("<key>")[:32]`, where the key is `<program>/<requirements|example>.txt` for catalog pages and
  `site/<host>/<slug>.md` for crawled pages. The same key always gives the same id, so a re-scrape updates a document instead
  of adding a copy.
- `documents.source` is the page's URL (the first re-scrape moved the old local file paths to URLs). `doc_metadata` holds
  `content_hash`, `url`, and for crawled pages the host, page title, sitemap `lastmod` and crawl time.
- `scrape_log` (migration 003) records every check: new, changed, unchanged, failed, duplicate or removed, with the hash, HTTP
  status and word count, in the same transaction as the change it describes.
- Certificates published on a combined school page are cut at their `Certificate in ...` headings, so each certificate is its own
  document (issues #11 and #12). The 22 certificate documents carry a short header (catalog name, school) in front of the cut
  section; in the one certificate chunk the spot check drew, that header was the only text not on the live page.
- `models.Embedding.vector` no longer fixes a size; the database column does (section 7).
- Deleting is soft: `is_deleted`. Retrieval ignores a deleted document. `retire` records why.

## 6. Chunking

**Decision in force.** 512 tokens with 64 tokens of overlap, counted with `cl100k_base`, as chosen in Week 1.

**Evidence for something else.** The retrieval sweep (`backend/eval/results/sweep_2026-11-29.md`) compared 256, 384, 512, 768
and 1,024 tokens with both embedding models. 768/96 with the large model is the only configuration that improves all six
measures against the baseline (nDCG@10 0.904 against 0.836, recall within 3,072 tokens 0.924 against 0.897), and the
retrieval owner recorded it as the provisional choice. It has not been applied to the database.

**What changes if it is applied.** Re-embed everything. Both are now environment settings (`CHUNK_SIZE`, `CHUNK_OVERLAP`,
`OPENAI_EMBEDDING_MODEL`), so the loader and the re-scrape produce the new layout without code changes. Section 7 explains why
the embedding model must be decided together with the deployment.

**Findings that bear on chunking.**

- Chunk 0 of every catalog page begins with the same toolbar text ("UT Dallas 2025 Undergraduate Catalog / Download page as a
  PDF ..."), which makes pages look alike. It is the only text in the spot-checked chunks that is not on the live page.
  Stripping it before chunking is the open item from the sweep and needs a re-embed.
- A chunk that is missing from a document because it was stored under another document (a merged duplicate) cannot be rebuilt
  from that document. It affects 2 of 199 catalog documents.
- Eleven catalog files hold two programs (a BA and its BS) on one page, so the BS has no document of its own.
- Number answers depend on the right chunk being retrieved. The app answered "120" for the BS in Computer Science credit
  hours although the stored page says 124; the figure 124 is in chunk 1, and other pages (Data Science, 120) compete for the
  top results. That is a retrieval and generation problem, not a corpus error.

## 7. Embedding model and vector size (open)

Three things currently disagree:

| Where | Model | Vector size |
|---|---|---|
| Neon (all 1,909 documents) | `text-embedding-3-small` | 1536 |
| `main`'s code default | `text-embedding-3-small` | 1536 |
| the deployed Cloud Run API until 2026-12-02 (an older build) | embeds each question with a 3072-dimension model | 3072 |

Every question to the deployed API fails with `different vector dimensions 1536 and 3072`. A smoke test of 25 questions
passed 0 of 25 (`backend/analysis/deployed_smoke_baseline_2026-12-01.md`). The same questions through `main`'s answer chain
against the same database passed 20 of 25.

**Update 2026-12-02.** PR #16 (deploy workflow) and PR #21 (generation) are merged and the API has been redeployed
from `main`: its route list now matches `main` and the admin routes are closed. Chat now requires a UTD sign-in, so the smoke
test without a token gets HTTP 401 on all 25 questions (`backend/analysis/deployed_smoke_2026-12-02.md`); the vector-size
error no longer shows, but whether answers work has to be confirmed with a signed-in token (`--token`) or in the browser.

**Options.**

1. Set `OPENAI_EMBEDDING_MODEL=text-embedding-3-small` on the Cloud Run service. No data changes; matches `main`, the evaluated
   retrieval numbers and the generation evaluation. Needs someone with GCP access; it takes about two minutes in the console.
2. Move the database to the large model (3072) and 768/96 chunks, as the sweep suggests. Everything is re-embedded and the
   column is altered; the generation evaluation would have to be redone on the new corpus.

**Recommendation.** Option 1 for the demo, option 2 afterwards as one deliberate change with its own evaluation. Cost is not
a factor: re-embedding the whole corpus with either model costs under two dollars.

## 8. Keeping the corpus fresh: the re-scrape design

Final design (PR #18). Parts marked *built* are tested; parts marked *not built* are described so they can be done.

- **Schedule.** Weekly, Sunday 02:00 America/Chicago, as a Cloud Run Job started by Cloud Scheduler. The API image has no
  browser, so the job has its own image. *Built* (`deploy/`); *not run against a real project*.
- **What it fetches.** The catalog and web pages (`rescrape.py`) and the student-facing sites (`sitecrawl.py`). Because the
  crawler stores each page's sitemap `lastmod`, ETag and extractor version, a weekly pass only fetches pages that changed,
  that were fetched with an older extractor, or that are more than 7 days old. *Built.*
- **Change detection.** sha256 over text normalized (Unicode NFKC, collapsed whitespace, the `Updated:` stamp removed),
  compared with `doc_metadata.content_hash` on the stored document. An unchanged page is not embedded again. *Built.*
- **Where the log lives.** `scrape_log` in Postgres, written with the change. The hash that decides "changed" lives on the
  document, so the log can never say a page is current while its embeddings failed. *Built.*
- **A bad page never replaces a good one.** A page must be HTTP 200 and have real content (60 words, or 15 with contact
  details). Otherwise it is logged as failed and the stored document is kept. After three failed runs in a row with a
  404 or 410 the document is soft-deleted; timeouts and server errors never delete. *Built.* The count is per run, not per
  week; repeated manual runs advance it faster.
- **Guards that stop a run before it writes anything** (exit code 2): more than 30 percent of existing pages changed; more
  than 30 percent failed; a full run found no catalog programs at all (blocked or redesigned). The first guard tripped on the
  first real run (68 of 187 pages had genuinely changed since October) and `--force` was used after the differences were read. *Built.*
- **After every run.** `dedupe_audit` (section 4). *Built*; wiring it into the job's last step is a one-line change, *not done*.
- **Keeping git in step.** The job's disk is ephemeral and cannot commit. `--save-dir` writes fetched pages to the corpus
  folders when run where it can; `scripts/export_neon_docs.py` writes Neon's own text back to the folders and
  `scripts/check_git_matches_neon.py` proves they agree (196 of 199 catalog documents match; PR #25). *Built.* Crawled site
  pages are kept in the crawl's own folder, not in git. *Not built.*
- **Announcing runs.** Run re-scrapes against Neon on the schedule, and post in the team chat before any manual run. The first
  production refresh ran three times in one evening and changed what the corpus held while others were measuring it.
- **Not built.** The undergraduate catalog is still fetched with Playwright and is blocked. The same site crawler can fetch it
  (section 2); its text format differs from what is stored, so the first run would re-embed the 199 catalog documents once
  (about one cent). Recommended after the demo, so one pipeline remains.

## 9. Quality gates

Run these after any ingest. All are read-only.

| Gate | Command (from `backend/`) | What it tells you |
|---|---|---|
| Duplicates and structure | `python -m app.services.scrapers.dedupe_audit` | hard failures: identical documents, empty documents, missing embeddings |
| Git matches Neon | `python scripts/check_git_matches_neon.py` | the folders rebuild what the database holds |
| Eval facts still true | `python scripts/check_eval_facts.py --expected <expected.json> --live --crawl-dir <dir>` | targets exist and each expected fact is on the stored text and the live page |
| Spot check | `python scripts/corpus_qa.py --crawl-dir <dir>` | ten random chunks compared with their live pages |
| Retrieval | `python scripts/eval_retrieval.py --questions-file eval_questions.md --refresh-bm25` | recall and MRR on the 55 labelled questions |
| Answers | `python scripts/answer_facts.py --expected <expected.json>` | the expected facts in what the app says |
| Real questions | `python scripts/smoke_deployed.py --local` (or `--base-url <api>`) | 25 student questions with pass/fail checks |

**Final state before the 2026-12-02 demo** (live corpus, all gates run after the last ingest):

| Measure | Result |
|---|---|
| Live documents / chunks | 1,900 / 5,875 (199 undergraduate catalog, 80 graduate catalog, 1,618 site pages, 3 web pages); one embedding model, one vector size (1536) |
| Duplicate audit | 0 hard failures; 11 warnings: 3 reversed-title double-major pairs, 1 non-URL source, 7 short pages (a few navigation fragments such as `site/utdallas.edu/hero8` should be retired) |
| Retrieval, 55 labelled questions (dense, strict) | Recall@1 0.448, @5 0.836, @10 0.894 (before the crawl: 0.639 @1) |
| Questions about crawled pages (48) | the right page is the top chunk's source for 30, in the top 5 for 40 |
| Expected facts in the app's answers | 51 of 56 (53 of 56 on the earlier 270-page corpus; Q27 and Q55 each lost one fact, Q2 and Q14 never matched) |
| Real questions, local answer chain | 22 of 25 pass (11 before the crawl); failures: two catalog credit-hour questions whose expected fact does not match, and "What is the Bursar's Office email address?" |
| Eval set vs live pages | 54 of 55 questions ok; Q55 reports the footer contact details missing only because the crawler copy of the tuition page has no footer, the footer text (email, hours) was fetched live on 2026-12-02 |
| Spot check, 10 random chunks | 8 of 10 at 98% or more of their text found on the source page; `web/utd_home` is a stale news block (0%), a club-sports page at 80% |
| Deployed API | 0 of 25 on 2026-12-01 (vector size mismatch); redeployed from `main` on 2026-12-02, now needs sign-in, answers not yet confirmed (section 7) |

Retrieval rank fell as the corpus grew 9x: more near-topic pages compete for the top slot, which the answer check shows
mostly does not cost facts. The remaining retrieval work is re-ranking, not more crawling.

A change that raises the number of documents has to be read against the first and fourth rows: adding 212 pages lowered
labelled-page Recall@1 from 0.639 to 0.485 while the app's answers on the 21 questions with expected facts went from 52 to 53
of 56 facts. Retrieval rank on a fixed label set undercounts a bigger corpus; the answer check is the one that matters.

## 10. Known problems and open decisions

| # | Problem | Who decides | Status |
|---|---|---|---|
| 1 | Deployed API could not answer (vector size mismatch, section 7) | whoever owns GCP | redeployed from `main` 2026-12-02 (PRs #16, #21); confirm with a signed-in smoke test |
| 2 | Embedding model and chunk size for production (section 7) | retrieval and backend owners | open |
| 3 | The CS credit-hour answer is wrong (120 for 124); numbers come from the wrong chunk | generation owner | open |
| 4 | Catalog toolbar text at the start of chunk 0 | data role | needs a re-embed; do with item 2 |
| 5 | Undergraduate catalog refresh is blocked for Playwright | data role | design in section 8 |
| 6 | Source pages that are out of date or contradict each other. The financial-aid deadlines page still shows January 15, 2026 priority dates. The Bursar says a refund takes 2-3 business days by direct deposit or 7-15 by check; the Financial Aid FAQ says 3 to 5. A UTD crisis page still lists 1-800-273-TALK (it still reaches 988) | UTD web owners; the answer prompt could include today's date | reported, not editable by us |
| 7 | Two tables on the Bursar's tuition-rates page differ in one cell: 7 credit hours, Fall/Spring is $5,222 in one and $5,522 in the other. The first follows the table's own steps of $578-579 per hour, so $5,522 looks like the error, but the chatbot can quote either | UTD Bursar | verified on the page, not ours to fix |
| 8 | Crisis, medical and legal pages (suicide resources, immigration questions) are in the corpus; answers about them need care | generation owner | open |
| 9 | Crawled site pages are not in git | data role | the crawl folder is the record |
| 10 | Eleven pages hold two programs; three double majors exist under two names | data role | accepted |
| 11 | Neon storage grows with the corpus; the large model would roughly double vector storage | backend owner | watch |
