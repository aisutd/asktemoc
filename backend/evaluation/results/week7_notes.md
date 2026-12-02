# Week 7: regression (2026-11-29)

Locked config, run through the app's `astream_rag` with read-only database sessions: 55 questions,
6 out-of-corpus, 5 misspelled. Table: `week7_regression.md`. Zero errors. Neon unchanged
(202 documents, 874 chunks); #16, #17, #18 and #20 still open. 60 of 61 questions retrieved the same
chunks as the evaluation snapshot.

## Failures, most serious first

| Failure | Cases | Cause | Owner |
| --- | --- | --- | --- |
| **Wrong total: CS answered as 120 hours, catalog says 124** | Q2, T-Q2 | The chunk with the total is not retrieved (not even at k=8) and the model supplies a number despite the rule against it. `main`'s earlier prompt does the same | Retrieval (chunking) + generation |
| Credit-hour figures not in the retrieved chunks | Q2, Q16, Q46 | Same pattern; Q46's figures happen to be right | Generation |
| Refused although partly answerable | Q14 | CS side of the comparison not retrieved | Retrieval |
| No target document retrieved | Q10, Q45, Q49, Q54 | Ranking | Retrieval |
| Missed a fact that was in context | Q7, Q14 | Prompt/model | Generation |
| Invalid citation quote or source number | 15 cases | Model alters or misattributes quotes | Generation |
| Citation does not support the claim | seen in Q22 | Quote is real but about something else; not measured | Generation |

## Checks the plan asked for

- **Deduplicated chunks:** confirmed. Q22 asks about the Finance and Economics double major and is given the
  page titled Economics and Finance (`also_in` lists the other), so the citation names the sibling.
- **Q45 (Fast Track):** likely unanswerable as labelled (Sal-Fakoya, Role B, comment on #17). The app lists programs from
  whichever pages it retrieved, which reads as a complete list and is not.

## Notes

- All 6 out-of-corpus questions were declined.
- Misspelled questions: 12 of 13 facts found; the miss is the CS total above.
- Temperature 0 is not deterministic: only 21 of 61 answers were word-for-word the same as the Week 4 run.
- Latency from one laptop, not the deployment: first token p50 1.0 s, p95 1.3 s.
- The ledger's Week 7 entries are token estimates (the app path does not report usage).
