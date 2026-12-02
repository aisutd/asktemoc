"""Router comparison for Weeks 5 and 6.

Three routers on the same test questions:
  1. TF-IDF + logistic regression (keyword baseline)
  2. text-embedding-3-small + logistic regression (the router classifier)
  3. zero-shot gpt-4o-mini (the prompted baseline)

Trained on batch 1's train rows. Tested on batch 1's frozen test rows, the 55
eval questions (router/data/eval_set_check.csv) and Sahil's web questions with
routes mapped from their groups.

Run from backend:
	python scripts/compare_router.py
"""
import csv
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
from openai import OpenAI
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from retrieval.stats import holm, paired_bootstrap_ci, randomization_test  # noqa: E402

LABELS_CSV = BACKEND / "router" / "data" / "labels_batch1.csv"
EVAL_CHECK_CSV = BACKEND / "router" / "data" / "eval_set_check.csv"
WEB_JSON = BACKEND / "eval" / "web_questions.json"
CACHE = BACKEND / ".cache" / "router_embeddings.json"
RESULTS = BACKEND / "eval" / "results"

ROUTES = ["academics", "housing", "general"]
WEB_GROUP_ROUTE = {
	"graduate": "academics",
	"housing": "housing",
	"money": "general",
	"services": "general",
}
# Hand-checked corrections to the group mapping (Sal, 2026-12-02)
LABEL_OVERRIDES = {
	"W21": ("general", "reporting hazing goes to the Dean of Students, not housing"),
	"W23": ("academics", "admission GPA for the teacher certification program"),
	"W30": ("general", "registration with an instructor permission number is a registrar task"),
	"W48": ("academics", "GPA for liberal arts honors"),
}
ROUTERS = {
	"tfidf": "TF-IDF + LR",
	"embed_lr": "embeddings + LR",
	"gpt": "gpt-4o-mini zero-shot",
}
EMBED_MODEL = "text-embedding-3-small"
LLM_MODEL = "gpt-4o-mini"
PRICE_IN, PRICE_OUT = 0.15, 0.60      # gpt-4o-mini, dollars per million tokens
EMBED_PRICE = 0.02                    # text-embedding-3-small, dollars per million tokens

SYSTEM_PROMPT = """You route questions from UT Dallas students to one of three knowledge sources.
academics: degree programs, majors, minors, certificates, courses, degree requirements, sample degree plans, graduate programs.
housing: on-campus housing, residence halls, campus apartments, housing applications and contracts, move-in and move-out.
general: everything else about UT Dallas, such as tuition and fees, payments, financial aid, scholarships, offices, campus services, IT, health, parking.
Answer with exactly one word: academics, housing or general."""


# ---------- loading ----------

def load_env():
	"""Read backend/.env into the environment without printing anything."""
	env = BACKEND / ".env"
	if not env.exists():
		return
	for line in env.read_text(encoding="utf-8").splitlines():
		line = line.strip()
		if line and not line.startswith("#") and "=" in line:
			key, value = line.split("=", 1)
			os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def read_csv_rows(path):
	if not path.exists():
		sys.exit(f"missing {path}")
	with open(path, encoding="utf-8", newline="") as f:
		return list(csv.DictReader(f))


def pick(row, *keys):
	"""First non-empty value among keys, so small column-name differences don't break loading."""
	for k in keys:
		if row.get(k):
			return row[k]
	sys.exit(f"none of {keys} found; columns are {list(row)}")


def load_web():
	data = json.loads(WEB_JSON.read_text(encoding="utf-8"))
	items = data["questions"] if isinstance(data, dict) else data
	out = []
	for q in items:
		group = pick(q, "group", "category").removeprefix("group_")
		if group not in WEB_GROUP_ROUTE:
			sys.exit(f"web group {group!r} has no route in WEB_GROUP_ROUTE")
		out.append({
			"id": pick(q, "id"),
			"query": pick(q, "question", "query", "text"),
			"label": LABEL_OVERRIDES.get(pick(q, "id"), (WEB_GROUP_ROUTE[group],))[0],
			"group": group,
		})
	return out


# ---------- models ----------

def embed(client, texts, cache):
	missing = [t for t in dict.fromkeys(texts) if t not in cache]
	for i in range(0, len(missing), 100):
		batch = missing[i:i + 100]
		resp = client.embeddings.create(model=EMBED_MODEL, input=batch)
		for text, item in zip(batch, resp.data):
			cache[text] = item.embedding
	return np.array([cache[t] for t in texts])


def time_embedding_calls(client, texts):
	"""Real, uncached API calls: what the router would add per question in production."""
	ms = []
	for t in texts:
		start = time.perf_counter()
		client.embeddings.create(model=EMBED_MODEL, input=[t])
		ms.append((time.perf_counter() - start) * 1000)
	return ms


