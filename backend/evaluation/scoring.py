"""Pure scoring: no network, no database."""

import re

from app.services.prompt_drafts import COT_FINAL_ANSWER_MARKER
from app.services.prompt_service import extract_inline_citations

ABSTAIN_RE = re.compile(
    r"i (do not|don't|don’t) (know|have (any |specific )?(information|details))"
    r"|(sources?|context|information|documents?)[^.]{0,60}(do not|does not|don't|doesn't)"
    r" (provide|contain|include|mention|specify|answer|have|state|list)"
    r"|(is|are) not (mentioned|specified|provided|available|listed|included|stated)",
    re.IGNORECASE)
CITATION_RE = re.compile(r'\[\s*\d+\s*,\s*"(?:[^"\\]|\\.)*"\s*\]')
# Anything that looks like an attempt at a source marker.
ATTEMPT_RE = re.compile(r"\[\s*(?:Source\s*)?\d+[^\]]*\]", re.IGNORECASE)


def visible_answer(variant: str, text: str) -> tuple[str, bool]:
    """What a user would see, and whether the variant kept its output format."""
    if variant != "chain_of_thought":
        return text, True
    if COT_FINAL_ANSWER_MARKER not in text:
        return text, False
    return text.split(COT_FINAL_ANSWER_MARKER, 1)[1].strip(), True


def _norm(text: str) -> str:
    return " ".join(text.split())


def _loose(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def check_citations(answer: str, chunks: list[dict]) -> dict:
    """
    valid: the quote is verbatim in the chunk it cites (the app's contract).
    The rest split into near (same words in that chunk, punctuation or case
    differs), wrong_source (found in another retrieved chunk) and unsupported.
    """
    cites = extract_inline_citations(answer)
    counts = {"valid": 0, "near": 0, "wrong_source": 0, "unsupported": 0}
    for c in cites:
        n, quote = c["source_index"], c["quote"]
        cited = chunks[n - 1]["text"] if 1 <= n <= len(chunks) else ""
        if quote.strip() and _norm(quote) in _norm(cited):
            counts["valid"] += 1
        elif _loose(quote) and _loose(quote) in _loose(cited):
            counts["near"] += 1
        elif _loose(quote) and any(_loose(quote) in _loose(x["text"]) for x in chunks):
            counts["wrong_source"] += 1
        else:
            counts["unsupported"] += 1
    leftover = ATTEMPT_RE.findall(CITATION_RE.sub("", answer))
    return {"markers": len(cites), **counts, "malformed": len(leftover)}


def facts_found(facts: list[str], text: str) -> int:
    return sum(bool(re.search(f, text, re.IGNORECASE)) for f in facts)


def score(variant: str, text: str, chunks: list[dict], *, relevant: list[str],
          facts: list[str] | None, out_of_corpus: bool) -> dict:
    answer, format_ok = visible_answer(variant, text)
    # Quoted source text may itself say "is not listed"; judge refusal on the prose.
    prose = CITATION_RE.sub("", answer)
    cites = check_citations(answer, chunks)
    # A refusal leads the answer; a caveat after a confident claim is not one.
    abstained = bool(ABSTAIN_RE.search(prose.strip()[:200]))
    hit = None if out_of_corpus else any(c["title"] in relevant for c in chunks)
    out = {"retrieval_hit": hit, "abstained": abstained, **cites}
    failures = []
    if out_of_corpus:
        if not abstained:
            failures.append("answered_unanswerable")
    else:
        if not hit:
            failures.append("retrieval_miss")
        if facts:
            found = facts_found(facts, answer)
            context = "\n".join(c["text"] for c in chunks)
            out.update(facts=len(facts), facts_found=found,
                       facts_in_context=facts_found(facts, context))
            # Only blame the prompt for facts the model was actually shown.
            if found < out["facts_in_context"]:
                failures.append("missed_facts")
            if out["facts_in_context"] < len(facts):
                failures.append("context_incomplete")
            if abstained and found == 0 and out["facts_in_context"]:
                failures.append("over_abstention")
        if cites["markers"] == 0 and not abstained:
            failures.append("no_citation")
    if cites["valid"] < cites["markers"]:
        failures.append("citation_invalid")
    if cites["malformed"]:
        failures.append("citation_malformed")
    if not format_ok:
        failures.append("output_format")
    out["failures"] = failures
    return out
