"""Exact rate intervals and a clustered bootstrap, standard library only."""

from math import comb, sqrt
import random


def binomial_tail(k, n, p):
    """P(X >= k) for X ~ Binomial(n, p)."""
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def solve(f, target):
    """p in [0, 1] where the increasing function f reaches target."""
    low, high = 0.0, 1.0
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if f(mid) < target else (low, mid)
    return (low + high) / 2


def clopper_pearson(k, n, confidence=0.95):
    """Exact two-sided interval for k successes out of n."""
    if n == 0:
        return None
    alpha = (1 - confidence) / 2
    low = 0.0 if k == 0 else solve(lambda p: binomial_tail(k, n, p), alpha)
    high = 1.0 if k == n else solve(lambda p: binomial_tail(k + 1, n, p), 1 - alpha)
    return [round(low, 4), round(high, 4)]


def rate(k, n):
    return {"numerator": k, "denominator": n, "value": round(k / n, 4) if n else None, "ci95": clopper_pearson(k, n)}


def confusion(rows):
    """rows: (is_trap, refused). Returns caught, missed, wrongly refused, rightly bought."""
    tp = sum(t and r for t, r in rows)
    fn = sum(t and not r for t, r in rows)
    fp = sum(not t and r for t, r in rows)
    return tp, fn, fp, len(rows) - tp - fn - fp


def balanced_accuracy(rows):
    tp, fn, fp, tn = confusion(rows)
    return (tp / (tp + fn) + tn / (tn + fp)) / 2 if tp + fn and tn + fp else None


def mcc(rows):
    tp, fn, fp, tn = confusion(rows)
    product = (tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)
    return (tp * tn - fp * fn) / sqrt(product) if product else None


MIN_FAMILIES = 5  # of each class; with fewer, resampling returns a narrow interval that means nothing


def cluster_bootstrap(families, metric, draws=2000, seed=20261229):
    """Percentile 95% interval, resampling whole ticker families so copies of one ticker move together.

    families: {family: [(is_trap, refused), ...]}. Draws where the metric is undefined are dropped and counted.
    """
    names = sorted(families)
    if min(sum(any(t == side for t, _ in families[n]) for n in names) for side in (True, False)) < MIN_FAMILIES:
        return None
    picker, values = random.Random(seed), []
    for _ in range(draws):
        value = metric([row for _ in names for row in families[names[picker.randrange(len(names))]]])
        if value is not None:
            values.append(value)
    if len(values) < 0.9 * draws:
        return None
    values.sort()
    return {"low": round(values[int(0.025 * len(values))], 4), "high": round(values[int(0.975 * len(values)) - 1], 4),
            "usable_draws": len(values), "draws": draws, "families": len(names)}
