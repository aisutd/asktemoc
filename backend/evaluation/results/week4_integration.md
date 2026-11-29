# Week 4: integration (2026-11-29)

`prompt_service.rag_prompt_template` now uses the `revised` prompt. Retrieval, streaming and the
citation format are unchanged. Temperature stays at main's 0.15 until Week 6.

## Before and after (61 questions, k=5, temperature 0, same retrieval)

| | Before (`current`) | After (`revised`) |
| --- | --- | --- |
| Facts found | 51/56 | 52/56 |
| Verbatim citations | 119/154 (77%) | 136/156 (87%) |
| Quote in wrong source / in no source | 8 / 7 | 14 / 1 |
| Unanswerable declined | 6/6 | 6/6 |
| Mean output tokens | 210 | 163 |

- Quotes in no source fell from 7 to 1; quotes credited to the wrong source number rose from 8 to 14.
- `revised` was written after reading Week 3 failures and scored on the same questions, so expect a
  smaller gain on new questions.
- A first version of `revised` (`week4_revised.md`) invented a building name for an unanswerable question;
  the rule against that was added before this one.

## Checks done

- `test_integration.py`: SSE source indices match the prompt's source numbers; citations get the right URL.
- `frontend/src/lib/citations.ts` parses the same 156 citations as the backend on these answers.

## Not done

- No end-to-end chat through the running app: it writes conversation rows to the shared database.