def llm_route(client, query):
	start = time.perf_counter()
	resp = client.chat.completions.create(
		model=LLM_MODEL,
		temperature=0,
		max_tokens=5,
		messages=[
			{"role": "system", "content": SYSTEM_PROMPT},
			{"role": "user", "content": query},
		],
	)
	ms = (time.perf_counter() - start) * 1000
	raw = (resp.choices[0].message.content or "").strip().lower()
	label = next((r for r in ROUTES if r in raw), None)
	return label, raw, ms, resp.usage.prompt_tokens, resp.usage.completion_tokens


# ---------- reporting ----------

def score(y, p):
	present = [r for r in ROUTES if r in set(y)]
	return {
		"accuracy": accuracy_score(y, p),
		"macro_f1": f1_score(y, p, labels=present, average="macro", zero_division=0),
		"correct": int(sum(a == b for a, b in zip(y, p))),
	}


def confusion_md(y, p):
	cm = confusion_matrix(y, p, labels=ROUTES)
	lines = ["| true \\ predicted | " + " | ".join(ROUTES) + " |",
			 "|---|" + "---:|" * len(ROUTES)]
	for route, row in zip(ROUTES, cm):
		lines.append(f"| {route} | " + " | ".join(str(x) for x in row) + " |")
	return "\n".join(lines)


def pct(values, q):
	return float(np.percentile(values, q)) if values else float("nan")


