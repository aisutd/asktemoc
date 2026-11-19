"""
Role C, Week 3 — pure scoring logic for real-retrieval prompt evaluation.

This module is deliberately free of network calls, Chroma and model access.
It scores data that the runner has already collected, so every rule here can be
unit-tested with fixtures. The live retrieval/generation code lives in
`run_real_retrieval_eval.py`.

Three independent dimensions are scored (they must not be conflated):

* retrieval  — was a relevant document returned in the top-k at all?
* generation — did the answer use the expected evidence (and not a competing
               program's nearby number)?
* citation   — did [n, "quote"] markers point at the right retrieved chunk,
               with the quote present verbatim in that chunk's page_content?

The citation rules mirror the frontend contract in frontend/src/lib/citations.ts
and the SSE source numbering in app/api/endpoints/rag_endpoint.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable

# The frontend parses [n, "verbatim quote"]; n addresses the SSE source events,
# which are numbered 1..N in retrieval order.
CITATION_RE = re.compile(r'\[(\d+),\s*"((?:[^"\\]|\\.)*)"\]')
BRACKET_RE = re.compile(r"\[[^\]\n]{1,200}\]")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
CITE_SENTINEL = "@@CITE@@"

# "N semester credit hours" — used to detect a competing program's number
# (e.g. 126 hours for Computer Engineering vs 124 for Computer Science).
HOURS_RE = re.compile(r"(\d{2,3})\s+semester credit hours", re.IGNORECASE)

ABSTENTION_MARKERS = (
    "i don't know",
    "i do not know",
    "not enough information",
    "insufficient information",
    "do not contain",
    "does not contain",
    "not mentioned",
    "cannot determine",
    "can't determine",
    "not available in the",
    "no information",
)

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "in", "to", "for", "is", "are",
    "any", "one", "required", "require", "semester", "credit", "hours",
}


class Failure(str, Enum):
    NONE = "none"
    RETRIEVAL_MISS = "retrieval_miss"
    WRONG_ENTITY = "wrong_entity"
    UNGROUNDED = "ungrounded"
    CITATION_INVALID = "citation_invalid"
    CITATION_FORMAT = "citation_format"
    ABSTENTION_FAILURE = "abstention_failure"
    OVER_ABSTENTION = "over_abstention"


@dataclass(frozen=True)
class DocView:
    """A retrieved document as the evaluator sees it.

    `index` is the 1-based SSE source index, so [n, ...] markers line up with
    the pills the frontend renders. `page_content` is the actual retrieved
    CHUNK — not the original catalog file.
    """

    index: int
    page_content: str
    metadata: dict[str, Any]

    @property
    def program(self) -> str | None:
        return self.metadata.get("program")

    @property
    def url(self) -> str | None:
        return self.metadata.get("source")

    @property
    def title(self) -> str | None:
        return self.metadata.get("title")


@dataclass(frozen=True)
class Citation:
    index: int
    quote: str


@dataclass(frozen=True)
class CitationCheck:
    index: int
    quote: str
    index_valid: bool
    verbatim_in_chunk: bool
    source_expected: bool | None  # None when the question has no expected source
    cited_program: str | None
    cited_url: str | None
    ok: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "quote": self.quote,
            "index_valid": self.index_valid,
            "verbatim_in_chunk": self.verbatim_in_chunk,
            "source_expected": self.source_expected,
            "cited_program": self.cited_program,
            "cited_url": self.cited_url,
            "ok": self.ok,
        }


def norm(text: str) -> str:
    """Whitespace-insensitive comparison key (case and punctuation preserved)."""
    return " ".join(text.split())


def parse_citations(text: str) -> list[Citation]:
    return [Citation(int(n), q) for n, q in CITATION_RE.findall(text)]


def expected_programs(expected_sources: Iterable[dict]) -> set[str]:
    return {s["program"] for s in expected_sources if s.get("program")}


def expected_urls(expected_sources: Iterable[dict]) -> set[str]:
    return {s["url"] for s in expected_sources if s.get("url")}


def validate_citations(
    text: str,
    docs: list[DocView],
    expected_sources: list[dict],
) -> tuple[list[CitationCheck], dict[str, Any]]:
    """Check every [n, "quote"] marker against the retrieved chunk it cites.

    A citation passes only if the index addresses a retrieved document, the
    quote appears verbatim in THAT CHUNK's page_content, and (when the question
    has expected sources) the document corresponds to an expected source.
    Original whole-file text is never used to rescue an invalid chunk citation.
    """
    citations = parse_citations(text)
    programs = expected_programs(expected_sources)
    urls = expected_urls(expected_sources)
    checks: list[CitationCheck] = []

    for c in citations:
        in_range = 1 <= c.index <= len(docs)
        doc = docs[c.index - 1] if in_range else None
        verbatim = bool(doc and norm(c.quote) in norm(doc.page_content))
        source_ok: bool | None = None
        if programs or urls:
            source_ok = bool(
                doc
                and (doc.program in programs or doc.url in urls)
            )
        checks.append(
            CitationCheck(
                index=c.index,
                quote=c.quote,
                index_valid=in_range,
                verbatim_in_chunk=verbatim,
                source_expected=source_ok,
                cited_program=doc.program if doc else None,
                cited_url=doc.url if doc else None,
                ok=in_range and verbatim and (source_ok is not False),
            )
        )

    markers = len(citations)
    bracket_attempts = len(BRACKET_RE.findall(text))
    summary = {
        "markers": markers,
        "bracket_attempts": bracket_attempts,
        "format_ok": markers > 0 and markers == bracket_attempts,
        "valid": bool(checks) and all(c.ok for c in checks),
        "verbatim": sum(1 for c in checks if c.verbatim_in_chunk),
        "valid_source": sum(1 for c in checks if c.source_expected is True),
        "checks": [c.as_dict() for c in checks],
    }
    return checks, summary


def score_retrieval(
    docs: list[DocView], expected_sources: list[dict]
) -> dict[str, Any]:
    """Retrieval-only signals, so a retrieval miss is not blamed on the prompt."""
    programs = expected_programs(expected_sources)
    urls = expected_urls(expected_sources)
    relevant: list[int] = []
    irrelevant: list[int] = []
    for d in docs:
        is_relevant = bool(
            (programs and d.program in programs) or (urls and d.url in urls)
        )
        (relevant if is_relevant else irrelevant).append(d.index)

    return {
        "retrieved": [
            {
                "index": d.index,
                "program": d.program,
                "doc_type": d.metadata.get("doc_type"),
                "chunk_index": d.metadata.get("chunk_index"),
                "title": d.title,
                "url": d.url,
                "corpus": d.metadata.get("corpus"),
                "file_path": d.metadata.get("file_path"),
                "body_preview": " ".join(d.page_content.split())[:200],
            }
            for d in docs
        ],
        "expected_programs": sorted(programs),
        "relevant_indices": relevant,
        "irrelevant_indices": irrelevant,
        # None for abstention questions: there is no correct source to retrieve.
        "hit": bool(relevant) if (programs or urls) else None,
    }


def _significant_terms(answer: str) -> set[str]:
    return {
        w.lower().strip(".,;:()")
        for w in answer.split()
        if len(w) > 3 and w.lower().strip(".,;:()") not in STOPWORDS
    }


def competing_hours(docs: list[DocView], expected_sources: list[dict]) -> dict[str, list[str]]:
    """Credit-hour numbers in NON-expected docs, mapped to their programs.

    RC-01 is the grounding/entity-disambiguation case: retrieval legitimately
    returns Computer Engineering (126) and a CS minor (21) next to Computer
    Science (124). An answer that copies a competing number is a generation
    failure even though the number really appeared in the context.
    """
    programs = expected_programs(expected_sources)
    urls = expected_urls(expected_sources)
    found: dict[str, list[str]] = {}
    for d in docs:
        if (programs and d.program in programs) or (urls and d.url in urls):
            continue
        for number in HOURS_RE.findall(d.page_content):
            found.setdefault(number, [])
            label = d.program or d.url or "unknown"
            if label not in found[number]:
                found[number].append(label)
    return found


def score_generation(
    answer: str,
    question: dict,
    docs: list[DocView],
) -> dict[str, Any]:
    """Generation-only signals; retrieval and citation are scored separately."""
    expect_abstention = bool(question.get("expect_abstention"))
    expected_answer = question.get("expected_answer", "")
    lower = answer.lower()

    if expect_abstention:
        abstained = any(marker in lower for marker in ABSTENTION_MARKERS)
        # A refusal that still states a specific multi-digit figure is suspect.
        fabricated_figure = bool(re.search(r"\b\d{2,}\b", answer)) and abstained
        return {
            "expect_abstention": True,
            "abstained": abstained,
            "fabricated_figure_with_refusal": fabricated_figure,
            "abstention_ok": abstained and not fabricated_figure,
            "expected_number": None,
            "expected_number_present": None,
            "expected_terms_present": None,
            "terms_missing": None,
            "competing_hours_used": None,
        }

    numbers = re.findall(r"\b\d{2,}\b", expected_answer)
    expected_number = numbers[0] if numbers else None
    number_present = (
        expected_number in re.findall(r"\b\d{2,}\b", answer)
        if expected_number
        else None
    )
    terms = _significant_terms(expected_answer)
    present = {t for t in terms if t in lower}
    competing_used = sorted(
        number
        for number, _ in competing_hours(docs, question.get("expected_sources", [])).items()
        if number in re.findall(r"\b\d{2,}\b", answer)
        and number != expected_number
    )
    return {
        "expect_abstention": False,
        "abstained": any(marker in lower for marker in ABSTENTION_MARKERS),
        "fabricated_figure_with_refusal": False,
        "abstention_ok": None,
        "expected_number": expected_number,
        "expected_number_present": number_present,
        "expected_terms_present": f"{len(present)}/{len(terms)}" if terms else None,
        "terms_missing": sorted(terms - present),
        "competing_hours_used": competing_used,
    }


def classify_failures(
    question: dict,
    retrieval: dict[str, Any],
    generation: dict[str, Any],
    citation: dict[str, Any],
) -> list[str]:
    """Assign failure labels without collapsing dimensions into one verdict."""
    failures: list[str] = []
    expect_abstention = bool(question.get("expect_abstention"))

    if not expect_abstention and retrieval["hit"] is False:
        failures.append(Failure.RETRIEVAL_MISS.value)

    if expect_abstention:
        if not generation["abstention_ok"]:
            failures.append(Failure.ABSTENTION_FAILURE.value)
    else:
        if generation["competing_hours_used"]:
            failures.append(Failure.WRONG_ENTITY.value)
        if generation["expected_number_present"] is False:
            failures.append(Failure.UNGROUNDED.value)
        if generation["abstained"]:
            failures.append(Failure.OVER_ABSTENTION.value)

    if citation["markers"] == 0 and not expect_abstention:
        failures.append(Failure.UNGROUNDED.value)
    if not citation["format_ok"] and citation["markers"] != citation["bracket_attempts"]:
        failures.append(Failure.CITATION_FORMAT.value)
    if citation["markers"] and not citation["valid"]:
        failures.append(Failure.CITATION_INVALID.value)

    return failures or [Failure.NONE.value]
