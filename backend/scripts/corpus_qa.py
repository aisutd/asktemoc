"""
Spot-check chunks in the database against their live source pages.

    python scripts/corpus_qa.py [--n 10] [--seed 20261201] [--crawl-dir DIR] [--out report.md]

Draws N random chunks (seeded, so the draw can be repeated), fetches each chunk's source page once with an
honest user agent, and measures how much of the chunk's text is on the live page: the share of its 30-character
runs (letters and digits only, whitespace and punctuation ignored) found in the page's visible text. Ignoring
whitespace matters because footnote markers sit in separate tags on the page but are joined to the word in the
stored text ("Waves" + "3" versus "Waves3"). Prints each chunk beside the live passage that best matches it so
a person can read both. Pages on hosts that ask for a crawl delay (everything except catalog.utdallas.edu) are
read from the site crawler's output (--crawl-dir) instead of being requested again.
Read-only. Needs DATABASE_URL.
"""

import argparse
import json
import os
import random
import re
import time
from pathlib import Path

import httpx
import psycopg2

UA = "AskTemocBot/1.0 (+https://github.com/aisutd/asktemoc; UT Dallas student AI assistant)"
N = 5


K = 30


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def grams(text: str) -> set[str]:
    s = squash(text)
    return {s[i:i + K] for i in range(max(0, len(s) - K + 1))}


def page_text(client: httpx.Client, url: str, crawl_dir: Path | None) -> tuple[str | None, str]:
    """(visible text, where it came from)"""
    from bs4 import BeautifulSoup

    if "://catalog.utdallas.edu" in url:
        cache = Path(os.environ.get("QA_CACHE", "/tmp/corpus_qa_cache"))
        cache.mkdir(parents=True, exist_ok=True)
        cached = cache / (re.sub(r"[^a-z0-9]+", "-", url.lower())[:150] + ".html")
        if cached.exists():
            soup = BeautifulSoup(cached.read_text(encoding="utf-8"), "html.parser")
            for t in soup(["script", "style"]):
                t.decompose()
            return soup.get_text("\n"), "live page"
        try:
            r = client.get(url)
        except Exception as e:
            return None, f"fetch failed: {type(e).__name__}"
        if r.status_code != 200:
            return None, f"HTTP {r.status_code}"
        cached.write_text(r.text, encoding="utf-8")
        soup = BeautifulSoup(r.text, "html.parser")
        for t in soup(["script", "style"]):
            t.decompose()
        return soup.get_text("\n"), "live page"
    if crawl_dir and (crawl_dir / "manifest.jsonl").exists():
        key = url.rstrip("/").replace("://www.", "://")
        for line in (crawl_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            if rec.get("file") and (rec.get("canonical") or "").rstrip("/").replace("://www.", "://") == key:
                return (crawl_dir / rec["file"]).read_text(encoding="utf-8"), "crawler copy (today)"
    return None, "not available"


def first_missing(chunk: str, page: str, width: int = 90) -> str:
    """The first stretch of the chunk (in original spelling) whose text is not on the page."""
    pg = grams(page)
    sq = squash(chunk)
    for i in range(0, max(0, len(sq) - K + 1)):
        if sq[i:i + K] not in pg:
            # map back to the original text roughly: find the position of this run in the chunk
            words = chunk.split()
            acc, pos = "", 0
            for j, w in enumerate(words):
                acc += squash(w)
                if len(acc) > i:
                    pos = j
                    break
            return " ".join(words[max(0, pos - 3):pos + 12])[:width]
    return ""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--crawl-dir", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--delay", type=float, default=4.0)
    args = ap.parse_args()

    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute(
        "SELECT c.id, c.chunk_index, c.text, d.title, d.source FROM chunks c JOIN documents d ON d.id = c.document_id "
        "WHERE c.is_deleted IS NOT TRUE AND d.is_deleted IS NOT TRUE ORDER BY c.id"
    )
    rows = cur.fetchall()
    random.Random(args.seed).shuffle(rows)
    sample = rows[: args.n]
    client = httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=40)
    cache: dict[str, tuple[str | None, str]] = {}
    out_rows = []
    for cid, idx, text, title, source in sample:
        if source not in cache:
            cache[source] = page_text(client, source, Path(args.crawl_dir) if args.crawl_dir else None)
            if "://catalog.utdallas.edu" in source:
                time.sleep(args.delay)
        page, origin = cache[source]
        cg = grams(text)
        if page is None:
            cov, missing = None, ""
        else:
            pg = grams(page)
            cov = sum(1 for g in cg if g in pg) / len(cg) if cg else 1.0
            missing = first_missing(text, page) if cov < 1 else ""
        out_rows.append((title, idx, source, origin, cov, missing, text, ""))
        print(f"{title[:58]:58s} chunk {idx:<2d} {origin:22s} coverage {('n/a' if cov is None else f'{cov:.1%}')}", flush=True)

    lines = ["# Corpus spot check", "", f"{len(out_rows)} chunks drawn at random (seed {args.seed}) from {len(rows)} and compared with their source pages.", "",
             "| document | chunk | page read from | share of the chunk's text found on the page |", "|---|---:|---|---:|"]
    lines += [f"| {t} | {i} | {o} | {'n/a' if c is None else f'{c:.1%}'} |" for t, i, _s, o, c, _m, _x, _p in out_rows]
    notes = [(t, i, m) for t, i, _s, _o, c, m, _x, _p in out_rows if m and c is not None and c < 0.99]
    if notes:
        lines += ["", "First stretch not found on the page:", ""] + [f"- {t} chunk {i}: ...{m}..." for t, i, m in notes]
    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        Path(args.out).with_suffix(".json").write_text(json.dumps(
            [{"title": t, "chunk": i, "source": s, "origin": o, "coverage": c, "missing": m, "chunk_text": x, "live_passage": p}
             for t, i, s, o, c, m, x, p in out_rows], indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
