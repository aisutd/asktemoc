"""
Real retrieval from Neon (read-only) + generation on gpt-4o-mini.

    python -m evaluation.run_eval --name week3 --env-file .env
    python -m evaluation.run_eval --name week5_k3 --variants few_shot --k 3

Retrieval is snapshotted once per question at k=8 and reused, so every variant
and k sees the same ranking. --refresh queries Neon again.
"""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from app.services.prompt_service import format_numbered_retrieval_context
from evaluation import retrieval
from evaluation.llm import EMBED_MODEL, LLM, MODEL, spent
from evaluation.prompts import VARIANTS
from evaluation.scoring import score

HERE = Path(__file__).parent
RESULTS = HERE / "results"
SNAPSHOT = RESULTS / "retrieval_snapshot.json"
MAX_K = 8


def load_questions() -> list[dict]:
    base = json.loads((HERE / "eval_set.json").read_text())["questions"]
    extra = json.loads((HERE / "expected.json").read_text())
    questions = [{"id": q["id"], "question": q["question"], "relevant": q["relevant"],
                  "facts": extra["facts"].get(q["id"]), "out_of_corpus": False} for q in base]
    questions += [{**q, "relevant": [], "facts": None, "out_of_corpus": True}
                  for q in extra["out_of_corpus"]]
    return questions


def snapshot(questions, llm, env_file, refresh=False) -> dict:
    if SNAPSHOT.exists() and not refresh:
        return json.loads(SNAPSHOT.read_text())
    vectors = llm.embed([q["question"] for q in questions], label="retrieval")
    with retrieval.connect(env_file) as conn:
        snap = {"taken": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "corpus": retrieval.corpus_stats(conn), "embed_model": EMBED_MODEL,
                "hits": {q["id"]: retrieval.search(conn, v, MAX_K, EMBED_MODEL)
                         for q, v in zip(questions, vectors)}}
    RESULTS.mkdir(exist_ok=True)
    SNAPSHOT.write_text(json.dumps(snap, indent=1))
    return snap


def rescore(name: str) -> None:
    path = RESULTS / f"{name}.json"
    data = json.loads(path.read_text())
    hits = json.loads(SNAPSHOT.read_text())["hits"]
    questions = {q["id"]: q for q in load_questions()}
    for row in data["rows"]:
        q = questions[row["id"]]
        row.update(score(row["variant"], row["text"], hits[row["id"]][: data["meta"]["k"]],
                         relevant=q["relevant"], facts=q["facts"],
                         out_of_corpus=q["out_of_corpus"]))
    path.write_text(json.dumps(data, indent=1))
    report = summarize(data["meta"], data["rows"])
    (RESULTS / f"{name}.md").write_text(report)
    print(report)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--env-file", type=Path, default=Path(".env"))
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS), choices=list(VARIANTS))
    ap.add_argument("--k", type=int, default=5, choices=range(1, MAX_K + 1))
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--top-p", type=float, default=1.0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--rescore", action="store_true",
                    help="re-score the saved answers of --name; no API or database calls")
    args = ap.parse_args()
    if args.rescore:
        return rescore(args.name)

    out_path = RESULTS / f"{args.name}.json"
    if out_path.exists():
        raise SystemExit(f"{out_path.name} exists; choose another --name")
    llm = LLM(args.env_file)
    questions = load_questions()
    snap = snapshot(questions, llm, args.env_file, args.refresh)
    before = spent()

    def run(job):
        q, variant = job
        chunks = snap["hits"][q["id"]][: args.k]
        context = format_numbered_retrieval_context(
            [(c["text"], c["source"], c["title"]) for c in chunks])
        prompt = VARIANTS[variant].format(context=context, question=q["question"])
        r = llm.chat(prompt, label=f"{args.name}:{variant}", temperature=args.temperature,
                     top_p=args.top_p)
        return {"id": q["id"], "variant": variant, **r,
                **score(variant, r["text"], chunks, relevant=q["relevant"], facts=q["facts"],
                        out_of_corpus=q["out_of_corpus"])}

    jobs = [(q, v) for q in questions for v in args.variants]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, jobs))

    meta = {"name": args.name, "model": MODEL, "k": args.k, "temperature": args.temperature,
            "top_p": args.top_p, "seed": 42, "variants": args.variants,
            "prompt_sha256": {v: hashlib.sha256(VARIANTS[v].template.encode()).hexdigest()[:12]
                              for v in args.variants},
            "retrieval_taken": snap["taken"], "corpus": snap["corpus"],
            "tokens_in": sum(r["tokens_in"] for r in rows),
            "tokens_out": sum(r["tokens_out"] for r in rows),
            "usd": round(sum(r["usd"] for r in rows), 4)}
    out_path.write_text(json.dumps({"meta": meta, "rows": rows}, indent=1))
    report = summarize(meta, rows)
    (RESULTS / f"{args.name}.md").write_text(report)
    print(report)
    print(f"this run ${spent() - before:.4f}, total ${spent():.4f}")


def summarize(meta: dict, rows: list[dict]) -> str:
    lines = [f"# {meta['name']}", "",
             f"`{meta['model']}`, k={meta['k']}, temperature={meta['temperature']}, "
             f"top_p={meta['top_p']}, seed 42. Retrieval taken {meta['retrieval_taken']} "
             f"({meta['corpus']['documents']} documents, {meta['corpus']['chunks']} chunks). "
             f"Cost ${meta['usd']}.", "",
             "| Variant | Facts found | All facts | Wrong refusals | Declined unanswerable | "
             "Valid citations | Near / wrong source / unsupported | Uncited answers | Malformed | Mean ms | Mean output tokens |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for v in meta["variants"]:
        rs = [r for r in rows if r["variant"] == v]
        fact_rows = [r for r in rs if "facts" in r]
        ooc = [r for r in rs if r["id"].startswith("X")]
        markers = sum(r["markers"] for r in rs)
        count = lambda label: sum(label in r["failures"] for r in rs)
        lines.append(
            f"| `{v}` | {sum(r['facts_found'] for r in fact_rows)}/{sum(r['facts'] for r in fact_rows)} "
            f"| {sum(r['facts_found'] == r['facts'] for r in fact_rows)}/{len(fact_rows)} "
            f"| {count('over_abstention')} "
            f"| {sum(r['abstained'] for r in ooc)}/{len(ooc)} "
            f"| {sum(r['valid'] for r in rs)}/{markers} "
            f"| {sum(r['near'] for r in rs)} / {sum(r['wrong_source'] for r in rs)} / "
            f"{sum(r['unsupported'] for r in rs)} "
            f"| {count('no_citation')} | {sum(r['malformed'] for r in rs)} "
            f"| {sum(r['ms'] for r in rs) // len(rs)} | {sum(r['tokens_out'] for r in rs) // len(rs)} |")
    lines += ["", "## Failures by question", ""]
    for v in meta["variants"]:
        by_label: dict[str, list[str]] = {}
        for r in rows:
            if r["variant"] == v:
                for f in r["failures"]:
                    by_label.setdefault(f, []).append(r["id"])
        lines.append(f"**`{v}`**")
        lines += [f"- {k}: {', '.join(ids)}" for k, ids in sorted(by_label.items())] + [""]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
