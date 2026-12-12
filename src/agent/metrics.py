from __future__ import annotations

import math
from collections import Counter
from typing import Any, Iterable, Sequence


def recall_at_k(ranked_ids: Sequence[str], positive_truth_ids: Iterable[str], k: int) -> dict[str, Any]:
    truth = set(positive_truth_ids)
    if not ranked_ids or not truth or k < 1:
        return {"status": "unavailable", "value": None, "reason": "insufficient_evidence"}
    top_k = list(ranked_ids[:k])
    hits = sum(1 for item in top_k if item in truth)
    return {
        "status": "available",
        "value": round(hits / len(truth), 6),
        "hits": hits,
        "total_positives": len(truth),
        "k": len(top_k),
    }


def lift_at_k(ranked_ids: Sequence[str], positive_truth_ids: Iterable[str], k: int) -> dict[str, Any]:
    truth = set(positive_truth_ids)
    total = len(ranked_ids)
    if total == 0 or not truth or k < 1:
        return {"status": "unavailable", "value": None, "reason": "insufficient_evidence"}
    top_k = list(ranked_ids[:k])
    effective_k = len(top_k)
    if effective_k == 0:
        return {"status": "unavailable", "value": None, "reason": "insufficient_evidence"}
    in_scope_truth = sum(1 for item in ranked_ids if item in truth)
    baseline_rate = in_scope_truth / total
    if baseline_rate <= 0:
        return {"status": "unavailable", "value": None, "reason": "no_positives_in_scope"}
    precision_k = sum(1 for item in top_k if item in truth) / effective_k
    return {
        "status": "available",
        "value": round(precision_k / baseline_rate, 6),
        "precision_at_k": round(precision_k, 6),
        "baseline_rate": round(baseline_rate, 6),
        "k": effective_k,
    }


def severity_weighted_recall(ranked_ids: Sequence[str], weighted_truth: dict[str, float], k: int) -> dict[str, Any]:
    if not ranked_ids or not weighted_truth or k < 1:
        return {"status": "unavailable", "value": None, "reason": "insufficient_evidence"}
    clean = {}
    for key, weight in weighted_truth.items():
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight < 0:
            return {"status": "unavailable", "value": None, "reason": "invalid_weights"}
        if weight > 0:
            clean[key] = float(weight)
    total_weight = sum(clean.values())
    if total_weight <= 0:
        return {"status": "unavailable", "value": None, "reason": "zero_total_weight"}
    top_k = set(ranked_ids[:k])
    captured = sum(weight for item, weight in clean.items() if item in top_k)
    return {
        "status": "available",
        "value": round(captured / total_weight, 6),
        "captured_weight": round(captured, 6),
        "total_weight": round(total_weight, 6),
        "k": min(k, len(ranked_ids)),
    }


def cohens_kappa(rater_a: Sequence[str], rater_b: Sequence[str]) -> dict[str, Any]:
    if not rater_a or len(rater_a) != len(rater_b):
        return {"status": "unavailable", "value": None, "reason": "insufficient_evidence"}
    n = len(rater_a)
    observed = sum(1 for left, right in zip(rater_a, rater_b) if left == right) / n
    counts_a = Counter(rater_a)
    counts_b = Counter(rater_b)
    categories = set(counts_a) | set(counts_b)
    expected = sum((counts_a[cat] / n) * (counts_b[cat] / n) for cat in categories)
    if math.isclose(1.0 - expected, 0.0):
        return {"status": "unavailable", "value": None, "reason": "degenerate_expected_agreement"}
    kappa = (observed - expected) / (1.0 - expected)
    return {
        "status": "available",
        "value": round(kappa, 6),
        "observed_agreement": round(observed, 6),
        "expected_agreement": round(expected, 6),
        "n": n,
    }


def explanation_precision(audited_explanations: Sequence[bool]) -> dict[str, Any]:
    if not audited_explanations or not all(isinstance(item, bool) for item in audited_explanations):
        return {"status": "unavailable", "value": None, "reason": "insufficient_evidence"}
    correct = sum(1 for item in audited_explanations if item)
    return {
        "status": "available",
        "value": round(correct / len(audited_explanations), 6),
        "correct": correct,
        "total": len(audited_explanations),
    }
