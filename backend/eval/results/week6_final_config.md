# Week 6: final retrieval config (locked 2026-12-02)

Owner: Sal (role B, retrieval). Evidence: `backend/eval/README.md` sections 9 to 11.

## Locked for the demo

| Setting | Value |
|---|---|
| Corpus | Neon: 5,880 chunks from 1,909 documents (catalog after the degree split, plus crawled UTD sites) |
| Chunking | 512 tokens with 64 overlap (`cl100k_base`) |
| Embedding model | `text-embedding-3-small`, 1,536 dimensions |
| Search | dense only, exact cosine search in pgvector (no index needed at this size) |
| Hybrid search, BM25, reranker | not used |
| Context sent to generation | 5 chunks, temperature 0 (Nithin, PRs #21 and #22) |
| Router | embeddings + logistic regression on the same small vectors if the route is a hint; `gpt-4o-mini` if the route filters retrieval (to confirm at integration) |

**The deployed API must embed questions with the same model:** Cloud Run
needs `OPENAI_EMBEDDING_MODEL=text-embedding-3-small` (Davis).

## Why this config

- **512/64:** it is what Neon holds. No chunk size beat it significantly on
  the catalog questions (0 of 45 pairs on nDCG@10 after the degree split),
  and chunk size cannot be tested on the crawled pages yet.
- **Small:** large led on all 12 metrics on the full corpus (nDCG@10 +3.5
  questions' worth), but not significantly on the two headline metrics
  (Holm p 0.131 and 0.944). The team chose small for the least friction
  before the demo: no re-embed of Neon.
- **Dense only:** BM25 is significantly worse on both headline metrics
  (about 20 questions' worth, Holm p <= 0.002), so hybrid search is not
  justified yet.
- **5 chunks:** Nithin found the same answer facts at 3, 5 and 8 chunks;
  fewer chunks made the model invent numbers, more hurt citations and cost.

## Measured performance of the locked config (2026-12-02, 102 questions)

| Group | n | nDCG@10 | Recall within 1,536 tokens | Recall within 3,072 tokens |
|---|---:|---:|---:|---:|
| all | 102 | 0.749 | 0.779 | 0.838 |
| catalog | 55 | 0.713 | 0.736 | 0.827 |
| graduate | 12 | 0.886 | 0.917 | 0.917 |
| housing | 12 | 0.744 | 0.750 | 0.833 |
| money | 11 | 0.903 | 0.909 | 0.909 |
| services | 12 | 0.641 | 0.750 | 0.750 |

Source: `eval/results/models_neon_2026-12-02.md`. These are the numbers to
beat in any later change.

## Rejected

- BM25 as the retriever (significantly worse).
- TF-IDF router (significantly worse on new questions; never predicts housing on the frozen test rows).
- 1024/128 with small (significantly worse recall within 1,536 tokens).
- Per-document cap of 2 (lowered context precision with no recall gain).

## Revisit after the demo

| Candidate | Why | What it needs |
|---|---|---|
| `text-embedding-3-large` | ahead on every metric, not proven | re-embed Neon (about 35 cents), rerun `compare_models.py`, match Cloud Run |
| 384/48 large | best on both headline metrics after the split, not proven | documents rebuilt from Neon (Sahil's reassembly code), Nithin's answer-level check |
| Reranker over the top 20 | context precision is about 60% of the best possible | a cross-encoder test on the 102 questions |
| Router batch 2 or hybrid router | classifier pushes unfamiliar questions to academics | more labeled general and housing rows |

## Checks before the demo

1. Cloud Run embeds with `text-embedding-3-small` (Davis).
2. Sahil's deployed smoke test passes (it was 0 of 25 before the fix).
3. If Neon changes again, rerun `python scripts/compare_models.py` and
   compare with the table above.