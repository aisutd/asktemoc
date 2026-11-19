"""
Role C, Week 3 — isolated tests for numbered retrieval context.

These tests use document fixtures only. They verify that Numbered Sources
formatting, source indices and citation markers stay consistent. They are NOT
real-retrieval validation: no Chroma, no model, and no network are involved.

Run without the full app install:

    python3 -m pytest backend/evaluation/test_prompt_context.py -q
"""

from __future__ import annotations

import re
import sys
import types
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _ensure_langchain_prompt_shim() -> None:
    """prompt_drafts.py needs PromptTemplate; a shim keeps this test install-free."""
    try:
        import langchain_core.prompts  # noqa: F401
        return
    except ModuleNotFoundError:
        pass

    pkg = types.ModuleType("langchain_core")
    prompts = types.ModuleType("langchain_core.prompts")

    class PromptTemplate:
        def __init__(self, template: str) -> None:
            self.template = template

        @classmethod
        def from_template(cls, template: str) -> "PromptTemplate":
            return cls(template)

        def format(self, **kwargs: object) -> str:
            return self.template.format(**kwargs)

    prompts.PromptTemplate = PromptTemplate
    pkg.prompts = prompts
    sys.modules.setdefault("langchain_core", pkg)
    sys.modules["langchain_core.prompts"] = prompts


_ensure_langchain_prompt_shim()

from app.services.prompt_drafts import format_numbered_context  # noqa: E402

try:
    from langchain_core.documents import Document  # type: ignore
except ModuleNotFoundError:
    class Document:  # type: ignore[no-redef]
        """Minimal stand-in with the same interface used by the formatter."""

        def __init__(self, page_content: str, metadata: dict | None = None) -> None:
            self.page_content = page_content
            self.metadata = metadata or {}


_SOURCE_RE = re.compile(r"^### Source (\d+)$", re.MULTILINE)
# Same shape the frontend parses: [n, "verbatim quote"]
_CITATION_RE = re.compile(r'\[(\d+),\s*"((?:[^"\\]|\\.)*)"\]')


def _documents():
    return [
        Document(
            page_content="Students should consult their degree plan.",
            metadata={
                "source": "https://catalog.utdallas.edu/ecs/computer-science",
                "title": "Bachelor of Science in Computer Science",
            },
        ),
        Document(
            page_content="Contact your academic advisor for guidance.",
            metadata={"source": "https://catalog.utdallas.edu/bbs/psychology"},
        ),
    ]


def test_numbering_and_metadata_from_documents():
    context = format_numbered_context(_documents())
    blocks = context.split("### Source ")[1:]

    assert len(blocks) == 2
    assert blocks[0].startswith("1\nURL: https://catalog.utdallas.edu/ecs/computer-science\n")
    assert "Title: Bachelor of Science in Computer Science\n" in blocks[0]
    assert "Students should consult their degree plan." in blocks[0]
    assert blocks[1].startswith("2\nURL: https://catalog.utdallas.edu/bbs/psychology\n")
    assert "Title:" not in blocks[1]
    assert "Contact your academic advisor for guidance." in blocks[1]


def test_tuple_input_matches_document_input():
    docs = _documents()
    from_documents = format_numbered_context(docs)
    from_tuples = format_numbered_context(
        [(d.page_content, d.metadata.get("source"), d.metadata.get("title")) for d in docs]
    )
    assert from_documents == from_tuples


def test_missing_metadata_is_graceful():
    context = format_numbered_context([Document(page_content="Only body text.")])
    assert "### Source 1" in context
    assert "URL: Unknown" in context
    assert "Title:" not in context
    assert "Only body text." in context


def test_empty_input_returns_placeholder():
    assert format_numbered_context([]) == "(No retrieval context.)"


def test_citation_indices_match_sse_source_indices():
    """A [n, ...] marker must address a source event emitted in the same order."""
    docs = _documents()
    context = format_numbered_context(docs)

    numbered = [int(n) for n in _SOURCE_RE.findall(context)]
    sse_source_indices = [i for i, _ in enumerate(docs, start=1)]  # rag_endpoint.py:43
    assert numbered == sse_source_indices == [1, 2]

    answer = (
        'Consult the degree plan [1, "Students should consult their degree plan."]. '
        'Ask an advisor [2, "Contact your academic advisor for guidance."].'
    )
    cited = [int(n) for n, _ in _CITATION_RE.findall(answer)]
    assert cited
    assert set(cited).issubset(set(sse_source_indices))

    # Every verbatim quote must come from the numbered source it cites.
    bodies = [d.page_content.strip() for d in docs]
    for n, quote in _CITATION_RE.findall(answer):
        assert quote.strip() in bodies[int(n) - 1]


def test_all_available_retrieval_metadata_is_preserved():
    """Real chunks carry more than source/title; none may be silently dropped.

    Mirrors the metadata written by scripts/seed_catalog.py and returned by the
    real retriever: source, title, program, doc_type, chunk_index, corpus and
    file_path. The formatter only renders URL/title, but it must not mutate or
    discard the rest of the metadata on the documents it receives.
    """
    metadata = {
        "source": "https://catalog.utdallas.edu/2025/undergraduate/programs/ecs/computer-science",
        "title": "Bachelor of Science in Computer Science",
        "program": "bachelor_of_science_in_computer_science",
        "doc_type": "requirements",
        "chunk_index": 6,
        "corpus": "catalog",
        "file_path": "data/catalog/bachelor_of_science_in_computer_science/requirements.txt",
    }
    doc = Document(page_content="Degree Requirements (124 semester credit hours)", metadata=dict(metadata))

    context = format_numbered_context([doc])

    assert doc.metadata == metadata, "formatter must not mutate document metadata"
    assert "URL: " + metadata["source"] in context
    assert "Title: " + metadata["title"] in context
    # Every available field survives on the document object, not just source/title.
    for key, value in metadata.items():
        assert doc.metadata[key] == value
    assert doc.metadata["chunk_index"] == 6
    assert doc.metadata["file_path"].endswith("requirements.txt")


def test_real_shaped_competing_docs_get_distinct_source_numbers():
    """Numbering must stay 1..N when real retrieval mixes competing programs."""
    docs = [
        Document(
            page_content="Degree Requirements (124 semester credit hours)",
            metadata={"source": "https://catalog.utdallas.edu/ecs/computer-science",
                      "title": "Bachelor of Science in Computer Science",
                      "program": "bachelor_of_science_in_computer_science"},
        ),
        Document(
            page_content="Degree Requirements (126 semester credit hours)",
            metadata={"source": "https://catalog.utdallas.edu/ecs/computer-engineering",
                      "title": "Bachelor of Science in Computer Engineering",
                      "program": "bachelor_of_science_in_computer_engineering"},
        ),
    ]
    context = format_numbered_context(docs)
    assert [int(n) for n in _SOURCE_RE.findall(context)] == [1, 2]
    assert "124 semester credit hours" in context
    assert "126 semester credit hours" in context
    assert "https://catalog.utdallas.edu/ecs/computer-engineering" in context
