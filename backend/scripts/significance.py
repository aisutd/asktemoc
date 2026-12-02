"""
Significance tests for a chunk-size sweep, from its per-question CSV.

    python scripts/significance.py                                  # latest sweep CSV
    python scripts/significance.py eval/results/sweep_2026-11-29.csv
    python scripts/significance.py --headline nDCG@10 R@1536tok --resamples 10000 --seed 42

For every metric in the CSV, compares every config with the baseline and every
pair of configs, question by question: mean difference (A minus B, also in
questions), 95% paired bootstrap interval, two-sided paired randomization
p-value, and win/loss/tie counts. Holm-adjusted p-values are computed within each
family (vs-baseline, and all pairs) separately for each metric.

Decisions should rest on the headline metrics, chosen before looking at results;
the rest are reported to explain them. Reads the CSV only: no search, no API calls.
Writes eval/results/significance_<csv name>.md.
"""
import argparse
import csv
import sys
from itertools import combinations
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from retrieval.stats import RESAMPLES, SEED, holm, paired_bootstrap_ci, randomization_test, win_loss_tie  # noqa: E402

RESULTS = BACKEND / "eval" / "results"
SKIP_COLUMNS = {"config", "model", "question_id", "first_hit"}
SKIP_PREFIXES = ("chunks@", "CPmax@")   # counts and ceilings, not quality metrics
ALPHA = 0.05


def label(config, model):
    return f"{config} {model.replace('text-embedding-3-', '')}"


