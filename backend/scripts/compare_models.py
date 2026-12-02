"""
Head-to-head on the production corpus: text-embedding-3-small vs -large (and BM25)
over Neon's own chunks, with the catalog eval set plus the crawled-page questions.

    python scripts/compare_models.py                 # small, large and BM25 on Neon's chunks
    python scripts/compare_models.py --no-bm25
    python scripts/significance.py eval/results/models_neon_<date>.csv

Neon's live chunks are loaded once (as the BM25 index does), embedded locally with
each model (cached in backend/.cache, so a rerun is free), and searched with exact
cosine in numpy. Chunking is whatever Neon holds (512/64), so the only difference
between the small and large rows is the model.

Questions: eval/eval_set.json (catalog, Q ids) and eval/web_questions.json (crawled
pages, W ids, target = doc_title). Questions whose target is not in Neon are left
out and listed. Scoring and metrics are the sweep's (strict mode).

Writes eval/results/models_neon_<date>.csv in the sweep's CSV format, so
significance.py reads it directly (labels "512/64 small", "512/64 large",
"512/64 bm25"), and a markdown summary with results per question group.
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

from sweep_chunking import (  # noqa: E402
    ENC, LARGE, METRICS, POOL, RESULTS, SMALL, mean, run_config, score_question,
)

CONFIG = "512/64"           # Neon's chunking
EVAL_SET = BACKEND / "eval" / "eval_set.json"
WEB_QUESTIONS = BACKEND / "eval" / "web_questions.json"
HEADLINE = ["nDCG@10", "MRR@10", "R@1536tok", "CP@1536tok", "R@3072tok"]


def load_questions():
    """Catalog questions (group 'catalog') plus crawled-page questions (their own groups)."""
    qs = []
    for q in json.loads(EVAL_SET.read_text(encoding="utf-8"))["questions"]:
        qs.append({"id": q["id"], "question": q["question"], "relevant": q["relevant"], "group": "catalog"})
    if WEB_QUESTIONS.exists():
        for q in json.loads(WEB_QUESTIONS.read_text(encoding="utf-8"))["questions"]:
            qs.append({"id": q["id"], "question": q["question"], "relevant": [q["doc_title"]],
                       "group": q.get("group", "web").replace("group_", "")})
    else:
        print(f"note: {WEB_QUESTIONS.name} not found; catalog questions only")
    return qs


def bm25_run(index, chunks, questions):
    """BM25 over the same chunks, scored like the dense runs."""
    by_id = {c["chunk_id"]: c for c in chunks}
    out = {}
    for q in questions:
        hits = index.search(q["question"], POOL)
        for h in hits:
            h["tokens"] = by_id[h["chunk_id"]]["tokens"]
        out[q["id"]] = score_question(q, hits, chunks)
    out["_chunks"] = len(chunks)
    return out


def write_csv(path, runs, questions):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["config", "model", "question_id", "first_hit"] + METRICS)
        for model, res in runs.items():
            for q in questions:
                r = res[q["id"]]
                w.writerow([CONFIG, model, q["id"], r["first_hit"] or ""] +
                           [f"{r[m]:.3f}" if isinstance(r[m], float) else r[m] for m in METRICS])


def label(model):
    return model.replace("text-embedding-3-", "")


def group_table(runs, questions, base):
    """Headline metrics per question group, each run against the baseline run."""
    groups = {}
    for q in questions:
        groups.setdefault(q["group"], []).append(q["id"])
    groups = {"all": [q["id"] for q in questions], **groups}
    lines = ["| group | n | run | " + " | ".join(HEADLINE) + " |", "|---|---:|---|" + "---:|" * len(HEADLINE)]
    for g, ids in groups.items():
        for model, res in runs.items():
            sub = {i: res[i] for i in ids}
            bsub = {i: runs[base][i] for i in ids}
            cells = []
            for m in HEADLINE:
                v = mean(sub, m)
                cells.append(f"{v:.3f}" if model == base else f"{v:.3f} ({(v - mean(bsub, m)) * len(ids):+.1f} q)")
            lines.append(f"| {g} | {len(ids)} | {label(model)} | " + " | ".join(cells) + " |")
    return lines


def write_md(path, runs, questions, meta, base, csv_path):
    L = [f"# Model comparison on Neon's chunks: {meta['date']}", ""]
    L += [f"- {k}: {v}" for k, v in meta.items() if k != "date"]
    L += [f"- Changes are against {label(base)}; q = change in questions (change x group size).",
          f"- Significance: `python scripts/significance.py {csv_path.relative_to(BACKEND).as_posix()}`", "",
          "## Results by question group", ""]
    L += group_table(runs, questions, base) + [""]
    L += ["## Rank-1 changes against the baseline", ""]
    for model, res in runs.items():
        if model == base:
            continue
        ids = [q["id"] for q in questions]
        won = [i for i in ids if runs[base][i]["first_hit"] != 1 and res[i]["first_hit"] == 1]
        lost = [i for i in ids if runs[base][i]["first_hit"] == 1 and res[i]["first_hit"] != 1]
        lost_detail = ", ".join(f"{i} (to {res[i]['first_hit'] or '-'})" for i in lost)
        L.append(f"- {label(model)}: newly rank 1 ({len(won)}): {', '.join(won) or 'none'}; "
                 f"lost rank 1 ({len(lost)}): {lost_detail or 'none'}")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def print_summary(runs, questions, base):
    groups = ["all"] + sorted({q["group"] for q in questions}, key=lambda g: (g != "catalog", g))
    ids_by = {g: [q["id"] for q in questions if g == "all" or q["group"] == g] for g in groups}
    try:
        from rich.console import Console
        from rich.table import Table
    except ImportError:
        for g in groups:
            for model, res in runs.items():
                sub = {i: res[i] for i in ids_by[g]}
                print(f"{g:9} {label(model):6} " + "  ".join(f"{m} {mean(sub, m):.3f}" for m in HEADLINE))
        return
    t = Table(title=f"Neon's chunks ({CONFIG}): small vs large vs BM25, against {label(base)}",
              caption="q = change in questions; green/red when at least 2 questions", header_style="bold")
    t.add_column("group")
    t.add_column("run")
    for m in HEADLINE:
        t.add_column(m, justify="right")
    for g in groups:
        ids = ids_by[g]
        for model, res in runs.items():
            row = [f"{g} ({len(ids)})" if model == base else "", label(model)]
            for m in HEADLINE:
                v = mean({i: res[i] for i in ids}, m)
                if model == base:
                    row.append(f"{v:.3f}")
                    continue
                q = (v - mean({i: runs[base][i] for i in ids}, m)) * len(ids)
                color = "green" if q >= 2 else "red" if q <= -2 else "dim"
                row.append(f"{v:.3f} [{color}]({q:+.1f} q)[/{color}]")
            t.add_row(*row, end_section=(model == list(runs)[-1]))
    Console().print(t)


def main():
    p = argparse.ArgumentParser(description="Small vs large (and BM25) on Neon's own chunks.")
    p.add_argument("--no-bm25", action="store_true", help="skip the BM25 run")
    args = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    from eval_retrieval import CachedEmbedder
    from retrieval.bm25 import get_index

    index = get_index(refresh=True)               # loads Neon's live chunks (and refreshes the BM25 cache)
    chunks = [dict(c, tokens=len(ENC.encode(c["text"]))) for c in index.chunks]
    titles = {c["doc_title"] for c in chunks}
    print(f"Neon: {len(chunks):,} chunks from {len(titles):,} documents")

    questions = load_questions()
    missing = [q for q in questions if not set(q["relevant"]) & titles]
    if missing:
        print(f"left out {len(missing)} question(s) whose target is not in Neon: "
              + ", ".join(f"{q['id']} ({q['relevant'][0]})" for q in missing))
    questions = [q for q in questions if q not in missing]
    print(f"{len(questions)} questions: " + ", ".join(
        f"{g} {sum(q['group'] == g for q in questions)}" for g in sorted({q['group'] for q in questions})))

    embedders = {SMALL: CachedEmbedder(SMALL), LARGE: CachedEmbedder(LARGE)}
    runs = {}
    try:
        for model in (SMALL, LARGE):
            runs[model] = run_config("neon", chunks, model, questions, embedders[model])
    finally:
        for e in embedders.values():
            e.save()
    if not args.no_bm25:
        runs["bm25"] = bm25_run(index, chunks, questions)

    print_summary(runs, questions, SMALL)
    stem = RESULTS / f"models_neon_{date.today().isoformat()}"
    meta = {"date": date.today().isoformat(), "corpus": f"Neon, {len(chunks):,} chunks, {len(titles):,} documents",
            "chunking": f"{CONFIG} (as stored)", "questions": len(questions),
            "left out (target not in Neon)": ", ".join(q["id"] for q in missing) or "none",
            "pool": f"top {POOL} chunks per question"}
    csv_path = Path(f"{stem}.csv")
    write_csv(csv_path, runs, questions)
    write_md(Path(f"{stem}.md"), runs, questions, meta, SMALL, csv_path)
    print(f"\nwrote {csv_path.relative_to(BACKEND)} and {stem.relative_to(BACKEND)}.md")
    print(f"next: python scripts/significance.py {csv_path.relative_to(BACKEND).as_posix()}")


if __name__ == "__main__":
    main()
