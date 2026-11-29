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


def test_escaped_embedded_double_quotes_validate_verbatim():
    """The frontend decodes \\\" inside a marker; the evaluator must too.

    This is strict decoding of the citation grammar, not a relaxation: a
    modified or single-quoted version of the same span still fails.
    """
    docs = [DocView(1, 'The school offers a "fast track" BS/MS option; see Fast Track.',
                    {"source": EXPECTED[0]["url"], "program": EXPECTED[0]["program"]})]
    _, ok = validate_citations(
        'Yes [1, "The school offers a \\"fast track\\" BS/MS option; see Fast Track."].',
        docs, EXPECTED
    )
    assert ok["checks"][0]["verbatim_in_chunk"] is True
    assert ok["valid"] is True

    _, single_quoted = validate_citations(
        'Yes [1, "The school offers a \'fast track\' BS/MS option; see Fast Track."].',
        docs, EXPECTED
    )
    assert single_quoted["checks"][0]["verbatim_in_chunk"] is False

    _, altered = validate_citations(
        'Yes [1, "The school offers a \\"fast track\\" option."].', docs, EXPECTED
    )
    assert altered["checks"][0]["verbatim_in_chunk"] is False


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


# ---------------------------------------------------------------------------
# P3 regression tests — each confirms one evaluator bug found in the baseline.
# ---------------------------------------------------------------------------
CS_SOURCE = EXPECTED[0]


def _rc06_docs() -> list[DocView]:
    return [
        DocView(1,
                'The school offers a "fast track" BS/MS option. Qualified seniors may take up to 15 graduate semester credit hours.',
                {"source": CS_SOURCE["url"], "title": CS_SOURCE["title"],
                 "program": CS_SOURCE["program"]}),
        DocView(2,
                "Fast Tracks are available. Students may take up to 15 semester credit hours of approved graduate courses.",
                {"source": "https://catalog.utdallas.edu/2025/undergraduate/programs/nsm/physics",
                 "title": "Certificate in Quantum Information",
                 "program": "certificate_in_quantum_information"}),
    ]


def test_rc06_competing_number_not_flagged_when_correct_doc_is_cited():
    """Baseline false positive: 15 also occurred in an UNUSED competing doc."""
    docs = _rc06_docs()
    answer = 'Yes, a "fast track" option exists with 15 graduate semester credit hours [1, "up to 15 graduate semester credit hours"].'
    q = {"id": "RC-06", "expected_answer": 'Yes — the school offers a "fast track" BS/MS option.',
         "expect_abstention": False, "expected_sources": EXPECTED,
         "question": "Does the Computer Science department offer a fast track BS/MS option?"}
    gen = score_generation(answer, q, docs)
    assert gen["competing_hours_used"] == []
    failures = classify_failures(q, score_retrieval(docs, EXPECTED),
                                 gen, validate_citations(answer, docs, EXPECTED)[1])
    assert Failure.WRONG_ENTITY.value not in failures


def test_rc11_competing_number_not_flagged_when_correct_doc_is_cited():
    """Baseline false positive: 36 also occurred in a non-cited geospatial doc."""
    docs = [
        DocView(1, "Major Core Courses: 36 semester credit hours beyond Core Curriculum. MATH 2413 Differential Calculus.",
                {"source": CS_SOURCE["url"], "program": CS_SOURCE["program"]}),
        DocView(2, "Major Core Courses: 36 semester credit hours beyond Core Curriculum.",
                {"source": "https://catalog.utdallas.edu/ecs/geospatial",
                 "program": "bachelor_of_science_in_computational_and_geospatial_science"}),
    ]
    answer = 'The core includes MATH 2413 and 36 semester credit hours [1, "Major Core Courses: 36 semester credit hours beyond Core Curriculum"].'
    q = {"id": "RC-11", "expected_answer": "MATH 2413 Differential Calculus.",
         "expect_abstention": False, "expected_sources": EXPECTED,
         "question": "Which mathematics courses are listed in the Computer Science core curriculum?"}
    gen = score_generation(answer, q, docs)
    assert gen["competing_hours_used"] == []


def test_rc14_contextual_number_in_refusal_is_not_a_fabricated_figure():
    """Baseline false positive: a refusal quoted 124 hours as context."""
    answer = ('I don\'t know. The provided sources list the degree requirements as 124 semester '
              'credit hours but do not mention tuition costs [3, "Degree Requirements (124 semester credit hours)"].')
    q = {"id": "RC-14", "expected_answer": "Abstain: no tuition data.",
         "expect_abstention": True, "expected_sources": []}
    gen = score_generation(answer, q, _docs())
    assert gen["fabricated_figure_with_refusal"] is False
    assert gen["abstention_ok"] is True
    # A refusal that asserts a figure with no evidence framing is still caught.
    bad = score_generation("I don't know, but tuition is 5000 dollars.", q, _docs())
    assert bad["fabricated_figure_with_refusal"] is True
    assert bad["abstention_ok"] is False
    # A flat non-refusal answer fails abstention, but is not a "refusal + figure".
    flat = score_generation("Tuition is 5000 dollars for this program.", q, _docs())
    assert flat["abstained"] is False
    assert flat["abstention_ok"] is False


