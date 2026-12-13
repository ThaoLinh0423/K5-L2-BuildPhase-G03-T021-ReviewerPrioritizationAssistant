from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from typing import Any, Iterable

from .context import ScopedContext
from .geometry import aspect_ratio, iou
from .loader import QueueData, load_queue, queue_digest, stable_hash
from .models import (
    BOX_STATUSES,
    CLASS_NAMES,
    IMAGE_ID_PATTERN,
    Label,
    ReviewedItem,
    finite_number,
)

EVALUATION_TOOL_NAMES = (
    "evaluation_results",
    "economic_tradeoff",
    "audit_progress",
    "pilot_progress",
    "evaluation_report",
)
TOOL_NAMES = (
    "explain_risk",
    "audit_dataset",
    "optimize_budget",
    "suggest_correction",
    "generate_report",
) + EVALUATION_TOOL_NAMES
PRIORITY_THRESHOLDS = {"high": 0.5, "medium": 0.1}


def _priority(probability: float) -> str:
    if probability >= PRIORITY_THRESHOLDS["high"]:
        return "high"
    if probability >= PRIORITY_THRESHOLDS["medium"]:
        return "medium"
    return "low"


class ToolInputError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _image_id(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(IMAGE_ID_PATTERN, value):
        raise ToolInputError("invalid_image_id")
    return value


def _box_id(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", value):
        raise ToolInputError("invalid_box_id")
    return value


def _sort_by(value: Any) -> str:
    if value not in {"risk", "safety"}:
        raise ToolInputError("invalid_sort")
    return value


def _statuses(values: Iterable[str] | None) -> set[str] | None:
    if values is None:
        return None
    if isinstance(values, (str, bytes)):
        raise ToolInputError("invalid_status_filter")
    try:
        result = set(values)
    except TypeError as exc:
        raise ToolInputError("invalid_status_filter") from exc
    if not result or not all(isinstance(item, str) for item in result) or not result <= BOX_STATUSES:
        raise ToolInputError("invalid_status_filter")
    return result


def _class_name(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or value not in CLASS_NAMES:
        raise ToolInputError("invalid_class_filter")
    return value


def _reviewed_ids(values: Iterable[str] | None) -> set[str] | None:
    if values is None:
        return None
    if isinstance(values, (str, bytes)):
        raise ToolInputError("invalid_reviewed_image_ids")
    try:
        return {_image_id(value) for value in values}
    except TypeError as exc:
        raise ToolInputError("invalid_reviewed_image_ids") from exc


def _number(value: Any, *, minimum: float, maximum: float, field: str, code: str) -> float:
    try:
        return finite_number(value, minimum=minimum, maximum=maximum, field=field)
    except ValueError as exc:
        raise ToolInputError(code) from exc


def _box_matches_class(box: Any, class_filter: str) -> bool:
    if box.original is not None and box.original.category == class_filter:
        return True
    if box.predicted is not None and box.predicted.category == class_filter:
        return True
    return False


class AgentTools:
    def __init__(
        self,
        queue: QueueData | None = None,
        allowed_image_ids: Iterable[str] | None = None,
        context: ScopedContext | None = None,
    ):
        self.context = context
        self.scope = context.scope if context is not None else ("session" if allowed_image_ids is not None else "queue")
        if self.scope == "evaluation":
            self.queue = None
            self.digest = None
            self.images = {}
            return
        self.queue = queue or load_queue()
        self.digest = queue_digest(self.queue)
        effective_allowed = context.allowed_image_ids if context is not None else allowed_image_ids
        allowed = {_image_id(value) for value in effective_allowed} if effective_allowed is not None else None
        self.images = {image.image_id: image for image in self.queue.images if allowed is None or image.image_id in allowed}
        self.scope = context.scope if context is not None else ("session" if allowed is not None else "queue")
        if allowed is not None and not self.images:
            raise ToolInputError("scope_empty")

    def _provenance(self) -> dict[str, Any]:
        return {
            "dataset": self.queue.dataset,
            "split": self.queue.split,
            "schema_version": self.queue.schema_version,
            "queue_digest": self.digest,
            "queue_version": self.context.queue_version if self.context is not None else None,
            "scope": self.scope,
            "scope_size": len(self.images),
            "data_source": "precomputed_queue_artifact",
            "context_source": self.context.metadata.get("source") if self.context is not None else "direct_queue",
            "truth_source": "none",
            "human_audit_ground_truth": False,
        }

    def _image(self, image_id: str):
        image = self.images.get(_image_id(image_id))
        if image is None:
            raise ToolInputError("image_not_found")
        return image

    def _box(self, image, box_id: str):
        target = _box_id(box_id)
        for box in image.boxes:
            if box.box_id == target:
                return box
        raise ToolInputError("box_not_found")

    def _sorted_images(self, sort_by: str):
        key = "risk_score" if _sort_by(sort_by) == "risk" else "safety_score"
        return sorted(self.images.values(), key=lambda image: (-getattr(image, key), image.original_order, image.image_id))

    def _resolve_reviewed_set(self, reviewed_image_ids: Iterable[str] | None) -> set[str] | None:
        if self.context is not None:
            if not self.context.review_status_available or self.context.reviewed_image_ids is None:
                return None
            return set(self.context.reviewed_image_ids)
        return _reviewed_ids(reviewed_image_ids)

    def explain_risk(self, image_id: str, box_id: str | None = None) -> dict[str, Any]:
        image = self._image(image_id)
        annotations = self._current_annotations_for(image.image_id)
        states = {}
        current_labels = {}
        for box in image.boxes:
            current = self._validated_current_label(annotations, box.box_id) if annotations is not None else None
            addressed = False
            if annotations is not None:
                if box.status == "MISSING":
                    current = self._missing_current_label(image, box, annotations)
                    addressed = current is not None
                elif box.status == "EXTRA":
                    addressed = current is None
                elif box.status == "CLASS":
                    addressed = current is None or current["category"] != box.original.category
                elif box.status == "LOOSE":
                    addressed = current is None or any(abs(a - b) > 1e-6 for a, b in zip(current["coordinates"], box.original.coordinates))
            states[box.box_id] = "ok" if box.status == "OK" else "addressed" if addressed else "open"
            current_labels[box.box_id] = {key: current[key] for key in ("category", "coordinates")} if current is not None else None
        ordered = sorted(image.boxes, key=lambda box: ({"open": 0, "addressed": 1, "ok": 2}[states[box.box_id]], -box.error_probability))
        selected = [self._box(image, box_id)] if box_id is not None and image.boxes else ordered[:5]
        open_boxes = [box for box in ordered if states[box.box_id] == "open"]
        shown_ids = {box.box_id for box in selected}
        other_open = [box for box in open_boxes if box.box_id not in shown_ids]
        class_counts = {}
        for box in open_boxes:
            key = (box.status, box.original.category if box.original else None, box.predicted.category if box.predicted else None)
            group = class_counts.setdefault(key, {"status": key[0], "original_category": key[1], "predicted_category": key[2], "count": 0, "high": 0, "medium": 0})
            group["count"] += 1
            priority = _priority(box.error_probability)
            if priority in {"high", "medium"}:
                group[priority] += 1
        rows = []
        for box in selected:
            source = "both" if box.original and box.predicted else "original" if box.original else "predicted"
            rows.append(
                {
                    "box_id": box.box_id,
                    "review_state": states[box.box_id],
                    "priority": _priority(box.error_probability),
                    "current_label": current_labels[box.box_id],
                    "status": box.status,
                    "error_probability": box.error_probability,
                    "impact_weight": box.impact_weight,
                    "source": source,
                    "original": box.original.model_dump() if box.original else None,
                    "predicted": box.predicted.model_dump() if box.predicted else None,
                    "iou": iou(box.original, box.predicted),
                    "aspect_ratio": aspect_ratio(box.original or box.predicted),
                    "description": box.description,
                }
            )
        metadata = image.metadata
        original_annotation_count = sum(1 for box in image.boxes if box.original is not None)
        suspected_box_count = sum(1 for box in image.boxes if box.status != "OK")
        response: dict[str, Any] = {
            "status": "ok",
            "image_id": image.image_id,
            "risk_score": image.risk_score,
            "safety_score": image.safety_score,
            "calibrated_probability": image.calibrated_probability,
            "risk_rank": metadata.get("risk_rank"),
            "safety_rank": metadata.get("safety_rank"),
            "score_status": metadata.get("score_status"),
            "box_count": len(image.boxes),
            "candidate_box_count": len(image.boxes),
            "original_annotation_count": original_annotation_count,
            "suspected_box_count": suspected_box_count,
            "open_suspected_box_count": len(open_boxes),
            "addressed_box_count": sum(state == "addressed" for state in states.values()),
            "open_status_counts": dict(sorted(Counter(box.status for box in open_boxes).items())),
            "open_priority_counts": {priority: sum(_priority(box.error_probability) == priority for box in open_boxes) for priority in ("high", "medium", "low")},
            "open_class_counts": sorted(class_counts.values(), key=lambda row: (-row["count"], row["status"], row["original_category"] or "", row["predicted_category"] or "")),
            "priority_thresholds": dict(PRIORITY_THRESHOLDS),
            "shown_box_count": len(rows),
            "boxes_truncated": bool(other_open),
            "image_review_status": next((item.review_status for item in self.context.reviewed_items or () if item.image_id == image.image_id), "unreviewed") if self.context is not None and self.context.review_status_available else None,
            "annotations_source": "saved_session_labels" if annotations is not None else "queue_original",
            "boxes": rows,
            "provenance": self._provenance(),
            "limitations": [
                "IoU is computed from existing normalized coordinates, not audited ground truth.",
                "error_probability is a model score, not a calibrated image-level probability.",
                "No SHAP or causal attribution is present in the queue.",
            ],
        }
        if box_id is None:
            response["other_open_boxes"] = [
                {"box_id": box.box_id, "status": box.status, "category": (box.predicted if box.status == "MISSING" else box.original).category, "error_probability": box.error_probability}
                for box in other_open[:40]
            ]
            response["other_open_boxes_truncated"] = len(other_open) > 40
        if not image.boxes:
            response.update(status="insufficient_evidence", code="no_boxes", limitations=["No candidate boxes exist for this frame in the queue artifact."])
        if self.context is not None and self.context.focus_image_id == image.image_id and self.context.current_annotations is not None:
            response["current_annotation_count"] = len(self.context.current_annotations)
        return response

    def audit_dataset(
        self,
        class_name: str | None = None,
        statuses: list[str] | None = None,
        reviewed: bool | None = None,
        reviewed_image_ids: list[str] | None = None,
        sort_by: str = "risk",
        limit: int = 20,
    ) -> dict[str, Any]:
        class_filter = _class_name(class_name)
        status_filter = _statuses(statuses)
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1 or limit > 100:
            raise ToolInputError("invalid_limit")
        if reviewed is not None and not isinstance(reviewed, bool):
            raise ToolInputError("invalid_reviewed_filter")
        reviewed_set = self._resolve_reviewed_set(reviewed_image_ids)
        if reviewed is not None and reviewed_set is None:
            return {
                "status": "insufficient_evidence",
                "code": "review_status_unavailable",
                "review_status_available": False,
                "reviewed_filter": reviewed,
                "provenance": self._provenance(),
                "limitations": [
                    "Review status is unavailable; unreviewed or reviewed progress is not fabricated.",
                ],
            }
        counts = Counter()
        priorities = Counter()
        classes = Counter()
        image_rows = []
        inspected_images = 0
        candidate_box_count = 0
        original_annotation_count = 0
        suspected_box_count = 0
        matching_boxes = 0
        filtered_order = class_filter is not None or status_filter is not None
        ordered = self._sorted_images(sort_by)
        strengths = {}
        for image in ordered:
            if reviewed is True and image.image_id not in reviewed_set:
                continue
            if reviewed is False and image.image_id in reviewed_set:
                continue
            inspected_images += 1
            candidate_box_count += len(image.boxes)
            original_annotation_count += sum(1 for box in image.boxes if box.original is not None)
            suspected_box_count += sum(1 for box in image.boxes if box.status != "OK")
            selected = []
            for box in image.boxes:
                if class_filter and not _box_matches_class(box, class_filter):
                    continue
                if status_filter and box.status not in status_filter:
                    continue
                category = class_filter if class_filter else (box.original or box.predicted).category
                selected.append(box)
                counts[box.status] += 1
                if box.status != "OK":
                    priorities[_priority(box.error_probability)] += 1
                classes[category] += 1
                matching_boxes += 1
            if selected:
                top_box = max(selected, key=lambda box: box.error_probability * box.impact_weight if filtered_order and sort_by == "safety" else box.error_probability)
                strengths[image.image_id] = top_box.error_probability * top_box.impact_weight if sort_by == "safety" else top_box.error_probability
                image_rows.append(
                    {
                        "image_id": image.image_id,
                        "risk_score": image.risk_score,
                        "safety_score": image.safety_score,
                        "risk_rank": image.metadata.get("risk_rank"),
                        "safety_rank": image.metadata.get("safety_rank"),
                        "matching_boxes": len(selected),
                        "max_error_probability": max(box.error_probability for box in selected),
                        "top_box_id": top_box.box_id,
                        "high_priority_boxes": sum(box.status != "OK" and _priority(box.error_probability) == "high" for box in selected),
                        "reviewed": image.image_id in reviewed_set if reviewed_set is not None else None,
                        "statuses": sorted({box.status for box in selected}),
                    }
                )
        if filtered_order:
            image_rows.sort(key=lambda row: -strengths[row["image_id"]])
        confirmed_error_count = None
        confirmed_truth_status = "unavailable"
        if self.context is not None and self.context.review_status_available and self.context.reviewed_items is not None:
            confirmed_error_count = sum(len(item.confirmed_errors) for item in self.context.reviewed_items)
            confirmed_truth_status = "session_confirmed_only"
        reviewed_image_count = len(reviewed_set & set(self.images)) if reviewed_set is not None else None
        unreviewed_image_count = (len(self.images) - reviewed_image_count) if reviewed_image_count is not None else None
        return {
            "status": "ok",
            "dataset": self.queue.dataset,
            "split": self.queue.split,
            "schema_version": self.queue.schema_version,
            "scope": self.scope,
            "total_images": len(self.images),
            "inspected_images": inspected_images,
            "total_boxes": candidate_box_count,
            "candidate_box_count": candidate_box_count,
            "original_annotation_count": original_annotation_count,
            "suspected_box_count": suspected_box_count,
            "confirmed_error_count": confirmed_error_count,
            "confirmed_truth_status": confirmed_truth_status,
            "truth_status": "unavailable",
            "review_status_available": reviewed_set is not None,
            "reviewed_image_count": reviewed_image_count,
            "unreviewed_image_count": unreviewed_image_count,
            "matching_boxes": matching_boxes,
            "images_with_matches": len(image_rows),
            "status_counts": dict(sorted(counts.items())),
            "class_counts": dict(sorted(classes.items())),
            "ordered_by": "strongest_matching_box" if filtered_order else "image_score",
            "priority_counts": {priority: priorities[priority] for priority in ("high", "medium", "low")},
            "priority_thresholds": dict(PRIORITY_THRESHOLDS),
            "reviewed_filter": reviewed,
            "top_images": image_rows[:limit],
            "provenance": self._provenance(),
            "limitations": [
                "Candidate box counts include model-only MISSING proposals and differ from original annotation counts.",
                "Suspected errors come from the precomputed queue artifact, not human-audited ground truth.",
                "Reviewed progress is reported only when trusted session review status is available.",
            ],
        }

    def optimize_budget(
        self,
        percent: float | None = None,
        seconds_per_image: float | None = None,
        reviewed_durations_ms: list[float] | None = None,
        sort_by: str = "risk",
        budget_minutes: float | None = None,
        max_images: int | None = None,
        class_name: str | None = None,
        statuses: list[str] | None = None,
        exclude_reviewed: bool = False,
        reviewed_image_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        if percent is None and budget_minutes is None and max_images is None:
            raise ToolInputError("missing_budget_constraint")
        _sort_by(sort_by)
        class_filter = _class_name(class_name)
        status_filter = _statuses(statuses)
        if not isinstance(exclude_reviewed, bool):
            raise ToolInputError("invalid_exclude_reviewed")
        rate = _number(percent, minimum=5.0, maximum=50.0, field="percent", code="invalid_percent") if percent is not None else None
        minutes = _number(budget_minutes, minimum=0.5, maximum=1440.0, field="budget_minutes", code="invalid_budget_minutes") if budget_minutes is not None else None
        max_count = None
        if max_images is not None:
            if not isinstance(max_images, int) or isinstance(max_images, bool) or max_images < 1 or max_images > 100000:
                raise ToolInputError("invalid_max_images")
            max_count = max_images
        supplied_seconds = None
        if seconds_per_image is not None:
            supplied_seconds = _number(seconds_per_image, minimum=0.1, maximum=3600.0, field="seconds_per_image", code="invalid_seconds_per_image")
        positive_durations: list[float] = []
        if self.context is not None:
            positive_durations = [float(value) for value in self.context.positive_durations_ms if value > 0]
        elif reviewed_durations_ms is not None:
            if not isinstance(reviewed_durations_ms, list):
                raise ToolInputError("invalid_duration")
            for value in reviewed_durations_ms:
                validated = _number(value, minimum=0.0, maximum=86400000.0, field="duration_ms", code="invalid_duration")
                if validated > 0:
                    positive_durations.append(validated)
        median_ms = statistics.median(positive_durations) if positive_durations else None
        effective_seconds = supplied_seconds if supplied_seconds is not None else round(median_ms / 1000.0, 3) if median_ms is not None else None
        time_source = "reviewer_seconds_per_image" if supplied_seconds is not None else "median_reviewed_duration" if median_ms is not None else "unavailable"
        reviewed_set = self._resolve_reviewed_set(reviewed_image_ids)
        if exclude_reviewed and reviewed_set is None:
            return {
                "status": "insufficient_evidence",
                "code": "review_status_unavailable",
                "sort_by": sort_by,
                "total_images": len(self.images),
                "eligible_images": 0,
                "selected_count": 0,
                "selected_image_ids": [],
                "time_seconds": None,
                "time_minutes": None,
                "time_source": time_source,
                "median_reviewed_ms": median_ms,
                "observed_duration_count": len(positive_durations),
                "provenance": self._provenance(),
                "limitations": [
                    "Cannot exclude reviewed images when trusted review status is unavailable.",
                ],
            }
        if minutes is not None and effective_seconds is None:
            return {
                "status": "insufficient_evidence",
                "code": "missing_time_assumption",
                "missing_assumption": "seconds_per_image_or_observed_review_duration",
                "budget_minutes": minutes,
                "sort_by": sort_by,
                "total_images": len(self.images),
                "eligible_images": len(self.images),
                "selected_count": 0,
                "selected_image_ids": [],
                "time_seconds": None,
                "time_minutes": None,
                "time_source": "unavailable",
                "median_reviewed_ms": None,
                "observed_duration_count": len(positive_durations),
                "provenance": self._provenance(),
                "limitations": [
                    "Minute-based planning requires positive observed review durations or reviewer-supplied seconds_per_image.",
                    "No default review time is invented.",
                ],
            }
        ordered = self._sorted_images(sort_by)
        filtered = []
        for image in ordered:
            if exclude_reviewed and reviewed_set is not None and image.image_id in reviewed_set:
                continue
            if class_filter is not None or status_filter is not None:
                matched = False
                for box in image.boxes:
                    if class_filter is not None and not _box_matches_class(box, class_filter):
                        continue
                    if status_filter is not None and box.status not in status_filter:
                        continue
                    matched = True
                    break
                if not matched:
                    continue
            filtered.append(image)
        eligible_count = len(filtered)
        limits: list[int] = []
        if rate is not None:
            limits.append(math.ceil(eligible_count * rate / 100.0))
        if minutes is not None and effective_seconds is not None:
            limits.append(min(eligible_count, int(math.floor((minutes * 60.0) / effective_seconds))))
        if max_count is not None:
            limits.append(min(eligible_count, max_count))
        selected_count = max(0, min(limits)) if eligible_count > 0 else 0
        selected = filtered[:selected_count]
        selected_ids = [image.image_id for image in selected]
        calibrated = [image.calibrated_probability for image in selected]
        if selected and all(value is not None for value in calibrated):
            caught = sum(float(value) for value in calibrated if value is not None)
            remaining = sum(
                float(image.calibrated_probability)
                for image in filtered[selected_count:]
                if image.calibrated_probability is not None
            )
            estimation = {"status": "available", "caught": round(caught, 6), "remaining": round(remaining, 6)}
        else:
            estimation = {"status": "unavailable", "caught": None, "remaining": None, "reason": "calibrated_probability_missing"}
        time_seconds = round(selected_count * effective_seconds, 3) if effective_seconds is not None else None
        time_minutes = round(time_seconds / 60.0, 3) if time_seconds is not None else None
        return {
            "status": "ok",
            "percent": rate,
            "budget_minutes": minutes,
            "max_images": max_count,
            "sort_by": sort_by,
            "filters": {
                "class_name": class_filter,
                "statuses": sorted(status_filter) if status_filter is not None else None,
                "exclude_reviewed": exclude_reviewed,
            },
            "total_images": len(ordered),
            "eligible_images": eligible_count,
            "selected_count": selected_count,
            "selected_image_ids": selected_ids,
            "truncated": False,
            "time_seconds": time_seconds,
            "time_minutes": time_minutes,
            "time_source": time_source,
            "median_reviewed_ms": median_ms,
            "observed_duration_count": len(positive_durations),
            "estimation": estimation,
            "provenance": self._provenance(),
            "limitations": [
                "No default review time is assumed; only positive observed durations or reviewer-supplied seconds_per_image are used.",
                "Error estimates are unavailable without calibrated image probabilities.",
                "The selected list is a ranking preview, not a guarantee of error capture.",
            ],
        }

    def _current_annotations_for(self, image_id: str) -> list[dict[str, Any]] | None:
        if self.context is None or self.context.focus_image_id != image_id or self.context.current_annotations is None:
            return None
        return self.context.current_annotations

    def _validated_current_label(self, annotations: list[dict[str, Any]], box_id: str) -> dict[str, Any] | None:
        for entry in annotations:
            if not isinstance(entry, dict) or entry.get("box_id") != box_id:
                continue
            category = entry.get("category")
            coords = entry.get("coordinates")
            if not isinstance(category, str) or category not in CLASS_NAMES:
                raise ToolInputError("invalid_current_annotation")
            if not isinstance(coords, list) or len(coords) != 4:
                raise ToolInputError("invalid_current_annotation")
            clean = [
                _number(val, minimum=0.0, maximum=1.0, field="coordinate", code="invalid_current_annotation")
                for val in coords
            ]
            if clean[0] >= clean[2] or clean[1] >= clean[3]:
                raise ToolInputError("invalid_current_annotation")
            return {"box_id": box_id, "category": category, "coordinates": clean}
        return None

    def _missing_current_label(self, image, box, annotations: list[dict[str, Any]]) -> dict[str, Any] | None:
        for target in (f"agent-{box.box_id}", box.box_id):
            current = self._validated_current_label(annotations, target)
            if current is not None:
                return current
        original_ids = {item.box_id for item in image.boxes if item.original is not None}
        for entry in annotations:
            if isinstance(entry, dict) and isinstance(entry.get("box_id"), str) and entry["box_id"] in original_ids:
                continue
            if not isinstance(entry, dict) or not isinstance(entry.get("box_id"), str) or not isinstance(entry.get("category"), str) or entry["category"] not in CLASS_NAMES:
                raise ToolInputError("invalid_current_annotation")
            if entry["category"] != box.predicted.category:
                continue
            current = self._validated_current_label([entry], entry["box_id"])
            if iou(Label(category=current["category"], coordinates=current["coordinates"]), box.predicted) >= 0.5:
                return current
        return None

    def suggest_correction(self, image_id: str, box_id: str) -> dict[str, Any]:
        image = self._image(image_id)
        box = self._box(image, box_id)
        if box.status == "OK":
            return {
                "status": "ok",
                "image_id": image.image_id,
                "box_id": box.box_id,
                "action": "NONE",
                "proposal": None,
                "provenance": self._provenance(),
                "limitations": [
                    "No suspected error is flagged for this box in the queue artifact.",
                ],
            }
        evidence = {
            "status": box.status,
            "error_probability": box.error_probability,
            "impact_weight": box.impact_weight,
            "iou": iou(box.original, box.predicted),
            "description": box.description,
        }
        current_annotations = self._current_annotations_for(image.image_id)
        current_label = self._validated_current_label(current_annotations, box.box_id) if current_annotations is not None else None
        if current_annotations is not None:
            if box.status == "MISSING":
                if self._missing_current_label(image, box, current_annotations) is not None:
                    return {
                        "status": "insufficient_evidence",
                        "code": "proposal_already_present",
                        "image_id": image.image_id,
                        "box_id": box.box_id,
                        "provenance": self._provenance(),
                        "limitations": [
                            "The proposed box already exists in the current annotation snapshot.",
                        ],
                    }
            elif current_label is None:
                return {
                    "status": "insufficient_evidence",
                    "code": "target_label_missing",
                    "image_id": image.image_id,
                    "box_id": box.box_id,
                    "provenance": self._provenance(),
                    "limitations": [
                        "The target box no longer exists in the current annotation snapshot.",
                    ],
                }
            elif (box.status == "CLASS" and current_label["category"] == box.predicted.category) or (
                box.status == "LOOSE" and all(abs(a - b) <= 1e-6 for a, b in zip(current_label["coordinates"], box.predicted.coordinates))
            ):
                return {
                    "status": "insufficient_evidence",
                    "code": "proposal_already_present",
                    "image_id": image.image_id,
                    "box_id": box.box_id,
                    "provenance": self._provenance(),
                    "limitations": ["The current annotation already matches this proposal."],
                }
        base_hash = stable_hash(
            {
                "queue": self.digest,
                "image": image.model_dump(),
                "box_id": box.box_id,
                "current_label": current_label,
            }
        )
        proposal = None
        if box.status == "MISSING" and box.predicted:
            proposal = {
                "action": "ADD_BOX",
                "target_box_id": box.box_id,
                "label": {"box_id": f"agent-{box.box_id}", "category": box.predicted.category, "coordinates": box.predicted.coordinates},
            }
        elif box.status == "EXTRA" and box.original:
            proposal = {"action": "REMOVE_BOX", "target_box_id": box.box_id, "label": None}
        elif box.status == "CLASS" and box.original and box.predicted:
            preserved_coords = current_label["coordinates"] if current_label is not None else box.original.coordinates
            proposal = {
                "action": "CHANGE_CLASS",
                "target_box_id": box.box_id,
                "label": {"box_id": box.box_id, "category": box.predicted.category, "coordinates": preserved_coords},
            }
        elif box.status == "LOOSE" and box.original and box.predicted:
            preserved_category = current_label["category"] if current_label is not None else box.original.category
            proposal = {
                "action": "EDIT_BOX",
                "target_box_id": box.box_id,
                "label": {"box_id": box.box_id, "category": preserved_category, "coordinates": box.predicted.coordinates},
            }
        if proposal is None:
            return {
                "status": "insufficient_evidence",
                "code": "proposal_evidence_missing",
                "image_id": image.image_id,
                "box_id": box.box_id,
                "provenance": self._provenance(),
                "limitations": [
                    "Required original or predicted box evidence is missing.",
                ],
            }
        return {
            "status": "ok",
            "image_id": image.image_id,
            "box_id": box.box_id,
            "base_hash": base_hash,
            "evidence": evidence,
            "proposal": proposal,
            "review_status": "edited",
            "provenance": self._provenance(),
            "limitations": [
                "This proposal is advisory and requires explicit reviewer acceptance.",
                "The proposal is derived from model evidence and current saved annotations, not audited truth.",
            ],
        }

    def generate_report(
        self,
        session_id: str | None = None,
        total_images: int | None = None,
        reviewed: list[ReviewedItem] | list[dict[str, Any]] | None = None,
        budget_percent: float | None = None,
        queue_version: str | None = None,
    ) -> dict[str, Any]:
        if self.context is not None:
            session_id = self.context.session_id
            total_images = len(self.images)
            queue_version = self.context.queue_version
            if budget_percent is None and self.context.budget_percent is not None:
                budget_percent = self.context.budget_percent
            reviewed = list(self.context.reviewed_items) if (self.context.review_status_available and self.context.reviewed_items is not None) else None
        if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", session_id):
            raise ToolInputError("invalid_session_id")
        if not isinstance(total_images, int) or isinstance(total_images, bool) or total_images < 1:
            raise ToolInputError("invalid_total_images")
        if queue_version is not None and (not isinstance(queue_version, str) or len(queue_version) > 128):
            raise ToolInputError("invalid_queue_version")
        if budget_percent is not None:
            budget_percent = _number(budget_percent, minimum=5.0, maximum=50.0, field="budget_percent", code="invalid_budget_percent")
        budget_target = math.ceil(total_images * budget_percent / 100.0) if budget_percent is not None else None
        if reviewed is None:
            return {
                "status": "insufficient_evidence",
                "code": "review_status_unavailable",
                "session_id": session_id,
                "queue_version": queue_version,
                "total_images": total_images,
                "review_status_available": False,
                "reviewed_count": None,
                "skipped_count": None,
                "remaining_count": None,
                "coverage_percent": None,
                "confirmed_error_count": None,
                "confirmed_errors_by_code": {},
                "budget_percent": budget_percent,
                "budget_target": budget_target,
                "metrics": None,
                "metrics_status": "unavailable",
                "ranking_metrics": {"status": "unavailable", "reason": "no_human_audited_ground_truth"},
                "provenance": self._provenance(),
                "limitations": [
                    "Session review records are unavailable; progress is not fabricated.",
                    "Recall and lift are unavailable without human-audited ground truth.",
                ],
            }
        items = []
        for item in reviewed:
            try:
                items.append(item if isinstance(item, ReviewedItem) else ReviewedItem.model_validate(item))
            except Exception as exc:
                raise ToolInputError("invalid_reviewed_item") from exc
        seen = [item.image_id for item in items]
        if len(seen) != len(set(seen)):
            raise ToolInputError("duplicate_reviewed_image")
        if any(image_id not in self.images for image_id in seen):
            raise ToolInputError("reviewed_image_outside_queue")
        confirmed = [error for item in items for error in item.confirmed_errors]
        reviewed_count = sum(1 for item in items if item.review_status != "skipped")
        skipped_count = sum(1 for item in items if item.review_status == "skipped")
        positive_durations = [
            float(item.duration_ms)
            for item in items
            if item.duration_ms is not None and item.duration_ms > 0 and item.review_status != "skipped"
        ]
        errors_by_code = Counter(error.code for error in confirmed)
        metrics = None
        if reviewed_count:
            metrics = {
                "confirmed_error_density": round(len(confirmed) / reviewed_count, 6),
                "confirmed_errors_by_code": dict(sorted(errors_by_code.items())),
                "median_duration_ms": statistics.median(positive_durations) if positive_durations else None,
            }
        return {
            "status": "ok",
            "session_id": session_id,
            "queue_version": queue_version,
            "total_images": total_images,
            "review_status_available": True,
            "reviewed_count": reviewed_count,
            "skipped_count": skipped_count,
            "remaining_count": max(0, total_images - reviewed_count - skipped_count),
            "coverage_percent": round(reviewed_count / total_images * 100.0, 3),
            "confirmed_error_count": len(confirmed),
            "confirmed_errors_by_code": dict(sorted(errors_by_code.items())),
            "budget_percent": budget_percent,
            "budget_target": budget_target,
            "metrics": metrics,
            "metrics_status": "real_counts_only" if reviewed_count else "no_reviewed_items",
            "ranking_metrics": {"status": "unavailable", "reason": "no_human_audited_ground_truth"},
            "provenance": self._provenance(),
            "limitations": [
                "Recall and lift are unavailable without human-audited ground truth.",
                "Ranking metrics must not be inferred from injected-test labels.",
                "Zero review durations are excluded from observed median duration.",
            ],
        }

    def run(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if tool not in TOOL_NAMES:
            raise ToolInputError("unknown_tool")
        if not isinstance(arguments, dict):
            raise ToolInputError("invalid_arguments")
        if self.scope == "evaluation" and tool not in EVALUATION_TOOL_NAMES:
            raise ToolInputError("session_required")
        allowed = {
            "explain_risk": {"image_id", "box_id"},
            "audit_dataset": {"class_name", "statuses", "reviewed", "reviewed_image_ids", "sort_by", "limit"},
            "optimize_budget": {
                "percent",
                "seconds_per_image",
                "reviewed_durations_ms",
                "sort_by",
                "budget_minutes",
                "max_images",
                "class_name",
                "statuses",
                "exclude_reviewed",
                "reviewed_image_ids",
            },
            "suggest_correction": {"image_id", "box_id"},
            "generate_report": {"session_id", "total_images", "reviewed", "budget_percent", "queue_version"},
            "evaluation_results": {"topic"},
            "economic_tradeoff": {"budget_percent", "budget_hours", "ranking", "image_count", "error_rate_percent", "seconds_clean", "seconds_error"},
            "audit_progress": {"disagreement_limit"},
            "pilot_progress": set(),
            "evaluation_report": set(),
        }[tool]
        unknown = set(arguments) - allowed
        if unknown:
            raise ToolInputError("unknown_argument")
        if tool in EVALUATION_TOOL_NAMES:
            from .evaluation_tools import EvaluationTools
            method = getattr(EvaluationTools(), tool)
        else:
            method = getattr(self, tool)
        try:
            return method(**arguments)
        except ToolInputError:
            raise
        except (TypeError, ValueError) as exc:
            raise ToolInputError("invalid_arguments") from exc
