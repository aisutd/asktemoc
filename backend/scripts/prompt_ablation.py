#!/usr/bin/env python3
"""
Role C — Week 2: prompt ablation against a hand-mocked retrieval output.

Feeds the same mock sources and question to the three Week 1 drafts
(`direct`, `few_shot`, `chain_of_thought`) and records what each one produces,
plus a few objective checks that feed the Task 2 scoring table.

Why this exists
---------------
Week 2 is a controlled experiment: change only the prompt template. The model,
the sources, the question, and the generation settings stay fixed. Two details
matter for that claim to hold:

* `temperature=0` (the wired chain sets none on the Ollama path, so it inherits
  LangChain's ~0.8 default and does not reproduce run to run);
* fixed `seed`, so repeats can be compared.

No dependencies
---------------
`prompt_drafts.py` imports `langchain_core.prompts.PromptTemplate`. LangChain is
not installed in this environment (and Week 2 should not require a full app
install just to run three prompts), so when the import is unavailable we install
a minimal stand-in exposing `from_template()` / `.template` / `.format()`.
That shim is *only* used here; production still uses the real class.

The model is served by the local `llm_proxy` stack as an Ollama-compatible API
(default http://localhost:11434, model llama3.1:8b). Nothing is downloaded.

Usage
-----
    python3 backend/scripts/prompt_ablation.py
    python3 backend/scripts/prompt_ablation.py --repeats 1 --out /tmp/report.md

Exit codes: 0 on success, 2 if the model endpoint is unreachable.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
import types
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _stub_langchain_if_missing() -> None:
    try:
        import langchain_core.prompts  # noqa: F401
        return
    except ModuleNotFoundError:
        pass

    pkg = types.ModuleType("langchain_core")
    prompts = types.ModuleType("langchain_core.prompts")

    class PromptTemplate:  # pragma: no cover - trivial shim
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


_stub_langchain_if_missing()

from app.services.prompt_drafts import (  # noqa: E402
    COT_FINAL_ANSWER_MARKER,
    DRAFT_PROMPTS,
    format_numbered_context,
)

# ---------------------------------------------------------------------------
# Week 2 experiment inputs (verbatim from .plans/Role C Task 2.md, Step 1)
# ---------------------------------------------------------------------------
MOCK_CHUNKS = [
    (
        "Students should consult their school's degree plan "
        "to confirm the courses required for graduation.",
        "mock://degree-planning-guide",
        "UT Dallas Degree Planning Guide",
    ),
    (
        "Graduation requirements may vary by degree program. "
        "Students should contact their academic advisor for "
        "program-specific guidance.",
        "mock://academic-advising",
        "UT Dallas Academic Advising",
    ),
]

MOCK_QUESTION = "How do I know which courses I need to graduate?"

# Task 2's citation contract: [n, "verbatim quote"] → frontend pill.
_CITATION_RE = re.compile(r'\[(\d+),\s*"((?:[^"\\]|\\.)*)"\]')
_BRACKET_RE = re.compile(r"\[[^\]\n]{1,200}\]")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
# Stand-in for a complete citation while counting sentences. Quoted text may
# contain sentence-ending punctuation, which would otherwise split one cited
# sentence into fragments and inflate the "uncited" count.
_CITE_SENTINEL = "@@CITE@@"


def _norm(text: str) -> str:
    """Whitespace-insensitive comparison key; case and punctuation preserved."""
    return " ".join(text.split())


def call_ollama(
    prompt: str,
    *,
    endpoint: str,
    model: str,
    temperature: float,
    seed: int,
    num_predict: int = 512,
    timeout: float = 180.0,
) -> tuple[str, dict]:
    body = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "seed": seed,
            "num_predict": num_predict,
        },
    }
    req = urllib.request.Request(
        endpoint.rstrip("/") + "/api/generate",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.load(resp)
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"error: cannot reach {endpoint}: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    return payload.get("response", ""), payload


def score_output(text: str, chunks: list[tuple[str, str, str]], draft: str) -> dict:
    """Objective signals for the human scorecard. No LLM-as-judge."""
    bodies = [_norm(c[0]) for c in chunks]
    markers = _CITATION_RE.findall(text)
    bracket_attempts = _BRACKET_RE.findall(text)

    verbatim = 0
    valid_source = 0
    for num, quote in markers:
        n = int(num)
        if 1 <= n <= len(bodies):
            valid_source += 1
            if _norm(quote) in bodies[n - 1]:
                verbatim += 1

    # Sentences in the user-facing answer that carry no citation at all.
    if draft == "chain_of_thought" and COT_FINAL_ANSWER_MARKER in text:
        answer = text.split(COT_FINAL_ANSWER_MARKER, 1)[1]
    else:
        answer = text
    masked = _CITATION_RE.sub(_CITE_SENTINEL, answer)
    sentences = [s for s in _SENTENCE_RE.split(masked.strip()) if len(s.strip()) > 30]
    uncited = sum(1 for s in sentences if _CITE_SENTINEL not in s)

    return {
        "markers": len(markers),
        "bracket_attempts": len(bracket_attempts),
        "format_ok": len(markers) == len(bracket_attempts) and len(markers) > 0,
        "verbatim": verbatim,
        "valid_source": valid_source,
        "uncited_sentences": uncited,
        "sentences": len(sentences),
        "has_final_marker": COT_FINAL_ANSWER_MARKER in text
        if draft == "chain_of_thought"
        else None,
        "leaks_scratchpad": (
            bool(text.split(COT_FINAL_ANSWER_MARKER)[0].strip())
            if draft == "chain_of_thought"
            else False
        ),
    }


def render_markdown(
    runs: dict[str, list[dict]],
    *,
    model: str,
    endpoint: str,
    temperature: float,
    seed: int,
    context: str,
) -> str:
    lines: list[str] = []
    add = lines.append

    add("# Role C — Week 2: prompt ablation results")
    add("")
    add("Generated by `backend/scripts/prompt_ablation.py`. Do not hand-edit the")
    add("run data below; re-run the script instead.")
    add("")
    add("## Settings")
    add("")
    add(f"- Model: `{model}` via `{endpoint}` (Ollama-compatible)")
    add(f"- Temperature: `{temperature}`, seed: `{seed}`")
    add("- Retrieval: hand-mocked (two sources), identical for all three prompts")
    add("")
    add("### Mock sources")
    add("")
    add("```text")
    add(context)
    add("```")
    add("")
    add(f"### Question\n\n```text\n{MOCK_QUESTION}\n```")
    add("")

    for draft, results in runs.items():
        add(f"## `{draft}`")
        add("")
        for i, r in enumerate(results, start=1):
            m = r["metrics"]
            add(f"### Run {i} — {r['elapsed_ms']} ms, {r['eval_count']} tokens")
            add("")
            add("```text")
            add(r["text"].strip())
            add("```")
            add("")
            add(
                f"- citations: {m['markers']} well-formed / "
                f"{m['bracket_attempts']} bracket groups "
                f"(format_ok={m['format_ok']})"
            )
            add(
                f"- verbatim quotes: {m['verbatim']}/{m['markers']}; "
                f"valid source numbers: {m['valid_source']}/{m['markers']}"
            )
            add(
                f"- uncited sentences: {m['uncited_sentences']}/{m['sentences']}"
            )
            if m["has_final_marker"] is not None:
                add(
                    f"- `{COT_FINAL_ANSWER_MARKER}` present: "
                    f"{m['has_final_marker']}; scratchpad leaked: "
                    f"{m['leaks_scratchpad']}"
                )
            add("")

    add("## Run summary")
    add("")
    add("| Draft | Runs | Latency (ms) | Citations (avg) | Verbatim (avg) | Uncited sent. | Identical repeats |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    for draft, results in runs.items():
        lat = [r["elapsed_ms"] for r in results]
        cites = statistics.mean(r["metrics"]["markers"] for r in results)
        verb = statistics.mean(r["metrics"]["verbatim"] for r in results)
        unc = statistics.mean(r["metrics"]["uncited_sentences"] for r in results)
        identical = len({r["text"].strip() for r in results}) == 1
        add(
            f"| `{draft}` | {len(results)} | "
            f"{statistics.mean(lat):.0f} | {cites:.1f} | {verb:.1f} | "
            f"{unc:.1f} | {identical} |"
        )
    add("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--endpoint", default="http://localhost:11434")
    ap.add_argument("--model", default="llama3.1:8b")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument(
        "--out", default=str(BACKEND_DIR / "prompt_ablation_results.md")
    )
    args = ap.parse_args()

    context = format_numbered_context(MOCK_CHUNKS)
    runs: dict[str, list[dict]] = {}

    for draft, template in DRAFT_PROMPTS.items():
        prompt = template.format(context=context, question=MOCK_QUESTION)
        runs[draft] = []
        print(f"[{draft}] prompt {len(prompt)} chars", file=sys.stderr)
        for i in range(args.repeats):
            started = time.perf_counter()
            text, payload = call_ollama(
                prompt,
                endpoint=args.endpoint,
                model=args.model,
                temperature=args.temperature,
                seed=args.seed,
            )
            elapsed = (time.perf_counter() - started) * 1000
            runs[draft].append(
                {
                    "text": text,
                    "elapsed_ms": round(elapsed),
                    "eval_count": payload.get("eval_count", 0),
                    "metrics": score_output(text, MOCK_CHUNKS, draft),
                }
            )
            print(
                f"  run {i + 1}: {elapsed:.0f} ms, {len(text)} chars",
                file=sys.stderr,
            )

    report = render_markdown(
        runs,
        model=args.model,
        endpoint=args.endpoint,
        temperature=args.temperature,
        seed=args.seed,
        context=context,
    )
    out = Path(args.out)
    out.write_text(report, encoding="utf-8")
    print(f"wrote {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
