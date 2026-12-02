"""
Questions about the crawled (non-catalog) pages: build the set, then measure retrieval on it.

    python scripts/web_questions.py build --qa-dir DIR/qa --crawl-dir DIR [--out eval/web_questions.json]
    cd backend && python scripts/web_questions.py recall [--questions eval/web_questions.json] [--out report.md]

build   reads the question files written from reading the crawled pages (each has a question, the page it is
        answered on, and a supporting quote copied from that page). A question is kept only if its quote is still
        found, ignoring whitespace and case, in the saved text of that page, so no question rests on text that
        is not on the page.
recall  asks the retriever each question and reports whether the page the question is about is among the
        top 1 and top 5 chunks' sources. Read-only on the database; needs DATABASE_URL, OPENAI_API_KEY and the
        embedding model the corpus was built with.
answers asks each question through the app's own answer chain (read-only) and checks that the specific facts in
        its supporting quote (emails, phone numbers, prices, dates, times, other numbers) appear in the answer. A
        question whose quote has no such fact cannot be scored this way and is listed as unscored.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def page_key(url: str) -> str:
    u = re.sub(r"^https?://(www\.)?", "", url.split("#")[0]).rstrip("/")
    return u.lower()


def build(qa_dir: Path, crawl_dir: Path, out: Path) -> None:
    manifest = {}
    for line in (crawl_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("file") and r.get("canonical"):
            manifest[page_key(r["canonical"])] = r
    kept, dropped = [], []
    for f in sorted(qa_dir.glob("group_*.json")):
        for q in json.loads(f.read_text(encoding="utf-8")).get("questions", []):
            rec = manifest.get(page_key(q.get("url", "")))
            if not rec:
                dropped.append((q["question"], "page is not in the crawl"))
                continue
            text = (crawl_dir / rec["file"]).read_text(encoding="utf-8")
            if squash(q["quote"]) not in squash(text):
                dropped.append((q["question"], "quote not found on the page"))
                continue
            kept.append({"id": f"W{len(kept) + 1}", "question": q["question"], "url": rec["canonical"], "category": q["category"],
                         "quote": q["quote"], "doc_title": f"site/{rec['host']}/{Path(rec['file']).stem}", "group": f.stem})
    out.write_text(json.dumps({"count": len(kept), "questions": kept}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(kept)} questions kept, {len(dropped)} dropped")
    for q, why in dropped:
        print(f"  dropped: {why}: {q[:70]}")


def recall(questions: Path, out: Path | None) -> None:
    from app.services.retriever_service import retriever_service

    qs = json.loads(questions.read_text(encoding="utf-8"))["questions"]
    rows, at1, at5 = [], 0, 0
    for q in qs:
        hits = retriever_service.search(q["question"], k=5)
        keys = [page_key(h["source"] or "") for h in hits]
        want = page_key(q["url"])
        rank = next((i + 1 for i, k in enumerate(keys) if k == want), None)
        at1 += rank == 1
        at5 += rank is not None
        rows.append((q["id"], q["category"], q["question"], rank, [h["title"] for h in hits[:3]]))
        print(f"{q['id']:4s} rank {rank or '-'}  {q['question'][:70]}", flush=True)
    n = len(qs)
    print(f"\nthe page is the top chunk's source for {at1}/{n} questions, among the top 5 chunks' sources for {at5}/{n}")
    if out:
        lines = [f"# Retrieval on questions about the crawled pages", "",
                 f"{n} questions, each answered on one page. Page is first: {at1}/{n} ({at1 / n:.0%}). Page is in the top 5: {at5}/{n} ({at5 / n:.0%}).", "",
                 "| Q | category | question | rank of the right page | top 3 documents returned |", "|---|---|---|---:|---|"]
        lines += [f"| {i} | {c} | {t} | {r or 'not in top 5'} | {', '.join(x[:48] for x in top)} |" for i, c, t, r, top in rows]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")


FACT = re.compile(
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}|\$\s?\d[\d,]*(?:\.\d+)?|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}(?:, \d{4})?|\d{1,2}(?::\d{2})?\s?[ap]\.?m\.?|\b\d[\d,.]*\b",
    re.I,
)


def facts_in(text: str) -> list[str]:
    seen, out = set(), []
    for m in FACT.findall(text):
        key = squash(m)
        if len(key) >= 2 and key not in seen:
            seen.add(key)
            out.append(m)
    return out


def answers(questions: Path, out: Path | None) -> None:
    from smoke_deployed import ask_local

    qs = json.loads(questions.read_text(encoding="utf-8"))["questions"]
    rows, scored, passed = [], 0, 0
    for q in qs:
        wanted = facts_in(q["quote"])
        res = ask_local(q["question"])
        got = [f for f in wanted if squash(f) in squash(res["text"])]
        if not wanted:
            verdict = "unscored"
        else:
            scored += 1
            declined = re.search(r"I (?:do not|don't) know|do(?:es)? not contain|no information", res["text"][:300], re.I)
            ok = len(got) >= max(1, (len(wanted) + 1) // 2) and not declined
            passed += ok
            verdict = "PASS" if ok else "FAIL"
        rows.append((q["id"], q["category"], q["question"], verdict, f"{len(got)}/{len(wanted)}", res["text"].replace("\n", " ")[:120]))
        print(f"{q['id']:4s} {verdict:8s} {len(got)}/{len(wanted)} facts  {q['question'][:62]}", flush=True)
    print(f"\n{passed}/{scored} scored questions answered with the facts on the page ({len(qs) - scored} unscored)")
    if out:
        lines = ["# Answers to questions about the crawled pages", "",
                 f"{passed} of {scored} scored questions: at least half the specific facts in the supporting quote appear in the answer, and it did not say it does not know. {len(qs) - scored} questions have no checkable fact in the quote.", "",
                 "| Q | category | question | result | facts found | answer (start) |", "|---|---|---|---|---:|---|"]
        lines += [f"| {i} | {c} | {t} | {v} | {f} | {a.replace('|', '/')} |" for i, c, t, v, f, a in rows]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--qa-dir", required=True)
    b.add_argument("--crawl-dir", required=True)
    b.add_argument("--out", default="eval/web_questions.json")
    r = sub.add_parser("recall")
    r.add_argument("--questions", default="eval/web_questions.json")
    r.add_argument("--out", default=None)
    a = sub.add_parser("answers")
    a.add_argument("--questions", default="eval/web_questions.json")
    a.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.cmd == "build":
        build(Path(args.qa_dir), Path(args.crawl_dir), Path(args.out))
    elif args.cmd == "answers":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        answers(Path(args.questions), Path(args.out) if args.out else None)
    else:
        recall(Path(args.questions), Path(args.out) if args.out else None)


if __name__ == "__main__":
    main()
