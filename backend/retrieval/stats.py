"""
Paired statistics for comparing two retrieval configs on the same questions.

Every function takes per-question differences (config A minus config B, one
value per question, in the same question order), so question difficulty cancels
out: each question is compared with itself.

    paired_bootstrap_ci(diff)    95% confidence interval for the mean difference
    randomization_test(diff)     two-sided p-value: could the difference be luck?
    win_loss_tie(diff)           how many questions A wins, loses and ties
    holm(pvalues)                Holm-adjusted p-values for a family of tests
"""
import numpy as np

RESAMPLES = 10_000
SEED = 42
TIE_TOLERANCE = 1e-9


def paired_bootstrap_ci(diff, resamples=RESAMPLES, seed=SEED, level=0.95):
    """
    Percentile bootstrap interval for the mean of `diff`: resample the questions
    with replacement `resamples` times, take each resample's mean, and return the
    (lower, upper) percentiles that hold `level` of them. Fixed seed, so the same
    inputs always give the same interval.
    """
    d = np.asarray(diff, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(resamples, len(d)))
    means = d[idx].mean(axis=1)
    tail = (1 - level) / 2 * 100
    lo, hi = np.percentile(means, [tail, 100 - tail])
    return float(lo), float(hi)


def randomization_test(diff, resamples=RESAMPLES, seed=SEED):
    """
    Two-sided paired randomization test. Under the null hypothesis the two configs
    are interchangeable, so each question's difference is as likely to be +d as
    -d. Flip each sign at random `resamples` times and count how often the mean
    is at least as far from zero as the real one. The +1s keep p above zero
    (the real labelling is itself one of the possible shuffles).
    """
    d = np.asarray(diff, dtype=float)
    observed = abs(d.mean())
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(resamples, len(d)))
    null = np.abs((signs * d).mean(axis=1))
    extreme = np.sum(null >= observed - TIE_TOLERANCE)
    return float((extreme + 1) / (resamples + 1))


def win_loss_tie(diff, tol=TIE_TOLERANCE):
    """Questions where A scored higher, lower and the same as B."""
    d = np.asarray(diff, dtype=float)
    return int(np.sum(d > tol)), int(np.sum(d < -tol)), int(np.sum(np.abs(d) <= tol))


def holm(pvalues):
    """
    Holm step-down adjustment. Sort the p-values ascending; the i-th smallest
    (counting from 0) is multiplied by (m - i), and each adjusted value is kept
    at least as large as the one before it. A test is significant at 0.05 if its
    adjusted p is below 0.05. Returns adjusted p-values in the original order.
    """
    p = np.asarray(pvalues, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    adjusted = np.empty(m)
    running = 0.0
    for i, j in enumerate(order):
        running = max(running, min(1.0, (m - i) * p[j]))
        adjusted[j] = running
    return adjusted.tolist()
