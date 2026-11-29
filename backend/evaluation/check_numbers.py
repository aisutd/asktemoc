"""
Offline check: credit-hour figures stated in an answer that appear nowhere in the
chunks the model was given. The LLM judge missed such a figure (CS "120 hours"),
so this is reported alongside it. It does not catch a figure that is present but
belongs to a different program.

    python -m evaluation.check_numbers week3 week4_revised2 week7_regression
"""

import json
import re
import sys
from pathlib import Path

from evaluation.scoring import CITATION_RE, visible_answer

RESULTS = Path(__file__).parent / "results"
HOURS_RE = re.compile(r"\b(\d{1,3})(?:\s*-\s*\d{1,3})?\s+(?:total\s+)?(?:semester\s+)?credit\s+hours", re.I)


def unsupported_hours(answer: str, context: str) -> list[str]:
    stated = HOURS_RE.findall(CITATION_RE.sub("", answer))
    return sorted({n for n in stated if not re.search(rf"(?<!\d){n}(?!\d)", context)})


def main(names: list[str]) -> None:
    snapshot = json.loads((RESULTS / "retrieval_snapshot.json").read_text())["hits"]
    for name in names:
        data = json.loads((RESULTS / f"{name}.json").read_text())
        k = data.get("meta", {}).get("k", 5)
        found: dict[str, list[str]] = {}
        for row in data["rows"]:
            qid = row["id"]
            if qid not in snapshot:  # typo variants retrieve their own chunks
                continue
            answer, _ = visible_answer(row["variant"], row["text"])
            bad = unsupported_hours(answer, "\n".join(h["text"] for h in snapshot[qid][:k]))
            if bad:
                found.setdefault(row["variant"], []).append(f"{qid} ({', '.join(bad)})")
        for variant in dict.fromkeys(r["variant"] for r in data["rows"]):
            print(f"{name:18} {variant:17} {len(found.get(variant, []))}: {'; '.join(found.get(variant, []))}")


if __name__ == "__main__":
    main(sys.argv[1:])
