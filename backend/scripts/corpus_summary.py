"""
What is in the corpus right now.

    python scripts/corpus_summary.py [--markdown]

Counts live documents and chunks by kind (undergraduate catalog, graduate catalog, student-facing sites, web
pages) and by site, the vector sizes and embedding models in use, and the latest ingest runs from scrape_log.
Read-only. Needs DATABASE_URL.
"""

import argparse
import collections
import os

import psycopg2


def kind_of(title: str) -> str:
    if title.startswith("site/catalog.utdallas.edu/"):
        return "graduate catalog"
    if title.startswith("site/"):
        return "student-facing sites"
    if title.startswith("web/"):
        return "web pages (home, academics, tuition)"
    return "undergraduate catalog"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--markdown", action="store_true")
    args = ap.parse_args()
    cur = psycopg2.connect(os.environ["DATABASE_URL"]).cursor()
    cur.execute(
        "SELECT d.title, d.is_deleted, (SELECT count(*) FROM chunks c WHERE c.document_id = d.id AND c.is_deleted IS NOT TRUE) "
        "FROM documents d"
    )
    live, retired = collections.Counter(), 0
    chunks, hosts = collections.Counter(), collections.Counter()
    for title, deleted, n in cur.fetchall():
        if deleted:
            retired += 1
            continue
        k = kind_of(title)
        live[k] += 1
        chunks[k] += n
        if title.startswith("site/") and not title.startswith("site/catalog."):
            hosts[title.split("/")[1]] += 1
    cur.execute("SELECT model, vector_dims(vector), count(*) FROM embeddings WHERE vector IS NOT NULL GROUP BY 1, 2")
    vecs = cur.fetchall()
    cur.execute("SELECT run_id, min(checked_at), count(*), string_agg(DISTINCT outcome, ',') FROM scrape_log GROUP BY run_id ORDER BY min(checked_at) DESC LIMIT 4")
    runs = cur.fetchall()
    tl, tc = sum(live.values()), sum(chunks.values())
    if args.markdown:
        print("| Kind | Documents | Chunks |\n|---|---:|---:|")
        for k in ("undergraduate catalog", "graduate catalog", "student-facing sites", "web pages (home, academics, tuition)"):
            print(f"| {k} | {live[k]} | {chunks[k]} |")
        print(f"| **Total** | **{tl}** | **{tc}** |")
    else:
        for k in ("undergraduate catalog", "graduate catalog", "student-facing sites", "web pages (home, academics, tuition)"):
            print(f"{k:40s} documents {live[k]:5d}  chunks {chunks[k]:5d}")
        print(f"{'total':40s} documents {tl:5d}  chunks {tc:5d}   (retired, hidden from search: {retired})")
    print("student-facing sites by host:", ", ".join(f"{h} {n}" for h, n in hosts.most_common()))
    print("embeddings (model, vector size, count):", vecs)
    print("latest runs:", [(r[0][:8], str(r[1])[:16], r[2], r[3]) for r in runs])


if __name__ == "__main__":
    main()
