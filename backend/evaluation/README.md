# Role C, Week 3 — real-retrieval prompt evaluation

This directory contains the provisional Role C evaluation set and the harness
that validates the Week 2 selected prompts against **real** Chroma retrieval.

It is deliberately separate from production wiring. Nothing here changes
`rag_chain_service.py`, `prompt_service.py` or the frontend.

## Files

| File | Purpose |
| --- | --- |
| `prompt_validation_questions.json` | 15 provisional cases (`provisional_role_c_evaluation`). Not Role A's official benchmark. |
| `test_prompt_context.py` | MOCKED unit tests for numbered context / citation-index alignment. |
| `test_eval_logic.py` | MOCKED unit tests for the scoring rules. |
| `eval_logic.py` | Pure scoring logic: retrieval / generation / citation dimensions. No network. |
| `run_real_retrieval_eval.py` | Runner with explicit `unit` and `real` modes. |
| `results/` | Generated real-mode artifacts (JSON + Markdown). |

## Setup

The real mode needs the working environment:

1. Python 3.11 + `backend/.venv` (`uv venv --python 3.11 .venv` and
   `uv pip install -r requirements-dev.txt`).
2. `backend/.env` (copy of `.env.example`). Local, gitignored.
3. The `llm_proxy` stack running from the repository root:

   ```bash
   cd llm_proxy
   LLAMA_ALIAS=qwen3.5:4b CHAT_MODEL=qwen3.5:4b ./start.sh
   ```

   The chat GGUF is **Qwen3.5-4B-Q4_K_M** (`general.architecture=qwen35`). It is
   registered truthfully as `qwen3.5:4b`; it must not be mislabelled as
   `llama3.1:8b`. The embedding GGUF is `nomic-embed-text-v1.5.Q4_K_M`,
   registered as `nomic-embed-text` (768-dim).

4. The vector store seeded with the same embeddings the API uses:

   ```bash
   cd backend && .venv/bin/python scripts/seed_catalog.py
   ```

   This produced 2,047 chunks from 193 documents across all 116 catalog
   program directories in collection `asktemoc_collection`.

## Running

From the repository root:

```bash
# Deterministic fixture checks — no Chroma, no model, no network.
backend/.venv/bin/python backend/evaluation/run_real_retrieval_eval.py --mode unit

# Live evaluation: real retrieve() + real generation.
backend/.venv/bin/python backend/evaluation/run_real_retrieval_eval.py --mode real

# Pytest regression suite (mocked only).
backend/.venv/bin/python -m pytest backend/evaluation -q
```

`--mode real` accepts `--endpoint`, `--model`, `--temperature`, `--seed`,
`--num-predict` and `--out`. It **fails** if the model is not registered at the
endpoint or if retrieval returns nothing; it never substitutes mock documents.
This is what keeps a broken environment from producing a plausible-looking
report.

## The three scoring dimensions

The runner scores each question once per selected prompt (`few_shot` primary,
`direct` control) and keeps the dimensions separate, so a retrieval miss is not
misreported as a prompt failure.

1. **Retrieval** — `score_retrieval()`: were documents from an expected source
   returned in the top-k? Relevant and irrelevant indices are recorded. For
   abstention questions there is no expected source, so `hit` is `null`.
2. **Generation** — `score_generation()`: does the answer contain the expected
   number/terms, and did it avoid a competing program's nearby number? RC-01
   is the entity-disambiguation case (Computer Science 124 vs Computer
   Engineering 126 vs CS minor 21). Abstention is scored as recognising that
   the top-four plausible docs are insufficient (RC-14) — retrieval is never
   artificially emptied to make this easier.
3. **Citation** — `validate_citations()`: every `[n, "quote"]` marker must
   have an in-range index, the quote must appear verbatim in **that retrieved
   chunk's `page_content`** (not the whole catalog file), and the document
   must correspond to an expected source. Chunking uses `chunk_size=1000`,
   which can split a passage from its surroundings, so whole-file validation
   would let an invalid chunk-level citation pass.

Each run records retrieved document identifiers/metadata, relevant vs
irrelevant documents, expected answer, actual answer, grounding signals,
citation validity, abstention correctness (where applicable) and a failure
classification. Reproducibility fields in the JSON meta block: dataset version,
registered model name, prompt template SHA-256 (12 chars), retrieval
collection/embeddings, temperature and seed.

## Dataset notes

- RC-05 and RC-13 ask about the **Certificate in Data Science**. Both the
  certificate page and the BS Data Science requirements file legitimately
  contain those facts. Real retrieval top-ranks the distinct
  `certificate_in_data_science` program, so both are listed as valid sources
  and the certificate program is recorded first; the evaluator reports which
  one was cited rather than crediting a bachelor's-only page as certificate
  evidence.
- The corpus is the 2025 undergraduate catalog snapshot. The plan document's
  "117 programs" is stale; the actual catalog contains 116 program
  directories, all of which produced indexed documents.

## Real-retrieval findings (from reconnaissance, before prompt changes)

The W2 mock used two generic advisory chunks. Real retrieval returns four
program-specific chunks with off-topic distractors:

- RC-01 returned CS (124), Computer Engineering (126), a CS minor (21) and
  Software Engineering — the exact competing-number condition the prompt must
  resist.
- RC-05 top-ranked the certificate program (both certificate and bachelor's
  chunks were present).
- RC-14 (tuition, absent from the corpus) returned four plausible-but-
  irrelevant requirement chunks — a genuine abstention test.

These findings drive the evidence-based prompt adjustments in the subsequent
`fix(prompts)` commit; none are applied by this harness itself.

## Known data / retrieval limitations (logged, not prompt fixes)

These were confirmed during the first real-retrieval run and are recorded here
as limitations only. No retriever, Chroma, or ingestion code is changed by the
prompt stage:

- **RC-02 metadata defect.** Two retrieved chunks carry malformed ingestion
  metadata (`program='1'` / `program='2'`, generic title/URL). They are
  data-quality artifacts, not program facts. A citation pointing at one is an
  unusable source regardless of prompt wording.
- **RC-12 hard retrieval miss.** The top-4 for "which physics courses are
  listed" contained no Computer Science document, even though the CS
  requirements file does list PHYS 2325/2326. With `k=4` and no reranking,
  semantic similarity alone was insufficient. A prompt-only change cannot fix
  a missing source.
- **Passage-level vs program-level hits.** Several questions retrieved the
  right program but not the chunk containing the expected fact. The evaluator
  reports `passage_hit` separately from the program-level `hit` so these
  retrieval-depth failures are not misreported as generation failures.
