"""Draw the retrieval and router result figures for the docs and EVAL_REPORT.md.

Reads the result CSVs in eval/results (no search, no API calls) and writes six
PNGs to docs/retrieval/figures. Significance intervals use retrieval/stats.py,
the same method as scripts/significance.py, so the numbers match its reports.

Run from backend:
    python scripts/plot_results.py
    python scripts/plot_results.py --models eval/results/models_neon_2026-12-02.csv \
        --sweep eval/results/sweep_2026-12-02.csv \
        --router eval/results/router_predictions_2026-12-02.csv
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from retrieval.stats import holm, paired_bootstrap_ci, randomization_test  # noqa: E402

RESULTS = BACKEND / "eval" / "results"
WEB_JSON = BACKEND / "eval" / "web_questions.json"
OUT = BACKEND.parent / "docs" / "retrieval" / "figures"

# Colors (validated categorical palette, light mode) and text inks
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
RUN_COLOR = {"small": BLUE, "large": ORANGE, "bm25": AQUA}
RUN_NAME = {"small": "small (locked)", "large": "large", "bm25": "BM25 (keywords)"}

METRIC_NAME = {
    "nDCG@10": "nDCG@10",
    "MRR@10": "MRR@10",
    "R@1536tok": "Recall, 1,536 tok",
    "R@3072tok": "Recall, 3,072 tok",
    "CP@1536tok": "Context precision, 1,536 tok",
    "CP@3072tok": "Context precision, 3,072 tok",
}
HEADLINE = ["nDCG@10", "R@1536tok"]
SIZES = ["256/32", "384/48", "512/64", "768/96", "1024/128"]
GROUPS = ["catalog", "graduate", "housing", "money", "services"]
ROUTES = ["academics", "housing", "general"]
ROUTERS = {"tfidf": "TF-IDF + LR", "embed_lr": "embeddings + LR", "gpt": "gpt-4o-mini"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT,
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT,
    "axes.edgecolor": GRID, "figure.facecolor": "white", "savefig.facecolor": "white",
})


# ---------- loading ----------

def short(model):
    return model.replace("text-embedding-3-", "")


def load(path):
    """{(config, model short name): {question_id: {metric: value}}}"""
    runs = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (r["config"], short(r["model"]))
            runs.setdefault(key, {})[r["question_id"]] = {
                m: float(r[m]) for m in METRIC_NAME if m in r}
    return runs


def question_groups():
    data = json.loads(WEB_JSON.read_text(encoding="utf-8"))
    items = data["questions"] if isinstance(data, dict) else data
    groups = {q["id"]: q["group"].removeprefix("group_") for q in items}
    return lambda qid: "catalog" if qid.startswith("Q") else groups.get(qid, "other")


def mean(run, metric, ids=None):
    ids = ids or list(run)
    return float(np.mean([run[q][metric] for q in ids]))


def compare(a, b, metric):
    """a minus b, question by question: mean, 95% interval, p."""
    # Same question order as scripts/significance.py, so the resampling (and so
    # the intervals and p-values) match its reports exactly.
    qs = sorted(b, key=lambda q: int(q[1:]))
    d = [a[q][metric] - b[q][metric] for q in qs]
    lo, hi = paired_bootstrap_ci(d)
    return {"n": len(qs), "diff": float(np.mean(d)), "lo": lo, "hi": hi,
            "p": randomization_test(d)}


# ---------- drawing helpers ----------

def tidy(ax, grid_axis="x"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def title(fig, main, sub):
    fig.text(0.02, 0.97, main, fontsize=14, weight="bold", va="top")
    fig.text(0.02, 0.915, sub, fontsize=10, color=TEXT2, va="top")


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=180)
    plt.close(fig)
    print("wrote", (OUT / name).relative_to(BACKEND.parent))


# ---------- figures ----------

def fig_models(models):
    """1. Small vs large vs BM25 on the full corpus."""
    metrics = ["nDCG@10", "MRR@10", "R@1536tok", "R@3072tok", "CP@1536tok"]
    runs = {m: models[("512/64", m)] for m in ("small", "large", "bm25")}
    n = len(runs["small"])
    stars = {}
    for metric in metrics:
        tests = [compare(runs[m], runs["small"], metric) for m in ("large", "bm25")]
        for m, adj in zip(("large", "bm25"), holm([t["p"] for t in tests])):
            stars[(m, metric)] = adj < 0.05

    fig, ax = plt.subplots(figsize=(11, 5.6))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.78, bottom=0.17)
    title(fig, f"Full corpus: small vs large embeddings vs BM25 ({n} questions)",
          "Neon after the degree split, 512/64 chunks. * = significantly different from small "
          "(paired randomization test, Holm).")
    x = np.arange(len(metrics))
    w = 0.26
    for i, m in enumerate(("small", "large", "bm25")):
        vals = [mean(runs[m], metric) for metric in metrics]
        ax.bar(x + (i - 1) * (w + 0.01), vals, width=w, color=RUN_COLOR[m], label=RUN_NAME[m])
        for xi, v, metric in zip(x, vals, metrics):
            star = "*" if stars.get((m, metric)) else ""
            ax.text(xi + (i - 1) * (w + 0.01), v + 0.012, f"{v:.2f}{star}",
                    ha="center", fontsize=8.5, color=TEXT)
    ax.set_xticks(x)
    ax.set_xticklabels([METRIC_NAME[m] for m in metrics])
    ax.set_ylim(0, 1)
    ax.set_ylabel("score (1.0 = perfect)")
    tidy(ax, "y")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.09))
    save(fig, "fig1_models_full_corpus.png")


def fig_forest(models):
    """2. Differences against small, with 95% intervals."""
    metrics = ["nDCG@10", "MRR@10", "R@1536tok", "R@3072tok", "CP@1536tok", "CP@3072tok"]
    small = models[("512/64", "small")]
    n = len(small)
    rows = []
    for metric in metrics:
        tests = {m: compare(models[("512/64", m)], small, metric) for m in ("large", "bm25")}
        for m, adj in zip(tests, holm([t["p"] for t in tests.values()])):
            tests[m]["holm"] = adj
        rows.append((metric, tests))

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), sharey=True)
    fig.subplots_adjust(left=0.2, right=0.98, top=0.76, bottom=0.12, wspace=0.08)
    title(fig, "How sure are we? Differences against small, in questions' worth",
          f"Dot = mean difference x {n} questions; line = 95% paired bootstrap interval; "
          "Holm-adjusted p on the right.\nFilled dot = significant after Holm (the decision "
          "rule); hollow = not proven, even where the interval only just clears 0.")
    y = np.arange(len(metrics))
    for ax, m in zip(axes, ("large", "bm25")):
        for yi, (metric, tests) in zip(y, rows):
            t = tests[m]
            proven = t["holm"] < 0.05
            ax.plot([t["lo"] * n, t["hi"] * n], [yi, yi], color=RUN_COLOR[m], linewidth=2)
            ax.plot(t["diff"] * n, yi, "o", markersize=8, color=RUN_COLOR[m] if proven else "white",
                    markeredgecolor=RUN_COLOR[m], markeredgewidth=2)
            ax.text(t["hi"] * n + 0.6, yi, f"p {t['holm']:.3f}", va="center", fontsize=8.5,
                    color=TEXT if proven else TEXT2)
        ax.axvline(0, color=TEXT2, linewidth=1)
        ax.set_title(f"{RUN_NAME[m]} minus small", loc="left", fontsize=11, weight="bold")
        ax.set_xlabel("difference (questions' worth)")
        tidy(ax, "x")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([METRIC_NAME[m] for m in metrics])
    axes[0].invert_yaxis()
    axes[0].set_xlim(-12, 16)
    axes[1].set_xlim(-34, 8)
    save(fig, "fig2_significance_forest.png")


def fig_tradeoff(sweep):
    """3. Chunk sweep: recall vs context precision."""
    fig, ax = plt.subplots(figsize=(9, 6.2))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.82, bottom=0.11)
    n = len(sweep[("512/64", "small")])
    title(fig, f"Chunk size is a dial between recall and precision ({n} catalog questions)",
          "Each point is one configuration, 1,536-token context. Smaller chunks fit more pieces "
          "(more recall);\nlarger chunks keep the context on one page (more precision).")
    for m, marker in (("small", "o"), ("large", "s")):
        xs = [mean(sweep[(s, m)], "CP@1536tok") for s in SIZES]
        ys = [mean(sweep[(s, m)], "R@1536tok") for s in SIZES]
        ax.plot(xs, ys, color=RUN_COLOR[m], linewidth=1.5, alpha=0.5)
        ax.scatter(xs, ys, s=70, marker=marker, color=RUN_COLOR[m], edgecolor="white",
                   linewidth=1.5, zorder=3, label=RUN_NAME[m].replace(" (locked)", ""))
        for s, xv, yv in zip(SIZES, xs, ys):
            ax.annotate(s.split("/")[0], (xv, yv), textcoords="offset points",
                        xytext=(7, -3 if m == "small" else 5), fontsize=8.5, color=TEXT)
    bx = mean(sweep[("512/64", "small")], "CP@1536tok")
    by = mean(sweep[("512/64", "small")], "R@1536tok")
    ax.scatter([bx], [by], s=260, facecolor="none", edgecolor=TEXT, linewidth=1.2, zorder=4)
    ax.annotate("locked config\n(512/64 small)", (bx, by), textcoords="offset points",
                xytext=(-95, -30), fontsize=8.5, color=TEXT,
                arrowprops={"arrowstyle": "-", "color": TEXT2})
    ax.set_xlabel("context precision: share of context from a correct page")
    ax.set_ylabel("recall: answer page inside the context")
    tidy(ax, "both")
    ax.legend(frameon=False, loc="lower left", title="labels = chunk size (tokens)",
              title_fontsize=8.5)
    save(fig, "fig3_sweep_tradeoff.png")


def fig_sweep_ndcg(sweep):
    """4. nDCG@10 by chunk size, with 95% intervals of each mean."""
    fig, ax = plt.subplots(figsize=(9, 5.4))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.8, bottom=0.13)
    n = len(sweep[("512/64", "small")])
    title(fig, f"Ranking quality by chunk size ({n} catalog questions)",
          "nDCG@10; bars are 95% bootstrap intervals of each mean. Large ranks higher at every "
          "size,\nbut the paired tests (significance_sweep) find no configuration significantly "
          "better than 512/64 small.")
    x = np.arange(len(SIZES))
    for i, (m, marker) in enumerate((("small", "o"), ("large", "s"))):
        means, los, his = [], [], []
        for s in SIZES:
            vals = [sweep[(s, m)][q]["nDCG@10"] for q in sorted(sweep[(s, m)])]
            lo, hi = paired_bootstrap_ci(vals)   # interval of the mean (no pairing needed)
            means.append(float(np.mean(vals)))
            los.append(means[-1] - lo)
            his.append(hi - means[-1])
        off = (i - 0.5) * 0.12
        ax.errorbar(x + off, means, yerr=[los, his], fmt=marker + "-", color=RUN_COLOR[m],
                    markersize=8, linewidth=2, capsize=0, elinewidth=1.5,
                    label=RUN_NAME[m].replace(" (locked)", ""))
    ax.set_xticks(x)
    ax.set_xticklabels([f"{s}\ntokens" for s in SIZES])
    ax.set_ylabel("nDCG@10")
    ax.set_ylim(0.6, 1.0)
    tidy(ax, "y")
    ax.legend(frameon=False, loc="lower right")
    save(fig, "fig4_sweep_ndcg.png")


def fig_groups(models):
    """5. Small vs large by question group."""
    group_of = question_groups()
    small, large = models[("512/64", "small")], models[("512/64", "large")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2), sharey=True)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.8, bottom=0.15, wspace=0.08)
    title(fig, "Where large helps: results by question group",
          "Full corpus, 512/64. Large's gain is mostly in catalog questions; the web groups "
          "have 11 or 12 questions,\nso one question moves recall by about 8 points.")
    y = np.arange(len(GROUPS))
    for ax, metric in zip(axes, HEADLINE):
        for i, (m, run) in enumerate((("small", small), ("large", large))):
            vals = []
            for g in GROUPS:
                ids = [q for q in run if group_of(q) == g]
                vals.append(mean(run, metric, ids))
            ax.barh(y + (i - 0.5) * 0.38, vals, height=0.36, color=RUN_COLOR[m],
                    label=RUN_NAME[m])
            for yi, v in zip(y, vals):
                ax.text(v + 0.01, yi + (i - 0.5) * 0.38, f"{v:.2f}", va="center", fontsize=8.5)
        ax.set_title(METRIC_NAME[metric], loc="left", fontsize=11, weight="bold")
        ax.set_xlim(0, 1.1)
        tidy(ax, "x")
    counts = {g: sum(group_of(q) == g for q in small) for g in GROUPS}
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([f"{g} ({counts[g]})" for g in GROUPS])
    axes[0].invert_yaxis()
    axes[0].legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(1.0, -0.08))
    save(fig, "fig5_groups.png")


def fig_router(path):
    """6. Router accuracy by test set, and the web-set confusion matrices."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    sets = list(dict.fromkeys(r["set"] for r in rows))
    fig = plt.figure(figsize=(14, 5.4))
    title(fig, "Query router: three approaches on three test sets",
          "Trained on 72 labeled questions. The web set (new topics and phrasing) is the real "
          "test; the eval set is almost all academics.")
    ax = fig.add_axes([0.06, 0.13, 0.3, 0.66])
    x = np.arange(len(sets))
    for i, (key, name) in enumerate(ROUTERS.items()):
        acc = [np.mean([r[key] == r["label"] for r in rows if r["set"] == s]) for s in sets]
        ax.bar(x + (i - 1) * 0.27, acc, width=0.25, color=[AQUA, BLUE, ORANGE][i], label=name)
        for xi, a in zip(x, acc):
            ax.text(xi + (i - 1) * 0.27, a + 0.015, f"{a:.0%}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(sets)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_ylabel("routed correctly")
    tidy(ax, "y")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1), fontsize=8.5)

    web = [r for r in rows if r["set"].startswith("web")]
    for j, (key, name) in enumerate(ROUTERS.items()):
        cax = fig.add_axes([0.47 + j * 0.18, 0.2, 0.15, 0.5])
        cm = np.array([[sum(1 for r in web if r["label"] == t and r[key] == p) for p in ROUTES]
                       for t in ROUTES])
        cax.imshow(cm, cmap="Blues", vmin=0, vmax=max(1, cm.max()))
        for (ti, pi), v in np.ndenumerate(cm):
            cax.text(pi, ti, str(v), ha="center", va="center", fontsize=10,
                     color="white" if v > cm.max() * 0.6 else TEXT)
        cax.set_xticks(range(3))
        cax.set_xticklabels(["acad.", "housing", "general"], fontsize=8.5)
        cax.set_yticks(range(3))
        cax.set_yticklabels(["academics", "housing", "general"] if j == 0 else [], fontsize=8.5)
        cax.set_title(name, fontsize=10, weight="bold")
        cax.set_xlabel("predicted", fontsize=8.5)
        if j == 0:
            cax.set_ylabel("true", fontsize=8.5)
        cax.tick_params(length=0)
        for s in cax.spines.values():
            s.set_visible(False)
    fig.text(0.47, 0.8, f"Web set ({len(web)} questions): who goes where", fontsize=10.5,
             weight="bold")
    save(fig, "fig6_router.png")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--models", default=RESULTS / "models_neon_2026-12-02.csv", type=Path)
    p.add_argument("--sweep", default=RESULTS / "sweep_2026-12-02.csv", type=Path)
    p.add_argument("--router", default=RESULTS / "router_predictions_2026-12-02.csv", type=Path)
    a = p.parse_args()
    models, sweep = load(a.models), load(a.sweep)
    fig_models(models)
    fig_forest(models)
    fig_tradeoff(sweep)
    fig_sweep_ndcg(sweep)
    fig_groups(models)
    fig_router(a.router)


if __name__ == "__main__":
    main()
