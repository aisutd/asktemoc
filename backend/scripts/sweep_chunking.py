"""
Chunk-size sweep over the local corpus, plus a sanity check against Neon.

	python scripts/sweep_chunking.py --dry-run       # chunk counts and cost, no API calls
	python scripts/sweep_chunking.py                 # embed (cached) and score every config
	python scripts/sweep_chunking.py --large         # also 512/64 with text-embedding-3-large
	python scripts/sweep_chunking.py --neon-check    # embed Neon's own chunks, compare with run 2

Corpus: corpus_prep.prepare_documents(), documents under MIN_WORDS skipped (as
embed_pipeline.py does), chunked with tiktoken cl100k_base at each (size,
overlap), then identical chunks merged: across all documents, in corpus_prep
order, the first document containing a chunk keeps it.

Search: exact cosine in numpy over cached chunk vectors (backend/.cache/, gitignored),
top POOL chunks per question, query embeddings shared with eval_retrieval.py.

Scoring (strict mode, eval/eval_set.json): document-level nDCG@10, MRR@10,
Recall@5/@10; and what generation receives under a token budget (recall and
context precision within 1,500 and 2,500 tokens), so chunk sizes are compared on
equal context, not equal chunk counts. Every config is compared with local
512/64, the setting Neon uses. Results: eval/results/sweep_<date>.{md,csv}.
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

import tiktoken

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

import corpus_prep  # noqa: E402
from corpus_prep import prepare_documents, text_hash  # noqa: E402

ENC = tiktoken.get_encoding("cl100k_base")
CONFIGS = [(256, 32), (384, 48), (512, 64), (768, 96), (1024, 128)]
BASELINE = (512, 64)
MIN_WORDS = 30          # same filter as embed_pipeline.py
POOL = 50               # chunks retrieved per question
# Token budgets that every chunk size divides into evenly (1536 = 3 x 512 = 2 x 768 = 6 x 256 =
# 4 x 384; 3072 = 6 x 512 = 4 x 768 = 3 x 1024), so no size is cut short by a budget edge.
TOKEN_BUDGETS = (1536, 3072)
CHUNK_COUNTS = (3, 5)    # fixed-count budgets, comparable with the eval_retrieval.py run tables
WATCH = ("Q10", "Q14", "Q18", "Q22", "Q45", "Q46", "Q48", "Q49", "Q50", "Q54")
SMALL, LARGE = "text-embedding-3-small", "text-embedding-3-large"
PRICE = {SMALL: 0.02, LARGE: 0.13}  # USD per 1M tokens
EVAL_SET = BACKEND / "eval" / "eval_set.json"
RESULTS = BACKEND / "eval" / "results"
CACHE_DIR = BACKEND / ".cache"


def chunk_text(text, size, overlap):
	"""Same token windows as embed_pipeline.chunk_text, with size/overlap as arguments."""
	tokens = ENC.encode(text)
	chunks, start = [], 0
	while start < len(tokens):
		end = min(start + size, len(tokens))
		chunks.append(ENC.decode(tokens[start:end]))
		if end == len(tokens):
			break
		start += size - overlap
	return chunks


def load_documents(corpus_dir=None, web_dir=None):
	"""Documents to chunk. corpus_dir / web_dir override corpus_prep's folders."""
	if corpus_dir:
		corpus_prep.CORPUS_DIR = Path(corpus_dir).resolve()
	if web_dir:
		corpus_prep.WEB_DIR = Path(web_dir).resolve()
	docs, _, _ = prepare_documents()
	return [d for d in docs if len(d["text"].split()) >= MIN_WORDS]


def build_chunks(docs, size, overlap):
	"""Chunks for one config, identical chunks merged. Returns (chunks, merged_count)."""
	seen, out, merged = set(), [], 0
	for d in docs:
		for i, text in enumerate(chunk_text(d["text"], size, overlap)):
			h = text_hash(text)
			if h in seen:
				merged += 1
				continue
			seen.add(h)
			out.append({"chunk_id": f"{size}/{overlap}:{d['title']}:{i}", "doc_title": d["title"],
						"chunk_index": i, "text": text, "tokens": len(ENC.encode(text))})
	return out, merged