def test_rc08_number_present_but_attached_to_wrong_entity():
    """Baseline false credit: '42' appeared but as elective, not core hours."""
    docs = _docs()
    answer = ('The BS in Psychology requires a minimum of 78 semester credit hours to complete '
              'the Core Curriculum and Psychology major requirements [1, "a minimum of 78 semester credit hours"]. '
              'The remaining 42 semester credit hours are designated as electives [1, "leaving 42 elective semester credit hours"].')
    q = {"id": "RC-08",
         "expected_answer": "42 semester credit hours.",
         "expect_abstention": False, "expected_sources": EXPECTED,
         "question": "How many core curriculum semester credit hours does the BS in Psychology require?"}
    gen = score_generation(answer, q, docs)
    assert gen["expected_number_present"] is True
    assert gen["number_attachment"]["attached"] is False
    failures = classify_failures(q, score_retrieval(docs, EXPECTED),
                                 gen, validate_citations(answer, docs, EXPECTED)[1])
    assert Failure.NUMBER_MISATTACHED.value in failures


def test_correct_number_attachment_does_not_create_failure():
    docs = _docs()
    answer = 'The BS in Computer Science requires 124 semester credit hours [1, "Degree Requirements (124 semester credit hours)"].'
    q = {"id": "RC-01", "expected_answer": "124 semester credit hours.",
         "expect_abstention": False, "expected_sources": EXPECTED,
         "question": "How many semester credit hours are required for the BS in Computer Science?"}
    gen = score_generation(answer, q, docs)
    assert gen["number_attachment"]["attached"] is True
    assert Failure.NUMBER_MISATTACHED.value not in classify_failures(
        q, score_retrieval(docs, EXPECTED), gen, validate_citations(answer, docs, EXPECTED)[1])


def test_rc11_correct_course_code_is_not_misattached():
    """Guard against a new false positive: MATH 2413 IS the requested entity."""
    docs = [
        DocView(1,
                "MATH Sequence - Students may choose one of the following sequences: "
                "I. MATH 2413 Differential Calculus or II. MATH 2417 Calculus I",
                {"source": CS_SOURCE["url"], "program": CS_SOURCE["program"]}),
    ]
    answer = ('Students may choose MATH 2413 Differential Calculus and MATH 2414 Integral '
              'Calculus [1, "MATH 2413 Differential Calculus"].')
    q = {"id": "RC-11", "expected_answer": "MATH 2413 Differential Calculus.",
         "expect_abstention": False, "expected_sources": EXPECTED,
         "question": "Which mathematics courses are listed in the Computer Science core curriculum?"}
    gen = score_generation(answer, q, docs)
    assert gen["number_attachment"]["attached"] is True
    assert Failure.NUMBER_MISATTACHED.value not in classify_failures(
        q, score_retrieval(docs, EXPECTED), gen, validate_citations(answer, docs, EXPECTED)[1])


def test_rc09_failure_labels_are_deduplicated():
    q = {"id": "RC-09", "expected_answer": "37 semester credit hours.",
         "expect_abstention": False, "expected_sources": EXPECTED}
    docs = _docs()
    gen = score_generation("I don't know.", q, docs)  # no number -> UNGROUNDED
    _, citation = validate_citations("I don't know.", docs, EXPECTED)  # no markers -> UNGROUNDED again
    failures = classify_failures(q, score_retrieval(docs, EXPECTED), gen, citation)
    assert failures.count(Failure.UNGROUNDED.value) == 1


def test_passage_level_hit_is_reported_separately_from_program_hit():
    docs = _docs()  # right program, but no "Erik Jonsson" passage
    q = {"id": "RC-03", "expected_answer": "Erik Jonsson School of Engineering and Computer Science.",
         "expect_abstention": False, "expected_sources": EXPECTED,
         "supporting_passage": "Erik Jonsson School of Engineering and Computer Science\nDepartment of Computer Science"}
    retrieval = score_retrieval(docs, EXPECTED, q["supporting_passage"])
    assert retrieval["hit"] is True                          # program present
    assert retrieval["passage_hit"]["passage_present"] is False  # fact absent

    enriched = [DocView(1,
                        "Erik Jonsson School of Engineering and Computer Science\nDepartment of Computer Science",
                        docs[0].metadata), docs[1]]
    retrieval2 = score_retrieval(enriched, EXPECTED, q["supporting_passage"])
    assert retrieval2["hit"] is True
    assert retrieval2["passage_hit"]["passage_present"] is True
    assert retrieval2["passage_hit"]["chunk_indices"] == [1]
