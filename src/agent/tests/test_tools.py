from pathlib import Path

import pytest

from agent.loader import load_queue
from agent.tools import AgentTools, ToolInputError

REAL_QUEUE = Path(__file__).resolve().parents[3] / "data" / "queue.json"


def test_explain_risk_image(fixture_tools):
    result = fixture_tools.explain_risk("aaaaaaaa-11111111")
    assert result["status"] == "ok"
    assert result["box_count"] == 5
    assert result["candidate_box_count"] == 5
    assert result["original_annotation_count"] == 4
    assert result["suspected_box_count"] == 4
    assert len(result["boxes"]) == 5
    assert result["provenance"]["human_audit_ground_truth"] is False
    assert any("not audited ground truth" in item for item in result["limitations"])


def test_explain_risk_single_box(fixture_tools):
    result = fixture_tools.explain_risk("aaaaaaaa-11111111", "2")
    assert result["boxes"][0]["status"] == "CLASS"
    assert result["boxes"][0]["iou"] == 1.0
    assert result["boxes"][0]["source"] == "both"
    assert result["provenance"]["schema_version"] == "2.1-real"


def test_explain_risk_missing_box(fixture_tools):
    with pytest.raises(ToolInputError, match="box_not_found"):
        fixture_tools.explain_risk("aaaaaaaa-11111111", "99")


def test_explain_risk_invalid_image(fixture_tools):
    with pytest.raises(ToolInputError, match="invalid_image_id"):
        fixture_tools.explain_risk("../x", None)


def test_audit_dataset(fixture_tools):
    result = fixture_tools.audit_dataset()
    assert result["total_images"] == 2
    assert result["total_boxes"] == 6
    assert result["candidate_box_count"] == 6
    assert result["original_annotation_count"] == 5
    assert result["suspected_box_count"] == 4
    assert result["confirmed_error_count"] is None
    assert result["truth_status"] == "unavailable"
    assert result["review_status_available"] is False
    assert result["status_counts"]["MISSING"] == 1
    assert result["status_counts"]["OK"] == 2
    assert result["provenance"]["scope"] == "queue"


def test_audit_dataset_filter(fixture_tools):
    result = fixture_tools.audit_dataset(class_name="person", statuses=["MISSING"])
    assert result["matching_boxes"] == 1
    assert result["images_with_matches"] == 1


def test_audit_dataset_unreviewed_regression(fixture_tools):
    result = fixture_tools.audit_dataset(reviewed=False, reviewed_image_ids=["aaaaaaaa-11111111"])
    assert result["status"] == "ok"
    assert result["review_status_available"] is True
    assert result["inspected_images"] == 1
    assert result["images_with_matches"] == 1
    assert result["top_images"][0]["image_id"] == "bbbbbbbb-22222222"
    assert result["reviewed_image_count"] == 1
    assert result["unreviewed_image_count"] == 1


def test_audit_dataset_reviewed_true(fixture_tools):
    result = fixture_tools.audit_dataset(reviewed=True, reviewed_image_ids=["aaaaaaaa-11111111"])
    assert result["status"] == "ok"
    assert result["inspected_images"] == 1
    assert result["top_images"][0]["image_id"] == "aaaaaaaa-11111111"


def test_audit_dataset_unknown_review_status(fixture_tools):
    result = fixture_tools.audit_dataset(reviewed=False, reviewed_image_ids=None)
    assert result["status"] == "insufficient_evidence"
    assert result["code"] == "review_status_unavailable"
    assert result["review_status_available"] is False


def test_audit_dataset_invalid_filter(fixture_tools):
    with pytest.raises(ToolInputError, match="invalid_status_filter"):
        fixture_tools.audit_dataset(statuses=["BROKEN"])
    with pytest.raises(ToolInputError, match="invalid_limit"):
        fixture_tools.audit_dataset(limit=0)


def test_budget_no_time(fixture_tools):
    result = fixture_tools.optimize_budget(50)
    assert result["selected_count"] == 1
    assert len(result["selected_image_ids"]) == 1
    assert result["truncated"] is False
    assert result["time_seconds"] is None
    assert result["time_source"] == "unavailable"
    assert result["estimation"]["status"] == "unavailable"
    assert result["provenance"]["human_audit_ground_truth"] is False


def test_budget_median_duration(fixture_tools):
    result = fixture_tools.optimize_budget(50, reviewed_durations_ms=[0.0, 10000.0, 30000.0])
    assert result["median_reviewed_ms"] == 20000.0
    assert result["time_seconds"] == 20.0
    assert result["time_source"] == "median_reviewed_duration"


