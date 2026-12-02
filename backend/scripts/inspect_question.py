"""
Show what one eval question retrieved under one or more sweep configs.

    python scripts/inspect_question.py Q34 --configs 512/64:small 768/96:large 1024/128:large
    python scripts/inspect_question.py Q34 --configs 768/96:large --top 15 --preview 160

For each config: the top chunks in rank order (document, position in the page,
similarity score, tokens, a text preview), the target's chunks marked with >>,
then where the target's best chunk landed and how far its score is below the top.

Cache-only: uses the chunk vectors and query embeddings that sweep_chunking.py
already saved, and stops with a message instead of calling OpenAI.
"""
import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

from sweep_chunking import (  # noqa: E402
    CONFIGS, EVAL_SET, LARGE, POOL, SMALL, build_chunks, cache_file, load_documents, search,
)

MODELS = {"small": SMALL, "large": LARGE}


def parse_config(text):
    """'768/96:large' -> ((768, 96), 'text-embedding-3-large'); stops on anything else."""
    try:
        sizes, model = text.split(":")
        size, overlap = (int(x) for x in sizes.split("/"))
    except ValueError:
        sys.exit(f"--configs: {text!r} should look like 768/96:large")
    if (size, overlap) not in CONFIGS:
        sys.exit(f"--configs: {size}/{overlap} is not a sweep config "
                 f"(choose from {', '.join(f'{s}/{o}' for s, o in CONFIGS)})")
    if model not in MODELS:
        sys.exit(f"--configs: model {model!r} should be small or large")
    return (size, overlap), MODELS[model]


def cached_query_vector(question, model):
    """The question's embedding from eval_retrieval's cache, or stop (never calls OpenAI)."""
    from eval_retrieval import CachedEmbedder
    vec = CachedEmbedder(model).vectors.get(question)
    if vec is None:
        sys.exit(f"no cached {model} embedding for this question; run sweep_chunking.py first")
    return vec


def preview(text, width):
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= width else one_line[:width - 3] + "..."


def show(label, hits, targets, top, width):
    """Print one config's block: top chunks, then where the target's best chunk landed."""
    print(f"\n=== {label} " + "=" * max(0, 60 - len(label)))
    doc_rank, seen = {}, []
    for h in hits:                          # document rank = order of first appearance
        if h["doc_title"] not in doc_rank:
            seen.append(h["doc_title"])
            doc_rank[h["doc_title"]] = len(seen)
    top_score = hits[0]["score"]
    for rank, h in enumerate(hits[:top], start=1):
        mark = ">>" if h["doc_title"] in targets else "  "
        print(f"{mark}{rank:3}  doc {doc_rank[h['doc_title']]:<2}  {h['score']:.3f}  "
              f"{h['tokens']:4} tok  {h['doc_title']} [chunk {h['chunk_index']}]")
        print(f"            {preview(h['text'], width)}")
    best = next(((r, h) for r, h in enumerate(hits, start=1) if h["doc_title"] in targets), None)
    if best is None:
        print(f"\n  target not in the top {len(hits)} chunks")
        return
    r, h = best
    print(f"\n  target first appears at chunk rank {r}, document rank {doc_rank[h['doc_title']]}: "
          f"{h['doc_title']} [chunk {h['chunk_index']}]")
    print(f"  score {h['score']:.3f}, {top_score - h['score']:.3f} below the top chunk ({top_score:.3f})")


def main():
    p = argparse.ArgumentParser(description="Show what one eval question retrieved per config.")
    p.add_argument("question_id", help="e.g. Q34")
    p.add_argument("--configs", nargs="+", required=True, metavar="SIZE/OVERLAP:MODEL",
                   help="e.g. 512/64:small 768/96:large")
    p.add_argument("--top", type=int, default=10, help="chunks to list per config (default 10)")
    p.add_argument("--preview", type=int, default=100, help="preview characters (default 100)")
    args = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    configs = [parse_config(c) for c in args.configs]
    questions = {q["id"]: q for q in json.loads(EVAL_SET.read_text(encoding="utf-8"))["questions"]}
    if args.question_id not in questions:
        sys.exit(f"{args.question_id} is not in {EVAL_SET.name}")
    q = questions[args.question_id]
    print(f"{q['id']}: {q['question']}\ntarget: {', '.join(q['relevant'])}")

    from retrieval.local_dense import load_index
    docs = load_documents()
    for (size, overlap), model in configs:
        name = f"{size}/{overlap}"
        chunks, _ = build_chunks(docs, size, overlap)
        try:
            index = load_index(chunks, model=model, path=cache_file(name, model))
        except RuntimeError:
            sys.exit(f"{name} {model.replace('text-embedding-3-', '')}: chunk vectors are not cached yet; "
                     "run sweep_chunking.py for this config first")
        by_id = {c["chunk_id"]: c for c in chunks}
        hits = search(index, by_id, cached_query_vector(q["question"], model), k=POOL)
        show(f"{name} {model.replace('text-embedding-3-', '')}", hits, set(q["relevant"]),
             args.top, args.preview)


if __name__ == "__main__":
    main()