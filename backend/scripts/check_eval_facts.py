"""
Are the eval set's answers still true?

    python scripts/check_eval_facts.py --expected path/to/expected.json [--live] [--out report.md]

For every question in eval/eval_set.json this checks
  1. each target document still exists in the database (not deleted),
  2. each expected-fact pattern (expected.json, written for the generation evaluation) still matches the
     stored text of the target documents,
  3. with --live, the same patterns against the live source page, fetched once with an honest user agent
     (a few seconds between requests). Only catalog.utdallas.edu is fetched here, because its robots.txt sets no
     delay; pages on the other hosts (which ask for 30 seconds) are read from the site crawler's output folder
     (--crawl-dir) instead of being requested a second time.
A fact that is in the database but not on the live page, or the reverse, means the answer has gone stale
or the corpus has: the question needs a new expected fact, or the page needs re-ingesting.
Read-only. Needs DATABASE_URL in the environment.
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx
import psycopg2

UA = "AskTemocBot/1.0 (+https://github.com/aisutd/asktemoc; UT Dallas student AI assistant)"


def db_texts(cur, titles: list[str]) -> dict[str, tuple[str, str]]:
    """title -> (source url, stored text) for live documents."""
    out = {}
    for title in titles:
        cur.execute("SELECT id, source FROM documents WHERE title = %s AND is_deleted IS NOT TRUE", (title,))
        row = cur.fetchone()
        if not row:
            continue
        cur.execute("SELECT text FROM chunks WHERE document_id = %s AND is_deleted IS NOT TRUE ORDER BY chunk_index", (row[0],))
        out[title] = (row[1] or "", "\n".join(r[0] for r in cur.fetchall()))
    return out


def crawled_text(crawl_dir: Path | None, url: str) -> str | None:
    """Text of this page as saved by the site crawler, if it has fetched it."""
    if crawl_dir is None or not (crawl_dir / "manifest.jsonl").exists():
        return None
    key = url.rstrip("/").replace("://www.", "://")
    for line in (crawl_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec.get("file") and (rec.get("canonical") or "").rstrip("/").replace("://www.", "://") == key:
            return (crawl_dir / rec["file"]).read_text(encoding="utf-8")
    return None


def live_text(client: httpx.Client, url: str, crawl_dir: Path | None = None) -> str | None:
    import trafilatura

    if not url.startswith("http"):
        return None
    if "://catalog.utdallas.edu" not in url:
        return crawled_text(crawl_dir, url)
    try:
        r = client.get(url)
    except Exception:
        return None
    if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
        return None
    return trafilatura.extract(r.text, url=str(r.url), output_format="markdown", include_tables=True, favor_recall=True) or ""


def matches(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text) or re.search(pattern, text, re.I))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--expected", required=True, help="expected.json with a 'facts' map of question id -> regex list")
    ap.add_argument("--eval-set", default=str(Path(__file__).resolve().parents[1] / "eval" / "eval_set.json"))
    ap.add_argument("--live", action="store_true", help="also check the live source pages")
    ap.add_argument("--crawl-dir", default=None, help="site crawler output folder, used for pages outside the catalog")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between live requests")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    qs = json.loads(Path(args.eval_set).read_text())["questions"]
    facts = json.loads(Path(args.expected).read_text())["facts"]
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    client = httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=40)
    live_cache: dict[str, str | None] = {}

    rows, problems = [], []
    for q in qs:
        qid, targets = q["id"], q["relevant"]
        docs = db_texts(cur, targets)
        missing = [t for t in targets if t not in docs]
        stored = "\n".join(t for _u, t in docs.values())
        pats = facts.get(qid, [])
        in_db = [p for p in pats if matches(p, stored)]
        live_hits, live_note = None, ""
        if args.live and pats and docs:
            texts = []
            for _title, (url, _t) in docs.items():
                if url not in live_cache:
                    live_cache[url] = live_text(client, url, Path(args.crawl_dir) if args.crawl_dir else None)
                    if "://catalog.utdallas.edu" in url:
                        time.sleep(args.delay)
                if live_cache[url] is not None:
                    texts.append(live_cache[url])
            if texts:
                joined = "\n".join(texts)
                live_hits = [p for p in pats if matches(p, joined)]
            else:
                live_note = "live page not fetchable"
        status = "ok"
        if missing:
            status = "TARGET MISSING"
        elif pats and len(in_db) < len(pats):
            status = "FACT NOT IN STORED TEXT"
        elif live_hits is not None and len(live_hits) < len(pats):
            status = "FACT NOT ON LIVE PAGE"
        if status != "ok":
            problems.append((qid, status, missing, [p for p in pats if p not in in_db], [p for p in pats if live_hits is not None and p not in live_hits]))
        rows.append((qid, q["question"], len(targets), len(missing), f"{len(in_db)}/{len(pats)}" if pats else "-",
                     f"{len(live_hits)}/{len(pats)}" if live_hits is not None else (live_note or "-"), status))
        print(f"{qid:4s} {status:26s} facts stored {rows[-1][4]:>5s} live {rows[-1][5]:>5s}  {q['question'][:60]}", flush=True)

    lines = ["# Eval set check: targets and expected facts", "",
             f"{len(qs)} questions, {len(facts)} with expected facts. {len(problems)} with a problem.", "",
             "| Q | question | targets | missing | facts in stored text | facts on live page | status |", "|---|---|---:|---:|---:|---:|---|"]
    lines += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {r[6]} |" for r in rows]
    if problems:
        lines += ["", "## Problems", ""]
        for qid, status, missing, not_stored, not_live in problems:
            lines.append(f"- **{qid}** {status}: missing targets {missing or 'none'}; patterns not in stored text {not_stored or 'none'}; not on live page {not_live or 'none'}")
    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(f"\n{len(problems)} of {len(qs)} questions have a problem")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
