# AskTemoc — Role C, Task 2: Prompt Ablation on Mock Retrieval

*Week 2 deliverable for Role C (Generation + its metrics). Runs the three Week 1
prompt drafts against one hand-mocked retrieval output, scores them, and selects
the prompts to carry into Week 3.*

---

## 1. What was tested

**Templates.** The Python drafts in `backend/app/services/prompt_drafts.py`:

| Draft | Symbol | Extra block vs. `direct` | Output shape |
| --- | --- | --- | --- |
| Direct | `direct_template` | — | plain prose |
| Few-shot | `few_shot_template` | 3 fictional worked examples | plain prose, format pinned |
| Structured reasoning | `cot_template` | two-stage reasoning scratchpad | scratchpad + `FINAL ANSWER:` |

These are the versions that emit the app's inline `[n, "verbatim quote"]`
citation format. (`backend/prompt_templates.md` is the Week 1 review doc; its
illustrative `[Source: …]` style does **not** render as a citation pill, so it
was not what the harness ran.)

**Mock retrieval output.** The two sources from `.plans/Role C Task 2.md`,
rendered as numbered sources:

```text
### Source 1
URL: mock://degree-planning-guide
Title: UT Dallas Degree Planning Guide
---
Students should consult their school's degree plan to confirm the courses required for graduation.
---

### Source 2
URL: mock://academic-advising
Title: UT Dallas Academic Advising
---
Graduation requirements may vary by degree program. Students should contact their academic advisor for program-specific guidance.
---
```

**Question.** `How do I know which courses I need to graduate?`

**Model and settings.** `llama3.1:8b` via the local `llm_proxy` stack at
`http://localhost:11434` (Ollama-compatible), `temperature=0`, `seed=42`,
`num_predict=512`, 3 repeats per prompt. The **only** variable is the prompt
template: same sources, question, model, and settings for all three.

**Reproduce.**

```bash
python3 backend/scripts/prompt_ablation.py --repeats 3 \
  --out backend/prompt_ablation_results.md
```

Full run transcript (every output, verbatim): `backend/prompt_ablation_results.md`.

---

## 2. Objective results

| Draft | Prompt chars | Output tokens (avg) | Latency (ms, avg) | Citations (avg) | Well-formed | Verbatim | Valid source # | Uncited sent. | Identical repeats |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `direct` | 1400 | 85 | 4242 | 2.3 | 100% | 100% | 100% | 0/6 | No |
| `few_shot` | 2708 | 87 | 4208 | 2.0 | 100% | 100% | 100% | 0/6 | No |
| `chain_of_thought` | 1863 | 263 | 12533 | 2.3 | 100% | 100% | 100% | 0/6 | No |

All three produced the same correct answer from both sources:

- consult the degree plan to confirm required courses (Source 1);
- requirements vary by program, so contact an academic advisor (Source 2).

No hallucinated facts, no invalid source numbers, and no malformed citation
markers in any run.

---

## 3. Scorecard (1–5)

| Criterion | Direct | Few-shot | Structured reasoning | Rationale |
| --- | --- | --- | --- | --- |
| Accuracy | 5 | 5 | 5 | All correct; both facts covered. |
| Citation quality | 5 | 5 | 5 | Every marker well-formed, verbatim, correct source number. |
| Groundedness | 5 | 5 | 5 | No outside knowledge or invented facts. |
| Clarity | 5 | 5 | 3 | CoT prints STAGE 1 reasoning before the answer; it must be stripped before streaming. |
| Consistency | 4 | 5 | 4 | Direct's citation count varied 3/2/2; few-shot was 2/2/2 with an identical answer shape; CoT's final answer was stable but the scratchpad length varied. |
| **Total / 25** | **24** | **25** | **22** | |

Direct and few-shot are effectively tied. Few-shot's only edge is citation-count
consistency; it uses ~1.9× the prompt characters but showed no measurable latency
penalty here, because prompt processing is cheap on this stack.

---

## 4. Decision

**Carry forward: `few_shot` (primary) + `direct` (cheap baseline/control).**

- `few_shot` is the most consistent on the citation contract: exactly two
  citations in every run, same answer shape.
- `direct` is within one point, uses roughly half the prompt tokens, and is the
  simpler fallback if the few-shot examples ever bias an answer.

**Do not carry forward: `chain_of_thought` (for now).**

- 3.0× latency (12.5 s vs 4.2 s) and ~3× output tokens.
- No accuracy or grounding gain on this test.
- The scratchpad is emitted in the response. `FINAL ANSWER:` is present, but
  everything before it leaks; streaming it as-is would show users the model's
  reasoning. Revisit only if Week 3 real-retrieval questions are multi-part
  enough that direct/few-shot miss evidence.

---

## 5. Caveats

- **Ceiling effect.** One easy question over two short sources. All prompts score
  high; this result is directional, not conclusive. The real discrimination
  should come in Week 3 (real retrieval) and Week 5 (full ablation over more
  question types).
- **Non-determinism.** No two repeats were identical, even with `temperature=0`
  and `seed=42`. The stack (llama-server behind `llm_proxy` / `ollama_gateway`)
  does not return byte-identical text for repeated requests. Score format and
  grounding, not exact wording; treat small phrasing differences as noise.
- **Citation-count differences are small.** 2 vs 3 markers is not a quality
  difference by itself; the consistency score reflects stability across runs,
  not "more citations is better".
- **Uncited-sentence metric.** The harness masks complete citation markers before
  splitting sentences, because quoted text often contains periods. On this set
  every sentence is cited, so the metric is 0 for all three and does not
  discriminate.
- **Wiring is not done.** The app still uses `prompt_service.rag_prompt_template`,
  and `rag_chain_service.format_docs` joins bare `page_content`. Week 4 must
  switch that formatter to `format_numbered_context` for `[n, …]` pills to line
  up, and strip everything before `FINAL ANSWER:` if CoT is ever used.

---

## 6. Next step (Week 3)

Run `few_shot` and `direct` against **real** seeded retrieval output — the same
question plus a few harder, multi-part ones — with the same settings, and confirm
the mock result holds. Keep `chain_of_thought` out unless real questions expose a
reasoning gap that the first two cannot cover.
