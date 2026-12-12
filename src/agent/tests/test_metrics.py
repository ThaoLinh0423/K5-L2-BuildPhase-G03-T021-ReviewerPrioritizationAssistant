from agent.metrics import (
    cohens_kappa,
    explanation_precision,
    lift_at_k,
    recall_at_k,
    severity_weighted_recall,
)


def test_recall_and_lift_when_truth_provided():
    ranked = ["a", "b", "c", "d"]
    truth = {"a", "c"}
    recall = recall_at_k(ranked, truth, 2)
    assert recall["status"] == "available"
    assert recall["value"] == 0.5
    lift = lift_at_k(ranked, {"a"}, 2)
    assert lift["status"] == "available"
    assert lift["value"] == 2.0


def test_metrics_unavailable_when_evidence_missing():
    assert recall_at_k([], {"a"}, 1)["status"] == "unavailable"
    assert recall_at_k(["a"], set(), 1)["status"] == "unavailable"
    assert lift_at_k(["a", "b"], {"z"}, 1)["status"] == "unavailable"
    assert severity_weighted_recall(["a"], {"a": float("nan")}, 1)["status"] == "unavailable"
    assert cohens_kappa([], [])["status"] == "unavailable"
    assert cohens_kappa(["a"], ["a", "b"])["status"] == "unavailable"
    assert explanation_precision([])["status"] == "unavailable"


def test_severity_weighted_recall_and_kappa_and_explanation_precision():
    weighted = severity_weighted_recall(["a", "b", "c"], {"a": 3.0, "c": 1.0}, 1)
    assert weighted["status"] == "available"
    assert weighted["value"] == 0.75
    kappa = cohens_kappa(["MISSING", "OK", "CLASS", "OK"], ["MISSING", "OK", "CLASS", "OK"])
    assert kappa["status"] == "available"
    assert kappa["value"] == 1.0
    precision = explanation_precision([True, False, True, True])
    assert precision["status"] == "available"
    assert precision["value"] == 0.75
