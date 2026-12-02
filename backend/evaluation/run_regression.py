"""
Week 7: regression through the app's own RagChainService.astream_rag (retrieval,
prompt, model, streaming), with every database connection forced read-only. The
HTTP endpoint is not used, so no conversation rows are written.

    python -m evaluation.run_regression --name week7_regression --env-file .env
"""

import argparse
import asyncio
import json
import os
import time
from pathlib import Path

from dotenv import dotenv_values

RESULTS = Path(__file__).parent / "results"

TYPES = {
    "single fact": "Q2 Q10 Q33 Q39 Q46 Q52 Q53 Q55",
    "requirements of one program": "Q1 Q3 Q5 Q6 Q7 Q8 Q9 Q11 Q12 Q15 Q16 Q17 Q19 Q20 Q21 Q23 Q24 "
                                   "Q26 Q27 Q29 Q31 Q32 Q34 Q35 Q40 Q42 Q47",
    "comparison": "Q14 Q18 Q22 Q36 Q38 Q48 Q51",
    "broad or multi-program": "Q4 Q13 Q25 Q28 Q30 Q37 Q41 Q45 Q49 Q54",
    "sample degree plan": "Q43 Q44 Q50",
    "out of corpus": "X1 X2 X3 X4 X5 X6",
}

# Includes typos, since students make them.
TYPOS = {
    "T-Q2": ("Q2", "how many credit hrs do i need for the compsci bs"),
    "T-Q19": ("Q19", "wat are the requirments for the cyber defence certificate"),
    "T-Q23": ("Q23", "data sience certificate corses??"),
    "T-Q52": ("Q52", "how much extra do oklahoma residnts pay per credit hour"),
    "T-Q55": ("Q55", "burser office email and hours"),
}


def read_only_sessions(url: str):
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(url, pool_pre_ping=True)

    @event.listens_for(engine, "connect")
    def _read_only(connection, _record):
        # psycopg 3 and psycopg2 name this differently.
        if hasattr(connection, "set_session"):
            connection.set_session(readonly=True)
        else:
            connection.read_only = True

    return sessionmaker(bind=engine, autoflush=False)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--env-file", type=Path, default=Path(".env"))
    args = ap.parse_args()
    out_path = RESULTS / f"{args.name}.json"
    if out_path.exists():
        raise SystemExit(f"{out_path.name} exists; choose another --name")

    env = dotenv_values(args.env_file)
    # Import the app against a dummy database, then swap in read-only sessions.
    os.environ["DATABASE_URL"] = "sqlite://"
    os.environ["OPENAI_API_KEY"] = env["OPENAI_API_KEY"]
    os.environ["LLM_PROVIDER"] = "openai"
    os.environ["OPENAI_MODEL"] = "gpt-4o-mini"

    from app.services import rag_chain_service as chain
    from app.services import retriever_service as retriever
    from app.services.prompt_service import format_numbered_retrieval_context, rag_prompt_template
    from evaluation import retrieval
    from evaluation.llm import CAP_USD, LEDGER, MODEL, PRICES, spent
    from evaluation.run_eval import SNAPSHOT, load_questions
    from evaluation.scoring import score

    retriever.SessionLocal = read_only_sessions(env["DATABASE_URL"])
    import tiktoken
    encoding = tiktoken.encoding_for_model(MODEL)
    with retrieval.connect(args.env_file) as conn:
        corpus = retrieval.corpus_stats(conn)
    snapshot = json.loads(SNAPSHOT.read_text())

    questions = {q["id"]: q for q in load_questions()}
    cases = list(questions.values()) + [
        {**questions[base], "id": tid, "question": text} for tid, (base, text) in TYPOS.items()]
    service = chain.rag_chain_service
    rows = []
    for q in cases:
        if spent() >= CAP_USD:
            raise SystemExit("spend cap reached")
        hits, pieces, error, first = [], [], None, None
        original = retriever.retriever_service.search

        def capture(message, k, db=None):
            hits.extend(original(message, k=k, db=db))
            return hits

        retriever.retriever_service.search = capture
        start = time.perf_counter()
        try:
            async for event in service.astream_rag(q["question"]):
                if event["type"] == "text":
                    first = first or time.perf_counter()
                    pieces.append(event["delta"])
                elif event["type"] == "error":
                    error = event["message"][:200]
        finally:
            retriever.retriever_service.search = original
        if error:
            raise SystemExit(f"{q['id']} failed: {error}")
        end = time.perf_counter()
        text = "".join(pieces)
        # The app path does not report usage, so the ledger entry is a token estimate.
        prompt = rag_prompt_template.format(question=q["question"], context=format_numbered_retrieval_context(
            [(h["text"], h["source"], h["title"]) for h in hits]))
        tokens = (len(encoding.encode(prompt)), len(encoding.encode(text)))
        usd = (tokens[0] * PRICES[MODEL][0] + tokens[1] * PRICES[MODEL][1]) / 1e6
        with LEDGER.open("a") as f:
            f.write(json.dumps({"label": f"{args.name}:estimate", "model": MODEL,
                                "in": tokens[0], "out": tokens[1], "usd": usd}) + "\n")
        same = None
        if q["id"] in snapshot["hits"]:
            same = [h["text"] for h in hits] == [h["text"] for h in snapshot["hits"][q["id"]][:len(hits)]]
        rows.append({"id": q["id"], "variant": "revised", "question": q["question"], "text": text,
                     "error": error, "first_token_ms": int(((first or end) - start) * 1000),
                     "total_ms": int((end - start) * 1000), "same_chunks_as_week3": same,
                     "retrieved": [h["title"] for h in hits],
                     **score("revised", text, hits, relevant=q["relevant"], facts=q["facts"],
                             out_of_corpus=q["out_of_corpus"])})

    out_path.write_text(json.dumps({"corpus": corpus, "rows": rows}, indent=1))
    report = summarize(args.name, corpus, rows)
    (RESULTS / f"{args.name}.md").write_text(report)
    print(report)
    print(f"total spend ${spent():.4f}")


def summarize(name: str, corpus: dict, rows: list[dict]) -> str:
    lines = [f"# {name}", "", f"Corpus: {corpus['documents']} documents, {corpus['chunks']} chunks. "
             f"Errors: {sum(bool(r['error']) for r in rows)}.", "",
             "| Question type | Questions | Facts found | No failures | Verbatim citations |",
             "| --- | --- | --- | --- | --- |"]
    groups = {t: ids.split() for t, ids in TYPES.items()}
    groups["typos"] = list(TYPOS)
    for label, ids in groups.items():
        rs = [r for r in rows if r["id"] in ids]
        lines.append(f"| {label} | {len(rs)} | {sum(r.get('facts_found', 0) for r in rs)}/"
                     f"{sum(r.get('facts', 0) for r in rs)} | {sum(not r['failures'] for r in rs)} | "
                     f"{sum(r['valid'] for r in rs)}/{sum(r['markers'] for r in rs)} |")
    first = sorted(r["first_token_ms"] for r in rows)
    total = sorted(r["total_ms"] for r in rows)
    lines += ["", f"Latency: first token p50 {first[len(first) // 2]} ms, p95 {first[int(len(first) * .95)]} ms; "
              f"total p50 {total[len(total) // 2]} ms, p95 {total[int(len(total) * .95)]} ms.", "",
              "## Failures", ""]
    by_label: dict[str, list[str]] = {}
    for r in rows:
        for f in r["failures"]:
            by_label.setdefault(f, []).append(r["id"])
    lines += [f"- {k}: {', '.join(v)}" for k, v in sorted(by_label.items())]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    asyncio.run(main())
