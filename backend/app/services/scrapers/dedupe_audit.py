"""
Read-only audit of the corpus in the database for duplicates and structural problems.

    python -m app.services.scrapers.dedupe_audit            # report; exit 1 if there is a hard failure
    python -m app.services.scrapers.dedupe_audit --strict   # near-duplicates also fail the run

Hard failures (exit code 1): two live documents with identical content, a live document with no chunks,
a chunk with no embedding, embeddings of more than one vector size.
Warnings: near-duplicate documents, several documents with the same page URL, chunk text shared across
documents, very short documents, documents whose source is not a URL.
Run it after every ingest and at the end of the weekly re-scrape.
"""

import argparse
import sys
from collections import defaultdict

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, Embedding
from . import dedupe
from .content import text_hash, word_count

THIN_WORDS = 30


def audit(db: Session) -> dict:
    docs = {d.id: d for d in db.query(Document).filter(Document.is_deleted.isnot(True)).all()}
    chunks_by_doc: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    for c in db.query(Chunk).filter(Chunk.is_deleted.isnot(True)).order_by(Chunk.document_id, Chunk.chunk_index):
        if c.document_id in docs:
            chunks_by_doc[c.document_id].append((c.chunk_index, c.id, c.text))
    embedded = {r[0] for r in db.query(Embedding.chunk_id).filter(Embedding.vector.isnot(None))}

    body = {did: "\n".join(t for _i, _c, t in chunks) for did, chunks in chunks_by_doc.items()}
    label = lambda did: docs[did].title  # noqa: E731
    hard: list[str] = []
    warn: list[str] = []

    for did in docs:
        if did not in chunks_by_doc:
            hard.append(f"no chunks: {label(did)}")
    for did, chunks in chunks_by_doc.items():
        for _i, cid, _t in chunks:
            if cid not in embedded:
                hard.append(f"chunk without embedding: {label(did)} ({cid})")
                break

    # identical content, by stored hash and by the text actually stored
    for name, pairs in (
        ("stored content hash", [(did, (d.doc_metadata or {}).get("content_hash")) for did, d in docs.items()]),
        ("stored text", [(did, text_hash(body[did])) for did in body]),
    ):
        for ids in dedupe.exact_groups((i, h) for i, h in pairs if h):
            hard.append(f"identical content ({name}): " + ", ".join(sorted(label(i) for i in ids)))

    near = dedupe.find_near_duplicates([(did, body[did]) for did in sorted(body, key=label)])
    exact_pairs = {frozenset(g) for g in dedupe.exact_groups((did, text_hash(body[did])) for did in body)}
    for a, b, jac in near:
        if frozenset((a, b)) not in exact_pairs:
            warn.append(f"near-duplicate (Jaccard {jac}): {label(a)}  ~  {label(b)}")

    urls: dict[str, list[str]] = defaultdict(list)
    for did, d in docs.items():
        if (d.source or "").startswith("http"):
            urls[dedupe.dedupe_key(d.source)].append(label(did))
        else:
            warn.append(f"source is not a URL: {label(did)}")
    for key, titles in urls.items():
        # certificates cut out of one combined catalog page legitimately share its URL; a crawled page sharing a
        # URL with any other document is a real duplicate
        if len(titles) > 1 and any(t.startswith(("site/", "web/")) for t in titles):
            hard.append(f"{len(titles)} documents for the same page {key}: " + ", ".join(sorted(titles)[:4]))

    seen: dict[str, set[str]] = defaultdict(set)
    for did, chunks in chunks_by_doc.items():
        for _i, _c, t in chunks:
            seen[text_hash(t)].add(did)
    shared = sum(1 for ds in seen.values() if len(ds) > 1)
    if shared:
        warn.append(f"{shared} chunk texts appear in more than one document")

    for did, t in body.items():
        if word_count(t) < THIN_WORDS:
            warn.append(f"short document ({word_count(t)} words): {label(did)}")

    try:
        dims = {r[0] for r in db.execute(text("SELECT DISTINCT vector_dims(vector) FROM embeddings WHERE vector IS NOT NULL"))}
        if len(dims) > 1:
            hard.append(f"embeddings of mixed sizes: {sorted(dims)}")
    except Exception:
        db.rollback()  # not Postgres/pgvector (tests)
        dims = set()

    return {
        "documents": len(docs), "chunks": sum(len(c) for c in chunks_by_doc.values()), "vector_dims": sorted(dims),
        "hard": hard, "warnings": warn,
    }


def format_report(r: dict, limit: int = 12) -> str:
    lines = [f"{r['documents']} live documents, {r['chunks']} chunks, vector size {r['vector_dims'] or 'n/a'}"]
    for name in ("hard", "warnings"):
        items = r[name]
        title = "HARD FAILURES" if name == "hard" else "warnings"
        lines.append(f"{title}: {len(items)}")
        lines += [f"  - {x}" for x in items[:limit]]
        if len(items) > limit:
            lines.append(f"  ... and {len(items) - limit} more")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--strict", action="store_true", help="near-duplicates also fail the run")
    ap.add_argument("--limit", type=int, default=12, help="lines to print per section")
    args = ap.parse_args()
    from app.db.database import SessionLocal

    db = SessionLocal()
    try:
        r = audit(db)
    finally:
        db.close()
    print(format_report(r, args.limit))
    near = [w for w in r["warnings"] if w.startswith("near-duplicate")]
    sys.exit(1 if r["hard"] or (args.strict and near) else 0)


if __name__ == "__main__":
    main()
