# AskTemoc — Role C, Task 1: Prompt Template Drafts

*Week 1 deliverable for Role C (Generation + its metrics). Three starter prompt
templates — direct, few-shot, step-by-step reasoning. These are drafts to review
and test, not the final prompts.*

---

## 1. What the existing code does

**`backend/app/services/prompt_service.py`** — builds the prompt the model sees.
It defines one `PromptTemplate` (`rag_prompt_template`) with two inputs:
`{context}` (the retrieved catalog chunks, joined with blank lines) and
`{question}` (the student's message). It sets the UTD persona, tells the model to
use only the context, and says "Cite the source" — but gives no citation *format*.

**`backend/app/services/llm_service.py`** — a placeholder only. `LLMService` wraps
`ChatOllama` and asks a demo question ("What is the capital of …?"). It is **not**
on the chat path.

The real path is **`backend/app/services/rag_chain_service.py`**: it picks the model
(OpenAI if `OPENAI_API_KEY` is set, otherwise Ollama), fills `{context}` and
`{question}` from the retriever, pipes the prompt into the LLM, and streams the
answer out of `rag_endpoint.py` as server-sent events.

So a prompt template is just a string with `{retrieved_context}` and `{question}`
holes. The three drafts below differ only in how they ask the model to behave.

---

## 2. The three drafts

### Prompt 1 — Direct

The model gets one block of plain instructions. Shortest and cheapest; the
baseline to beat.

```
You are AskTemoc, a helpful assistant for The University of Texas at Dallas (UTD).
Answer the student's question using only the provided context.
If the context does not contain the answer, say you don't know. Do not guess.
Cite the source of each fact you state.

Context:
{retrieved_context}

Question:
{question}

Answer:
```

---

### Prompt 2 — Few-shot

Same instructions, plus one worked example so the model imitates the expected
answer shape and citation style.

```
You are AskTemoc, a helpful assistant for The University of Texas at Dallas (UTD).
Answer using only the provided context and cite your sources.
If the context does not contain the answer, say you don't know.

Example:
Question: Where can I find academic deadlines?
Context: The academic calendar lists registration and payment deadlines.
Answer: Check the official UTD academic calendar for registration and payment deadlines. [Source: Academic Calendar]

Now answer the student's question the same way.

Context:
{retrieved_context}

Question:
{question}

Answer:
```

---

### Prompt 3 — Step-by-step reasoning

The model analyzes the evidence before answering: find relevant context, check
whether it supports an answer, then respond concisely — or say the evidence is
insufficient.

```
You are AskTemoc, a helpful assistant for The University of Texas at Dallas (UTD).
Before answering, work through the student's question step by step:
1. Identify the student's question.
2. Find the information in the context that is relevant to it.
3. Check whether that information actually supports an answer.
4. If it does, give a concise answer and cite the source of each fact.
   If it does not, say you don't know rather than guessing.

Context:
{retrieved_context}

Question:
{question}

Step-by-step reasoning:
Final answer:
```

---

## 3. How the prompts differ

| Draft | Structure | Strength | Weakness |
| --- | --- | --- | --- |
| **Direct** | one instruction block | shortest, fastest, cheapest | citation style can drift between answers |
| **Few-shot** | direct + one worked example | most consistent answer/citation format | the example is extra tokens and could bias answers |
| **Step-by-step** | directs reasoning before the answer | stronger on multi-part questions; refuses when evidence is thin | more tokens/latency; the reasoning can leak into the visible answer |

The point of the experiment is to see which structure gives the most accurate,
best-cited answers for UTD catalog questions without wasting tokens.

---

## 4. Notes before wiring (Week 2)

- **Variable name.** This doc uses `{retrieved_context}`. The current code calls
  it `{context}` (`rag_chain_service.py` fills it via `format_docs`). Rename one
  side when wiring a draft into `rag_prompt_template`.
- **Citation format.** The example uses human-readable `[Source: Academic Calendar]`.
  The deployed frontend only turns *inline* `[n, "verbatim quote"]` markers into
  linked pills (`frontend/src/lib/citations.ts`); the numbering must match the
  source order the API streams, which means the context has to be numbered. Week 2
  decides which convention to standardize on.
- **Where it plugs in.** Replace the template in `prompt_service.py` (or swap the
  import in `rag_chain_service.py`). Nothing else changes.
- **Status.** These are drafts. Nothing is wired up, and no existing file was
  modified.

## 5. Week 1 checklist (from the task)

- [x] Read and understand `prompt_service.py` and `llm_service.py`.
- [x] Create three prompt-template drafts (direct, few-shot, step-by-step).
- [x] Save them somewhere the team can review (this file).
- [x] Be ready to explain how the prompts differ (see §3).

---

## 6. Week 2 outcome

The three drafts were run against a hand-mocked retrieval output at
`temperature=0` (3 repeats each) on `llama3.1:8b`. All produced correct,
fully-cited answers. **Few-shot** and **direct** were carried forward;
**step-by-step reasoning** was dropped for now (≈3× latency, no accuracy gain,
and the reasoning leaks into the response). Details and scores:
`prompt_ablation_report.md`; raw runs: `prompt_ablation_results.md`.