def dry_run(docs):
	print(f"{'config':>9} {'docs':>5} {'chunks':>7} {'merged':>7} {'tokens':>9} "
		  f"{'avg tok':>8} {'small $':>8} {'large $':>8}")
	for size, overlap in CONFIGS:
		chunks, merged = build_chunks(docs, size, overlap)
		tokens = sum(c["tokens"] for c in chunks)
		n_docs = len({c["doc_title"] for c in chunks})
		print(f"{size:>4}/{overlap:<4} {n_docs:>5} {len(chunks):>7} {merged:>7} {tokens:>9,} "
			  f"{tokens / len(chunks):>8.0f} {tokens / 1e6 * PRICE[SMALL]:>8.4f} "
			  f"{tokens / 1e6 * PRICE[LARGE]:>8.4f}")


# -- scoring -------------------------------------------------------------------

def ideal_context(q, chunks, budget=None, count=None):
	"""
	Best possible context precision for one question: fill the budget with the
	target documents' chunks first (largest first, so the most target text fits),
	then other chunks of this config (largest first, so as few as possible are
	needed). Depends only on how the config chunked the corpus.
	"""
	from retrieval.evaluate import take_tokens
	targets = set(q["relevant"])
	mine = sorted((c for c in chunks if c["doc_title"] in targets), key=lambda c: -c["tokens"])
	# once the targets run out, the rest of the budget holds ordinary chunks of this config
	others = sorted((c for c in chunks if c["doc_title"] not in targets), key=lambda c: -c["tokens"])
	order = mine + others
	sent = order[:count] if count else take_tokens(order, budget)
	return sum(c["doc_title"] in targets for c in sent) / len(sent)


def score_question(q, hits, chunks):
	"""All sweep metrics for one question from its ranked chunk hits."""
	from retrieval.evaluate import doc_ranking, ndcg, score, strict_classes, take_tokens
	classes = strict_classes(q["relevant"])
	ranking = [d["doc_title"] for d in doc_ranking(hits)]
	s10 = score(ranking, q["relevant"], classes, 10)
	row = {
		"nDCG@10": ndcg(ranking, q["relevant"], classes, 10),
		"MRR@10": s10["rr"],
		"R@5": score(ranking, q["relevant"], classes, 5)["recall"],
		"R@10": s10["recall"],
		"first_hit": s10["relevant"][0]["rank"] if s10["relevant"] else None,
	}
	for b in TOKEN_BUDGETS:
		sent = take_tokens(hits, b)
		sb = score([h["doc_title"] for h in sent], q["relevant"], classes, len(sent))
		row[f"R@{b}tok"] = sb["recall"]
		row[f"CP@{b}tok"] = sb["precision"]
		row[f"chunks@{b}tok"] = len(sent)
		row[f"CPmax@{b}tok"] = ideal_context(q, chunks, budget=b)
	for k in CHUNK_COUNTS:
		sk = score([h["doc_title"] for h in hits], q["relevant"], classes, k)
		row[f"R@{k}chunks"] = sk["recall"]
		row[f"CP@{k}chunks"] = sk["precision"]
		row[f"CPmax@{k}chunks"] = ideal_context(q, chunks, count=k)
	return row


METRICS = (["nDCG@10", "MRR@10", "R@5", "R@10"]
		   + [f"{m}@{b}tok" for b in TOKEN_BUDGETS for m in ("R", "CP", "CPmax", "chunks")]
		   + [f"{m}@{k}chunks" for k in CHUNK_COUNTS for m in ("R", "CP", "CPmax")])

def cache_file(name, model):
	"""Where one config's chunk vectors are cached, e.g. .cache/sweep_text-embedding-3-large_768-96.npz."""
	return CACHE_DIR / f"sweep_{model}_{name.replace('/', '-')}.npz"


