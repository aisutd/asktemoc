from evaluation.scoring import score

CHUNKS = [{"text": "The program requires 124 semester credit hours.", "title": "cs"}]
CITE = '[1, "requires 124 semester credit hours"]'


def run(text, variant="direct", **kw):
    args = {"relevant": ["cs"], "facts": [r"\b124\b"], "out_of_corpus": False, **kw}
    return score(variant, text, CHUNKS, **args)


def test_clean_answer():
    assert run(f"It is 124 hours {CITE}.")["failures"] == []


def test_invented_quote_and_bad_index():
    r = run('It is 124 [1, "needs 124 hours"] [4, "requires 124 semester credit hours"].')
    assert r["valid"] == 0 and "citation_invalid" in r["failures"]


def test_malformed_marker():
    assert "citation_malformed" in run(f"124 {CITE} [Source 1].")["failures"]


def test_refusal_with_answer_available():
    assert {"missed_facts", "over_abstention"} <= set(run("I don't know.")["failures"])


def test_unanswerable():
    kw = {"relevant": [], "facts": None, "out_of_corpus": True}
    assert run("I don't know.", **kw)["failures"] == []
    assert "answered_unanswerable" in run(f"Yes {CITE}.", **kw)["failures"]


def test_missing_context_is_not_blamed_on_prompt():
    r = run(f"124 {CITE}", facts=[r"\b124\b", r"\b999\b"])
    assert r["failures"] == ["context_incomplete"]


def test_chain_of_thought_scores_only_final_answer():
    r = run("124 in scratchpad\nFINAL ANSWER:\nI don't know.", variant="chain_of_thought")
    assert r["facts_found"] == 0
    assert "output_format" in run(f"124 {CITE}", variant="chain_of_thought")["failures"]


def test_invalid_citation_kinds():
    chunks = CHUNKS + [{"text": "Advisors approve electives.", "title": "x"}]
    answer = ('124 [1, "Requires 124, semester credit hours"] [1, "Advisors approve electives"] '
              '[1, "needs 130 hours"]')
    r = score("direct", answer, chunks, relevant=["cs"], facts=None, out_of_corpus=False)
    assert (r["valid"], r["near"], r["wrong_source"], r["unsupported"]) == (0, 1, 1, 1)


def test_late_caveat_is_not_a_refusal():
    text = "Visit the card office on campus and ask. " * 6 + "I do not have specific details."
    assert not run(text)["abstained"]
    assert run("I do not have information on that.")["abstained"]
