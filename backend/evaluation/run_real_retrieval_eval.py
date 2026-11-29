#!/usr/bin/env python3
"""
Role C, Week 3 — real-retrieval prompt evaluation runner.

Two explicit modes; there is no implicit fallback between them:

  --mode unit   Deterministic fixture checks. No Chroma, no model, no network.
                Verifies the dataset schema, context formatting and the scoring
                rules against hand-built retrieved-document fixtures.

  --mode real   Live evaluation. Uses the application's real retrieve()
                implementation (Chroma + configured embeddings) and generates
                answers through the Ollama-compatible llm_proxy endpoint. If
                retrieval or the model is unavailable, the run FAILS — it never
                substitutes mock documents.

The selected prompts are the ones carried forward from Week 2: `few_shot`
(primary) and `direct` (control). Templates are imported from
app.services.prompt_drafts.py; they are not redefined here.

Usage (from repo root):

    backend/.venv/bin/python backend/evaluation/run_real_retrieval_eval.py --mode unit
    backend/.venv/bin/python backend/evaluation/run_real_retrieval_eval.py --mode real

Real-mode artifacts are written to backend/evaluation/results/ by default.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
import time
import types
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVAL_DIR.parent
for _p in (str(BACKEND_DIR), str(EVAL_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from eval_logic import (  # noqa: E402
    DocView,
    Failure,
    classify_failures,
    norm,
    parse_citations,
    score_generation,
    score_retrieval,
    validate_citations,
)

QUESTIONS_FILE = EVAL_DIR / "prompt_validation_questions.json"
RESULTS_DIR = EVAL_DIR / "results"

# Week 2 decision: few_shot primary, direct cheap baseline/control.
SELECTED_PROMPTS = ("few_shot", "direct")
COT_FINAL_ANSWER_MARKER = "FINAL ANSWER:"  # only relevant if CoT is re-added


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def _stub_langchain_if_missing() -> None:
    """Allow --mode unit to import prompt_drafts without the full venv."""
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


def load_questions() -> dict:
    data = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    if len(data.get("questions", [])) != 15:
        raise SystemExit("eval dataset must contain exactly 15 questions")
    return data


def prompt_versions() -> dict[str, str]:
    """Content hash per prompt so a result names the exact template version."""
    _stub_langchain_if_missing()
    from app.services.prompt_drafts import DRAFT_PROMPTS

    versions = {}
    for name in SELECTED_PROMPTS:
        template = DRAFT_PROMPTS[name].template
        versions[name] = hashlib.sha256(template.encode("utf-8")).hexdigest()[:12]
    return versions


def call_ollama(
    prompt: str,
    *,
    endpoint: str,
    model: str,
    temperature: float,
    seed: int,
    num_predict: int = 512,
    timeout: float = 240.0,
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
        raise SystemExit(f"model endpoint unreachable ({endpoint}): {exc}") from exc
    return payload.get("response", ""), payload


def advertised_models(endpoint: str) -> list[str]:
    try:
        with urllib.request.urlopen(endpoint.rstrip("/") + "/api/tags", timeout=10) as resp:
            data = json.load(resp)
        return [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        return []


def clean_answer(text: str, prompt_name: str) -> str:
    """CoT scratchpad stripping, kept for compatibility if CoT is re-added."""
    if prompt_name == "chain_of_thought" and COT_FINAL_ANSWER_MARKER in text:
        return text.split(COT_FINAL_ANSWER_MARKER, 1)[1].strip()
    return text.strip()


# ---------------------------------------------------------------------------
# --mode unit — deterministic fixture checks
# ---------------------------------------------------------------------------
def _fixture_docs() -> list[DocView]:
    return [
        DocView(
            1,
            "Degree Requirements (124 semester credit hours) for the BS in Computer Science.",
            {
                "source": "https://catalog.utdallas.edu/2025/undergraduate/programs/ecs/computer-science",
                "title": "Bachelor of Science in Computer Science",
                "program": "bachelor_of_science_in_computer_science",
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


def run_unit() -> int:
    checks: list[tuple[str, bool]] = []

    def check(name: str, condition: bool) -> None:
        checks.append((name, bool(condition)))

    data = load_questions()
    check("dataset has 15 questions", len(data["questions"]) == 15)
    check("dataset version present", bool(data.get("dataset_version")))
    check(
        "RC-05 has certificate source",
        any(
            s["program"] == "certificate_in_data_science"
            for q in data["questions"] if q["id"] == "RC-05"
            for s in q["expected_sources"]
        ),
    )
    check(
        "RC-13 keeps bachelor's source too",
        any(
            s["program"] == "bachelor_of_science_in_data_science"
            for q in data["questions"] if q["id"] == "RC-13"
            for s in q["expected_sources"]
        ),
    )

    docs = _fixture_docs()
    expected = [{"program": "bachelor_of_science_in_computer_science",
                 "url": docs[0].url, "title": docs[0].title, "file": "requirements.txt"}]

    _, good = validate_citations(
        'Requires 124 hours [1, "Degree Requirements (124 semester credit hours)"].',
        docs, expected,
    )
    check("verbatim citation in correct chunk passes", good["valid"])

    _, wrong_chunk = validate_citations(
        'Requires 124 hours [2, "Degree Requirements (124 semester credit hours)"].',
        docs, expected,
    )
    check("quote not present in cited chunk fails", not wrong_chunk["checks"][0]["verbatim_in_chunk"])

    _, out_of_range = validate_citations('Bad [9, "anything"].', docs, expected)
    check("out-of-range index fails", not out_of_range["valid"])

    _, wrong_source = validate_citations(
        'Requires 126 hours [2, "Degree Requirements (126 semester credit hours)"].',
        docs, expected,
    )
    check("competing-program source is not expected", wrong_source["checks"][0]["source_expected"] is False)

    retrieval = score_retrieval(docs, expected)
    check("retrieval hit recorded", retrieval["hit"] is True)
    check("competing doc marked irrelevant", retrieval["irrelevant_indices"] == [2])

    question = {
        "id": "RC-01-fixture",
        "expected_answer": "124 semester credit hours.",
        "expect_abstention": False,
        "expected_sources": expected,
    }
    gen = score_generation(
        'The BS requires 126 semester credit hours [2, "Degree Requirements (126 semester credit hours)"].',
        question, docs,
    )
    check("competing 126 detected", gen["competing_hours_used"] == ["126"])
    check("missing 124 detected", gen["expected_number_present"] is False)

    abst_q = {"id": "abst", "expected_answer": "Abstain.",
              "expect_abstention": True, "expected_sources": []}
    ok_abst = score_generation("I don't know; the sources do not mention tuition.", abst_q, docs)
    bad_abst = score_generation("Tuition is 5000 dollars [1, \"Degree Requirements (124 semester credit hours)\"].", abst_q, docs)
    check("abstention recognized", ok_abst["abstention_ok"] is True)
    check("non-abstention answer fails abstention", bad_abst["abstention_ok"] is False)

    failures = classify_failures(question, retrieval, gen, wrong_source)
    check("retrieval miss not fabricated when doc present", Failure.RETRIEVAL_MISS.value not in failures)
    check("wrong entity classified", Failure.WRONG_ENTITY.value in failures)

    _stub_langchain_if_missing()
    from app.services.prompt_drafts import DRAFT_PROMPTS, format_numbered_context

    context = format_numbered_context(docs)
    check("numbered context has both sources", "### Source 1" in context and "### Source 2" in context)
    check("metadata preserved in context", "URL: " + docs[0].url in context and "Title: " + docs[0].title in context)
    check("all selected prompts importable", all(p in DRAFT_PROMPTS for p in SELECTED_PROMPTS))

    passed = sum(1 for _, ok in checks if ok)
    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    print(f"\nunit mode: {passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


# ---------------------------------------------------------------------------
# --mode real — live retrieval + generation
# ---------------------------------------------------------------------------
def run_real(args: argparse.Namespace) -> int:
    # Fail fast if either live dependency is missing; never fall back to mocks.
    try:
        from app.core.config import get_settings
        from app.services.prompt_drafts import DRAFT_PROMPTS, format_numbered_context
        from app.services.retriever_service import embedding_signature, get_retriever_service
    except Exception as exc:  # pragma: no cover - environment failure
        raise SystemExit(f"real mode requires the full backend environment: {exc}") from exc

    settings = get_settings()
    if args.model and args.model != settings.ollama_model:
        print(
            f"warning: --model {args.model!r} differs from configured "
            f"OLLAMA_MODEL {settings.ollama_model!r}",
            file=sys.stderr,
        )
    model = args.model or settings.ollama_model

    retriever = get_retriever_service().get_retriever()
    data = load_questions()
    versions = prompt_versions()
    models = advertised_models(args.endpoint)
    if model not in models:
        raise SystemExit(
            f"model {model!r} is not registered at {args.endpoint} (found {models}); "
            "refusing to run against an unverified model"
        )

    meta = {
        "created": datetime.now(timezone.utc).isoformat(),
        "mode": "real",
        "dataset_version": data["dataset_version"],
        "dataset_label": data["label"],
        "model": {
            "registered_name": model,
            "endpoint": args.endpoint,
            "advertised_models": models,
            "temperature": args.temperature,
            "seed": args.seed,
            "num_predict": args.num_predict,
        },
        "prompts": {
            name: {"source": "app.services.prompt_drafts", "template_sha256_12": versions[name]}
            for name in SELECTED_PROMPTS
        },
        "retrieval": {
            "collection": settings.chroma_collection_name,
            "embedding": embedding_signature(settings),
            "k": 4,  # langchain Chroma.as_retriever() default; actual count recorded per question
            "persist_directory": settings.chroma_persist_directory,
        },
    }

    runs: list[dict[str, Any]] = []
    for q in data["questions"]:
        try:
            lc_docs = retriever.invoke(q["question"])
        except Exception as exc:
            raise SystemExit(f"real retrieval failed for {q['id']}: {exc}") from exc
        if not lc_docs:
            raise SystemExit(f"real retrieval returned no documents for {q['id']}; refusing to substitute mocks")

        docs = [DocView(i, d.page_content, dict(d.metadata)) for i, d in enumerate(lc_docs, start=1)]
        context = format_numbered_context(lc_docs)
        retrieval = score_retrieval(
            docs, q.get("expected_sources", []), q.get("supporting_passage")
        )

        results: dict[str, Any] = {}
        for name in SELECTED_PROMPTS:
            prompt = DRAFT_PROMPTS[name].format(context=context, question=q["question"])
            started = time.perf_counter()
            text, payload = call_ollama(
                prompt,
                endpoint=args.endpoint,
                model=model,
                temperature=args.temperature,
                seed=args.seed,
                num_predict=args.num_predict,
            )
            elapsed = (time.perf_counter() - started) * 1000
            answer = clean_answer(text, name)
            _, citation = validate_citations(answer, docs, q.get("expected_sources", []))
            generation = score_generation(answer, q, docs)
            failures = classify_failures(q, retrieval, generation, citation)
            results[name] = {
                "answer": answer,
                "generation": generation,
                "citation": citation,
                "failures": failures,
                "latency_ms": round(elapsed),
                "eval_count": payload.get("eval_count", 0),
            }

        runs.append({
            "id": q["id"],
            "category": q["category"],
            "question": q["question"],
            "expected_answer": q.get("expected_answer"),
            "expect_abstention": bool(q.get("expect_abstention")),
            "expected_sources": q.get("expected_sources", []),
            "supporting_passage": q.get("supporting_passage"),
            "retrieval": retrieval,
            "results": results,
        })
        print(f"[{q['id']}] {len(docs)} docs, "
              f"hit={retrieval['hit']}, "
              + ", ".join(f"{n}:{','.join(r['failures'])}" for n, r in results.items()),
              file=sys.stderr)

    summary = _summarize(runs)
    report = {"meta": meta, "runs": runs, "summary": summary}

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path = args.out.with_suffix(".md")
    md_path.write_text(_render_markdown(report), encoding="utf-8")
    print(f"wrote {args.out}\nwrote {md_path}", file=sys.stderr)
    return 0


def _summarize(runs: list[dict]) -> dict:
    out: dict[str, Any] = {"per_prompt": {}}
    for name in SELECTED_PROMPTS:
        failures: dict[str, int] = {}
        latencies: list[int] = []
        clean = 0
        for run in runs:
            r = run["results"][name]
            latencies.append(r["latency_ms"])
            for f in r["failures"]:
                failures[f] = failures.get(f, 0) + 1
            if r["failures"] == [Failure.NONE.value]:
                clean += 1
        out["per_prompt"][name] = {
            "runs": len(runs),
            "clean_runs": clean,
            "mean_latency_ms": round(statistics.mean(latencies)) if latencies else None,
            "failure_counts": failures,
        }
    out["retrieval_hits"] = {
        "questions_with_expected_source": sum(
            1 for r in runs if r["retrieval"]["hit"] is not None
        ),
        "hits": sum(1 for r in runs if r["retrieval"]["hit"] is True),
    }
    return out


def _render_markdown(report: dict) -> str:
    m = report["meta"]
    lines = [
        "# Role C — Week 3: real-retrieval prompt evaluation",
        "",
        "Generated by `backend/evaluation/run_real_retrieval_eval.py --mode real`.",
        "Do not hand-edit; re-run the script instead.",
        "",
        "## Run metadata",
        "",
        f"- Dataset: `{m['dataset_version']}` ({m['dataset_label']})",
        f"- Model: `{m['model']['registered_name']}` via `{m['model']['endpoint']}`",
        f"- Generation: temperature={m['model']['temperature']}, seed={m['model']['seed']}",
        f"- Retrieval: collection `{m['retrieval']['collection']}`, embeddings "
        f"`{m['retrieval']['embedding']['embedding_provider']}/"
        f"{m['retrieval']['embedding']['embedding_model']}`, k={m['retrieval']['k']}",
        "- Prompts: " + ", ".join(
            f"`{n}` (sha256:{v['template_sha256_12']})" for n, v in m["prompts"].items()
        ),
        "",
        "## Summary",
        "",
        "| Prompt | Clean runs | Mean latency (ms) | Failures |",
        "| --- | --- | --- | --- |",
    ]
    for name, s in report["summary"]["per_prompt"].items():
        fails = ", ".join(f"{k}={v}" for k, v in s["failure_counts"].items()) or "none"
        lines.append(
            f"| `{name}` | {s['clean_runs']}/{s['runs']} | {s['mean_latency_ms']} | {fails} |"
        )
    rh = report["summary"]["retrieval_hits"]
    lines += [
        "",
        f"Retrieval hits: {rh['hits']}/{rh['questions_with_expected_source']} "
        "questions with an expected source (retrieval failures are recorded "
        "separately, not blamed on the prompt).",
        "",
        "## Per-question results",
        "",
    ]
    for run in report["runs"]:
        lines += [
            f"### {run['id']} — {run['question']}",
            "",
            f"- Expected: {run['expected_answer']}",
            f"- Retrieval: hit={run['retrieval']['hit']}, "
            f"relevant={run['retrieval']['relevant_indices']}, "
            f"retrieved programs="
            f"{[d['program'] for d in run['retrieval']['retrieved']]}",
        ]
        for name, r in run["results"].items():
            lines += [
                "",
                f"**`{name}`** — {r['latency_ms']} ms, failures={r['failures']}",
                "",
                "```text",
                r["answer"],
                "```",
                "",
                f"- citation: valid={r['citation']['valid']}, "
                f"markers={r['citation']['markers']}, "
                f"verbatim={r['citation']['verbatim']}, "
                f"valid_source={r['citation']['valid_source']}",
                f"- generation: expected_number_present="
                f"{r['generation']['expected_number_present']}, "
                f"abstention_ok={r['generation']['abstention_ok']}, "
                f"competing_hours_used={r['generation']['competing_hours_used']}",
            ]
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["unit", "real"], required=True)
    ap.add_argument("--endpoint", default="http://localhost:11434")
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--num-predict", type=int, default=512)
    ap.add_argument("--out", default=str(RESULTS_DIR / "real_eval.json"))
    args = ap.parse_args()
    args.out = Path(args.out)

    # The first 30-generation run is the immutable baseline evidence. A later
    # comparison run must use a distinct --out path so it cannot be overwritten.
    if args.mode == "real" and args.out.name in {"real_eval.json", "real_eval.md"}:
        raise SystemExit(
            f"refusing to write {args.out.name}: that is the protected baseline. "
            "Use --out evaluation/results/real_eval_v2.json for a new run."
        )

    if args.mode == "unit":
        return run_unit()
    return run_real(args)


if __name__ == "__main__":
    raise SystemExit(main())