def search(index, by_id, query_vec, k=POOL):
	"""Top-k chunks for one query vector, each with its token count attached."""
	hits = index.search(query_vec, k)
	for h in hits:
		h["tokens"] = by_id[h["chunk_id"]]["tokens"]
	return hits

def run_config(name, chunks, model, questions, embed_query):
	"""Embed chunks (cached), search every question, return {question_id: metrics}."""
	from retrieval.local_dense import embed_chunks, load_index
	path = cache_file(name, model)
	new = embed_chunks(chunks, model=model, path=path,
					   on_batch=lambda done, total: print(f"  embedding {name} {short(model)}: "
														 f"{done}/{total}", end="\r", flush=True))
	status = f"embedded {new} new" if new else "all cached"
	print(f"  {name:>9} {short(model):5}  {len(chunks):5} chunks ({status})".ljust(60))
	index = load_index(chunks, model=model, path=path)
	by_id = {c["chunk_id"]: c for c in chunks}
	out = {}
	for q in questions:
		hits = search(index, by_id, embed_query(q["question"]))
		out[q["id"]] = score_question(q, hits, chunks)
	out["_chunks"] = len(chunks)
	return out


def mean(results, metric):
	vals = [r[metric] for k, r in results.items() if not k.startswith("_")]
	return sum(vals) / len(vals)


def short(model):
	return model.replace("text-embedding-3-", "")


def console():
	"""A rich console if rich is installed, else None (plain text fallback)."""
	try:
		from rich.console import Console
		return Console()
	except ImportError:
		return None


def change_text(d, n, threshold=2.0):
	"""Change as '+0.035 (+1.9 q)', colored when at least `threshold` questions."""
	q = d * n
	t = f"{d:+.3f} ({q:+.1f} q)"
	if abs(q) >= threshold:
		return f"[green]{t}[/green]" if d > 0 else f"[red]{t}[/red]"
	return f"[dim]{t}[/dim]"


def print_summary(runs, n):
	"""End-of-sweep table: every config against the 512/64 small baseline."""
	base_key = (f"{BASELINE[0]}/{BASELINE[1]}", SMALL)
	base = runs[base_key]
	b1, b2 = TOKEN_BUDGETS
	cols = [("nDCG@10", "nDCG@10"), ("MRR@10", "MRR@10"),
			(f"R@{b1}tok", f"recall\n{b1} tok"), (f"CP@{b1}tok", f"ctx prec\n{b1} tok"),
			(f"R@{b2}tok", f"recall\n{b2} tok"), (f"CP@{b2}tok", f"ctx prec\n{b2} tok")]
	c = console()
	if c is None:
		print("\nconfig     model   " + "  ".join(f"{m:>18}" for m, _ in cols))
		for (name, model), res in runs.items():
			cells = []
			for m, _ in cols:
				v = mean(res, m)
				cells.append(f"{v:.3f}".rjust(18) if (name, model) == base_key
							 else f"{v:.3f} {(v - mean(base, m)) * n:+.1f}q".rjust(18))
			print(f"{name:10} {short(model):7} " + "  ".join(cells))
		return
	from rich.table import Table
	t = Table(title=f"Chunk-size sweep: every config against 512/64 small ({n} questions)",
			  caption="q = change in questions; green/red when at least 2 questions", header_style="bold")
	t.add_column("config", style="bold")
	t.add_column("model")
	t.add_column("chunks", justify="right")
	for _, label in cols:
		t.add_column(label, justify="right")
	for (name, model), res in runs.items():
		is_base = (name, model) == base_key
		row = [name + (" (baseline)" if is_base else ""), short(model), str(res["_chunks"])]
		for m, _ in cols:
			v = mean(res, m)
			row.append(f"{v:.3f}" if is_base else f"{v:.3f}\n{change_text(v - mean(base, m), n)}")
		t.add_row(*row, end_section=True)
	c.print(t)


# -- report --------------------------------------------------------------------

