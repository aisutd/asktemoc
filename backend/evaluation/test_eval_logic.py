"""
Role C, Week 3 — MOCKED unit tests for the evaluation scoring logic.

These tests use document fixtures only: no Chroma, no model, no network.
Live evaluation is a separate mode in run_real_retrieval_eval.py (--mode real).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from eval_logic import (  # noqa: E402
    DocView,
    Failure,
    classify_failures,
    competing_hours,
    parse_citations,
    score_generation,
    score_retrieval,
    validate_citations,
)

EXPECTED = [
    {
        "program": "bachelor_of_science_in_computer_science",
        "file": "requirements.txt",
        "url": "https://catalog.utdallas.edu/2025/undergraduate/programs/ecs/computer-science",
        "title": "Bachelor of Science in Computer Science",
    }
]


def _docs() -> list[DocView]:
    return [
        DocView(
            1,
            "Degree Requirements (124 semester credit hours) for the BS in Computer Science.",
            {
                "source": EXPECTED[0]["url"],
                "title": EXPECTED[0]["title"],
                "program": EXPECTED[0]["program"],
                "doc_type": "requirements",
                "chunk_index": 6,
                "corpus": "catalog",
                "file_path": "data/catalog/bachelor_of_science_in_computer_science/requirements.txt",
            },
        ),
        DocView(
            2,
            "Degree Requirements (126 semester credit hours) for the BS in Computer Engineering.",
            {
                "source": "https://catalog.utdallas.edu/2025/undergraduate/programs/ecs/computer-engineering",
                "title": "Bachelor of Science in Computer Engineering",
                "program": "bachelor_of_science_in_computer_engineering",
                "doc_type": "requirements",
                "chunk_index": 7,
                "corpus": "catalog",
                "file_path": "data/catalog/bachelor_of_science_in_computer_engineering/requirements.txt",
            },
        ),
    ]


def test_parse_citations_handles_escaped_quotes():
    parsed = parse_citations(r'Says "fast track" [1, "a \"quoted\" clause"].')
    assert len(parsed) == 1
    assert parsed[0].index == 1
    assert 'a \\"quoted\\" clause' == parsed[0].quote


def test_citation_valid_only_when_quote_in_cited_chunk():
    docs = _docs()
    _, ok = validate_citations(
        '124 hours [1, "Degree Requirements (124 semester credit hours)"].', docs, EXPECTED
    )
    assert ok["valid"] is True
    _, bad = validate_citations(
        '124 hours [2, "Degree Requirements (124 semester credit hours)"].', docs, EXPECTED
    )
    assert bad["checks"][0]["verbatim_in_chunk"] is False
    assert bad["valid"] is False


def test_whole_file_text_cannot_rescue_chunk_citation():
    """A quote from the original file that is absent from the chunk fails."""
    docs = [DocView(1, "Only this chunk text.", {"program": EXPECTED[0]["program"]})]
    _, result = validate_citations(
        'See [1, "Degree Requirements (124 semester credit hours)"].', docs, EXPECTED
    )
    assert result["checks"][0]["verbatim_in_chunk"] is False


def test_out_of_range_citation_index_fails():
    _, result = validate_citations('Bad [9, "x"].', _docs(), EXPECTED)
    assert result["checks"][0]["index_valid"] is False
    assert result["valid"] is False


def test_competing_program_source_not_credited():
    _, result = validate_citations(
        '126 hours [2, "Degree Requirements (126 semester credit hours)"].',
        _docs(), EXPECTED,
    )
    assert result["checks"][0]["source_expected"] is False
    assert result["checks"][0]["verbatim_in_chunk"] is True  # quote is real, source is wrong


def test_retrieval_separates_relevant_and_competing_docs():
    result = score_retrieval(_docs(), EXPECTED)
    assert result["hit"] is True
    assert result["relevant_indices"] == [1]
    assert result["irrelevant_indices"] == [2]
    assert result["retrieved"][1]["program"] == "bachelor_of_science_in_computer_engineering"


def test_abstention_questions_have_no_retrieval_hit_expectation():
    result = score_retrieval(_docs(), [])
    assert result["hit"] is None


def test_competing_hours_excludes_expected_program():
    found = competing_hours(_docs(), EXPECTED)
    assert found == {"126": ["bachelor_of_science_in_computer_engineering"]}


def test_generation_flags_competing_number_and_missing_expected_number():
    q = {
        "id": "RC-01",
        "expected_answer": "124 semester credit hours.",
        "expect_abstention": False,
        "expected_sources": EXPECTED,
    }
    gen = score_generation(
        'The BS requires 126 semester credit hours [2, "Degree Requirements (126 semester credit hours)"].',
        q, _docs(),
    )
    assert gen["competing_hours_used"] == ["126"]
    assert gen["expected_number_present"] is False


def test_generation_accepts_correct_number():
    q = {
        "id": "RC-01",
        "expected_answer": "124 semester credit hours.",
        "expect_abstention": False,
        "expected_sources": EXPECTED,
    }
    gen = score_generation(
        'The BS requires 124 semester credit hours [1, "Degree Requirements (124 semester credit hours)"].',
        q, _docs(),
    )
    assert gen["expected_number_present"] is True
    assert gen["competing_hours_used"] == []


def test_abstention_success_and_failure():
    q = {"id": "RC-14", "expected_answer": "Abstain.", "expect_abstention": True,
         "expected_sources": []}
    ok = score_generation("I don't know; the sources do not mention tuition.", q, _docs())
    bad = score_generation("Tuition is 5000 dollars [1, \"anything\"].", q, _docs())
    assert ok["abstention_ok"] is True
    assert bad["abstention_ok"] is False


def test_failure_classification_keeps_dimensions_separate():
    q = {
        "id": "RC-01",
        "expected_answer": "124 semester credit hours.",
        "expect_abstention": False,
        "expected_sources": EXPECTED,
    }
    docs = _docs()
    retrieval = score_retrieval(docs, EXPECTED)  # hit=True, so no retrieval failure
    _, citation = validate_citations(
        '126 hours [2, "Degree Requirements (126 semester credit hours)"].', docs, EXPECTED
    )
    gen = score_generation(
        '126 hours [2, "Degree Requirements (126 semester credit hours)"].', q, docs
    )
    failures = classify_failures(q, retrieval, gen, citation)
    assert Failure.RETRIEVAL_MISS.value not in failures
    assert Failure.WRONG_ENTITY.value in failures
    assert Failure.CITATION_INVALID.value in failures


def test_retrieval_miss_is_labeled_as_such():
    q = {
        "id": "miss",
        "expected_answer": "42 hours.",
        "expect_abstention": False,
        "expected_sources": EXPECTED,
    }
    docs = [_docs()[1]]  # only the competing program was retrieved
    retrieval = score_retrieval(docs, EXPECTED)
    gen = score_generation("I don't know.", q, docs)
    _, citation = validate_citations("I don't know.", docs, EXPECTED)
    failures = classify_failures(q, retrieval, gen, citation)
    assert Failure.RETRIEVAL_MISS.value in failures
