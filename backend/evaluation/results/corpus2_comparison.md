# Re-run on the larger corpus (2026-12-02)

After #17 and #20 merged, the corpus on Neon grew from **202 documents / 874 chunks** (what Weeks 3-7 used)
to **1,901 documents / 5,922 chunks** (retrieval snapshot). The regression run a few minutes later saw
**1,910 / 5,927**, so ingestion was still going while these runs happened. Every number below is one run
at temperature 0 on a moving corpus; a difference of one question is within noise.

Runs: `corpus2_k5`, `corpus2_k3`, `corpus2_k8`, `corpus2_regression`, `corpus2_faithfulness` (all
`gpt-4o-mini`, seed 42, read-only retrieval). `week7_recheck` is the first run on the new corpus, made
before the out-of-corpus questions were replaced. The 874-chunk results are kept as history.

## Out-of-corpus questions had to change

On the new corpus, `week7_recheck` answered four of the six out-of-corpus questions, and the answers cite
real pages (parking, library hours, student health insurance, Comet Card): those topics are now ingested.
X3-X6 were replaced. Even so, two of the new ones are partly covered (dining options, nearby pizza), and at
k=8 the University Village rent question (X1) is answered with real prices from a housing page. So
**"declined 6/6" at k=5 is partly luck of retrieval**. Next step: use topics no university site can hold
(weather, professor reviews, news) for this set.

## Prompt comparison at k=5

| | Facts found | All facts | Valid citations | Declined unanswerable | Supported claims (judge) |
| --- | --- | --- | --- | --- | --- |
| `current` (main's old prompt) | 50/56 | 16/21 | 129/160 (81%) | 4/6 | 94.7% |
| `direct` | 50/56 | 16/21 | 146/161 (91%) | 4/6 | 96.8% |
| `few_shot` | 47/56 | 16/21 | 158/204 (77%) | 4/6 | 94.9% |
| `chain_of_thought` | 48/56 | 14/21 | 113/143 (79%) | 3/6 | 97.8% |
| `revised` (in the app) | 50/56 | 16/21 | 134/148 (91%) | 6/6 | 98.3% |

`revised` is still at or near the top on every column, and `few_shot` and `chain_of_thought` are still
worse on citations. The Week 4 conclusion holds.

## k on the larger corpus (`revised`)

| | Old corpus k=3 / 5 / 8 | New corpus k=3 | k=5 | k=8 |
| --- | --- | --- | --- | --- |
| Facts found | 52 / 52 / 52 of 56 | 46 | 50 | 51 |
| All facts | 18 / 18 / 18 of 21 | 15 | 16 | 17 |
| Valid citations | 135/147, 136/156, 132/162 | 110/114 | 134/148 | 145/159 |
| Supported claims (judge) | 95.3 / 94.6 / 99.1% | 95.6% | 98.3% | 100% |
| Retrieval misses (questions) | | 12 | 7 | 6 |
| Mean ms | 2785 / 3043 / 3393 | 2218 | 2564 | 2744 |

On the old corpus k hardly mattered for correctness. On the larger corpus **k=3 clearly loses answers
(46 vs 50-51 facts)**, and k=8 is slightly ahead of k=5 on facts, citations and the judge, at about 180 ms
more latency. The k=5 lock from Week 6 is therefore no longer clearly the best; k=8 deserves a decision
(it also answers the now-covered X1, which counts against it in this table).

## Regression (locked config, through the app)

| | Old corpus | New corpus |
| --- | --- | --- |
| Facts found | 64/69 | 61/69 |
| Verbatim citations | 139/160 | 142/156 |
| First token p50 / p95 | 976 / 1302 ms | 1187 / 5110 ms |

(`corpus2_regression`, run after the questions were replaced.) New retrieval misses: Q27, Q28, Q55.

## Still failing

- **CS total hours (Q2, Q14, Q46): still `context_incomplete`** at k=5 and k=8. Needs a chunk or retrieval
  change by the owners of #17/#20 or a check on figures after generation.
- Retrieval misses at every k: Q10, Q28, Q45, Q49, Q54, Q55.
- About 9% of citations are still not verbatim.
- Faithfulness figures come from the same model that wrote the answers. Treat them as relative only.
