# Retrieval evaluation: Weeks 4 to 6

Owner: Sal (role B, retrieval and its metrics). Branch: `feat/retrieval-router-v2` (draft PR #20).

This file records what was done on this branch, in order, with the results, so
anyone can follow it and reproduce every number. Newest results are at the
bottom of each section. If you change the corpus, the eval set or the harness,
add a dated entry to the log at the end.

## Contents

1. [Where this branch comes from](#1-where-this-branch-comes-from)
2. [Setup on Windows (PowerShell)](#2-setup-on-windows-powershell)
3. [The merge with Sahil's dedupe, and two bugs it exposed](#3-the-merge-with-sahils-dedupe-and-two-bugs-it-exposed)
4. [Baseline after the dedupe](#4-baseline-after-the-dedupe)
5. [Neon changed between two runs](#5-neon-changed-between-two-runs)
6. [Metrics: what each one measures](#6-metrics-what-each-one-measures)
7. [Context precision](#7-context-precision)
8. [Where retrieval loses context precision](#8-where-retrieval-loses-context-precision)
9. [Week 5: chunk-size and embedding sweep](#9-week-5-chunk-size-and-embedding-sweep)
10. [Decisions so far](#10-decisions-so-far)
11. [Open issues for the team](#11-open-issues-for-the-team)
12. [Next steps](#12-next-steps)
13. [Log](#13-log)

## 1. Where this branch comes from

| Branch | Owner | What it holds |
|---|---|---|
| `feat/retrieval-eval` | Sal | Week 3: dense and BM25 retrieval over Neon, the eval harness (`scripts/eval_retrieval.py`), small vs large embedding comparison |
| `feat/query-router` | Sal | Week 3 review (`eval/results/week3_review.md`) and query-router batch 1 (`router/data/labels_batch1.csv`, 90 rows, 18 frozen test rows). This completed Week 4. |
| `fix/corpus-dedupe-and-sources` | Sahil | `corpus_prep.py`, `embed_pipeline.py`, 55 eval questions (`eval_questions.md`), after-dedupe eval (`analysis/retrieval_eval_after_dedupe.md`) |
| `feat/week5-retrieval-router` | Sal | `feat/query-router` + Sahil's fix and the start of Week 5. Superseded: it branched from an April main and conflicted with main in about 600 files. |
| **`feat/retrieval-router-v2`** | Sal | This branch, draft PR #20: the retrieval, eval and router work ported onto Sahil's #17 (which reads the corpus from `backend/app/services/data`). Replaces the closed PRs #5, #7 and #10. Merge after #17. |

Sahil's fix split each school's combined certificates page into one document
per certificate and merged the three identical catalog index pages into one
overview page. On the original 30 questions, dense strict MRR@10 went from
0.769 (Week 3) to 0.867, and Recall@5 from 0.761 to 0.928. It fixed Q6, Q8 and
Q19 from the Week 3 worst-five list. It did not fix Q10 or chunk repetition.

## 2. Setup on Windows (PowerShell)

Work outside OneDrive (git and OneDrive fight over line endings and lock files).

```powershell
cd C:\dev
git clone https://github.com/aisutd/asktemoc.git
cd asktemoc
git checkout feat/retrieval-router-v2
cd backend
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   # once, so Activate.ps1 can run
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt tiktoken scikit-learn joblib rich
```

`backend\.env` (gitignored, never commit it) needs two values:

```
OPENAI_API_KEY=sk-...
NEON_DATABASE_URL=postgresql://...neon.tech/...
```

`NEON_DATABASE_URL` is read only by the eval code (`retrieval/db.py`), which
opens a read-only session. The app itself uses `DATABASE_URL`. The team's
database is Postgres hosted on Neon, with the pgvector extension doing the
vector search.

Checks:

```powershell
pytest -q
python -c "import corpus_prep as c; d,_,f=c.prepare_documents(); print(len(d), f)"   # expect: 203 []
```

203 local documents matches Neon's 202: `embed_pipeline.py` skips one page with
fewer than 30 words.

PowerShell tips that cost time once:

- Multi-line Python: wrap it in `@'` ... `'@ | python -`. The closing `'@`
  must be first on its own line. Anything typed before it becomes part of the
  script.
- Writing files from PowerShell: use `Set-Content -Encoding ascii` (or utf8).
  The default in Windows PowerShell is UTF-16, which git and Python reject.
- `Get-Content` shows UTF-8 files garbled (`â€”`). Add `-Encoding utf8`; the
  file itself is fine.

## 3. The merge with Sahil's dedupe, and two bugs it exposed

```powershell
git checkout -b feat/week5-retrieval-router    # from feat/query-router
git merge origin/fix/corpus-dedupe-and-sources
```

Three conflicts, all resolved to this branch's side:

| File | Resolution | Why |
|---|---|---|
| `backend/requirements.txt` | ours | Sahil only added playwright and crawl4ai, already in `requirements-scrape.txt` |
| `backend/.env.example` | ours, plus `NEON_DATABASE_URL=` | ours is the documented version; the eval code needs that variable |
| `backend/.gitignore` | deleted | the root `.gitignore` covers `.env`, `*.log` and `.cache/` |

**Catalog location.** This branch moved the catalog to `data/catalog/` on
2026-10-05 (`6edd28b`). Sahil's branch still used `backend/test_output/`. Git
carried the move through for his existing files. His 7 new education folders
were moved by hand into `data/catalog/`, and `CORPUS_DIR` in `corpus_prep.py`
now points at `HERE.parent / "data" / "catalog"`. Without that edit,
`prepare_documents()` silently builds a corpus of only the 3 web pages. Merge
commit: `faaa668`.

**Bug 1, Windows paths (`d73de2f`).** `corpus_prep.py` built document keys with
`str(path)`, which uses backslashes on Windows, then split them on `/`. Fixed
with `.as_posix()`. This affects anyone running `embed_pipeline.py` on Windows.

**Bug 2, `.md` targets (`00c5747`).** Sahil's questions Q52 to Q55 target the
Crawl4AI web pages as `web/utd_tuition_rates.md`, but documents are titled
without the extension. `parse_questions` in `retrieval/evaluate.py` stripped
only `.txt`; it now strips `.txt` and `.md`.

## 4. Baseline after the dedupe

```powershell
python scripts/eval_retrieval.py --questions-file eval_questions.md --refresh-bm25
```

55 questions: Q1 to Q30 (the original set), Q31 to Q51 (new catalog questions,
many about the education programs), Q52 to Q55 (web pages). Dense is
`text-embedding-3-small` over Neon pgvector, 512-token chunks with 64 overlap.

Run 1 (2026-11-18 18:41 CT, 202 docs, 892 chunks), dense strict, by group:

| Group | MRR@10 | Recall@5 | nDCG@10 |
|---|---:|---:|---:|
| Q1-30 | 0.867 | 0.928 | 0.894 |
| Q31-51 | 0.767 | 0.833 | 0.801 |
| Q52-55 web | 0.750 | 0.750 | 0.750 |
| all 55 | 0.820 | 0.879 | 0.848 |

Q1 to Q30 reproduce Sahil's after-dedupe report (Recall@5 0.928 exactly;
MRR@10 0.867 vs 0.883 is one question moving from rank 1 to rank 2, likely
cached vs fresh query embeddings). BM25 beats dense only on the web pages
(4/4 vs 3/4).

Questions where dense's first hit is worse than rank 3: Q10, Q45, Q46, Q48,
Q49, Q50, Q54. Three failure types:

- sibling programs with near-identical text (Q10, Q46, Q48): a ranking problem
- small sections inside long documents (Q45 Fast Track, Q50 sample degree plan): a miss
- exact terms on long web pages (Q54): BM25 territory

Files: `eval/results/retrieval_eval_2026-11-18.{md,csv}`.

## 5. Neon changed between two runs

A second run at 19:47 CT gave different dense numbers with identical cached
query embeddings and identical BM25. Querying Neon showed why: at 18:48 to
18:51 CT (00:48 to 00:51 UTC), Sahil's new scheduled re-scrape job
(`app/services/scrapers/rescrape.py`, commits `0d81ebb` to `383867a` on
`fix/corpus-dedupe-and-sources` and `feat/scheduled-rescrape`) downloaded fresh
copies of the catalog pages from the live UTD site, re-chunked and re-embedded
the ones whose text changed (`web/utd_home`, the education pages and several
other program pages), and merged identical chunks by hash: a chunk whose text
appears in two documents is stored once. Chunks went from 892 to 874;
documents stayed at 202. The job uses the same chunking as `corpus_prep.py`
(512/64, cl100k_base), so the change is in the page text, not the settings.

Chunks per document that changed (before, after): most lost one shared
boilerplate chunk; `bs_in_finance_and_economics_double_major` went from 5 to 1
because four chunks are word-for-word copies of
`bs_in_economics_and_finance_double_major`; `bachelor_of_science_in_healthcare_management`
went from 5 to 6.

Run 2 (19:47 CT, 202 docs, 874 chunks) against run 1, dense strict:

| Metric | 892 chunks | 874 chunks | Change |
|---|---:|---:|---:|
| Recall@3 | 0.836 | 0.891 | +0.055 (+3.0 q) |
| Recall@5 | 0.879 | 0.906 | +0.027 (+1.5 q) |
| Recall@10 | 0.945 | 0.958 | +0.012 (+0.7 q) |
| MRR@10 | 0.820 | 0.827 | +0.007 (+0.4 q) |
| nDCG@10 | 0.848 | 0.853 | +0.006 (+0.3 q) |
| Recall, 3 chunks | 0.827 | 0.882 | +0.055 (+3.0 q) |
| Recall, 5 chunks | 0.879 | 0.906 | +0.027 (+1.5 q) |
| Recall, 8 chunks | 0.915 | 0.942 | +0.027 (+1.5 q) |

"q" is the change in questions (change x 55). BM25 was unchanged because it
reads the chunk cache on disk, not live Neon.

**Local corpus vs Neon.** The re-scrape writes fetched pages straight into
Neon and does not save them to `app/services/data`, so no folder in git holds
exactly what Neon holds. Chunk text identical to Neon, rebuilding at 512/64:

| Local corpus from | Identical to Neon |
|---|---:|
| `data/catalog` on this branch (Nov 11 scrape) | 491 of 874 |
| `app/services/data` at `d8c2241` (Sahil, Nov 18 18:46) | 653 of 874 |

Most remaining differences are education pages from the 18:51 run. Raised
with Sahil as a GitHub issue ("Save re-scraped pages to `app/services/data` so
git matches Neon").

**Run 2 is the baseline from here on.** Gains on Q46, Q48 and Q50 come from
Sahil's re-ingestion and must not be credited to any Week 5 experiment.

Lessons: Week 5 tuning runs on a frozen local corpus (`scripts/sweep_chunking.py`),
not live Neon; and whoever re-ingests posts in the team chat first.

Files: `eval/results/retrieval_eval_2026-11-18_run2.{md,csv}`. Compare any two
runs with:

```powershell
python scripts/compare_runs.py OLD.csv NEW.csv --labels "892 chunks" "874 chunks"
python scripts/compare_runs.py OLD.csv NEW.csv --md    # markdown for notes
```

## 6. Metrics: what each one measures

All relevance is binary (a document is a target or not), strict mode unless
stated. Strict and duplicate-aware now agree, so strict is reported.

- **MRR@k**: 1 / rank of the first correct document, averaged. Rank 1 = 1.0,
  rank 2 = 0.5, miss = 0. Only the first hit counts.
- **Recall@k**: share of a question's targets in the top k. Recall@10 says
  whether the answer is reachable; Recall@5 is closer to what generation gets.
- **Precision@k**: share of the top k documents that are targets. Most
  questions have one target, so the best possible P@10 on this set is 0.127.
  Dense scores 0.122, 96% of that. Document precision is not a problem here.
- **nDCG@k**: every target in the top k earns 1 / log2(rank + 1), divided by
  the best possible. Rewards finding all targets and ranking them high. The
  best single number for comparing configs.
- **Recall within k chunks**: recall over the raw chunk list sent to
  generation, repeats included.
- **Context precision (CP@k chunks)**: share of the k chunks sent to
  generation that come from a target document. See section 7.

Headline metrics for Week 5 decisions: nDCG@10, recall within 3 and 5 chunks,
context precision at 3 and 5 chunks. Decision rule: a change counts only if
it moves a headline metric by at least 2 questions (about 0.035 on 55
questions) without dropping any question currently at rank 1.

## 7. Context precision

Added to the harness (`retrieval/evaluate.py`, `scripts/eval_retrieval.py`).
The existing `score()` already returned it as `precision` on the chunk list;
it is now written to the CSV (`CP@{3,5,8}chunks`) and the report. A
per-document cap (`cap_per_doc`, `DOC_CAP = 2`) was added as an option and
measured.

Run 2, dense strict:

| Chunks sent | Recall, no cap | Recall, cap 2 | CP, no cap | CP, cap 2 | Best possible CP |
|---|---:|---:|---:|---:|---:|
| 3 | 0.882 | 0.891 | 0.558 | 0.509 | 0.885 |
| 5 | 0.906 | 0.906 | 0.447 | 0.338 | 0.796 |
| 8 | 0.942 | 0.942 | 0.352 | 0.223 | 0.664 |

"Best possible" fills every slot with target chunks, limited by how many
chunks the targets have. It is slightly optimistic, since not every chunk of
a target contains the answer.

- Dense reaches about 60% of the best possible CP at every budget. At 3
  chunks, generation gets about 1.7 relevant chunks out of 3 where about 2.65
  are possible. This is a real retrieval gap.
- The per-document cap gains half a question of recall at 3 chunks and none at
  5 or 8, and lowers CP every time. **Rejected.** (An earlier note compared
  capped run 2 against uncapped run 1, which mixed corpora; that comparison
  was wrong.)
- CP at "k chunks" depends on chunk size. The chunk-size sweep must compare
  configs at equal token budgets, not equal chunk counts.

## 8. Where retrieval loses context precision

The 12 questions with the largest gap between actual and best possible CP at 3
chunks (run 2) show three patterns:

| Pattern | Questions | Example |
|---|---|---|
| Sibling programs take the slots | Q10, Q49, Q2, Q5, Q17, Q31, Q16, Q26 | healthcare studies for healthcare management; education 7-12 / 4-8 for EC-6; computational and geospatial science for CS |
| Hub document | Q5, Q30, Q45 | the catalog overview ranks first for specific programs, yet nowhere for Q45 (Fast Track), where it is the target |
| `/example` pages | Q12, Q26 | `accounting/example` and `marketing/example` take a slot and may actually be relevant |

In Q16, Q17, Q26 and Q31 the correct document ranks first but contributes only
1 of the 3 chunks: its other chunks score below a sibling's chunk that matches
the question's wording. A reranker fixes wrong-first cases (Q10, Q49, Q2) but
not this one, because it also scores chunk by chunk.

## 9. Week 5: chunk-size and embedding sweep

### What was tested

`scripts/sweep_chunking.py` rebuilds the corpus locally from
`backend/app/services/data` with `corpus_prep.py` (202 documents), cuts it at
five chunk sizes, embeds each with both OpenAI models, searches in numpy, and
scores all 55 questions. Ten configs in total:

| | `text-embedding-3-small` | `text-embedding-3-large` |
|---|---|---|
| 256/32, 384/48, 768/96, 1024/128 | tested | tested |
| **512/64** | **baseline** (the setting Neon uses) | tested |

Overlap is 1/8 of the chunk size everywhere, so chunk size is the only
variable besides the model. Identical chunks are merged across documents, as
`embed_pipeline.py` does.

What generation receives is measured under token budgets of **1,536 and 3,072
tokens**: chunks are taken in rank order until the next one would not fit.
These numbers divide evenly by every chunk size (1,536 = 3 x 512 = 2 x 768 =
6 x 256; 3,072 = 4 x 768 = 3 x 1,024), so no size is cut short by a budget
edge. A first run with 1,500 and 2,500 tokens fit only two 512-token chunks
in 1,500 and undercounted 512/64 (`sweep_2026-11-28`); it is superseded.

**Corpus caveats.** The files in git are older than Neon (section 5): the 14
education documents still contain site navigation text. And 11 files hold two
programs on one catalog page (below). Both affect every config equally, so
comparisons between configs are fair, but absolute numbers will move once the
corpus is cleaned.

### The local setup reproduces production

`--neon-check` embeds Neon's own 874 chunks locally and compares each question
with run 2: **PASS**. 54 of 55 questions have the same first-hit rank (Q49 moved
from 7 to 8, a near-tie), and MRR@10, Recall@5 and @10, and recall and context
precision at 3 and 5 chunks all match run 2 to three decimals. So local search
and scoring behave like pgvector, and sweep results carry over to Neon.

### Results

Change against 512/64 small, in questions' worth (difference x 55):

| config | nDCG@10 | MRR@10 | recall 1,536 | ctx prec 1,536 | recall 3,072 | ctx prec 3,072 |
|---|---:|---:|---:|---:|---:|---:|
| 512/64 small (baseline) | 0.836 | 0.811 | 0.833 | 0.524 | 0.897 | 0.406 |
| 256/32 small | -3.0 | -3.8 | +3.7 | -5.2 | +2.2 | -5.0 |
| 384/48 small | +0.9 | +1.4 | +3.2 | -2.6 | +0.7 | -2.8 |
| 768/96 small | +0.3 | +1.6 | -3.8 | +3.9 | -4.5 | +1.8 |
| 1024/128 small | -0.1 | +0.6 | -7.5 | +7.1 | -4.0 | +3.4 |
| 256/32 large | +1.7 | +1.8 | +5.0 | -4.5 | +4.0 | -3.7 |
| 384/48 large | +2.3 | +2.1 | +4.3 | -1.2 | +4.0 | -0.5 |
| 512/64 large | +1.9 | +2.3 | +2.7 | +1.5 | +2.0 | +0.3 |
| **768/96 large** | **+3.7** | **+4.4** | **+1.3** | **+5.2** | **+1.5** | **+4.3** |
| 1024/128 large | +4.4 | +5.2 | -2.5 | +12.7 | -1.2 | +3.7 |

Context precision against its best possible (every slot filled with target
chunks, which depends on how a config chunked the targets):

| config | share of best @1,536 | share of best @3,072 |
|---|---:|---:|
| 512/64 small (baseline) | 60% | 53% |
| 512/64 large | 63% | 54% |
| 768/96 large | 68% | 61% |
| 1024/128 large | 83% | 59% |

What the results show:

- **Chunk size is a dial between recall and precision.** Smaller chunks fit
  more pieces in the budget and cover more documents (256/32 has the best
  recall and the worst precision); larger chunks do the opposite (1024/128 has
  the best precision and the worst recall).
- **The large model improves ranking at every chunk size.** nDCG@10, large
  minus small at the same size: +0.084 (256), +0.025 (384), +0.035 (512),
  +0.062 (768), +0.083 (1024). This reverses Week 3, where large made no
  difference, probably because Sahil's dedupe removed the duplicates that hurt
  large more.
- **768/96 large is the only config that improves all six metrics**, and the
  large model fixed exactly the weakness 768/96 had with small embeddings:
  recall at 1,536 tokens went from 0.764 to 0.858, and at 3,072 from 0.815 to
  0.924.
- **1024/128 large** has the best ranking and precision but fits only about
  1.4 chunks in 1,536 tokens, usually one document, so recall drops below the
  baseline. Its precision edge disappears at 3,072 tokens (59% of best vs 61%
  for 768/96 large).
- Problem questions solved by 768/96 large: Q45 (none -> 1), Q50 (none -> 1),
  Q48 (5 -> 1), Q49 (6 -> 1), Q10 (6 -> 2). Q54 is missed by every config; BM25
  finds it, so it is a case for hybrid search.

### Significance

`scripts/significance.py` reads the sweep CSV and compares every config with
the baseline (9 tests) and every pair (45 tests), per metric: paired bootstrap
95% interval and two-sided paired randomization test (10,000 resamples, seed
42), win/loss/tie counts, and Holm-adjusted p-values within each family. The
headline metrics, chosen before looking, are **nDCG@10** and **recall within
1,536 tokens**.

Against the baseline, headline metrics:

| config | nDCG@10 [95% interval] | Holm p | recall 1,536 [95% interval] | Holm p |
|---|---|---:|---|---:|
| 1024/128 large | +0.081 [+0.013, +0.154] | 0.226 | -0.045 [-0.164, +0.073] | 1.000 |
| 768/96 large | +0.068 [-0.003, +0.144] | 0.535 | +0.024 [-0.073, +0.124] | 1.000 |
| 384/48 large | +0.042 [-0.023, +0.109] | 1.000 | +0.079 [+0.003, +0.167] | 0.521 |
| 512/64 large | +0.035 [-0.020, +0.089] | 1.000 | +0.048 [-0.027, +0.133] | 0.808 |
| 1024/128 small | -0.002 [-0.056, +0.043] | 1.000 | **-0.136 [-0.227, -0.055]** | **0.030** |

- **The only significant difference from the baseline is a loss:** 1024/128
  small has worse recall at 1,536 tokens. It is ruled out.
- **No config is proven better than the baseline with 55 questions.** Several
  come close: 1024/128 large's nDCG interval lies entirely above zero, but
  with 9 comparisons its Holm-adjusted p is 0.226.
- **The top large configs (384, 512, 768) are statistically tied** with each
  other.
- Of the pairwise recall tests, 5 of 45 are significant, all of them bigger
  chunks losing to smaller ones: the recall/precision dial is statistically
  real. Pairwise nDCG: 1 of 45 (1024/128 large beats 256/32 small).
- The large-beats-small pattern at all five sizes is consistent but was noticed
  after looking at the data, so it is reported as exploratory. A pooled
  large-vs-small test across sizes would test it properly.

55 questions can only detect large differences: reliably detecting a gain of
about 2 questions would take several hundred. "Not significant" here means too
small to prove with this eval set, not no effect.

### What the losses revealed

`scripts/inspect_question.py` shows what one question retrieved per config.
768/96 large loses rank 1 on five questions: Q18 and Q22 (comparison questions
with two targets) drop to 2, Q16 and Q33 to 3 and 2, and **Q34 to 6**. 1024/128
large's three losses (Q14, Q16, Q34) all stay at rank 2 or 3.

Inspecting Q34 ("Which calculus and general chemistry courses are required for
the BS in Biochemistry?"):

- With 768/96 large, **one page, `bachelor_of_arts_in_chemistry`, takes 5 of
  the top 6 chunks.** That file holds **two degrees**: the BA in Chemistry
  (line 25) and the BS in Chemistry (line 216), plus UTeach and Fast Track
  sections. Their shared core curriculum and math and physics blocks appear
  twice, so the page gets extra chances to match.
- `bachelor_of_science_in_biochemistry/example`, Biochemistry's own sample
  degree plan, ranks first with 1024/128 large and fifth with 768/96 large. It
  probably answers the question but is not labeled as a target.
- Chunk 0 of nearly every page starts with the same catalog header ("UT Dallas
  2025 Undergraduate Catalog, Download page as a PDF..."), which makes pages
  look alike.

Across the corpus, **11 `requirements.txt` files hold two programs** (two
"Degree Requirements (" headings), mostly a BA and a BS saved under the BA's
name: biology, chemistry, economics, IPE, interdisciplinary studies,
mathematics, physics, BS Ed 4-8 mathematics and science, and the biomedical
data analytics and quantum information certificates. This explains Week 3's
worst hub: BA Economics, in BM25's top 5 for 23 of 30 questions, is one of
them. And **30 pages mention Fast Track**, while Q45's only target is the
catalog overview, so Q45 is unanswerable as labeled. Both raised with Sahil on
PR #17.

### Decision: 768/96 with `text-embedding-3-large` (provisional)

- **Model: large.** It improved ranking at every chunk size, and the cost per
  query is negligible (a question is about 15 tokens).
- **Chunk size: 768/96.** Among the statistically tied large configs it is the
  most balanced: better than the baseline on all six metrics, the best context
  precision share among 384, 512 and 768, and its recall weakness with small
  embeddings is gone. Its one real loss (Q34) is caused by the combined
  Chemistry page, which the planned split should fix.
- **What would change it:** if 384/48 or 512/64 large beats 768/96 large
  significantly on recall within 1,536 tokens on a larger or cleaned eval set,
  or if an end-to-end check with generation shows answers suffer from 768's
  lower recall.
- **Revisit** after Sahil splits the combined pages: rerun the sweep and the
  significance test before locking the config in Week 6.
- **Production notes.** Applying it means Sahil re-embeds Neon at 768/96 with
  large (about 5 cents). Large vectors have 3,072 dimensions, above pgvector's
  2,000-dimension limit for HNSW and IVFFlat indexes; exact search is fine at
  this corpus size, and `halfvec` would be needed for an index later (Davis).
  768-token chunks give generation about 2.2 chunks per 1,536 tokens instead of
  3.2; the context budget needs agreeing with Nithin.

### Reproduce

From `backend` (everything is cached after the first run):

```powershell
python scripts/sweep_chunking.py --neon-check
python scripts/sweep_chunking.py --large-configs all
python scripts/significance.py
python scripts/inspect_question.py Q34 --configs 512/64:small 768/96:large 1024/128:large --top 8
```

Files: `eval/results/sweep_2026-11-29.{md,csv}` and
`eval/results/significance_sweep_2026-11-29.md`. Embedding all ten configs
cost about 30 cents in total.

## 10. Decisions so far

| Decision | Status | Evidence |
|---|---|---|
| Embedding model | **`text-embedding-3-large`** (provisional), replacing small | section 9: better ranking at every chunk size after the dedupe; Week 3 had found no difference |
| Chunk size | **768/96** (provisional), replacing 512/64 | section 9: the most balanced of the tied large configs; revisit after the combined pages are split |
| 1024/128 with small | rejected | section 9: significantly worse recall within 1,536 tokens (Holm p = 0.030) |
| Token budgets for evaluation | 1,536 and 3,072 | section 9: divide evenly by every chunk size |
| Report strict mode only | adopted | strict and duplicate-aware agree after the dedupe |
| Per-document cap of 2 | rejected at 512/64 small; retest on the finalists | section 7; Q34 with 768/96 large (one page takes 5 of 6 slots) is the case it targets |
| Precision@10 as a target | rejected | at 96% of its ceiling; context precision is the metric that matters |
| Reranking | Week 6, justified | section 8 |
| Hybrid search | Week 6, weak case | BM25 wins only on the 4 web questions and loses badly on catalog |

## 11. Open issues for the team

- **Housing is not in the corpus.** `data/housing/` (36 files) exists on this
  branch, but `corpus_prep.py` reads only `data/catalog/` and the 3 Crawl4AI
  pages. The router can send queries to housing, but retrieval has nothing
  there. Data role (Sahil).
- **Two programs on one page.** 11 `requirements.txt` files hold two
  programs (mostly BA + BS under the BA's name); they act as hubs and the BS
  versions have no document of their own (section 9). Raised on PR #17 (Sahil).
- **Q45 labels.** 30 program pages mention Fast Track, but Q45's only target is
  the catalog overview. Relabel or mark as a known limitation (Sahil, eval set).
- **`/example` labels.** Sample degree plans often answer "which courses are
  required" questions but are not targets (Q12, Q26, Q34). A label review in a
  separate questions file would fix the measurement.
- **Catalog header in chunk 0.** Every page starts with the same navigation
  text, which makes pages look alike; strip it before chunking (Sahil).
- **`t*.py` in `backend/.gitignore`.** It ignored every new test file
  (`test_*.py`); this branch adds a `!test_*.py` exception. Worth checking
  whether the rule is still needed.
- **Re-scraped pages are not in git.** The re-scrape job updates Neon but not
  `app/services/data`, so the production corpus cannot be rebuilt from the
  repo (section 5). GitHub issue open (Sahil).
- **Re-scrape coordination.** Announce re-scrape or re-ingestion runs against
  Neon in the team chat, or run them on a known schedule (section 5).
- **Corpus location.** Settled on `backend/app/services/data` (main and Sahil's
  #17). This branch reads it there; `data/catalog/` belonged to the superseded
  branches.
- **Windows bug on Sahil's branch.** His new `corpus_prep.py` builds keys with
  `str(p.relative_to(...))` again; `.as_posix()` fixes it (`d73de2f`).
- **Vector dimension mismatch.** On main, `app/db/models.py` declares
  `Vector(3072)` ("text-embedding-3-large dimension"), while Neon and
  `embed_pipeline.py` use 1536 (small). Backend (Davis).
- **Citations after chunk dedup.** Shared chunks are attached to one
  document, so a Finance and Economics question may cite the Economics and
  Finance page. Same content, different source label. Generation (Nithin).
- **`CORPUS_DIR` moved.** `embed_pipeline.py` imports `corpus_prep`, so
  ingestion from this branch reads `data/catalog/` (Sahil). This branch's
  `corpus_prep.py` now reads only `<program>/requirements.txt` and
  `example.txt`, the same rule as Sahil's, because his data folder also holds
  housing pages that are not ingested yet.

## 12. Next steps

Week 5:

1. **Chunk-size and embedding sweep: done** (section 9). Provisional choice
   768/96 large. Before locking it: rerun after the combined pages are split;
   optionally strengthen the evidence with a label review (`/example` pages,
   Q45), a larger synthetic question set generated from whole pages, an
   end-to-end answer check with Nithin (768/96 large vs 512/64 large), a
   pooled large-vs-small test, and overlap at 768 (768/0, 768/192).
2. **Neighbor expansion** on 768/96 large: fill remaining slots with the
   top document's other chunks. Check the two-target questions Q14, Q18, Q22.
3. **Title-match boost**: small score bonus when the document title contains
   the program named in the query. Targets the sibling-program pattern.
4. **Label review**: decide by hand whether `/example` pages answer Q12, Q26
   and similar; add them as extra targets in a separate questions file.
5. **Router**: label batch 2 (`router/data/labels_batch2.csv`, 100 to 150
   rows, 20% frozen as test), then train logistic regression on
   `text-embedding-3-small` embeddings, plus a TF-IDF baseline.

Week 6:

1. Router: classifier vs zero-shot `gpt-4o-mini` on the frozen test rows
   (accuracy, macro-F1, confusion matrix, p50/p95 latency, cost).
2. Reranker (cross-encoder) over the top 20, aimed at the sibling cases left
   after Week 5.
3. Hybrid (reciprocal rank fusion) only if it helps web questions without
   hurting catalog.
4. Lock the final config in `eval/results/week6_final_config.md` and
   re-embed it into Neon.

## 13. Log

| Date | Commit | What |
|---|---|---|
| 2026-10-05 | `6edd28b` | Catalog moved to `data/catalog/` |
| 2026-10-21 | `1a89404`, `0330a52` | Week 3 harness; small vs large |
| 2026-10-27 | `b161a8c`, `90eae2f` | Week 3 review; router batch 1 (Week 4) |
| 2026-11-11 | `c9644f0` (Sahil) | Corpus dedupe; 55 eval questions |
| 2026-11-18 | `faaa668` | Merge Sahil's fix; education pages into `data/catalog/` |
| 2026-11-18 | `d73de2f` | Windows path fix in `corpus_prep.py` |
| 2026-11-18 | `00c5747` | `.md` target fix; baseline run 1 (892 chunks) |
| 2026-11-18 | | Context precision, per-doc cap, `compare_runs.py`, run 2 (874 chunks), this README |
| 2026-11-18 | `0d81ebb`..`383867a` (Sahil) | Scheduled re-scrape job; ran against Neon 18:48 to 18:51 CT |
| 2026-11-18 | `c95ca28`, `803faa6` | Sweep dry run; `--corpus-dir`/`--web-dir`; `corpus_prep.py` reads only requirements/example pages; section 5 corrected |
| 2026-11-28 | `900d486` | Port onto #17 as `feat/retrieval-router-v2` (PR #20); `eval_set_check.csv` to 55 questions (Q52, Q53, Q55 general); closes #5, #7, #10 |
| 2026-11-28 | `d71222e` | Sweep embedding and scoring, Neon check, nDCG and token budgets, context-precision ceiling |
| 2026-11-29 | `598bf0e` | Summary tables, 1,536/3,072 budgets, `--large-configs` |
| 2026-11-29 | `8633ba7`, `fbfe06d` | `cache_file()`/`search()` refactor; `inspect_question.py` |
| 2026-11-29 | `660f708` | `retrieval/stats.py`, `significance.py`, `!test_*.py` in `.gitignore` |
| 2026-11-29 | | Section 9 (sweep results and decision); sections 1, 2, 10 to 12 updated |

## Appendix: ad-hoc checks

These were run as one-off scripts. Turn them into files under `scripts/` if
they are needed again.

Best possible context precision (needs `NEON_DATABASE_URL`):

```python
import json, sys
sys.path.insert(0, ".")
from retrieval.db import connect
qs = json.load(open("eval/eval_set.json", encoding="utf-8"))["questions"]
with connect() as conn, conn.cursor() as cur:
    cur.execute("""SELECT d.title, count(c.id) FROM documents d JOIN chunks c ON c.document_id = d.id
                   WHERE NOT c.is_deleted AND NOT d.is_deleted GROUP BY d.title""")
    n_chunks = dict(cur.fetchall())
for k in (3, 5, 8):
    ceil = [min(sum(n_chunks.get(t, 0) for t in q["relevant"]), k) / k for q in qs]
    print(f"best possible context precision at {k} chunks: {sum(ceil) / len(ceil):.3f}")
```

When Neon last changed:

```python
import sys; sys.path.insert(0, ".")
from retrieval.db import connect
with connect() as conn, conn.cursor() as cur:
    for t in ("documents", "chunks", "embeddings"):
        cur.execute(f"SELECT count(*), max(created_at), max(updated_at) FROM {t}")
        print(t, cur.fetchone())
```