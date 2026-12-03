=# Retrieval evaluation: Weeks 4 to 8

Owner: Sal (role B, retrieval and its metrics). Branch: `feat/router-week6`,
cut from main on 2026-12-02 after #28 (`feat/retrieval-weeks-6-8`) and #29
(the degree split) were merged.

This file records what was done on this branch, in order, with the results, so
anyone can follow it and reproduce every number. Newest results are at the
bottom of each section. If you change the corpus, the eval set or the harness,
add a dated entry to the log at the end.

Figures of the main results are in `docs/retrieval/README.md` ("Results at a
glance"); redraw them with `python scripts/plot_results.py`.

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
10. [Full-corpus model comparison (Dec 1)](#10-full-corpus-model-comparison-dec-1)
11. [Query router (Weeks 5 and 6)](#11-query-router-weeks-5-and-6)
12. [Decisions so far](#12-decisions-so-far)
13. [Open issues for the team](#13-open-issues-for-the-team)
14. [Next steps](#14-next-steps)
15. [Log](#15-log)

## 1. Where this branch comes from

| Branch | Owner | What it holds |
|---|---|---|
| `feat/retrieval-eval` | Sal | Week 3: dense and BM25 retrieval over Neon, the eval harness (`scripts/eval_retrieval.py`), small vs large embedding comparison |
| `feat/query-router` | Sal | Week 3 review (`eval/results/week3_review.md`) and query-router batch 1 (`router/data/labels_batch1.csv`, 90 rows, 18 frozen test rows). This completed Week 4. |
| `fix/corpus-dedupe-and-sources` | Sahil | `corpus_prep.py`, `embed_pipeline.py`, 55 eval questions (`eval_questions.md`), after-dedupe eval (`analysis/retrieval_eval_after_dedupe.md`) |
| `feat/week5-retrieval-router` | Sal | `feat/query-router` + Sahil's fix and the start of Week 5. Superseded: it branched from an April main and conflicted with main in about 600 files. |
| `feat/retrieval-router-v2` | Sal | This branch, draft PR #20: the retrieval, eval and router work ported onto Sahil's #17 (which reads the corpus from `backend/app/services/data`). Replaces the closed PRs #5, #7 and #10. Merged to main 2026-12-01. |
| `feat/retrieval-weeks-6-8` | Sal | The full-corpus model comparison (section 10). Merged to main as #28 on 2026-12-02. |
| **`feat/router-week6`** | Sal | This branch: the router comparison (section 11), the sweep rerun after the degree split (section 9) and the model rerun (section 10). |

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
git checkout feat/router-week6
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

> **Superseded on 2026-12-01 by section 10.** This held on the catalog-only
> corpus. On the full corpus only the model could be tested, and the
> recommendation is now 512/64 large, with 768/96 re-tested after the demo.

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


### Rerun after the degree split (2026-12-02)

Sahil's #29 split the nine catalog pages that held two degrees (seven BA
pages that held the BS, and two education pages that held the UTeach
option) into one document per degree, in `corpus_prep.py` and in Neon
(`docs/corpus-week6-8/degree_split.md`). The local corpus went from 203 to
212 documents. The sweep and significance test were rerun as planned.

Against 512/64 small (55 questions, q = change in questions):

| Config | nDCG@10 | R@1536tok | CP@1536tok | nDCG on Nov 29 |
|---|---:|---:|---:|---:|
| 384/48 large | +3.3 q | +3.3 q | -1.7 q | +2.3 q |
| 768/96 large | +2.0 q | -0.7 q | +5.2 q | +3.7 q |
| 1024/128 large | +2.5 q | -5.5 q | +10.4 q | +4.4 q |
| 512/64 large | +1.0 q | +1.7 q | +1.7 q | +1.9 q |
| 256/32 large | +1.2 q | +4.0 q | -4.3 q | +1.7 q |

- **768/96 large lost its lead.** Part of it came from the combined pages.
  384/48 large is now best on both headline metrics.
- **Still no winner.** 0 of 45 pairs differ significantly on nDCG@10 after
  Holm. On recall within 1,536 tokens, the significant differences are
  1024/128 small losing to most configs and 256/32 small beating 768/96
  small. 384/48 large's nDCG interval only just clears zero
  ([+0.004, +0.118]) and its Holm p is 0.390; with ten configs the top one
  is partly luck.
- **1024/128 has the best context precision but loses recall.** Only one
  or two of its chunks fit in 1,536 tokens, so it scores well when the
  first chunk is right and misses whatever the question needed beyond it
  (large: -5.5 q, interval [-0.197, -0.003]). Nithin found that too little
  context makes the model invent numbers, so recall comes first.
- **Large's edge on catalog shrank** (nDCG +1.0 q at 512/64, from +1.9 q).
  Section 10's full-corpus test is the stronger evidence for the model.
- **Neon check: CHECK, expected.** It compares local search over Neon
  against the Nov 18 run (874 catalog chunks), but Neon now holds 5,880
  chunks including the crawled pages, which compete for the top ranks. The
  check needs to filter Neon to catalog documents before it can validate
  anything again.

**Decision.** Unchanged for the demo: 512/64, as stored in Neon. After the
demo, **384/48 large replaces 768/96** as the config to test on the full
corpus. Five 384-token chunks are about 1,920 tokens instead of 2,560,
which suits Nithin's cost finding, but it needs his answer-level check
because of the too-little-context risk.

Files: `eval/results/sweep_2026-12-02.{md,csv}`,
`eval/results/significance_sweep_2026-12-02.md`.


## 10. Full-corpus model comparison (Dec 1)

### Why this test

Section 9 ran on the 202 catalog documents only. Since then Sahil's PRs #18
and #27 crawled UTD's other sites (graduate school, housing, bursar and financial
aid, student services) into Neon, and #25 synced Neon's catalog text into git.
Neon now holds **5,875 chunks from about 1,900 documents**, all at 512/64 with
`text-embedding-3-small`, and Sahil added 48 web questions
(`eval/web_questions.json`). The model finding had to be checked on the corpus
the demo actually uses. Two more things made it urgent the night before the
demo:

- **Nithin's generation results** (PRs #21, #22). With 3, 5 or 8 chunks the
  answers contain the same expected facts. Fewer chunks make the model invent
  credit-hour numbers; more chunks slightly hurt citations (87% correct at
  k=5, 81% at k=8) and cost about 40% more. He locked k=5, temperature 0,
  top_p 1. So recall matters, and so does context size.
- **The deployed API is broken.** Cloud Run embeds questions with a
  3,072-dimension model (large) while Neon holds 1,536-dimension vectors
  (small), so every question fails (0 of 25 in Sahil's smoke test). Whatever
  we choose, the API and Neon must use the same model.

### What was tested

`scripts/compare_models.py` reads Neon's chunks as stored (512/64), embeds them
a second time with large on this machine (cached in `backend/.cache/`, nothing
is written to Neon), and runs three retrievers over the same chunks:

| Run | What it is |
|---|---|
| small | `text-embedding-3-small`, what production uses today |
| large | `text-embedding-3-large`, same chunks |
| bm25 | keyword search (rank_bm25), same chunks |

Questions: the 55 catalog questions plus the 48 web questions, minus W25
(its target page is not in Neon), so **102 questions** in five groups:
catalog 55, graduate 12, housing 12, money 11, services 12. Metrics, pool size
(top 50 chunks) and token budgets are the same as section 9. Significance uses
`scripts/significance.py` (paired bootstrap, randomization test, Holm), with
the same pre-registered headline metrics: nDCG@10 and recall within 1,536
tokens.

**Why chunk size was not tested.** The sweep rebuilds each document from the
files in git and cuts it at every size. The crawled pages only exist in Neon,
already cut at 512/64, so there is nothing to re-cut. Testing 768/96 on this
corpus needs the documents reassembled from Neon's chunks first (Sahil has
code for that).

### Results

All 102 questions (change against small, in questions' worth):

| Run | nDCG@10 | MRR@10 | R@1536tok | CP@1536tok | R@3072tok |
|---|---:|---:|---:|---:|---:|
| small | 0.752 | 0.707 | 0.779 | 0.389 | 0.843 |
| large | 0.789 (+3.8 q) | 0.749 (+4.3 q) | 0.788 (+0.8 q) | 0.398 (+0.9 q) | 0.899 (+5.7 q) |
| bm25 | 0.544 (-21.2 q) | 0.484 (-22.8 q) | 0.600 (-18.3 q) | 0.237 (-15.6 q) | 0.658 (-18.8 q) |

By group, nDCG@10 and recall within 1,536 tokens, large minus small:

| Group | n | nDCG@10 | R@1536tok | R@3072tok |
|---|---:|---:|---:|---:|
| catalog | 55 | +3.3 q | +2.8 q | +2.7 q |
| graduate | 12 | +0.6 q | +1.0 q | +1.0 q |
| housing | 12 | -0.4 q | -1.0 q | 0.0 q |
| money | 11 | -0.4 q | -1.0 q | +1.0 q |
| services | 12 | +0.6 q | -1.0 q | +1.0 q |

### Significance

- **Large vs small, headline metrics: not significant.** nDCG@10 +0.037
  (+3.8 q), 95% interval [-0.006, +0.080], Holm p = 0.106, 27 wins, 17 losses,
  58 ties. Recall within 1,536 tokens +0.008 (+0.8 q), Holm p = 0.835, 8 / 9 /
  85.
- **Large vs small, other metrics: every one moves in large's favour, none
  against.** Recall@5 documents (+7.5 q, p = 0.006), recall within 3,072 tokens
  (+5.7 q, p = 0.048) and context precision within 3,072 tokens (+3.0 q,
  p = 0.030) are significant on their own. They were not pre-registered as
  headline metrics, so they support the direction rather than decide it.
- **BM25 is significantly worse than dense** on both headline metrics:
  nDCG@10 -21.2 q, recall within 1,536 tokens -18.3 q, Holm p <= 0.002. It wins
  only on a handful of services questions. This answers the Week 7
  BM25-vs-dense question and makes hybrid search a low priority.

### What it means

- Large's gain on the full corpus comes almost entirely from the **catalog**
  questions, the same place section 9 found it. On the web groups it is mixed:
  one question lost at 1,536 tokens in housing, money and services, which
  large wins back at 3,072. With 11 or 12 questions per group, one question is
  8 to 9 points of recall, so these groups cannot separate the models yet.
- By the rule agreed before the run (switch if large is at least as good on
  the headline metrics and better on most others), the answer is **switch to
  512/64 large**, but it is a weak-to-moderate case, not a significant win.
- **768/96 large** was the strongest config on the catalog-only corpus but is
  untested here. Five 768-token chunks are also about 50% more context than
  five 512-token chunks, which runs against Nithin's cost finding. It is a
  post-demo experiment. (After the degree split, 384/48 large took its place
  as the post-demo candidate; see section 9's rerun.)

### Recommendation for the demo

Two options, both valid. The team decides at integration.

| | A. Switch Neon to large (recommended) | B. Stay on small |
|---|---|---|
| Retrieval quality | slightly better, mainly on catalog | today's baseline |
| Fixes the deployed API | yes, Cloud Run already embeds with large | needs `OPENAI_EMBEDDING_MODEL=text-embedding-3-small` on Cloud Run |
| Work | Sahil re-embeds Neon (about 35 cents); Sahil reruns his audit and smoke test; Sal reruns `compare_models.py` against the new Neon | one environment variable (Davis) |
| Risk the night before | moderate: a full re-embed | lowest |
| Index note | 3,072 dimensions is above pgvector's 2,000 limit for HNSW and IVFFlat; exact search is fine at this size, `halfvec` later | none |

Report wording: "On the catalog-only corpus the top large configs are
statistically tied; after the degree split, 384/48 large leads on both
headline metrics. Chunk size could not be tested on the full corpus, so the
recommendation is 512/64 large, with 384/48 large tested on the full corpus
after the demo."

### Reproduce

From `backend`, with `NEON_DATABASE_URL` in `.env` (read-only):

```powershell
python scripts/compare_models.py            # add --no-bm25 to skip BM25
python scripts/significance.py eval/results/models_neon_2026-12-01.csv
```

Files: `eval/results/models_neon_2026-12-01.{md,csv}` and
`eval/results/significance_models_neon_2026-12-01.md`. Embedding Neon's chunks
with large cost about 35 cents; reruns are free from the cache.

### Rerun after the degree split (2026-12-02)

After Sahil's #29, Neon holds 5,880 chunks from 1,909 documents. Same 102
questions (W25 still left out). This doubles as the Week 7 final retrieval
regression test, since it runs on the corpus the demo uses.

| Large vs small, 102 questions | Dec 1 | Dec 2 |
|---|---|---|
| nDCG@10 (headline) | +3.8 q, Holm p 0.106 | +3.5 q, Holm p 0.131 |
| Recall within 1,536 tokens (headline) | +0.8 q, p 0.835 | +0.3 q, p 0.944 |
| Recall@5 documents | +7.5 q, p 0.006 * | +7.0 q, p 0.014 * |
| Recall within 3,072 tokens | +5.7 q, p 0.048 * | +5.7 q, p 0.054 |
| Context precision within 3,072 tokens | +3.0 q, p 0.030 * | +2.9 q, p 0.040 * |
| BM25 vs small, nDCG@10 | -21.2 q * | -21.0 q * |

- The web groups are identical to Dec 1; the split only touched catalog
  pages. On catalog, large leads by +2.9 q on nDCG@10 and +2.3 q on recall
  within 1,536 tokens.
- Large is ahead on all 12 metrics and behind on none, and the headline
  metrics are still not significant. Recall within 3,072 tokens kept the
  same +5.7 q but moved from p 0.048 to 0.054: 0.05 is a line, not a cliff.
- BM25 is still significantly worse on both headline metrics.
- The recommendation (option A or B) is unchanged. On 2026-12-02 the team
  chose **option B, small**, for the least friction before the demo.

Files: `eval/results/models_neon_2026-12-02.{md,csv}`,
`eval/results/significance_models_neon_2026-12-02.md`.

## 11. Query router (Weeks 5 and 6)

The router picks one of three routes for each question before retrieval:
**academics**, **housing** or **general**.

### Data

- **Training:** batch 1's 72 train rows (40 academics, 16 housing,
  16 general). Batch 2 was not labeled; it is left for after the demo.
- **Test sets:**
  - batch 1's 18 frozen rows (10 / 4 / 4): same style as training;
  - the 55 eval questions in `router/data/eval_set_check.csv` (52
    academics, 3 general): the questions retrieval is graded on;
  - Sahil's 48 web questions: new topics and phrasing, labeled from his
    groups (graduate to academics, housing to housing, money and services
    to general).
- **Hand check of the web labels.** After the first run, the questions
  where all three routers agreed against the mapped label were checked by
  hand (`LABEL_OVERRIDES` in the script):
  - W21 (reporting hazing) changed to general: it belongs to the Dean of
    Students, not housing.
  - W23 (teacher certification GPA) and W48 (liberal arts honors GPA)
    changed to academics.
  - W30 (registering with an instructor permission number) was kept as
    general under the registration tiebreaker below, although all three
    routers say academics.
  - Final web labels: 14 academics, 10 housing, 24 general.

### Routers

1. **TF-IDF + logistic regression:** words and two-word phrases; the
   keyword baseline.
2. **Embeddings + logistic regression:** `text-embedding-3-small` vectors;
   the router classifier.
3. **`gpt-4o-mini` zero-shot:** the three routes described in one prompt,
   temperature 0, no examples; the prompted baseline.

Both classifiers use `class_weight="balanced"` and default settings, with
no tuning.

### Results

| Router | Frozen 18 | Eval 55 | Web 48 | Latency p50 (p95) |
|---|---:|---:|---:|---|
| TF-IDF + LR | 0.667 | 0.964 | 0.542 | 1 ms (2 ms) |
| embeddings + LR | 0.889 | 1.000 | 0.750 | 0.2 ms, plus a 219 ms (582 ms) embedding call unless it reuses retrieval's vector |
| `gpt-4o-mini` | 0.944 | 1.000 | 0.833 | 491 ms (657 ms) |

Significance (paired randomization test, Holm across the three pairs in
each test set):

- **Frozen and eval sets:** no difference is significant. 18 questions is
  too few, and the eval set is nearly all academics.
- **Web set:**
  - embeddings + LR beats TF-IDF by 20.8 points (Holm p 0.031);
  - `gpt-4o-mini` beats TF-IDF by 29.2 points (Holm p 0.001);
  - embeddings + LR trails `gpt-4o-mini` by 8.3 points (interval
    [-0.188, 0.000], Holm p 0.214): not significant.

`gpt-4o-mini` costs about 2 cents per 1,000 questions, so cost is not the
difference; latency is, at about half a second added to every question.

`gpt-4o-mini` got 16 of 18 held-out rows on the first run and 17 of 18 on the
rerun with the corrected web labels: even at temperature 0 its answers vary
slightly between runs. The table shows the committed rerun.

### What the errors show

- **TF-IDF** never predicts housing on the frozen set (0 of 4). Sixteen
  examples are too few for keywords. Rejected.
- **Embeddings + LR** sends unfamiliar questions to academics (7 general
  and 3 housing web questions), the route with the most training rows.
  Labeling more general and housing rows (batch 2) is the fix.
- **`gpt-4o-mini`'s** weak spot is housing: it sends 5 of 10 housing web
  questions to general. Some may be label ambiguity; read those 10 after
  the demo.

### Recommendation

It depends on how the app uses the route (to confirm with Davis and
Nithin):

- **If the route is a hint**, and retrieval still searches the whole
  corpus (as section 10 does): use **embeddings + LR**. It is statistically tied with `gpt-4o-mini` on questions like its
  training data and costs about 0 ms
  when it reuses retrieval's question vector. That needs the same
  embedding model, so retrain it on large vectors under option A.
- **If the route filters retrieval**, a wrong route means a missed answer.
  Then use `gpt-4o-mini`, or a hybrid: the classifier when it is
  confident, `gpt-4o-mini` otherwise (after the demo).

**Labeling tiebreaker:** registration questions are general (W30), like
tuition and the bursar (Q52, Q53, Q55).

### Reproduce

From `backend`:

```powershell
python scripts/compare_router.py
```

Files: `eval/results/router_compare_2026-12-02.md` and
`eval/results/router_predictions_2026-12-02.csv` (every question with each
router's prediction). Cost: under 1 cent. Embeddings are cached in
`.cache/router_embeddings.json`.

## 12. Decisions so far

| Decision | Status | Evidence |
|---|---|---|
| Embedding model | **`text-embedding-3-small`** for the demo (team decision 2026-12-02, option B: least friction); large is the post-demo candidate | section 9 (catalog only: better at every chunk size) and section 10 (full corpus: better on every metric, not significant on the headline metrics) |
| Chunk size | **512/64** for the demo; 384/48 large is the post-demo candidate | section 9 rerun after the split: 384/48 large best on both headline metrics, 768/96 lost its lead, none significant |
| 1024/128 with small | rejected | section 9: significantly worse recall within 1,536 tokens (Holm p = 0.030; 0.006 after the split) |
| Token budgets for evaluation | 1,536 and 3,072 | section 9: divide evenly by every chunk size |
| Report strict mode only | adopted | strict and duplicate-aware agree after the dedupe |
| Per-document cap of 2 | rejected at 512/64 small; retest on the finalists | section 7; Q34 with 768/96 large (one page takes 5 of 6 slots) is the case it targets |
| Precision@10 as a target | rejected | at 96% of its ceiling; context precision is the metric that matters |
| Reranking | justified, after the demo | section 8 |
| BM25 vs dense | **dense** | section 10: BM25 significantly worse on both headline metrics (Holm p <= 0.002) on 102 questions |
| Hybrid search | not pursued before the demo | section 10: BM25 is far behind dense in every group but services |
| Generation context | k=5 chunks (Nithin) | PRs #21, #22: same facts at 3, 5 and 8 chunks; fewer invent numbers, more hurt citations and cost |
| Router | embeddings + LR if the route is a hint; `gpt-4o-mini` or a hybrid if it filters retrieval (team decides) | section 11 |
| TF-IDF router | rejected | section 11: significantly worse on web questions; never predicts housing on the frozen set |

## 13. Open issues for the team

- **Deployed API embeds with the wrong model (blocking the demo).** Cloud Run
  embeds questions with large (3,072 dimensions) while Neon holds small
  (1,536), so every question fails. The team chose option B: set
  `OPENAI_EMBEDDING_MODEL=text-embedding-3-small` on Cloud Run (Davis).
- ~~Housing is not in the corpus.~~ Fixed by Sahil's crawl (#18, #27):
  housing, graduate, money and services pages are in Neon, with 48 web
  questions.
- ~~Two programs on one page.~~ Fixed by Sahil's #29: nine pages split by
  their "Degree Requirements (" headings (`docs/corpus-week6-8/degree_split.md`).
- **Neon check is out of date.** `sweep_chunking.py --neon-check` compares
  against a catalog-only run, but Neon now includes the crawled pages. Filter
  Neon to catalog documents first (Sal, after the demo).
- **Three files differ between git and Neon:** `ba_in_literature_spanish_concentration`,
  `bs_in_finance_and_economics_double_major` and
  `bs_in_global_business_and_supply_chain_management_and_analytics_double_major`
  (found by Sahil's `check_git_matches_neon.py`; not yet looked at).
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
- ~~Re-scraped pages are not in git.~~ Fixed by Sahil's #25: Neon's catalog
  text is saved to `app/services/data`, so the corpus rebuilds from the repo.
  Both #18 and #25 are merged to main, so issue #19 can be closed.
- **Re-scrape coordination.** Announce re-scrape or re-ingestion runs against
  Neon in the team chat, or run them on a known schedule (section 5).
- **Corpus location.** Settled on `backend/app/services/data` (main and Sahil's
  #17). This branch reads it there; `data/catalog/` belonged to the superseded
  branches.
- ~~Windows bug on Sahil's branch.~~ Fixed with `.as_posix()` (`d0d4e9e`).
- **Vector dimension mismatch.** On main, `app/db/models.py` declares
  `Vector(3072)` ("text-embedding-3-large dimension"), while Neon and
  `embed_pipeline.py` use 1536 (small). Backend (Davis).
- **Citations after chunk dedup.** Shared chunks are attached to one
  document, so a Finance and Economics question may cite the Economics and
  Finance page. Same content, different source label. Generation (Nithin).
- ~~`CORPUS_DIR` moved.~~ Obsolete: everything reads
  `backend/app/services/data` now.

## 14. Next steps

Status on 2026-12-02, before integration and the demo.

| Week | Item | Status |
|---|---|---|
| 4 | Review metrics; router batch 1 | done (sections 6 to 8; `router/data/labels_batch1.csv`) |
| 5 | Chunk size and embedding vs baseline | done on catalog, rerun after the split (section 9); model on the full corpus (section 10) |
| 5 | Finish labeling; train the router classifier | batch 1 only; classifier trained (section 11). Batch 2 after the demo |
| 6 | Classifier vs zero-shot baseline (accuracy, latency) | done (section 11) |
| 6 | Lock the final retrieval config | locked: 512/64 with `text-embedding-3-small` (team decision, option B); `eval/results/week6_final_config.md` to do |
| 6 | Hybrid search and reranking if justified | hybrid not justified (section 10); reranking after the demo |
| 7 | Final retrieval regression test | done on the post-split corpus (section 10); rerun if Neon is re-embedded |
| 7 | BM25-vs-dense write-up | section 10 |
| 7 | Classifier-vs-prompted write-up | section 11 |
| 8 | Test the deployed system | at integration, once the API and Neon use the same model |
| 8 | Retrieval section of `EVAL_REPORT.md` | to do (Sahil's #26 has the corpus and generation sections) |

Analyses planned but not yet run (after the demo):

- **Question groups** beyond section 10's table: per-group significance once
  each group has more questions.
- **Latency and cost** per query for small vs large, end to end.
- **Hub detection**: which documents appear in the top 5 for many unrelated
  questions (BA Economics was the Week 3 hub).
- **Score margins**: the gap between the best target chunk and the best
  non-target chunk, to find near-misses a reranker could fix.
- **Recall curve**: recall at every k from 1 to 20, to show where more context
  stops helping.
- **Regression gate**: a script that fails if a new corpus or config drops the
  headline metrics below today's numbers.
- **Robustness**: paraphrased and misspelled versions of the questions.
- **Answer-level evaluation with Nithin**: does better retrieval change the
  generated answers?
- **384/48 large on the full corpus**, using Sahil's reassembly code, with
  Nithin's answer-level check (section 9 rerun).
- **Router**: batch 2 (more general and housing rows), the hybrid router,
  and a read of the 10 housing web questions.
- Label fixes (`/example` pages, Q45), a synthetic question set, a pooled
  large-vs-small test, overlap at 384, neighbor expansion, title-match boost,
  reranker over the top 20.

## 15. Log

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
| 2026-11-29 | `b84991a` | Section 9 (sweep results and decision); sections 1, 2, 10 to 12 updated |
| 2026-12-01 | `dace0b2`, `acb3d2c` | #17 and #20 merged to main; branch `feat/retrieval-weeks-6-8` cut from main |
| 2026-12-01 | `c04fe21` | `compare_models.py`; small vs large vs BM25 on Neon's 5,875 chunks, 102 questions (section 10) |
| 2026-12-01 | | Section 10; decisions, open issues, next steps and log updated |
| 2026-12-02 | `5386000` (Sahil, #29) | Combined degree pages split; 212 local documents |
| 2026-12-02 | | Sweep and significance rerun after the split (section 9) |
| 2026-12-02 | | `compare_models.py` rerun after the split (section 10) |
| 2026-12-02 | | `compare_router.py`; router comparison with hand-checked web labels (section 11) |
| 2026-12-02 | | `plot_results.py`: six figures in `docs/retrieval/figures`; gpt-4o-mini held-out score corrected |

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