def test_budget_supplied_seconds(fixture_tools):
    result = fixture_tools.optimize_budget(50, seconds_per_image=12.5)
    assert result["time_seconds"] == 12.5
    assert result["time_source"] == "reviewer_seconds_per_image"


def test_budget_minutes_missing_assumption(fixture_tools):
    result = fixture_tools.optimize_budget(budget_minutes=30)
    assert result["status"] == "insufficient_evidence"
    assert result["code"] == "missing_time_assumption"
    assert result["selected_count"] == 0
    assert result["selected_image_ids"] == []


def test_budget_minutes_with_filters_and_safety(fixture_tools):
    result = fixture_tools.optimize_budget(
        budget_minutes=1.0,
        seconds_per_image=20.0,
        class_name="person",
        statuses=["MISSING"],
        sort_by="safety",
    )
    assert result["status"] == "ok"
    assert result["selected_count"] == 1
    assert result["selected_image_ids"] == ["aaaaaaaa-11111111"]
    assert result["sort_by"] == "safety"


def test_budget_max_images_and_exclude_reviewed(fixture_tools):
    result = fixture_tools.optimize_budget(
        max_images=1,
        exclude_reviewed=True,
        reviewed_image_ids=["aaaaaaaa-11111111"],
    )
    assert result["status"] == "ok"
    assert result["selected_count"] == 1
    assert result["selected_image_ids"] == ["bbbbbbbb-22222222"]


def test_budget_exclude_reviewed_without_status(fixture_tools):
    result = fixture_tools.optimize_budget(percent=50, exclude_reviewed=True)
    assert result["status"] == "insufficient_evidence"
    assert result["code"] == "review_status_unavailable"


def test_budget_invalid_percent(fixture_tools):
    with pytest.raises(ToolInputError, match="invalid_percent"):
        fixture_tools.optimize_budget(100)


def test_budget_missing_constraint(fixture_tools):
    with pytest.raises(ToolInputError, match="missing_budget_constraint"):
        fixture_tools.optimize_budget()


def test_real_queue_audit_and_budget_regressions():
    if not REAL_QUEUE.is_file():
        pytest.skip("real queue missing")
    queue = load_queue(str(REAL_QUEUE))
    tools = AgentTools(queue)
    first_id = sorted(queue.images, key=lambda img: (-img.risk_score, img.original_order, img.image_id))[0].image_id
    audit = tools.audit_dataset(reviewed=False, reviewed_image_ids=[first_id], limit=5)
    assert audit["status"] == "ok"
    assert audit["inspected_images"] == 6654
    assert audit["images_with_matches"] > 0
    assert all(row["image_id"] != first_id for row in audit["top_images"])
    budget = tools.optimize_budget(percent=20)
    assert budget["selected_count"] == 1331
    assert len(budget["selected_image_ids"]) == 1331
    assert budget["truncated"] is False
    person_missing = tools.optimize_budget(
        budget_minutes=30,
        seconds_per_image=15.0,
        class_name="person",
        statuses=["MISSING"],
        sort_by="safety",
    )
    assert person_missing["status"] == "ok"
    assert person_missing["selected_count"] > 0
    assert len(person_missing["selected_image_ids"]) == person_missing["selected_count"]


def test_correction_missing(fixture_tools):
    result = fixture_tools.suggest_correction("aaaaaaaa-11111111", "0")
    assert result["proposal"]["action"] == "ADD_BOX"
    assert result["proposal"]["label"]["category"] == "person"
    assert len(result["base_hash"]) == 64
    assert result["provenance"]["human_audit_ground_truth"] is False


def test_correction_extra(fixture_tools):
    result = fixture_tools.suggest_correction("aaaaaaaa-11111111", "1")
    assert result["proposal"]["action"] == "REMOVE_BOX"


def test_correction_class(fixture_tools):
    result = fixture_tools.suggest_correction("aaaaaaaa-11111111", "2")
    assert result["proposal"]["action"] == "CHANGE_CLASS"
    assert result["proposal"]["label"]["category"] == "truck"


def test_correction_loose(fixture_tools):
    result = fixture_tools.suggest_correction("aaaaaaaa-11111111", "3")
    assert result["proposal"]["action"] == "EDIT_BOX"
    assert result["proposal"]["label"]["coordinates"] == [0.12, 0.11, 0.32, 0.42]


