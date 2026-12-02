"""
Put pages that hold two degrees into the database as one document per degree.

    python scripts/split_combined_degrees.py            # show what would change
    python scripts/split_combined_degrees.py --apply    # write it

The undergraduate catalog shows some degrees together on one page (the BA and the BS in Chemistry, or two options
of the BS in Education 4-8). Stored as one document under the first degree's name, the page matched questions about
both degrees and the second degree had no document of its own. corpus_prep.prepare_documents() now cuts such pages
at their 'Degree Requirements (' headings; this applies that to the database through the re-scrape's own change path
(hashing, duplicate checks, one transaction per document, scrape_log). Only the documents of the affected pages are
touched. The catalog is not re-fetched: it reads the stored pages in app/services/data, which match the database.
Needs DATABASE_URL and OPENAI_API_KEY.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import corpus_prep  # noqa: E402
from app.db.database import SessionLocal  # noqa: E402
from app.db.models import Document  # noqa: E402
from app.services.scrapers.content import text_hash, word_count  # noqa: E402
from app.services.scrapers.rescrape import Item, Unit, run_items  # noqa: E402


def build_items(db) -> list[Item]:
    docs, _dropped, _flagged = corpus_prep.prepare_documents()
    items = []
    for d in docs:
        if d["kind"] != "degree-section":
            continue
        folder, _, file = d["title"].partition("/")
        parent_title = d["metadata"].get("derived_from", d["key"]).removesuffix(".txt")
        parent = db.query(Document).filter(Document.title == parent_title, Document.is_deleted.isnot(True)).first()
        url = (parent.source if parent else None) or d["source"]
        kind = "derived" if "derived_from" in d["metadata"] else "catalog"
        unit = Unit(d["key"], d["title"], url, folder, file, kind)
        items.append(Item(unit, status=200, text=d["text"], hash=text_hash(d["text"]), words=word_count(d["text"])))
    return items


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        items = build_items(db)
        summary = run_items(db, items, dry_run=not args.apply, force=True)
        for i in items:
            print(f"  {i.outcome:10s} {i.unit.title} ({i.words} words) {i.detail}")
        print(("applied" if args.apply else "dry run") + f": {dict(summary.counts)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
