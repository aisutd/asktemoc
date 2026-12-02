"""
Soft-delete documents by title, with a log row saying why. Nothing is erased: retrieval ignores a document with
is_deleted set, and `--restore` brings it back.

    python -m app.services.scrapers.retire --title site/bursar.utdallas.edu/tuition-tuition-rates --reason "duplicate of web/utd_tuition_rates"
    python -m app.services.scrapers.retire --title ... --restore
"""

import argparse
import sys
import uuid

from sqlalchemy.orm import Session

from app.db.models import Document
from . import scrape_log


def retire(db: Session, titles: list[str], reason: str, restore: bool = False) -> list[str]:
    """Returns the titles that were changed."""
    changed, run_id = [], str(uuid.uuid4())
    for title in titles:
        doc = db.query(Document).filter(Document.title == title).first()
        if doc is None or bool(doc.is_deleted) == (not restore):
            continue
        doc.is_deleted = not restore
        scrape_log.record(db, run_id, f"{doc.title}.md", doc.source or "", "removed" if not restore else "changed",
                          document_id=doc.id, detail=("restored: " if restore else "retired: ") + reason)
        changed.append(title)
    db.commit()
    return changed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--title", action="append", required=True, help="document title (repeat for several)")
    ap.add_argument("--reason", default="retired by an operator")
    ap.add_argument("--restore", action="store_true")
    args = ap.parse_args()
    from app.db.database import SessionLocal

    db = SessionLocal()
    try:
        changed = retire(db, args.title, args.reason, args.restore)
    finally:
        db.close()
    print(f"{'restored' if args.restore else 'retired'} {len(changed)} of {len(args.title)} documents: {changed}")
    sys.exit(0 if len(changed) == len(args.title) else 1)


if __name__ == "__main__":
    main()
