"""
Does the corpus in git rebuild to exactly what is in the database?

    cd backend && python scripts/check_git_matches_neon.py [--allow 5]

Builds the documents from app/services/data with corpus_prep, as the loader does, and compares each document's
content hash with the one stored in Neon. Prints documents that differ, files with no document, and catalog
documents in Neon that no file produces. Exits 1 if more than --allow documents differ (the default allows the
known exceptions: documents whose chunks were merged into another document cannot be rebuilt from Neon, and two
files are left out of Neon on purpose: the dead BA Education page and a duplicate double major).
Read-only. Needs DATABASE_URL.
"""

import argparse
import collections
import hashlib
import os
import sys
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corpus_prep  # noqa: E402

KNOWN_NOT_IN_NEON = {"bachelor_of_arts_in_education/requirements.txt", "bs_in_molecular_biology_and_healthcare_management_double_major/requirements.txt"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--allow", type=int, default=3, help="documents allowed to differ")
    args = ap.parse_args()
    docs, _dropped, _flagged = corpus_prep.prepare_documents()
    doc_id = lambda k: hashlib.sha256(k.encode()).hexdigest()[:32]  # noqa: E731
    cur = psycopg2.connect(os.environ["DATABASE_URL"]).cursor()
    cur.execute("SELECT id, title, doc_metadata, is_deleted FROM documents")
    neon = {r[0]: (r[1], (r[2] or {}).get("content_hash"), r[3]) for r in cur.fetchall()}
    tally, differ, absent = collections.Counter(), [], []
    for d in docs:
        if d["kind"] == "web":
            continue
        entry = neon.get(doc_id(d["key"]))
        if entry is None:
            tally["file with no document"] += 1
            if d["key"] not in KNOWN_NOT_IN_NEON:
                absent.append(d["key"])
        elif entry[1] == d["metadata"]["content_hash"]:
            tally["identical"] += 1
        else:
            tally["differs"] += 1
            differ.append(d["key"])
    built = {doc_id(d["key"]) for d in docs}
    orphans = [t for i, (t, _h, deleted) in neon.items() if not deleted and not t.startswith(("site/", "web/")) and i not in built]
    print(dict(tally))
    print("differ:", differ)
    print("files with no document (not expected):", absent)
    print("catalog documents no file produces:", orphans)
    sys.exit(1 if len(differ) > args.allow or absent or orphans else 0)


if __name__ == "__main__":
    main()