def write_reports(runs, questions, meta):
	RESULTS.mkdir(parents=True, exist_ok=True)
	stem = RESULTS / f"sweep_{meta['date']}"
	with open(f"{stem}.csv", "w", newline="", encoding="utf-8") as f:
		w = csv.writer(f)
		w.writerow(["config", "model", "question_id", "first_hit"] + METRICS)
		for (name, model), res in runs.items():
			for q in questions:
				r = res[q["id"]]
				w.writerow([name, model, q["id"], r["first_hit"] or ""] +
						   [f"{r[m]:.3f}" if isinstance(r[m], float) else r[m] for m in METRICS])

	n = len(questions)
	base_key = (f"{BASELINE[0]}/{BASELINE[1]}", SMALL)
	base = runs[base_key]
	lines = [f"# Chunk-size sweep: {meta['date']}", ""]
	lines += [f"- {k}: {v}" for k, v in meta.items() if k != "date"]
	lines += [f"- Questions: {n} from `eval/eval_set.json`; strict mode",
			  f"- Changes are against {base_key[0]} small. q = change in questions (change x {n}).", ""]
	head_metrics = ["nDCG@10", "MRR@10", "R@5", "R@10"]
	budget_metrics = [f"{m}@{b}tok" for b in TOKEN_BUDGETS for m in ("R", "CP")]
	for title, ms in (("Document ranking", head_metrics),
					  ("What generation receives (token budgets)", budget_metrics)):
		lines += [f"## {title}", "", "| config | model | " + " | ".join(ms) + " |",
				  "|---|---|" + "---:|" * len(ms)]
		for (name, model), res in runs.items():
			cells = []
			for m in ms:
				v, d = mean(res, m), mean(res, m) - mean(base, m)
				cells.append(f"{v:.3f}" if (name, model) == base_key else f"{v:.3f} ({d * n:+.1f} q)")
			lines.append(f"| {name} | {short(model)} | " + " | ".join(cells) + " |")
		lines.append("")
	lines += ["## Context precision against its best possible", "",
			  "Best possible = every slot filled with target chunks, given how this config "
			  "chunked the targets. It differs by chunk size, so compare the share, not only the raw value.", "",
			  "| config | model | " + " | ".join(f"CP / best @{b} tok" for b in TOKEN_BUDGETS) + " |",
			  "|---|---|" + "---:|" * len(TOKEN_BUDGETS)]
	for (name, model), res in runs.items():
		cells = [f"{mean(res, f'CP@{b}tok'):.3f} / {mean(res, f'CPmax@{b}tok'):.3f} "
				 f"({mean(res, f'CP@{b}tok') / mean(res, f'CPmax@{b}tok'):.0%})" for b in TOKEN_BUDGETS]
		lines.append(f"| {name} | {short(model)} | " + " | ".join(cells) + " |")
	lines += ["", "## Fixed chunk counts (comparable with the eval_retrieval.py run tables)", "",
			  "| config | model | " + " | ".join(f"{m}@{k} chunks" for k in CHUNK_COUNTS for m in ("R", "CP")) + " |",
			  "|---|---|" + "---:|" * (2 * len(CHUNK_COUNTS))]
	for (name, model), res in runs.items():
		lines.append(f"| {name} | {short(model)} | " + " | ".join(
			f"{mean(res, f'{m}@{k}chunks'):.3f}" for k in CHUNK_COUNTS for m in ("R", "CP")) + " |")
	lines += ["", "Average chunks sent within each budget:", "",
			  "| config | " + " | ".join(f"{b} tokens" for b in TOKEN_BUDGETS) + " |",
			  "|---|" + "---:|" * len(TOKEN_BUDGETS)]
	for (name, model), res in runs.items():
		lines.append(f"| {name} {short(model)} | " +
					 " | ".join(f"{mean(res, f'chunks@{b}tok'):.1f}" for b in TOKEN_BUDGETS) + " |")
	lines += ["", "## Watched questions: rank of first relevant document (top 10, - = none)", "",
			  "| config | " + " | ".join(WATCH) + " |", "|---|" + "---:|" * len(WATCH)]
	for (name, model), res in runs.items():
		lines.append(f"| {name} {short(model)} | " +
					 " | ".join(str(res[w]["first_hit"] or "-") if w in res else "" for w in WATCH) + " |")
	lines += ["", "## Rank-1 changes against the baseline", ""]
	for (name, model), res in runs.items():
		if (name, model) == base_key:
			continue
		qs = [q for q in res if not q.startswith("_")]
		lost = [q for q in qs if base[q]["first_hit"] == 1 and res[q]["first_hit"] != 1]
		won = [q for q in qs if base[q]["first_hit"] != 1 and res[q]["first_hit"] == 1]
		lines.append(f"- {name} {short(model)}: newly rank 1: {', '.join(won) or 'none'}; "
					 f"lost rank 1: {', '.join(lost) or 'none'}")
	md = Path(f"{stem}.md")
	md.write_text("\n".join(lines) + "\n", encoding="utf-8")
	return md, Path(f"{stem}.csv")


