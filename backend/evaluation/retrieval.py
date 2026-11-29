"""
Read-only retrieval against the shared Neon corpus.

Same query and filters as app/services/retriever_service.search (what the app
sends to the model), with a chunk-id tiebreak so runs are stable. The session is
read-only, so Postgres rejects any write: Neon also serves the live app.
"""

from pathlib import Path

from dotenv import dotenv_values

SEARCH_SQL = """
    SELECT c.id, c.text, c.chunk_index, d.source, d.title,
           c.chunk_metadata, 1 - (e.vector <=> %(qvec)s::vector) AS score
    FROM chunks c
    JOIN embeddings e ON e.chunk_id = c.id
    JOIN documents d ON d.id = c.document_id
    WHERE e.model = %(model)s AND e.vector IS NOT NULL
      AND NOT c.is_deleted AND NOT d.is_deleted
    ORDER BY e.vector <=> %(qvec)s::vector, c.id
    LIMIT %(k)s
"""


def connect(env_file: Path):
    import psycopg

    url = dotenv_values(env_file).get("DATABASE_URL")
    if not url:
        raise SystemExit(f"DATABASE_URL is not set in {env_file}")
    conn = psycopg.connect(url.replace("postgresql+psycopg2://", "postgresql://"))
    conn.read_only = True
    return conn


def search(conn, vector: list[float], k: int, model: str) -> list[dict]:
    params = {"qvec": "[" + ",".join(map(repr, vector)) + "]", "model": model, "k": k}
    with conn.cursor() as cur:
        cur.execute(SEARCH_SQL, params)
        rows = cur.fetchall()
    return [{"chunk_id": str(i), "text": t, "chunk_index": n, "source": s, "title": title,
             "metadata": meta, "score": float(score)}
            for i, t, n, s, title, meta, score in rows]


def corpus_stats(conn) -> dict:
    with conn.cursor() as cur:
        out = {}
        for table in ("documents", "chunks", "embeddings"):
            cur.execute(f"SELECT count(*) FROM {table}")
            out[table] = cur.fetchone()[0]
    return out


def document_text(conn, title: str) -> str:
    """All of a document's own chunks, in order (shared chunks live elsewhere)."""
    with conn.cursor() as cur:
        cur.execute("""SELECT c.text FROM chunks c JOIN documents d ON d.id = c.document_id
                       WHERE d.title = %s AND NOT c.is_deleted AND NOT d.is_deleted
                       ORDER BY c.chunk_index""", (title,))
        return "\n".join(r[0] for r in cur.fetchall())
