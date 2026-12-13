from pathlib import Path

import pytest

from agent.context import ScopedContext
from agent.loader import load_queue
from agent.models import ReviewedItem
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


def scoped_tools(queue, annotations, **kwargs):
    return AgentTools(queue, context=ScopedContext(
        scope="session", session_id="5", queue_version="v1",
        allowed_image_ids=tuple(image.image_id for image in queue.images),
        focus_image_id="aaaaaaaa-11111111", current_annotations=annotations, **kwargs,
    ))


def test_explain_whole_image_counts_and_overflow(fixture_queue):
    fixture_queue = fixture_queue.model_copy(deep=True)
    image = fixture_queue.images[0]
    template = image.boxes[1]
    image.boxes.extend(template.model_copy(update={"box_id": str(i), "error_probability": 0.2 if i == 5 else 0.01}) for i in range(5, 52))
    tools = AgentTools(fixture_queue)
    result = tools.explain_risk(image.image_id)
    assert result["suspected_box_count"] == result["open_suspected_box_count"] == 51
    assert result["addressed_box_count"] == 0
    assert result["shown_box_count"] == 5
    assert result["boxes_truncated"] is True
    assert result["open_status_counts"] == {"MISSING": 1, "EXTRA": 48, "CLASS": 1, "LOOSE": 1}
    assert result["open_priority_counts"] == {"high": 4, "medium": 1, "low": 46}
    assert result["priority_thresholds"] == {"high": 0.5, "medium": 0.1}
    assert result["open_class_counts"][0] == {"status": "EXTRA", "original_category": "car", "predicted_category": None, "count": 48, "high": 1, "medium": 1}
    assert len(result["other_open_boxes"]) == 40
    assert result["other_open_boxes_truncated"] is True
    assert result["other_open_boxes"][0] == {"box_id": "6", "status": "EXTRA", "category": "car", "error_probability": 0.01}
    assert all(row["review_state"] == "open" and row["current_label"] is None for row in result["boxes"])
    assert result["annotations_source"] == "queue_original"
    assert result["image_review_status"] is None
    single = tools.explain_risk(image.image_id, "4")
    for key in ("open_suspected_box_count", "addressed_box_count", "open_status_counts", "open_priority_counts", "open_class_counts"):
        assert single[key] == result[key]
    assert single["shown_box_count"] == 1
    assert single["boxes_truncated"] is True
    assert single["boxes"][0]["review_state"] == "ok"
    assert "other_open_boxes" not in single


@pytest.mark.parametrize("missing_id", ["agent-0", "0", "manual-7"])
def test_addressed_statuses_and_missing_no_op(fixture_queue, missing_id):
    labels = [
        {"box_id": missing_id, "category": "person", "coordinates": [0.11, 0.2, 0.31, 0.6]},
        {"box_id": "2", "category": "bus", "coordinates": [0.5, 0.5, 0.7, 0.8]},
        {"box_id": "3", "category": "bus", "coordinates": [0.11, 0.1, 0.3, 0.4]},
    ]
    tools = scoped_tools(fixture_queue, labels, review_status_available=True, reviewed_items=(ReviewedItem(image_id="aaaaaaaa-11111111", review_status="edited"),))
    result = tools.explain_risk("aaaaaaaa-11111111")
    assert result["addressed_box_count"] == 4
    assert result["open_suspected_box_count"] == 0
    assert result["open_status_counts"] == {}
    assert result["open_priority_counts"] == {"high": 0, "medium": 0, "low": 0}
    assert result["boxes_truncated"] is False
    assert result["other_open_boxes"] == []
    assert result["annotations_source"] == "saved_session_labels"
    assert result["image_review_status"] == "edited"
    assert all(row["review_state"] == "addressed" for row in result["boxes"] if row["status"] != "OK")
    assert result["boxes"][0]["current_label"] == {key: labels[0][key] for key in ("category", "coordinates")}
    assert tools.suggest_correction("aaaaaaaa-11111111", "0")["code"] == "proposal_already_present"


def test_open_boxes_precede_addressed_and_ok(fixture_queue):
    fixture_queue = fixture_queue.model_copy(deep=True)
    image = fixture_queue.images[0]
    labels = [{"box_id": box.box_id, "category": box.original.category, "coordinates": box.original.coordinates} for box in image.boxes if box.original]
    labels.append({"box_id": "0", "category": "person", "coordinates": image.boxes[0].predicted.coordinates})
    image.boxes[4].error_probability = 0.99
    result = scoped_tools(fixture_queue, labels, review_status_available=True).explain_risk(image.image_id)
    assert [row["box_id"] for row in result["boxes"]] == ["2", "1", "3", "0", "4"]
    assert result["image_review_status"] == "unreviewed"


@pytest.mark.parametrize("box_id", ["2", "3"])
def test_deleted_class_and_loose_are_addressed(fixture_queue, box_id):
    result = scoped_tools(fixture_queue, []).explain_risk("aaaaaaaa-11111111", box_id)
    assert result["boxes"][0]["review_state"] == "addressed"
    assert result["boxes"][0]["current_label"] is None


@pytest.mark.parametrize("box_id", ["2", "3"])
def test_correction_already_matches_prediction(fixture_queue, box_id):
    box = next(box for box in fixture_queue.images[0].boxes if box.box_id == box_id)
    coords = list(box.predicted.coordinates)
    if box_id == "3":
        coords[0] += 0.0000005
    result = scoped_tools(fixture_queue, [{"box_id": box_id, "category": box.predicted.category, "coordinates": coords}]).suggest_correction("aaaaaaaa-11111111", box_id)
    assert result["status"] == "insufficient_evidence"
    assert result["code"] == "proposal_already_present"
    assert result["limitations"] == ["The current annotation already matches this proposal."]