# -- modes ---------------------------------------------------------------------

def neon_check(questions, embed_query, run_csv):
	"""Embed Neon's own chunks locally, search them, compare per question with a Neon eval CSV."""
	from retrieval.bm25 import get_index
	chunks = [dict(c, tokens=len(ENC.encode(c["text"]))) for c in get_index(refresh=True).chunks]
	print(f"Neon: {len(chunks)} chunks from {len({c['doc_title'] for c in chunks})} documents")
	res = run_config("neon", chunks, SMALL, questions, embed_query)
	qs = [q for q in res if not q.startswith("_")]
	rows = {r["question_id"]: r for r in csv.DictReader(open(run_csv, encoding="utf-8"))
			if r["method"] == "dense" and r["mode"] == "strict"}
	same = [q for q in qs if str(res[q]["first_hit"] or "") == (rows[q]["first_hit_rank_at_10"] or "")]
	metrics = [("MRR@10", "MRR@10"), ("R@5", "Recall@5"), ("R@10", "Recall@10"),
			   ("R@3chunks", "Recall, 3 chunks"), ("R@5chunks", "Recall, 5 chunks"),
			   ("CP@3chunks", "Context precision, 3 chunks"), ("CP@5chunks", "Context precision, 5 chunks")]
	vals = [(label, mean(res, m), sum(float(rows[q][m]) for q in qs) / len(qs)) for m, label in metrics]
	worst = max(abs(a - b) for _, a, b in vals)
	ok = len(same) >= len(qs) - 3 and worst <= 0.02
	diff = [f"{q} {rows[q]['first_hit_rank_at_10'] or '-'} -> {res[q]['first_hit'] or '-'}"
			for q in qs if q not in same]
	c = console()
	if c is None:
		print(f"\nfirst-hit rank identical to {Path(run_csv).name}: {len(same)} of {len(qs)} questions")
		for label, a, b in vals:
			print(f"  {label:28} local {a:.3f}   Neon {b:.3f}   diff {a - b:+.3f}")
		if diff:
			print("  differing (Neon -> local): " + ", ".join(diff))
		print("PASS" if ok else "CHECK: local search does not reproduce the Neon run")
		return
	from rich.table import Table
	t = Table(title=f"Neon check: local search over Neon's chunks vs {Path(run_csv).name}",
			  header_style="bold")
	t.add_column("metric")
	t.add_column("local", justify="right")
	t.add_column("Neon run", justify="right")
	t.add_column("diff", justify="right")
	for label, a, b in vals:
		d = a - b
		t.add_row(label, f"{a:.3f}", f"{b:.3f}",
				  f"[dim]{d:+.3f}[/dim]" if abs(d) < 0.005 else f"[yellow]{d:+.3f}[/yellow]")
	c.print(t)
	c.print(f"first-hit rank identical: [bold]{len(same)} of {len(qs)}[/bold] questions"
			+ (f"; differing (Neon -> local): {', '.join(diff)}" if diff else ""))
	c.print("[bold green]PASS[/bold green]: local search and scoring reproduce production" if ok else
			"[bold red]CHECK[/bold red]: local results differ from the Neon run; investigate before the sweep")


