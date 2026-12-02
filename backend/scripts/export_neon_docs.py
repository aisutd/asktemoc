"""
Write the catalog documents stored in the database back to the corpus folders, so git holds what Neon holds.

    cd backend && python scripts/export_neon_docs.py [--out app/services/data] [--overlap 64] [--dry-run]

Chunks overlap by `overlap` tokens, so a document is rebuilt by joining its chunks and dropping the repeated
tokens. Every rebuilt document is checked against the content hash stored with it; only documents that
reproduce exactly are written, and the rest are listed (a chunk merged into another document leaves a gap that
cannot be filled from this document alone). Pages from the site crawl and the web/ pages are not exported here.
Read-only on the database. Needs DATABASE_URL.
"""

import argparse
import collections
import os
import sys
from pathlib import Path

import psycopg2
import tiktoken

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from corpus_prep import text_hash  # noqa: E402


def rebuild(chunks: list[tuple[int, str]], overlap: int, enc) -> str | None:
    """Join chunks that were cut with `overlap` tokens of overlap. None if a chunk is missing."""
    if not chunks or [i for i, _ in chunks] != list(range(len(chunks))):
        return None
    toks = enc.encode(chunks[0][1])
    for _i, text in chunks[1:]:
        toks += enc.encode(text)[overlap:]
    return enc.decode(toks)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "app" / "services" / "data"))
    ap.add_argument("--overlap", type=int, default=64)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    enc = tiktoken.get_encoding("cl100k_base")
    cur.execute("SELECT id, title, doc_metadata FROM documents WHERE is_deleted IS NOT TRUE AND title NOT LIKE 'site/%%' AND title NOT LIKE 'web/%%' ORDER BY title")
    out, tally, skipped = Path(args.out), collections.Counter(), []
    for did, title, meta in cur.fetchall():
        folder, _, name = title.partition("/")
        if name not in ("requirements", "example"):
            tally["not a catalog page"] += 1
            continue
        cur.execute("SELECT chunk_index, text FROM chunks WHERE document_id = %s AND is_deleted IS NOT TRUE ORDER BY chunk_index", (did,))
        text = rebuild(cur.fetchall(), args.overlap, enc)
        if text is None:
            tally["gap: a chunk is stored under another document"] += 1
            skipped.append(title)
            continue
        if text_hash(text) != (meta or {}).get("content_hash"):
            tally["does not reproduce the stored hash"] += 1
            skipped.append(title)
            continue
        path = out / folder / f"{name}.txt"
        if not path.exists() or path.read_text(encoding="utf-8", errors="replace") != text:
            tally["written" if not args.dry_run else "would write"] += 1
            if not args.dry_run:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        else:
            tally["already identical"] += 1
    print(dict(tally))
    if skipped:
        print("not exported:", skipped)


if __name__ == "__main__":
    main()
