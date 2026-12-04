"""M0 rules, M1 L2-regularised logistic regression and evaluation metrics."""

import math
import random

from .features import FEATURES

TARGETS = ("voluntary", "involuntary")


def rules_score(target, f):
    """M0 baseline: a points score, not a probability."""
    if target == "involuntary":
        return 2.0 * min(f["pay_failures_90d"], 2) + 2.0 * f["payment_warning"] + 0.5 * f["mandate_upi"]
    return 1.5 * f["dormant"] + 1.0 * f["discounted"] + 1.0 * (f["followed_ending"] or f["followed_ended"])


class Logistic:
    def __init__(self, l2=1e-3, epochs=14, rate=0.03, batch=128, seed=7, features=None):
        self.l2, self.epochs, self.rate, self.batch, self.seed = l2, epochs, rate, batch, seed
        self.features = list(features or FEATURES)

    def fit(self, rows, y):
        n, k = len(rows), len(self.features)
        if n == 0 or len(set(y)) < 2:
            raise ValueError("Training data needs rows from both classes")
        raw = [[row[name] for name in self.features] for row in rows]
        self.mean = [sum(col) / n for col in zip(*raw)]
        self.std = [math.sqrt(sum((v - m) ** 2 for v in col) / n) or 1.0
                    for col, m in zip(zip(*raw), self.mean)]
        x = [[(v - m) / s for v, m, s in zip(row, self.mean, self.std)] + [1.0] for row in raw]
        base = sum(y) / n
        w = [0.0] * k + [math.log(base / (1 - base))]
        first, second = [0.0] * (k + 1), [0.0] * (k + 1)
        order, rng, step = list(range(n)), random.Random(self.seed), 0
        for epoch in range(self.epochs):
            rng.shuffle(order)
            rate = self.rate / (1 + 0.3 * epoch)
            for begin in range(0, n, self.batch):
                members = order[begin:begin + self.batch]
                grad = [self.l2 * v for v in w[:k]] + [0.0]
                for i in members:
                    row = x[i]
                    error = (_sigmoid(sum(a * b for a, b in zip(w, row))) - y[i]) / len(members)
                    grad = [g + error * v for g, v in zip(grad, row)]
                step += 1
                for j in range(k + 1):  # Adam update
                    first[j] = 0.9 * first[j] + 0.1 * grad[j]
                    second[j] = 0.999 * second[j] + 0.001 * grad[j] ** 2
                    adjusted = first[j] / (1 - 0.9 ** step)
                    scale = math.sqrt(second[j] / (1 - 0.999 ** step))
                    w[j] -= rate * adjusted / (scale + 1e-8)
        self.weights, self.bias = w[:k], w[k]
        return self

    def contributions(self, row):
        """Log-odds added by each feature relative to the training average."""
        return {name: w * (row[name] - m) / s
                for name, w, m, s in zip(self.features, self.weights, self.mean, self.std)}

    def predict(self, row):
        return _sigmoid(self.bias + sum(self.contributions(row).values()))


def _sigmoid(value):
    value = max(-35.0, min(35.0, value))
    return 1 / (1 + math.exp(-value))


def roc_auc(y, scores):
    pairs = sorted(zip(scores, y))
    positives = sum(y)
    negatives = len(y) - positives
    if not positives or not negatives:
        return None
    rank_sum, i = 0.0, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        rank_sum += (i + j + 1) / 2 * sum(label for _, label in pairs[i:j])  # tied ranks
        i = j
    return (rank_sum - positives * (positives + 1) / 2) / (positives * negatives)


def average_precision(y, scores):
    """PR-AUC as average precision; tied scores are scored as one group."""
    pairs = sorted(zip(scores, y), key=lambda p: -p[0])
    positives = sum(y)
    if not positives:
        return None
    found, total, i = 0, 0.0, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        hits = sum(label for _, label in pairs[i:j])
        found += hits
        total += hits * found / j
        i = j
    return total / positives


def top_decile(y, scores):
    """(lift, recall) among the 10% with the highest scores; ties share credit."""
    n, positives = len(y), sum(y)
    if not positives:
        return None, None
    size = max(1, n // 10)
    cut = sorted(scores, reverse=True)[size - 1]
    above = [label for label, s in zip(y, scores) if s > cut]
    tied = [label for label, s in zip(y, scores) if s == cut]
    hits = sum(above) + (size - len(above)) * sum(tied) / len(tied)
    return (hits / size) / (positives / n), hits / positives


def evaluate(y, scores, probabilities=True):
    lift, recall = top_decile(y, scores)
    result = {"rows": len(y), "base_rate": sum(y) / len(y) if y else None,
              "pr_auc": average_precision(y, scores), "roc_auc": roc_auc(y, scores),
              "top_decile_lift": lift, "top_decile_recall": recall}
    if probabilities and y:
        result["brier"] = sum((p - t) ** 2 for p, t in zip(scores, y)) / len(y)
        ordered = sorted(zip(scores, y))
        bins = [ordered[len(y) * i // 10:len(y) * (i + 1) // 10] for i in range(10)]
        result["calibration"] = [
            {"predicted": sum(p for p, _ in b) / len(b), "actual": sum(t for _, t in b) / len(b)}
            for b in bins if b]
    return result


def compare_pr_auc(y, first, second, groups, samples=300, seed=11):
    """PR-AUC of `first` minus `second` on the same rows, with a 95% interval.

    The bootstrap resamples whole groups (accounts), because one account can
    contribute several rows.
    """
    members = {}
    for index, group in enumerate(groups):
        members.setdefault(group, []).append(index)
    clusters = list(members.values())
    rng = random.Random(seed)
    differences = []
    for _ in range(samples):
        rows = [i for cluster in rng.choices(clusters, k=len(clusters)) for i in cluster]
        labels = [y[i] for i in rows]
        if any(labels):
            differences.append(average_precision(labels, [first[i] for i in rows])
                               - average_precision(labels, [second[i] for i in rows]))
    differences.sort()
    low = differences[int(0.025 * (len(differences) - 1))]
    high = differences[int(round(0.975 * (len(differences) - 1)))]
    return {"difference": average_precision(y, first) - average_precision(y, second),
            "low": low, "high": high,
            "verdict": "graph helps" if low > 0 else "graph hurts" if high < 0 else "no clear difference"}
