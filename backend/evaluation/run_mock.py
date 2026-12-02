"""
Week 2: the four prompts against one hand-mocked retrieval output.

    python -m evaluation.run_mock --env-file .env
"""

import argparse
import json
from pathlib import Path

from app.services.prompt_service import extract_inline_citations, format_numbered_retrieval_context
from evaluation.llm import LLM, spent
from evaluation.prompts import VARIANTS

CHUNKS = [
    ("Students should consult their school's degree plan to confirm the courses required for graduation.",
     "mock://degree-planning-guide", "UT Dallas Degree Planning Guide"),
    ("Graduation requirements may vary by degree program. Students should contact their academic advisor "
     "for program-specific guidance.", "mock://academic-advising", "UT Dallas Academic Advising"),
]
QUESTION = "How do I know which courses I need to graduate?"
RESULTS = Path(__file__).parent / "results"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env-file", type=Path, default=Path(".env"))
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()
    llm = LLM(args.env_file)
    context = format_numbered_retrieval_context(CHUNKS)
    runs = []
    for name, template in VARIANTS.items():
        for i in range(args.repeats):
            r = llm.chat(template.format(context=context, question=QUESTION), label=f"mock:{name}")
            cites = extract_inline_citations(r["text"])
            r.update(prompt=name, repeat=i, citations=len(cites), verbatim=sum(
                1 for c in cites
                if 1 <= c["source_index"] <= len(CHUNKS) and c["quote"] in CHUNKS[c["source_index"] - 1][0]))
            runs.append(r)
    (RESULTS / "week2_mock.json").write_text(json.dumps(runs, indent=1))
    for name in VARIANTS:
        rs = [r for r in runs if r["prompt"] == name]
        n = len(rs)
        print(f"{name:17} cites={[r['citations'] for r in rs]} verbatim={[r['verbatim'] for r in rs]} "
              f"ms={sum(r['ms'] for r in rs)//n} out={sum(r['tokens_out'] for r in rs)//n} "
              f"identical={len({r['text'] for r in rs}) == 1}")
    for name in VARIANTS:
        print(f"\n--- {name}\n{next(r['text'] for r in runs if r['prompt'] == name)}")
    print(f"\nspent so far: ${spent():.4f}")


if __name__ == "__main__":
    main()