def test_correction_preserves_current_saved_geometry_and_category(fixture_queue):
    from agent.context import ScopedContext

    ctx = ScopedContext(
        scope="session",
        session_id="5",
        queue_version="v1",
        allowed_image_ids=("aaaaaaaa-11111111",),
        focus_image_id="aaaaaaaa-11111111",
        focus_box_id="2",
        current_annotations=[
            {"box_id": "2", "category": "car", "coordinates": [0.51, 0.52, 0.69, 0.79]},
            {"box_id": "3", "category": "truck", "coordinates": [0.1, 0.1, 0.3, 0.4]},
        ],
    )
    scoped = AgentTools(fixture_queue, context=ctx)
    class_prop = scoped.suggest_correction("aaaaaaaa-11111111", "2")
    assert class_prop["status"] == "ok"
    assert class_prop["proposal"]["action"] == "CHANGE_CLASS"
    assert class_prop["proposal"]["label"]["category"] == "truck"
    assert class_prop["proposal"]["label"]["coordinates"] == [0.51, 0.52, 0.69, 0.79]

    loose_prop = scoped.suggest_correction("aaaaaaaa-11111111", "3")
    assert loose_prop["status"] == "ok"
    assert loose_prop["proposal"]["action"] == "EDIT_BOX"
    assert loose_prop["proposal"]["label"]["category"] == "truck"
    assert loose_prop["proposal"]["label"]["coordinates"] == [0.12, 0.11, 0.32, 0.42]

    missing_target = scoped.suggest_correction("aaaaaaaa-11111111", "1")
    assert missing_target["status"] == "insufficient_evidence"
    assert missing_target["code"] == "target_label_missing"


def test_correction_ok(fixture_tools):
    result = fixture_tools.suggest_correction("aaaaaaaa-11111111", "4")
    assert result["action"] == "NONE"
    assert result["proposal"] is None
    assert result["provenance"]["scope"] == "queue"


def test_report(fixture_tools):
    result = fixture_tools.generate_report(
        "42",
        2,
        [
            {"image_id": "aaaaaaaa-11111111", "review_status": "edited", "duration_ms": 10000, "confirmed_errors": [{"code": "MISSING", "box_id": "0"}]},
            {"image_id": "bbbbbbbb-22222222", "review_status": "skipped"},
        ],
        budget_percent=20,
        queue_version="abc",
    )
    assert result["reviewed_count"] == 1
    assert result["skipped_count"] == 1
    assert result["confirmed_error_count"] == 1
    assert result["metrics"]["confirmed_error_density"] == 1.0
    assert result["metrics"]["median_duration_ms"] == 10000.0
    assert result["ranking_metrics"]["status"] == "unavailable"
    assert result["budget_target"] == 1
    assert result["provenance"]["human_audit_ground_truth"] is False


def test_report_unavailable_when_review_none(fixture_tools):
    result = fixture_tools.generate_report("42", 2, None)
    assert result["status"] == "insufficient_evidence"
    assert result["code"] == "review_status_unavailable"
    assert result["review_status_available"] is False
    assert result["reviewed_count"] is None


def test_report_ignores_zero_duration(fixture_tools):
    result = fixture_tools.generate_report(
        "42",
        2,
        [{"image_id": "aaaaaaaa-11111111", "review_status": "edited", "duration_ms": 0, "confirmed_errors": []}],
    )
    assert result["status"] == "ok"
    assert result["metrics"]["median_duration_ms"] is None


def test_report_duplicate(fixture_tools):
    with pytest.raises(ToolInputError, match="duplicate_reviewed_image"):
        fixture_tools.generate_report(
            "42",
            2,
            [
                {"image_id": "aaaaaaaa-11111111", "review_status": "confirmed"},
                {"image_id": "aaaaaaaa-11111111", "review_status": "confirmed"},
            ],
        )


def test_report_outside_queue(fixture_tools):
    with pytest.raises(ToolInputError, match="reviewed_image_outside_queue"):
        fixture_tools.generate_report("42", 2, [{"image_id": "cccccccc-33333333", "review_status": "confirmed"}])


def test_run_unknown_argument(fixture_tools):
    with pytest.raises(ToolInputError, match="unknown_argument"):
        fixture_tools.run("explain_risk", {"image_id": "aaaaaaaa-11111111", "path": "/etc/passwd"})


def test_run_nonfinite_argument_sanitized(fixture_tools):
    with pytest.raises(ToolInputError, match="invalid_seconds_per_image"):
        fixture_tools.run("optimize_budget", {"percent": 20, "seconds_per_image": float("inf")})