def parse_large_configs(values, large_flag):
	"""
	Configs to run with the large model, from --large-configs and --large.
	"all" means every config; otherwise each value is SIZE/OVERLAP, e.g. 512/64.
	--large on its own keeps its old meaning: 512/64 only.
	"""
	chosen = [BASELINE] if large_flag else []
	if not values:
		return chosen
	if values == ["all"]:
		return list(CONFIGS)
	for v in values:
		try:
			size, overlap = (int(x) for x in v.split("/"))
		except ValueError:
			sys.exit(f"--large-configs: {v!r} should look like 512/64, or be the word all")
		if (size, overlap) not in CONFIGS:
			known = ", ".join(f"{s}/{o}" for s, o in CONFIGS)
			sys.exit(f"--large-configs: {v} is not a sweep config (choose from {known})")
		if (size, overlap) not in chosen:
			chosen.append((size, overlap))
	return chosen


def main():
	p = argparse.ArgumentParser(description="Chunk-size sweep over the local corpus.")
	p.add_argument("--dry-run", action="store_true", help="print chunk counts and cost, no API calls")
	p.add_argument("--large", action="store_true", help="also run 512/64 with text-embedding-3-large")
	p.add_argument("--large-configs", nargs="+", metavar="CONFIG",
				help='configs to also run with text-embedding-3-large: "all", or e.g. 512/64 768/96')
	p.add_argument("--neon-check", action="store_true",
				   help="embed Neon's chunks locally and compare with --run-csv (no sweep)")
	p.add_argument("--run-csv", default=str(RESULTS / "retrieval_eval_2026-11-18_run2.csv"),
				   help="eval CSV from a Neon run to compare the check against")
	p.add_argument("--corpus-dir", help="catalog folder to read (default: corpus_prep.CORPUS_DIR)")
	p.add_argument("--web-dir", help="Crawl4AI folder to read (default: corpus_prep.WEB_DIR)")
	args = p.parse_args()
	sys.stdout.reconfigure(encoding="utf-8", errors="replace")
	large_configs = parse_large_configs(args.large_configs, args.large)

	if args.dry_run:
		docs = load_documents(args.corpus_dir, args.web_dir)
		print(f"catalog: {corpus_prep.CORPUS_DIR}\nweb:     {corpus_prep.WEB_DIR}")
		print(f"{len(docs)} documents after the {MIN_WORDS}-word filter\n")
		dry_run(docs)
		return

	from eval_retrieval import CachedEmbedder
	questions = json.loads(EVAL_SET.read_text(encoding="utf-8"))["questions"]
	embedders = {SMALL: CachedEmbedder(SMALL)}
	if large_configs:
		embedders[LARGE] = CachedEmbedder(LARGE)
	try:
		if args.neon_check:
			neon_check(questions, embedders[SMALL], args.run_csv)
			return
		docs = load_documents(args.corpus_dir, args.web_dir)
		print(f"catalog: {corpus_prep.CORPUS_DIR}\n{len(docs)} documents, {len(questions)} questions\n")
		plan = [((s, o), SMALL) for s, o in CONFIGS] + [(c, LARGE) for c in large_configs]		
		runs = {}
		for (size, overlap), model in plan:
			chunks, _ = build_chunks(docs, size, overlap)
			name = f"{size}/{overlap}"
			runs[name, model] = run_config(name, chunks, model, questions, embedders[model])
	finally:
		for e in embedders.values():
			e.save()
	try:
		corpus = corpus_prep.CORPUS_DIR.relative_to(BACKEND.parent).as_posix()
	except ValueError:
		corpus = str(corpus_prep.CORPUS_DIR)
	meta = {"date": date.today().isoformat(), "corpus": corpus, "documents": len(docs),
			"pool": f"top {POOL} chunks per question"}
	print_summary(runs, len(questions))
	md, csv_path = write_reports(runs, questions, meta)
	print(f"\nwrote {md.relative_to(BACKEND)} and {csv_path.relative_to(BACKEND)}")


if __name__ == "__main__":
	main()