@pytest.mark.parametrize("label", [
    {"box_id": "agent-0", "category": "bad", "coordinates": [0.1, 0.2, 0.3, 0.6]},
    {"box_id": "0", "category": "person", "coordinates": []},
    {"box_id": "manual", "category": "person", "coordinates": [0.3, 0.2, 0.1, 0.6]},
    {"box_id": "manual", "category": [], "coordinates": []},
])
def test_missing_rejects_malformed_relevant_labels(fixture_queue, label):
    tools = scoped_tools(fixture_queue, [label])
    for method in (tools.explain_risk, tools.suggest_correction):
        with pytest.raises(ToolInputError, match="invalid_current_annotation"):
            method("aaaaaaaa-11111111", "0")


def test_missing_ignores_irrelevant_original_and_nonmatching_geometry(fixture_queue):
    labels = [{"box_id": "2", "category": "bad", "coordinates": []}, {"box_id": "manual", "category": "car", "coordinates": []}]
    result = scoped_tools(fixture_queue, labels).suggest_correction("aaaaaaaa-11111111", "0")
    assert result["status"] == "ok"
    labels = [{"box_id": "manual", "category": "person", "coordinates": [0.7, 0.7, 0.8, 0.8]}]
    assert scoped_tools(fixture_queue, labels).suggest_correction("aaaaaaaa-11111111", "0")["status"] == "ok"


@pytest.mark.parametrize("box_id", ["1", "2", "3"])
def test_relevant_existing_label_must_be_valid(fixture_queue, box_id):
    tools = scoped_tools(fixture_queue, [{"box_id": box_id, "category": "car", "coordinates": []}])
    for method in (tools.explain_risk, tools.suggest_correction):
        with pytest.raises(ToolInputError, match="invalid_current_annotation"):
            method("aaaaaaaa-11111111", box_id)


def test_budget_supplied_seconds_override_observed_median(fixture_tools, fixture_queue):
    result = fixture_tools.optimize_budget(budget_minutes=0.5, seconds_per_image=30, reviewed_durations_ms=[0, 1000, 3000])
    assert result["time_source"] == "reviewer_seconds_per_image"
    assert result["median_reviewed_ms"] == 2000
    assert result["observed_duration_count"] == 2
    assert result["time_seconds"] == 30
    assert result["selected_count"] == 1
    scoped = scoped_tools(fixture_queue, None, positive_durations_ms=(1000, 3000))
    assert scoped.optimize_budget(max_images=1, seconds_per_image=30)["time_seconds"] == 30
    unavailable = scoped.optimize_budget(max_images=1, exclude_reviewed=True)
    assert unavailable["median_reviewed_ms"] == 2000
    assert unavailable["observed_duration_count"] == 2
    missing = fixture_tools.optimize_budget(budget_minutes=1)
    assert missing["observed_duration_count"] == 0


@pytest.mark.parametrize("sort_by", ["risk", "safety"])
@pytest.mark.parametrize("filters", [{"class_name": "car"}, {"statuses": ["EXTRA"]}])
def test_filtered_audit_uses_strongest_matching_box(fixture_queue, sort_by, filters):
    fixture_queue = fixture_queue.model_copy(deep=True)
    first, second = fixture_queue.images
    second.boxes = [first.boxes[1].model_copy(update={"error_probability": 0.9, "impact_weight": 3.0})]
    tools = AgentTools(fixture_queue)
    unfiltered = tools.audit_dataset(sort_by=sort_by)
    assert unfiltered["ordered_by"] == "image_score"
    assert [row["image_id"] for row in unfiltered["top_images"]] == [first.image_id, second.image_id]
    assert unfiltered["top_images"][0]["top_box_id"] == "0"
    result = tools.audit_dataset(sort_by=sort_by, reviewed_image_ids=[second.image_id], **filters)
    assert result["ordered_by"] == "strongest_matching_box"
    assert [row["image_id"] for row in result["top_images"]] == [second.image_id, first.image_id]
    assert result["top_images"][0]["max_error_probability"] == 0.9
    assert result["top_images"][0]["top_box_id"] == "1"
    assert result["top_images"][0]["high_priority_boxes"] == 1
    assert result["top_images"][0]["reviewed"] is True
    assert result["top_images"][1]["reviewed"] is False
    assert result["priority_thresholds"] == {"high": 0.5, "medium": 0.1}
    assert result["priority_counts"] == {"high": 3 if "class_name" in filters else 2, "medium": 0, "low": 0}
    assert unfiltered["top_images"][0]["reviewed"] is None


def test_filtered_safety_top_box_and_session_ties(fixture_queue):
    fixture_queue = fixture_queue.model_copy(deep=True)
    first, second = fixture_queue.images
    first.boxes = [first.boxes[1], first.boxes[2]]
    first.boxes[0].impact_weight = 3
    second.boxes = [first.boxes[0].model_copy()]
    second.risk_score = 2
    second.safety_score = 2
    result = AgentTools(fixture_queue).audit_dataset(class_name="car", sort_by="safety")
    assert [row["image_id"] for row in result["top_images"]] == [second.image_id, first.image_id]
    assert result["top_images"][1]["top_box_id"] == "1"
    assert result["top_images"][1]["max_error_probability"] == 0.7
