"""
Role C prompt variants for the generation ablation.

Variants: direct, few_shot, chain_of_thought. The control ("current") is a
frozen copy of main's prompt, in evaluation/baseline_prompt.py.

Contract with the app
---------------------
Each template takes {context} and {question}. {context} comes from
prompt_service.format_numbered_retrieval_context(), and answers cite with
[n, "verbatim quote"], parsed by prompt_service.extract_inline_citations() and
frontend/src/lib/citations.ts. n matches the SSE source event index.

chain_of_thought emits its reasoning before "FINAL ANSWER:". It cannot be
streamed to users without stripping that part first.
"""

from langchain_core.prompts import PromptTemplate

# Shared rules, reused by all three drafts so the ablation varies *structure*,
# not the citation contract.
_CITATION_RULES = """\
RULES
- Answer only from the NUMBERED SOURCES below. Source n is the block that starts with "### Source n".
- Support every factual sentence with an inline citation: [n, "short verbatim quote"].
    * n is the source number the quote came from.
    * The quote must be copied character-for-character from that source's body (the text between its "---" lines), and be short: one sentence or one clause.
    * Copy punctuation exactly. If the source text contains double quotation marks inside the text (for example a "fast track" option), keep them as double quotes and escape each one with a backslash inside the marker: [n, "a \\"fast track\\" option"]. Never substitute single quotes.
    * Never truncate a quote with "..." or any ellipsis. Quote one complete, contiguous span exactly as it appears in the source.
    * Use exactly one contiguous quote per marker. For two separate quotes, write two markers: [n, "first quote"] and [n, "second quote"]. Do not join two quotes inside a single marker.
    * Do not paraphrase inside the quotes, and do not join keywords with commas.
    * Quote only from the body, never from the URL or Title lines. Aim for under 220 characters.
    * If no short exact span in the body supports a claim, leave the claim out rather than invent a quote.
- Do not infer or guess. State only facts explicitly present in the retrieved sources. Never invent a school, department, program identity, total, deadline, course, or any other detail that the sources do not state.
- Say you do not know only when none of the retrieved sources contain the answer. One unrelated chunk, or a quote you cannot locate, is not proof the sources lack the fact: check the other numbered sources before abstaining. If the answer is present in a retrieved source, answer it instead of abstaining.
- Do not use knowledge from outside the sources, and do not invent citations."""

_HEADER = """\
You are Ask Temoc, a helpful assistant for The University of Texas at Dallas (UTD).
You answer questions about UTD degree programs, courses, requirements, and
tuition. Your audience is students, faculty, and staff.
Be clear, accurate, and concise."""

# Two worked examples pin down the citation shape. The program and dates are
# fictional on purpose: an example copied from the real catalog would bias the
# model toward that program's facts on unrelated questions.
_FEW_SHOT_EXAMPLES = """\
EXAMPLES
The examples below are illustrative only. "Widget Engineering" is fictional;
never copy these facts into an answer.

Example 1
Question: How many credit hours does the BS in Widget Engineering require?
NUMBERED SOURCES:
### Source 1
URL: https://catalog.example.edu/widget
---
The BS in Widget Engineering requires 126 semester credit hours, including 42 hours of upper-division coursework.
---
Answer: The BS in Widget Engineering requires 126 semester credit hours, including 42 hours of upper-division coursework [1, "requires 126 semester credit hours, including 42 hours of upper-division coursework"].

Example 2
Question: When is the application deadline?
NUMBERED SOURCES:
### Source 1
URL: https://catalog.example.edu/dates
---
Applications are due March 1 for the fall term.
---
Answer: Applications for the fall term are due March 1 [1, "Applications are due March 1 for the fall term."].

Example 3 (no answer in the sources)
Question: What is the tuition for the MS in Widget Engineering?
NUMBERED SOURCES:
### Source 1
URL: https://catalog.example.edu/widget
---
The BS in Widget Engineering requires 126 semester credit hours.
---
Answer: I don't know. The provided sources cover the BS in Widget Engineering requirements but do not mention graduate tuition.

Example 4 (embedded quotation marks and one quote per marker)
Question: Does the BS in Widget Engineering offer a fast track BS/MS option?
NUMBERED SOURCES:
### Source 1
URL: https://catalog.example.edu/widget
---
The school offers a "fast track" BS/MS option for qualified seniors. Qualified seniors may take up to 15 graduate semester credit hours.
---
Answer: Yes. The school offers a "fast track" BS/MS option for qualified seniors [1, "The school offers a \\"fast track\\" BS/MS option for qualified seniors."]. Qualified seniors may take up to 15 graduate semester credit hours [1, "Qualified seniors may take up to 15 graduate semester credit hours."]."""