def main():
	load_env()
	client = OpenAI()

	batch1 = read_csv_rows(LABELS_CSV)
	train = [r for r in batch1 if r["split"] == "train"]
	frozen = [{"id": r["id"], "query": r["query"], "label": r["label"]}
			  for r in batch1 if r["split"] == "test"]
	eval55 = [{"id": pick(r, "id", "qid"), "query": pick(r, "query", "question"),
			   "label": pick(r, "label", "route")}
			  for r in read_csv_rows(EVAL_CHECK_CSV)]
	web = load_web()
	sets = {f"frozen {len(frozen)}": frozen, f"eval {len(eval55)}": eval55, f"web {len(web)}": web}

	print(f"train: {len(train)} rows", {r: sum(t['label'] == r for t in train) for r in ROUTES})
	for name, items in sets.items():
		print(f"{name}:", {r: sum(q['label'] == r for q in items) for r in ROUTES})

	train_text = [r["query"] for r in train]
	train_y = [r["label"] for r in train]

	tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
	tf_clf = LogisticRegression(max_iter=2000, class_weight="balanced")
	tf_clf.fit(tfidf.fit_transform(train_text), train_y)

	cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
	emb_clf = LogisticRegression(max_iter=2000, class_weight="balanced")
	emb_clf.fit(embed(client, train_text, cache), train_y)

	preds, llm_raw = {}, {}
	latency = {k: [] for k in ROUTERS}
	tokens_in = tokens_out = llm_calls = unparsed = 0

	for name, items in sets.items():
		texts = [q["query"] for q in items]
		vecs = embed(client, texts, cache)
		p = {k: [] for k in ROUTERS}
		raws = []
		for text, vec in zip(texts, vecs):
			start = time.perf_counter()
			p["tfidf"].append(tf_clf.predict(tfidf.transform([text]))[0])
			latency["tfidf"].append((time.perf_counter() - start) * 1000)

			start = time.perf_counter()
			p["embed_lr"].append(emb_clf.predict(vec.reshape(1, -1))[0])
			latency["embed_lr"].append((time.perf_counter() - start) * 1000)

			label, raw, ms, t_in, t_out = llm_route(client, text)
			if label is None:
				unparsed += 1
				label = "general"
			p["gpt"].append(label)
			raws.append(raw)
			latency["gpt"].append(ms)
			tokens_in += t_in
			tokens_out += t_out
			llm_calls += 1
		preds[name], llm_raw[name] = p, raws
		print(f"{name}: done")

	CACHE.parent.mkdir(exist_ok=True)
	CACHE.write_text(json.dumps(cache), encoding="utf-8")

	embed_ms = time_embedding_calls(client, [q["query"] for q in frozen])

	# ----- report -----
	today = date.today().isoformat()
	RESULTS.mkdir(parents=True, exist_ok=True)
	md = [f"# Router comparison: {today}", "",
		  f"- Training: batch 1 train rows ({len(train)}); batch 2 not labeled (left for after the demo).",
		  "- Classifiers: logistic regression, `class_weight=balanced`, default C=1.0, no tuning.",
		  f"- Embeddings: `{EMBED_MODEL}`. Prompted baseline: `{LLM_MODEL}`, temperature 0, no examples.",
		  f"- Web questions: routes mapped from Sahil's groups: {WEB_GROUP_ROUTE}.",
		  f"- Label overrides after hand check: {', '.join(f'{k} -> {v[0]} ({v[1]})' for k, v in LABEL_OVERRIDES.items())}.",
		  "- Significance: paired randomization test on per-question correctness, 10,000 resamples, "
		  "Holm across the 3 router pairs within each test set. * = Holm p < 0.05.",
		  f"- Unparseable `{LLM_MODEL}` answers (counted as general): {unparsed}.", ""]

	for name, items in sets.items():
		y = [q["label"] for q in items]
		md += [f"## Test set: {name}", "",
			   "| router | accuracy | macro-F1 | correct |", "|---|---:|---:|---:|"]
		correct = {}
		for key, label in ROUTERS.items():
			s = score(y, preds[name][key])
			correct[key] = np.array([a == b for a, b in zip(y, preds[name][key])], dtype=float)
			md.append(f"| {label} | {s['accuracy']:.3f} | {s['macro_f1']:.3f} | {s['correct']} / {len(y)} |")
		md.append("")

		pairs = [("embed_lr", "tfidf"), ("embed_lr", "gpt"), ("tfidf", "gpt")]
		diffs = [correct[a] - correct[b] for a, b in pairs]
		pvals = [randomization_test(d) for d in diffs]
		adjusted = holm(pvals)
		md += ["| A vs B | accuracy difference | 95% interval | p | Holm p |", "|---|---:|---:|---:|---:|"]
		for (a, b), d, pv, adj in zip(pairs, diffs, pvals, adjusted):
			lo, hi = paired_bootstrap_ci(d)
			star = " *" if adj < 0.05 else ""
			md.append(f"| {ROUTERS[a]} vs {ROUTERS[b]}{star} | {d.mean():+.3f} | "
					  f"[{lo:+.3f}, {hi:+.3f}] | {pv:.3f} | {adj:.3f} |")
		md.append("")

		for key, label in ROUTERS.items():
			md += [f"**{label}**", "", confusion_md(y, preds[name][key]), ""]

	per_1000 = (tokens_in / llm_calls * PRICE_IN + tokens_out / llm_calls * PRICE_OUT) / 1e6 * 1000
	md += ["## Latency and cost per question", "",
		   "| router | p50 ms | p95 ms | cost per 1,000 questions |", "|---|---:|---:|---:|",
		   f"| {ROUTERS['tfidf']} | {pct(latency['tfidf'], 50):.2f} | {pct(latency['tfidf'], 95):.2f} | about $0 |",
		   f"| {ROUTERS['embed_lr']} (prediction only) | {pct(latency['embed_lr'], 50):.2f} | "
		   f"{pct(latency['embed_lr'], 95):.2f} | about $0 |",
		   f"| embedding API call it needs ({len(embed_ms)} timed) | {pct(embed_ms, 50):.0f} | "
		   f"{pct(embed_ms, 95):.0f} | about ${15 * EMBED_PRICE / 1e6 * 1000:.4f} |",
		   f"| {ROUTERS['gpt']} | {pct(latency['gpt'], 50):.0f} | {pct(latency['gpt'], 95):.0f} | ${per_1000:.4f} |",
		   "",
		   "The embedding call is only extra if retrieval embeds the question with a different model; "
		   "with small in Neon the router can reuse retrieval's vector.", ""]

	web_name = f"web {len(web)}"
	suspects = [(q, preds[web_name]["gpt"][i]) for i, q in enumerate(web)
				if len({preds[web_name][k][i] for k in ROUTERS}) == 1
				and preds[web_name]["gpt"][i] != q["label"]]
	md += ["## Web questions to check by hand", "",
		   "All three routers agree with each other but not with the mapped label, "
		   "so the label may be the problem.", ""]
	if suspects:
		md += ["| id | group | mapped | all three say | question |", "|---|---|---|---|---|"]
		md += [f"| {q['id']} | {q['group']} | {q['label']} | {pred} | {q['query']} |" for q, pred in suspects]
	else:
		md.append("None.")
	md.append("")

	md_path = RESULTS / f"router_compare_{today}.md"
	md_path.write_text("\n".join(md), encoding="utf-8")

	csv_path = RESULTS / f"router_predictions_{today}.csv"
	with open(csv_path, "w", encoding="utf-8", newline="") as f:
		w = csv.writer(f)
		w.writerow(["set", "id", "query", "label", "tfidf", "embed_lr", "gpt", "gpt_raw"])
		for name, items in sets.items():
			for i, q in enumerate(items):
				w.writerow([name, q["id"], q["query"], q["label"],
							preds[name]["tfidf"][i], preds[name]["embed_lr"][i],
							preds[name]["gpt"][i], llm_raw[name][i]])

	print(f"wrote {md_path.relative_to(BACKEND)} and {csv_path.relative_to(BACKEND)}")


if __name__ == "__main__":
	main()