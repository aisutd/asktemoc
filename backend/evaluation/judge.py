"""
LLM faithfulness judge: is each claim in a saved answer supported by the chunks
that answer was generated from?

    python -m evaluation.judge --runs week3 week4_revised2 --name week5_faithfulness

The judge is gpt-4o-mini, the same model that wrote the answers, so treat the
scores as relative and hand-check them.
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.services.prompt_service import format_numbered_retrieval_context
from evaluation.llm import LLM, spent
from evaluation.scoring import CITATION_RE, visible_answer

RESULTS = Path(__file__).parent / "results"
PROMPT = """You check whether an answer is supported by its sources.

SOURCES:
{context}

QUESTION: {question}

ANSWER:
{answer}

List every factual claim in the ANSWER. For each, decide whether the SOURCES state it
(directly or by plain restatement). A claim that needs outside knowledge, or that
attaches a fact to a different program or entity than the sources do, is not supported.
Statements that the sources lack information are not claims.

Reply with JSON only: {{"claims": [{{"claim": "...", "supported": true}}]}}"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--env-file", type=Path, default=Path(".env"))
    args = ap.parse_args()
    out_path = RESULTS / f"{args.name}.json"
    if out_path.exists():
        raise SystemExit(f"{out_path.name} exists; choose another --name")
    llm = LLM(args.env_file)
    snap = json.loads((RESULTS / "retrieval_snapshot.json").read_text())["hits"]
    from evaluation.run_eval import load_questions
    questions = {q["id"]: q for q in load_questions()}

    jobs = []
    for run in args.runs:
        data = json.loads((RESULTS / f"{run}.json").read_text())
        jobs += [(run, data["meta"]["k"], row) for row in data["rows"]]

    def judge(job):
        run, k, row = job
        answer, _ = visible_answer(row["variant"], row["text"])
        answer = CITATION_RE.sub("", answer).strip()
        out = {"run": run, "k": k, "variant": row["variant"], "id": row["id"], "claims": []}
        if row["abstained"] and row.get("facts_found", 0) == 0:
            return out
        chunks = snap[row["id"]][:k]
        context = format_numbered_retrieval_context(
            [(c["text"], c["source"], c["title"]) for c in chunks])
        r = llm.chat(PROMPT.format(context=context, question=questions[row["id"]]["question"],
                                   answer=answer), label=f"{args.name}:{run}", json_mode=True)
        try:
            out["claims"] = json.loads(r["text"])["claims"]
        except (json.JSONDecodeError, KeyError):
            out["error"] = r["finish"]
        return out

    before = spent()
    with ThreadPoolExecutor(max_workers=4) as pool:
        verdicts = list(pool.map(judge, jobs))
    out_path.write_text(json.dumps(verdicts, indent=1))
    report = summarize(args.name, verdicts)
    (RESULTS / f"{args.name}.md").write_text(report)
    print(report)
    print(f"this run ${spent() - before:.4f}, total ${spent():.4f}")


def summarize(name: str, verdicts: list[dict]) -> str:
    lines = [f"# {name}", "", "| Run | Variant | k | Supported claims | Answers with an unsupported claim | "
             "Judge errors |", "| --- | --- | --- | --- | --- | --- |"]
    for key in dict.fromkeys((v["run"], v["variant"], v["k"]) for v in verdicts):
        vs = [v for v in verdicts if (v["run"], v["variant"], v["k"]) == key]
        claims = [c for v in vs for c in v["claims"]]
        good = sum(c.get("supported") is True for c in claims)
        judged = [v for v in vs if v["claims"]]
        bad = sum(any(c.get("supported") is not True for c in v["claims"]) for v in judged)
        lines.append(f"| {key[0]} | `{key[1]}` | {key[2]} | {good}/{len(claims)} "
                     f"({good / max(len(claims), 1):.1%}) | {bad}/{len(judged)} | "
                     f"{sum('error' in v for v in vs)} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
