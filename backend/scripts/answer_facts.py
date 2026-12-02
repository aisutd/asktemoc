"""
Do the app's answers contain the expected facts?

    cd backend && python scripts/answer_facts.py --expected expected.json [--label text] [--out report.md]

Asks each eval question (those that have expected facts) through the app's own answer chain, read-only on the
database, and checks the answer for each expected-fact pattern. Run it with different corpus states to see whether
adding documents changed what the app says. Needs DATABASE_URL, OPENAI_API_KEY, and the embedding model the corpus
was built with.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smoke_deployed import ask_local  # noqa: E402


def exclude_titles(prefix: str) -> None:
    """Make this process behave as if documents whose title starts with `prefix` did not exist. Nothing is written
    to the database: every ORM query in this process gets an extra condition."""
    from app.db.models import Document

    @event.listens_for(Session, "do_orm_execute")
    def _filter(state):
        if state.is_select:
            state.statement = state.statement.options(
                with_loader_criteria(Document, Document.title.notlike(prefix + "%"), include_aliases=True)
            )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--expected", required=True)
    ap.add_argument("--eval-set", default=str(Path(__file__).resolve().parents[1] / "eval" / "eval_set.json"))
    ap.add_argument("--label", default="")
    ap.add_argument("--exclude-title-prefix", default=None, help="act as if documents with this title prefix were not in the corpus (this process only)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.exclude_title_prefix:
        exclude_titles(args.exclude_title_prefix)
    facts = json.loads(Path(args.expected).read_text())["facts"]
    qs = {q["id"]: q["question"] for q in json.loads(Path(args.eval_set).read_text())["questions"]}
    rows, found_total, total = [], 0, 0
    for qid, pats in facts.items():
        res = ask_local(qs[qid])
        hit = [p for p in pats if re.search(p, res["text"]) or re.search(p, res["text"], re.I)]
        found_total += len(hit)
        total += len(pats)
        rows.append((qid, qs[qid], len(hit), len(pats), res["error"] or "", res["text"].replace("\n", " ")[:110]))
        print(f"{qid:4s} {len(hit)}/{len(pats)} {res['error'] or ''}  {qs[qid][:60]}", flush=True)
    print(f"\n{args.label}: {found_total}/{total} expected facts found across {len(rows)} questions")
    if args.out:
        lines = [f"# Expected facts in the app's answers {args.label}", "", f"{found_total} of {total} facts found across {len(rows)} questions.", "",
                 "| Q | question | found | answer (start) |", "|---|---|---:|---|"]
        lines += [f"| {q} | {t} | {h}/{n} | {a.replace('|', '/')} |" for q, t, h, n, e, a in rows]
        Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        Path(args.out).with_suffix(".json").write_text(json.dumps(
            [{"q": q, "found": h, "of": n, "error": e, "answer": a} for q, _t, h, n, e, a in rows], indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