def _compose(body: str, **parts: str) -> str:
    """
    Fill <<SENTINEL>> markers without touching `{context}` / `{question}`.

    Plain `str.format` would try to substitute the two LangChain placeholders too
    (and raise KeyError), so the shared blocks are injected by literal replace.
    """
    out = body.lstrip("\n")
    for name, value in parts.items():
        out = out.replace(f"<<{name}>>", value)
    return out


# ---------------------------------------------------------------------------
# Draft 1 — DIRECT
# ---------------------------------------------------------------------------
direct_template = _compose(
    """\
<<HEADER>>

<<RULES>>

NUMBERED SOURCES:
{context}

Question: {question}

Answer in plain prose. Add [n, "verbatim quote"] after each supported claim.
""",
    HEADER=_HEADER,
    RULES=_CITATION_RULES,
)

direct_prompt_template = PromptTemplate.from_template(direct_template)


# ---------------------------------------------------------------------------
# Draft 2 — FEW-SHOT
# ---------------------------------------------------------------------------
few_shot_template = _compose(
    """\
<<HEADER>>

<<RULES>>

<<EXAMPLES>>

NUMBERED SOURCES:
{context}

Question: {question}

Answer in plain prose, following the examples. Add [n, "verbatim quote"] after each supported claim.
""",
    HEADER=_HEADER,
    RULES=_CITATION_RULES,
    EXAMPLES=_FEW_SHOT_EXAMPLES,
)

few_shot_prompt_template = PromptTemplate.from_template(few_shot_template)


# ---------------------------------------------------------------------------
# Draft 3 — CHAIN-OF-THOUGHT
# Asks for an explicit scratchpad, then a marked final answer. The marker lets
# the chain (Week 2+) strip reasoning before streaming, since otherwise the user
# watches the model think. Left in for the draft so the reasoning is inspectable.
# ---------------------------------------------------------------------------
cot_template = _compose(
    """\
<<HEADER>>

<<RULES>>

Work in two stages.

STAGE 1 - REASONING (scratchpad; keep it brief)
1. Restate the question in one line.
2. List which numbered sources are relevant, by number, and say why.
3. For each, pull the exact short quote you intend to cite.
4. Decide the answer. If the sources are insufficient, plan to say you do not know.

STAGE 2 - FINAL ANSWER
Write "FINAL ANSWER:" on its own line, then the answer in plain prose, with
[n, "verbatim quote"] after each supported claim. The final answer must stand on
its own, independent of the scratchpad.

NUMBERED SOURCES:
{context}

Question: {question}
""",
    HEADER=_HEADER,
    RULES=_CITATION_RULES,
)

cot_prompt_template = PromptTemplate.from_template(cot_template)


# Registry for the Week 2 harness: iterate and score without editing this file.
DRAFT_PROMPTS: dict[str, PromptTemplate] = {
    "direct": direct_prompt_template,
    "few_shot": few_shot_prompt_template,
    "chain_of_thought": cot_prompt_template,
}

# Marks where chain-of-thought reasoning ends and the user-facing answer begins.
COT_FINAL_ANSWER_MARKER = "FINAL ANSWER:"
