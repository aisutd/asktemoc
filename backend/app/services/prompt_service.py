from __future__ import annotations

import re
from typing import TypedDict

from langchain_core.prompts import PromptTemplate

from app.services.prompt_drafts import revised_template


class ParsedCitation(TypedDict):
    """One inline citation marker parsed from model output."""

    source_index: int
    quote: str


# The app's prompt. Wording lives with the other variants in prompt_drafts.py;
# evaluation results are in backend/evaluation/results/.
template = revised_template
rag_prompt_template = PromptTemplate.from_template(template)


def format_numbered_retrieval_context(
    chunks: list[tuple[str, str | None, str | None]],
) -> str:
    """
    Format retrieved chunks for the citation protocol.

    Each tuple is (body_text, url, title). Indices are 1-based ### Source n blocks.
    """
    parts: list[str] = []
    for i, (body, url, title) in enumerate(chunks, start=1):
        url_s = (url or "Unknown").strip()
        title_s = (title or "").strip()
        body_s = (body or "").strip()
        title_line = f"Title: {title_s}\n" if title_s else ""
        parts.append(
            f"### Source {i}\n"
            f"URL: {url_s}\n"
            f"{title_line}"
            f"---\n"
            f"{body_s}\n"
            f"---"
        )
    if not parts:
        return "(No retrieval context.)"
    return "\n\n".join(parts)


# Inline citations: [1, "verbatim quote"] possibly with escapes inside quotes
_INLINE_CITE_RE = re.compile(
    r"\[\s*(\d+)\s*,\s*\"((?:[^\"\\]|\\.)*)\"\s*\]"
)


def extract_inline_citations(answer: str) -> list[ParsedCitation]:
    """
    Parse citation markers from the assistant answer for the frontend.

    Returns ordered list of {source_index, quote}. Duplicates preserved if repeated.
    """
    out: list[ParsedCitation] = []
    for m in _INLINE_CITE_RE.finditer(answer or ""):
        idx = int(m.group(1))
        raw_q = m.group(2).replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t")
        out.append({"source_index": idx, "quote": raw_q})
    return out
