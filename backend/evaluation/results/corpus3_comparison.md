# Re-run on the final corpus (2026-12-02)

After #17 and #20 merged, the corpus on Neon grew from **202 documents / 874 chunks** (Weeks 3-7) to
**1,910 documents / 5,927 chunks**. These are the numbers to quote; the 874-chunk results are kept as
history. Every figure is one run at temperature 0 (`gpt-4o-mini`, seed 42, read-only retrieval), so a
difference of one question is within noise.

Runs: `corpus3_k5`, `corpus3_k3`, `corpus3_k8`, `corpus3_regression`, `corpus3_faithfulness`.
`week7_recheck` and `corpus2_*` are earlier runs on a corpus that was still being ingested; they are
superseded but kept, because they show that four of the old out-of-corpus questions became answerable.

## Out-of-corpus questions

Parking, library hours, student health insurance, the Comet Card, housing prices and dining are all in
the corpus now, so questions on them are no longer out of corpus. The six questions were replaced with
topics no UTD page holds (Super Bowl, weather, professor reviews, Bitcoin price, a movie, "my GPA").
All six are declined by every prompt at every k.

## Prompt comparison at k=5

| | Facts found | All facts | Valid citations | Declined unanswerable | Supported claims (judge) |
| --- | --- | --- | --- | --- | --- |
| `current` (main's old prompt) | 49/56 | 17/21 | 127/155 (82%) | 6/6 | 95.7% |
| `direct` | 50/56 | 16/21 | 147/161 (91%) | 6/6 | 97.4% |
| `few_shot` | 47/56 | 16/21 | 155/183 (85%) | 6/6 | 95.5% |
| `chain_of_thought` | 41/56 | 13/21 | 99/135 (73%) | 6/6 | 97.2% |
| `revised` (in the app) | 50/56 | 16/21 | 142/151 (94%) | 6/6 | 97.0% |

`revised` still has the best citations and ties for the most facts. The Week 4 choice holds.

## k (`revised`)

| | Old corpus k=3 / 5 / 8 | New k=3 | New k=5 | New k=8 |
| --- | --- | --- | --- | --- |
| Facts found (of 56) | 52 / 52 / 52 | 46 | 50 | 52 |
| All facts (of 21) | 18 / 18 / 18 | 15 | 16 | 18 |
| Valid citations | 135/147, 136/156, 132/162 | 113/122 | 142/151 (94%) | 130/144 (90%) |
| Supported claims (judge) | 95.3 / 94.6 / 99.1% | 97.2% | 97.0% | 98.3% |
| Questions with a retrieval miss | | 11 | 7 | 6 |
| Mean ms | 2785 / 3043 / 3393 | 2325 | 2519 | 2911 |

**Decision: k stays at 5.** k=3 is clearly worse (46 facts). k=8 finds two more questions' facts (Q7, Q27) than
k=5, but at about 15% more latency, about 38% higher cost per run and, in this run, 4 points fewer verbatim
citations. The gain is small for the cost, and one earlier run (`corpus2_*`) had k=8 only one fact ahead.

## Regression (locked config at k=5, through the app's chain)

| | Old corpus | Final corpus |
| --- | --- | --- |
| Expected facts found | 64/69 | 61/69 |
| Verbatim citations | 139/160 | 146/160 |
| Out-of-corpus declined | 6/6 | 6/6 |
| First token p50 / p95 | 976 / 1302 ms | 1184 / 1822 ms |
| Total p50 / p95 | 3176 / 5280 ms | 3031 / 5143 ms |

No errors. New retrieval misses compared with the old corpus: Q27, Q28 and Q55.

## Still failing

- **CS total hours (Q2, Q14, Q46): still `context_incomplete`.** The chunk with the total is not retrieved.
  Needs a chunk or retrieval change by the owners of #17/#20, or a check on figures after generation.
- Retrieval misses at k=5: Q10, Q27, Q28, Q45, Q49, Q54, Q55.
- About 6% of citation quotes are still not verbatim in the named chunk.
- Faithfulness numbers come from the same model that wrote the answers: relative only.