def load(path):
    """{config label: {question_id: {metric: value}}} and the metric names, in CSV order."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        metrics = [c for c in reader.fieldnames
                   if c not in SKIP_COLUMNS and not c.startswith(SKIP_PREFIXES)]
        runs = {}
        for r in reader:
            runs.setdefault(label(r["config"], r["model"]), {})[r["question_id"]] = \
                {m: float(r[m]) for m in metrics}
    return runs, metrics


def compare(runs, a, b, metric, questions, resamples, seed):
    """All statistics for config a minus config b on one metric."""
    diff = [runs[a][q][metric] - runs[b][q][metric] for q in questions]
    mean = sum(diff) / len(diff)
    lo, hi = paired_bootstrap_ci(diff, resamples, seed)
    w, l, t = win_loss_tie(diff)
    return {"a": a, "b": b, "metric": metric, "diff": mean, "q": mean * len(questions),
            "lo": lo, "hi": hi, "p": randomization_test(diff, resamples, seed),
            "wins": w, "losses": l, "ties": t,
            "won": [q for q, d in zip(questions, diff) if d > 1e-9],
            "lost": [q for q, d in zip(questions, diff) if d < -1e-9]}


def adjust(family):
    """Add Holm-adjusted p-values to a list of comparisons (one metric, one family)."""
    for c, p_adj in zip(family, holm([c["p"] for c in family])):
        c["p_holm"] = p_adj
        c["significant"] = p_adj < ALPHA
    return family


def run_all(runs, metrics, baseline, resamples, seed):
    questions = sorted(next(iter(runs.values())), key=lambda q: int(q[1:]))
    for name, res in runs.items():
        if set(res) != set(questions):
            sys.exit(f"{name} has different questions from the others")
    others = [c for c in runs if c != baseline]
    vs_base, pairs = {}, {}
    for m in metrics:
        vs_base[m] = adjust([compare(runs, c, baseline, m, questions, resamples, seed) for c in others])
        pairs[m] = adjust([compare(runs, a, b, m, questions, resamples, seed)
                           for a, b in combinations(runs, 2)])
    return questions, vs_base, pairs


# -- output --------------------------------------------------------------------

def cell(c):
    star = " *" if c["significant"] else ""
    return (f"{c['diff']:+.3f} ({c['q']:+.1f} q) [{c['lo']:+.3f}, {c['hi']:+.3f}] "
            f"p={c['p']:.3f} holm={c['p_holm']:.3f}{star}")


def write_report(path, src, runs, metrics, headline, baseline, questions, vs_base, pairs, resamples, seed):
    n = len(questions)
    L = [f"# Significance tests: {src.name}", "",
         f"- Source: `{src.relative_to(BACKEND).as_posix() if src.is_relative_to(BACKEND) else src}`",
         f"- {len(runs)} configs, {n} questions; baseline {baseline}",
         f"- Headline metrics (decisions rest on these): {', '.join(headline)}",
         f"- Paired bootstrap 95% interval and two-sided paired randomization test, "
         f"{resamples:,} resamples each, seed {seed}",
         f"- Holm adjustment within each family (vs baseline: {len(runs) - 1} tests; all pairs: "
         f"{len(runs) * (len(runs) - 1) // 2} tests), per metric. * = Holm-adjusted p < {ALPHA}.",
         "- Difference = row config minus the other config; q = difference x number of questions.", ""]

    L += ["## Against the baseline: headline metrics", ""]
    for m in headline:
        L += [f"### {m}", "", "| config | difference | 95% interval | p | Holm p | W / L / T |",
              "|---|---:|---:|---:|---:|---:|"]
        for c in sorted(vs_base[m], key=lambda c: -c["diff"]):
            L.append(f"| {c['a']}{' *' if c['significant'] else ''} | {c['diff']:+.3f} ({c['q']:+.1f} q) | "
                     f"[{c['lo']:+.3f}, {c['hi']:+.3f}] | {c['p']:.3f} | {c['p_holm']:.3f} | "
                     f"{c['wins']} / {c['losses']} / {c['ties']} |")
        L.append("")

    n_pairs = len(runs) * (len(runs) - 1) // 2
    L += ["## All pairs: headline metrics", "",
          f"Cell = row minus column, mean difference; * = Holm-adjusted p < 0.05 within the "
          f"{n_pairs}-pair family. Full statistics for every pair follow the grids.", ""]
    names = list(runs)
    for m in headline:
        lookup = {}
        for c in pairs[m]:
            lookup[c["a"], c["b"]] = (c["diff"], c["significant"])
            lookup[c["b"], c["a"]] = (-c["diff"], c["significant"])
        L += [f"### {m}", "", "| | " + " | ".join(names) + " |", "|---|" + "---:|" * len(names)]
        for r in names:
            cells = ["" if r == col else f"{lookup[r, col][0]:+.3f}{'*' if lookup[r, col][1] else ''}"
                     for col in names]
            L.append(f"| **{r}** | " + " | ".join(cells) + " |")
        L.append("")

    for m in headline:
        L += [f"#### Every pair, {m}", "", "| A | B | A minus B, interval, p, Holm p | W / L / T |",
              "|---|---|---|---:|"]
        for c in sorted(pairs[m], key=lambda c: c["p"]):
            L.append(f"| {c['a']} | {c['b']} | {cell(c)} | {c['wins']} / {c['losses']} / {c['ties']} |")
        L.append("")

    L += ["## Questions behind the wins and losses (vs baseline, headline metrics)", ""]
    for m in headline:
        L += [f"### {m}", ""]
        for c in sorted(vs_base[m], key=lambda c: -c["diff"]):
            L.append(f"- **{c['a']}**: wins {', '.join(c['won']) or 'none'}; losses {', '.join(c['lost']) or 'none'}")
        L.append("")

    L += ["## Against the baseline: every metric", ""]
    for m in metrics:
        tag = " (headline)" if m in headline else ""
        L += [f"### {m}{tag}", "", "| config | difference, interval, p, Holm p | W / L / T |", "|---|---|---:|"]
        for c in vs_base[m]:
            L.append(f"| {c['a']} | {cell(c)} | {c['wins']} / {c['losses']} / {c['ties']} |")
        L.append("")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def print_summary(vs_base, pairs, headline, baseline, n):
    try:
        from rich.console import Console
        from rich.table import Table
    except ImportError:
        for m in headline:
            print(f"\n{m} vs {baseline}")
            for c in sorted(vs_base[m], key=lambda c: -c["diff"]):
                print(f"  {c['a']:16} {cell(c)}  W/L/T {c['wins']}/{c['losses']}/{c['ties']}")
        return
    con = Console()
    t = Table(title=f"Against {baseline} ({n} questions): headline metrics",
              caption="95% paired bootstrap interval; Holm-adjusted p; * = significant at 0.05",
              header_style="bold")
    t.add_column("config", style="bold")
    for m in headline:
        t.add_column(f"{m}\ndifference [95% interval]", justify="right")
        t.add_column("Holm p\nW/L/T", justify="right")
    by_config = {c["a"]: {} for c in vs_base[headline[0]]}
    for m in headline:
        for c in vs_base[m]:
            by_config[c["a"]][m] = c
    for name in sorted(by_config, key=lambda k: -by_config[k][headline[0]]["diff"]):
        row = [name]
        for m in headline:
            c = by_config[name][m]
            color = ("green" if c["diff"] > 0 else "red") if c["significant"] else "dim"
            row += [f"[{color}]{c['diff']:+.3f} ({c['q']:+.1f} q)[/{color}]\n[{c['lo']:+.3f}, {c['hi']:+.3f}]",
                    f"{c['p_holm']:.3f}{' *' if c['significant'] else ''}\n{c['wins']}/{c['losses']}/{c['ties']}"]
        t.add_row(*row, end_section=True)
    con.print(t)
    for m in headline:
        sig = [c for c in pairs[m] if c["significant"]]
        con.print(f"{m}: {len(sig)} of {len(pairs[m])} pairs differ significantly after Holm"
                  + (": " + "; ".join(f"{c['a']} vs {c['b']} {c['diff']:+.3f}" for c in sig) if sig else ""))


def main():
    p = argparse.ArgumentParser(description="Significance tests for a chunk-size sweep CSV.")
    p.add_argument("csv", nargs="?", help="sweep CSV (default: the newest eval/results/sweep_*.csv)")
    p.add_argument("--baseline", default="512/64 small", help='config label, e.g. "512/64 small"')
    p.add_argument("--headline", nargs="+", default=["nDCG@10", "R@1536tok"],
                   help="metrics decisions rest on (default: nDCG@10 R@1536tok)")
    p.add_argument("--resamples", type=int, default=RESAMPLES)
    p.add_argument("--seed", type=int, default=SEED)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if a.csv:
        src = Path(a.csv).resolve()
    else:
        found = sorted(RESULTS.glob("sweep_*.csv"))
        if not found:
            sys.exit("no eval/results/sweep_*.csv found; run sweep_chunking.py first")
        src = found[-1]
    runs, metrics = load(src)
    if a.baseline not in runs:
        sys.exit(f"baseline {a.baseline!r} not in the CSV (configs: {', '.join(runs)})")
    unknown = [m for m in a.headline if m not in metrics]
    if unknown:
        sys.exit(f"headline metric(s) not in the CSV: {', '.join(unknown)} (have: {', '.join(metrics)})")

    print(f"{src.name}: {len(runs)} configs, {len(metrics)} metrics; "
          f"{a.resamples:,} resamples, seed {a.seed}")
    questions, vs_base, pairs = run_all(runs, metrics, a.baseline, a.resamples, a.seed)
    print_summary(vs_base, pairs, a.headline, a.baseline, len(questions))
    out = RESULTS / f"significance_{src.stem}.md"
    write_report(out, src, runs, metrics, a.headline, a.baseline, questions, vs_base, pairs,
                 a.resamples, a.seed)
    print(f"\nwrote {out.relative_to(BACKEND)}")


if __name__ == "__main__":
    main()
