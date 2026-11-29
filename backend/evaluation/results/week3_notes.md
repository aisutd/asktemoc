# Week 3: real retrieval (2026-11-29)

61 questions (Role B's 55 from `feat/retrieval-router-v2` at b84991a, plus 6 out-of-corpus) x 4 variants.
Table: `week3.md`. Raw answers: `week3.json`. Retrieved chunks: `retrieval_snapshot.json`.

## Findings

- All variants found nearly the same facts (51-52 of 56). Fact recall does not separate them.
- 4 retrieval misses (Q10, Q45, Q49, Q54) and 3 questions where a needed fact was not in the
  5 chunks (Q2, Q14, Q46). A prompt cannot fix these.
- Citations are the weak point. Verbatim: `direct` 82%, `current` 77%, `few_shot` 75%, `chain_of_thought` 71%.
- Counting only quotes credited to the wrong source or not in any source: `current` 15, `chain_of_thought` 17,
  `direct` 20, `few_shot` 43. `few_shot`, the Week 2 favourite on llama3.1, is worst here.
- `chain_of_thought` left out `FINAL ANSWER:` in 5 answers, and costs more tokens and time.
- None of the drafts clearly beats `main`'s prompt.

## Limits

- Expected facts cover 21 questions and were drafted with AI help; spot-check them.
- Facts are regex matches. They do not detect extra wrong statements (Week 5 judges faithfulness).
- One run per variant at temperature 0.
