#!/usr/bin/env python3
"""Rescore the immutable baseline with evaluator v2 — WITHOUT regenerating answers.

GPT authorization (Checkpoint 2B follow-up): "produce corrected scoring against
the existing raw outputs. Clearly label the revised results as rescored baseline
results; do not regenerate answers to fix evaluator bugs."

This script:
  * reads results/real_eval.json (never writes it);
  * re-runs the same deterministic Chroma retrieval once per question to recover
    the full chunk text (the baseline stored only a 200-char preview), and
    VERIFIES the re-retrieved documents match the baseline's program/chunk
    identity before using them;
  * recomputes generation signals and failure classification with the corrected
    evaluator; keeps the original answers and citation checks untouched;
  * writes results/real_eval_rescored.json / .md, clearly labelled.

Usage (from the repo root):

    backend/.venv/bin/python backend/evaluation/rescore_baseline.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVAL_DIR.parent
for _p in (str(BACKEND_DIR), str(EVAL_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from eval_logic import (  # noqa: E402
    DocView,
    classify_failures,
    score_generation,
    score_retrieval,
)

BASELINE = EVAL_DIR / "results" / "real_eval.json"
OUT_JSON = EVAL_DIR / "results" / "real_eval_rescored.json"
OUT_MD = EVAL_DIR / "results" / "real_eval_rescored.md"
VERIFY_LOG = EVAL_DIR / "results" / "rescore_verification.txt"
PROMPTS = ("few_shot", "direct")


def main() -> int:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    questions = {
        q["id"]: q
        for q in json.loads(
            (EVAL_DIR / "prompt_validation_questions.json").read_text(encoding="utf-8")
        )["questions"]
    }

    from app.services.retriever_service import get_retriever_service

    retriever = get_retriever_service().get_retriever()

    verification_lines = [
        "RESCORING RETRIEVAL VERIFICATION",
        "Baseline: evaluation/results/real_eval.json",
        "Check: (index, program, chunk_index) identity per question, plus SHA-256 of each full retrieved chunk.",
        "",
    ]
    rescored_runs = []
    for run in baseline["runs"]:
        qid = run["id"]
        q = questions[qid]
        lc_docs = retriever.invoke(q["question"])
        docs = [DocView(i, d.page_content, dict(d.metadata))
                for i, d in enumerate(lc_docs, start=1)]

        # Guard: never rescore against a different retrieval context.
        baseline_ids = [
            (d["index"], d["program"], d["chunk_index"])
            for d in run["retrieval"]["retrieved"]
        ]
        fresh_ids = [
            (d.index, d.program, d.metadata.get("chunk_index")) for d in docs
        ]
        if baseline_ids != fresh_ids:
            raise SystemExit(
                f"{qid}: re-retrieved documents differ from baseline; "
                f"baseline={baseline_ids} fresh={fresh_ids}"
            )

        retrieval_v2 = score_retrieval(
            docs, q.get("expected_sources", []), q.get("supporting_passage")
        )
        chunk_hashes = {
            str(d.index): hashlib.sha256(d.page_content.encode("utf-8")).hexdigest()
            for d in docs
        }
        verification_lines.append(f"{qid}: MATCH baseline_ids={baseline_ids}")
        for d in docs:
            verification_lines.append(
                f"    [{d.index}] chunk_sha256={chunk_hashes[str(d.index)]} "
                f"program={d.program} chunks_from_baseline_preview="
                f"{' '.join(x['body_preview'][:60] for x in run['retrieval']['retrieved'] if x['index'] == d.index)!r}"
            )

        retrieval_v1 = dict(run["retrieval"])
        retrieval_v2 = {
            **retrieval_v1,
            "passage_hit": retrieval_v2["passage_hit"],
            "page_content_available": True,
            # Ties the full-text chunk evidence used for rescoring back to this
            # exact retrieval; the baseline stored only a 200-char preview.
            "chunk_sha256": chunk_hashes,
        }

        results_v2 = {}
        for name in PROMPTS:
            res_v1 = run["results"][name]
            answer = res_v1["answer"]  # UNCHANGED
            citation = res_v1["citation"]  # validated at run time; unchanged
            gen_v2 = score_generation(answer, q, docs)
            failures_v2 = classify_failures(q, retrieval_v2, gen_v2, citation)
            results_v2[name] = {
                "answer": answer,
                "generation": gen_v2,
                "generation_v1": res_v1["generation"],
                "citation": citation,
                "failures": failures_v2,
                "failures_v1": res_v1["failures"],
                "latency_ms": res_v1["latency_ms"],
                "eval_count": res_v1.get("eval_count", 0),
            }

        rescored_runs.append({
            "id": qid,
            "category": run["category"],
            "question": run["question"],
            "expected_answer": run["expected_answer"],
            "expect_abstention": run["expect_abstention"],
            "expected_sources": run["expected_sources"],
            "supporting_passage": run.get("supporting_passage"),
            "retrieval": retrieval_v2,
            "results": results_v2,
            "retrieval_context_verified": True,
        })
        ph = retrieval_v2["passage_hit"]
        pstate = "n/a" if ph is None else ("present" if ph["passage_present"] else "ABSENT")
        print(f"[{qid}] program_hit={run['retrieval']['hit']} passage={pstate} "
              + ", ".join(
                  f"{n}:{','.join(results_v2[n]['failures'])}" for n in PROMPTS
              ), file=sys.stderr)

    summary = {"per_prompt": {}}
    for name in PROMPTS:
        v1_clean = sum(1 for r in rescored_runs
                       if r["results"][name]["failures_v1"] == ["none"])
        v2_clean = sum(1 for r in rescored_runs
                       if r["results"][name]["failures"] == ["none"])
        counts_v2: dict[str, int] = {}
        for r in rescored_runs:
            for f in r["results"][name]["failures"]:
                counts_v2[f] = counts_v2.get(f, 0) + 1
        summary["per_prompt"][name] = {
            "v1_clean": v1_clean,
            "v2_clean": v2_clean,
            "v2_failure_counts": counts_v2,
            "mean_latency_ms": baseline["summary"]["per_prompt"][name]["mean_latency_ms"],
        }
    summary["passage_level_hits"] = {
        "answerable_questions": sum(1 for r in rescored_runs
                                    if r["retrieval"]["passage_hit"] is not None),
        "passage_present": sum(1 for r in rescored_runs
                               if (r["retrieval"]["passage_hit"] or {}).get("passage_present")),
    }

    report = {
        "meta": {
            **baseline["meta"],
            "rescoring": {
                "label": "RESCORED BASELINE — evaluator v2, answers UNCHANGED",
                "created": datetime.now(timezone.utc).isoformat(),
                "baseline_file": "evaluation/results/real_eval.json",
                "baseline_answers_modified": False,
                "answers_regenerated": False,
                "citation_checks_recomputed": False,
                "retrieval_context_verified_against_baseline": True,
                "verification_log": "evaluation/results/rescore_verification.txt",
                "chunk_content_sha256_recorded": True,
                "changes": [
                    "competing-hour attribution now inspects only the CITED document",
                    "contextual numbers in a refusal no longer count as fabricated figures",
                    "failure labels deduplicated",
                    "number-to-entity attachment check added",
                    "passage-level retrieval hit reported alongside program-level hit",
                ],
            },
        },
        "runs": rescored_runs,
        "summary": summary,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_MD.write_text(_render(report), encoding="utf-8")
    verification_lines += [
        "",
        f"Verified {len(rescored_runs)} questions; all re-retrieved document identities matched the baseline.",
        "Answers and citation checks were copied unchanged from the baseline.",
    ]
    VERIFY_LOG.write_text("\n".join(verification_lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT_JSON}\nwrote {OUT_MD}\nwrote {VERIFY_LOG}", file=sys.stderr)
    return 0


def _render(report: dict) -> str:
    s = report["summary"]
    ph = s["passage_level_hits"]
    lines = [
        "# CHECKPOINT 2C — RESCORED BASELINE (evaluator v2)",
        "",
        "**Answers are unchanged.** This is a re-scoring of the original 30-generation "
        "baseline with the corrected evaluator, not a new model run. No prompt was modified.",
        "",
        "## Aggregate: evaluator v1 vs v2",
        "",
        "| Prompt | v1 clean | v2 clean | v2 failure counts | Mean latency (ms) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, p in s["per_prompt"].items():
        fails = ", ".join(f"{k}={v}" for k, v in p["v2_failure_counts"].items()) or "none"
        lines.append(f"| `{name}` | {p['v1_clean']}/15 | {p['v2_clean']}/15 | {fails} | {p['mean_latency_ms']} |")
    lines += [
        "",
        f"Passage-level retrieval: {ph['passage_present']}/{ph['answerable_questions']} "
        "answerable questions retrieved the answer-bearing chunk "
        "(program-level hit was 12/13).",
        "",
        "## Per-question rescoring",
        "",
    ]
    for r in report["runs"]:
        p = r["retrieval"]["passage_hit"]
        pstate = "n/a" if p is None else ("present" if p["passage_present"] else "ABSENT")
        lines += [
            f"### {r['id']} — program_hit={r['retrieval']['hit']}, passage={pstate}",
            "",
        ]
        for name in PROMPTS:
            res = r["results"][name]
            v1, v2 = res["failures_v1"], res["failures"]
            if v1 != v2:
                lines.append(f"- `{name}`: v1={v1} -> **v2={v2}**")
            else:
                lines.append(f"- `{name}`: v2={v2} (unchanged)")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
