"""Tests for dedupe_audit.py on an in-memory SQLite database."""

import os

os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base, Chunk, Document, Embedding
from app.services.scrapers import dedupe_audit


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[Document.__table__, Chunk.__table__, Embedding.__table__])
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def words(tag, n=120):
    return " ".join(f"{tag}{i}" for i in range(n))


def add(db, did, title, text, source="https://x.utdallas.edu/p/", chunk_texts=None, embed=True, content_hash=None):
    db.add(Document(id=did, title=title, source=source, doc_metadata={"content_hash": content_hash or did}))
    for i, t in enumerate(chunk_texts or [text]):
        cid = f"{did}-{i}"
        db.add(Chunk(id=cid, document_id=did, chunk_index=i, text=t))
        if embed:
            db.add(Embedding(id=f"e-{cid}", chunk_id=cid, vector=[0.1, 0.2], model="m"))
    db.commit()


def test_clean_corpus_has_no_hard_failures(db):
    add(db, "a", "site/h/a", words("alpha"), "https://h.utdallas.edu/a/")
    add(db, "b", "site/h/b", words("beta"), "https://h.utdallas.edu/b/")
    r = dedupe_audit.audit(db)
    assert r["hard"] == [] and r["documents"] == 2


def test_identical_documents_are_a_hard_failure(db):
    add(db, "a", "site/h/a", words("same"), "https://h.utdallas.edu/a/")
    add(db, "b", "site/h/b", words("same"), "https://h.utdallas.edu/b/")
    r = dedupe_audit.audit(db)
    assert any(x.startswith("identical content (stored text)") and "site/h/a" in x and "site/h/b" in x for x in r["hard"])


def test_same_stored_hash_is_a_hard_failure_even_if_text_differs(db):
    add(db, "a", "site/h/a", words("one"), "https://h.utdallas.edu/a/", content_hash="H")
    add(db, "b", "site/h/b", words("two"), "https://h.utdallas.edu/b/", content_hash="H")
    assert any("stored content hash" in x for x in dedupe_audit.audit(db)["hard"])


def test_missing_chunks_and_embeddings_are_hard_failures(db):
    add(db, "a", "site/h/a", words("alpha"), "https://h.utdallas.edu/a/", embed=False)
    db.add(Document(id="empty", title="site/h/empty", source="https://h.utdallas.edu/e/", doc_metadata={"content_hash": "e"}))
    db.commit()
    hard = dedupe_audit.audit(db)["hard"]
    assert any(x.startswith("chunk without embedding") for x in hard)
    assert any(x == "no chunks: site/h/empty" for x in hard)


def test_a_shared_crawled_url_fails_and_near_duplicates_and_short_documents_warn(db):
    base = words("alpha", 200)
    add(db, "a", "site/h/a", base, "https://www.h.utdallas.edu/a")
    add(db, "b", "site/h/b", base + " plus a short extra sentence", "https://h.utdallas.edu/a/")   # same page, near copy
    add(db, "c", "site/h/c", "tiny page", "https://h.utdallas.edu/c/")
    add(db, "d", "site/h/d", words("delta"), "/Users/me/local/path.txt")
    r = dedupe_audit.audit(db)
    assert any("for the same page h.utdallas.edu/a" in h for h in r["hard"])     # two crawled pages, one URL
    w = " | ".join(r["warnings"])
    assert "near-duplicate" in w
    assert "short document" in w and "source is not a URL: site/h/d" in w


def test_shared_chunks_are_counted(db):
    shared = words("shared", 60)
    add(db, "a", "site/h/a", None, "https://h.utdallas.edu/a/", chunk_texts=[shared, words("a1")])
    add(db, "b", "site/h/b", None, "https://h.utdallas.edu/b/", chunk_texts=[shared, words("b1")])
    assert any("chunk texts appear in more than one document" in x for x in dedupe_audit.audit(db)["warnings"])


def test_soft_deleted_documents_are_ignored(db):
    add(db, "a", "site/h/a", words("same"), "https://h.utdallas.edu/a/")
    add(db, "b", "site/h/b", words("same"), "https://h.utdallas.edu/b/")
    db.get(Document, "b").is_deleted = True
    db.commit()
    assert dedupe_audit.audit(db)["hard"] == []


def test_retire_hides_a_document_from_the_audit_and_can_be_undone(db):
    from app.db.models import ScrapeLog
    from app.services.scrapers import retire

    ScrapeLog.__table__.create(db.get_bind(), checkfirst=True)
    add(db, "a", "site/h/a", words("same"), "https://h.utdallas.edu/a/")
    add(db, "b", "site/h/b", words("same"), "https://h.utdallas.edu/b/")
    assert dedupe_audit.audit(db)["hard"]
    assert retire.retire(db, ["site/h/b"], "duplicate of site/h/a") == ["site/h/b"]
    assert dedupe_audit.audit(db)["hard"] == []
    assert db.query(ScrapeLog).one().detail == "retired: duplicate of site/h/a"
    assert retire.retire(db, ["site/h/b"], "x") == []                       # already retired: nothing to do
    assert retire.retire(db, ["site/h/b"], "false alarm", restore=True) == ["site/h/b"]
    assert dedupe_audit.audit(db)["hard"]
