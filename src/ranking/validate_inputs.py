import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SPLITS = ("meta_train", "val", "test")
ERROR_TYPES = {"MISSING", "EXTRA", "CLASS", "LOOSE"}
INFERENCES = {"observed", "confirmed_empty", "unconfirmed"}
FIELDS = {
    "images": {"inference", "labels", "predictions", "rows"},
    "candidates": {"candidate_index", "label_index", "pred_index", "label_class",
                   "pred_class", "label_bbox", "pred_bbox", "iou", "confidence",
                   "model_variance", "num_models_agreed", "status", "inference"},
    "targets": {"candidate_index", "event_index", "injected_error", "is_injected"},
    "events": {"event_index", "error_type", "candidate_index", "outcome"},
}


def integer(value):
    return type(value) is int and value >= 0


def number(value, minimum=0, maximum=math.inf):
    return type(value) in (int, float) and math.isfinite(value) and minimum <= value <= maximum


def valid_box(box):
    return (isinstance(box, list) and len(box) == 4
            and all(number(value, 0, 1) for value in box)
            and box[0] < box[2] and box[1] < box[3])


def read_object(path):
    try:
        with path.open(encoding="utf-8-sig") as stream:
            value = json.load(stream)
    except (ValueError, UnicodeError) as error:
        raise ValueError(f"{path}: invalid JSON: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def read_rows(path, kind, split, errors):
    rows = {}
    source = "original" if split == "val" else "injected"
    required = FIELDS[kind] | {"image_id", "split", "annotation_source"}
    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            location = f"{path}:{line_number}"
            try:
                row = json.loads(line)
            except ValueError as error:
                errors.append(f"{location}: invalid JSON: {error}")
                continue
            if not isinstance(row, dict) or not required <= row.keys():
                errors.append(f"{location}: missing required fields or expected an object")
                continue
            if not isinstance(row["image_id"], str) or not row["image_id"]:
                errors.append(f"{location}: invalid image_id")
                continue
            if row["split"] != split or row["annotation_source"] != source:
                errors.append(f"{location}: split or annotation_source mismatch")
            scalar_fields = {"inference", "status", "error_type", "outcome", "injected_error"} & row.keys()
            if any(row[field] is not None and not isinstance(row[field], str) for field in scalar_fields):
                errors.append(f"{location}: status, inference and error fields must be strings or null")
                continue
            key = row["image_id"]
            index_field = "event_index" if kind == "events" else "candidate_index"
            if kind != "images":
                if not integer(row[index_field]):
                    errors.append(f"{location}: invalid {index_field}")
                    continue
                key = (key, row[index_field])
            if key in rows:
                errors.append(f"{location}: duplicate {kind} key {key}")
                continue
            rows[key] = (row, location)
    return rows


def validate_split(folder, split, run_config):
    errors = []
    tables = {kind: read_rows(folder / f"{kind}.jsonl", kind, split, errors) for kind in FIELDS}
    images, candidates, targets, events = (tables[kind] for kind in FIELDS)
    nulls = Counter()
    inference_counts = Counter()
    candidate_counts = Counter()
    side_indexes = defaultdict(lambda: {"label": [], "pred": [], "candidate": []})
    usable = set()
    unconfirmed = []
    for image_id, (row, location) in images.items():
        inference = row["inference"]
        if inference not in INFERENCES:
            errors.append(f"{location}: invalid inference")
        if not integer(row["labels"]) or not integer(row["rows"]):
            errors.append(f"{location}: invalid labels/rows count")
        predictions = row["predictions"]
        valid_predictions = integer(predictions)
        if inference == "unconfirmed":
            unconfirmed.append(image_id)
            valid_predictions = predictions is None
        elif inference == "confirmed_empty":
            valid_predictions = type(predictions) is int and predictions == 0
        elif inference == "observed":
            valid_predictions = integer(predictions) and predictions > 0
        if not valid_predictions:
            errors.append(f"{location}: predictions count inconsistent with inference")

    for key, (row, location) in candidates.items():
        image_id, index = key
        image = images.get(image_id)
        if image is None:
            errors.append(f"{location}: image_id missing from images")
            continue
        inference = row["inference"]
        if inference != image[0]["inference"]:
            errors.append(f"{location}: inference differs from image")
        if inference in ("observed", "confirmed_empty") and inference == image[0]["inference"]:
            usable.add(key)
        inference_counts[str(inference)] += 1
        candidate_counts[image_id] += 1
        side_indexes[image_id]["candidate"].append(index)
        nulls.update(field for field in FIELDS["candidates"] if row[field] is None)
        for side in ("label", "pred"):
            side_index = row[f"{side}_index"]
            box = row[f"{side}_bbox"]
            category = row[f"{side}_class"]
            if side_index is None:
                if box is not None or category is not None:
                    errors.append(f"{location}: absent {side} must have null bbox/class")
            elif not integer(side_index) or not valid_box(box) or not isinstance(category, str) or not category:
                errors.append(f"{location}: invalid {side} index, bbox or class")
            else:
                side_indexes[image_id][side].append(side_index)
        has_label = row["label_index"] is not None
        has_pred = row["pred_index"] is not None
        if not has_label and not has_pred:
            errors.append(f"{location}: both sides absent")
        if has_pred:
            if not number(row["confidence"], 0, 1):
                errors.append(f"{location}: invalid confidence")
            if row["model_variance"] is not None and not number(row["model_variance"]):
                errors.append(f"{location}: invalid model_variance")
            agreed = row["num_models_agreed"]
            if agreed is not None and (not integer(agreed) or agreed == 0):
                errors.append(f"{location}: invalid num_models_agreed")
        elif any(row[field] is not None for field in ("confidence", "model_variance", "num_models_agreed")):
            errors.append(f"{location}: absent prediction must have null prediction fields")
        if has_label and has_pred:
            if not number(row["iou"], 0, 1) or row["status"] not in ("OK", "CLASS", "LOOSE"):
                errors.append(f"{location}: paired candidate has invalid IoU/status")
        elif row["iou"] is not None:
            errors.append(f"{location}: unpaired candidate must have null IoU")
        expected = None
        if inference == "unconfirmed":
            if has_pred or row["status"] is not None:
                errors.append(f"{location}: unconfirmed candidate has prediction/status")
        elif not has_label:
            expected = "MISSING"
        elif not has_pred:
            expected = "EXTRA"
        if expected and row["status"] != expected:
            errors.append(f"{location}: expected status {expected}")

    for image_id, (row, location) in images.items():
        if candidate_counts[image_id] != row["rows"]:
            errors.append(f"{location}: candidate row count mismatch")
        for side, count_field in (("label", "labels"), ("pred", "predictions"), ("candidate", "rows")):
            indexes = side_indexes[image_id][side]
            count = row[count_field]
            if count is None:
                count = 0
            if integer(count) and (len(indexes) != count or sorted(indexes) != list(range(len(indexes)))):
                errors.append(f"{location}: {side} indexes/count mismatch")

    label_counts = Counter()
    for key, (row, location) in targets.items():
        if key not in usable:
            errors.append(f"{location}: target has no usable candidate")
        label = row["is_injected"]
        if type(label) is not int or label not in (0, 1):
            errors.append(f"{location}: is_injected must be integer 0 or 1")
            continue
        label_counts[str(label)] += 1
        if label == 0:
            if row["event_index"] is not None or row["injected_error"] is not None:
                errors.append(f"{location}: negative target must have null event/error")
        else:
            event_index = row["event_index"]
            event = events.get((key[0], event_index)) if integer(event_index) else None
            if (event is None or event[0]["candidate_index"] != key[1]
                    or event[0]["error_type"] != row["injected_error"]):
                errors.append(f"{location}: positive target/event link mismatch")
    if split == "val":
        if targets or events:
            errors.append(f"{folder}: original Val must not contain injected targets/events")
    else:
        for key in sorted(usable - targets.keys()):
            errors.append(f"{candidates[key][1]}: usable candidate missing target")

    outcomes = Counter()
    linked_candidates = set()
    event_indexes = defaultdict(list)
    for key, (row, location) in events.items():
        image = images.get(key[0])
        event_indexes[key[0]].append(key[1])
        outcomes[str(row["outcome"])] += 1
        if image is None or row["error_type"] not in ERROR_TYPES:
            errors.append(f"{location}: invalid event image/error_type")
            continue
        candidate_index = row["candidate_index"]
        expected_outcome = "unconfirmed" if image[0]["inference"] == "unconfirmed" else "unlinked"
        if candidate_index is not None:
            candidate_key = (key[0], candidate_index) if integer(candidate_index) else None
            candidate = candidates.get(candidate_key)
            target = targets.get(candidate_key)
            if candidate is None or candidate_key not in usable:
                errors.append(f"{location}: event points to absent/excluded candidate")
                continue
            if candidate_key in linked_candidates:
                errors.append(f"{location}: multiple events link to one candidate")
            linked_candidates.add(candidate_key)
            expected_outcome = "correct" if candidate[0]["status"] == row["error_type"] else "wrong_status"
            if (target is None or target[0]["is_injected"] != 1
                    or target[0]["event_index"] != key[1]
                    or target[0]["injected_error"] != row["error_type"]):
                errors.append(f"{location}: event/positive target link mismatch")
        if row["outcome"] != expected_outcome:
            errors.append(f"{location}: event outcome mismatch, expected {expected_outcome}")
    for image_id, indexes in event_indexes.items():
        if sorted(indexes) != list(range(len(indexes))):
            errors.append(f"{folder / 'events.jsonl'}: noncontiguous event indexes for {image_id}")

    summary = read_object(folder / "summary.json")
    counts = {"images": len(images), "rows": len(candidates), "usable_candidates": len(usable),
              "label_boxes": sum(len(value["label"]) for value in side_indexes.values()),
              "prediction_boxes": sum(len(value["pred"]) for value in side_indexes.values())}
    for field, expected in counts.items():
        if summary.get(field) != expected:
            errors.append(f"{folder / 'summary.json'}: {field} mismatch, expected {expected}")
    config_split = run_config["splits"][split]
    for path, configured in ((folder / "summary.json", summary.get("unconfirmed")),
                             (folder.parent / "run_config.json", config_split.get("unconfirmed"))):
        if not isinstance(configured, list) or sorted(configured) != sorted(unconfirmed):
            errors.append(f"{path}: {split} unconfirmed IDs mismatch")
    if config_split.get("annotation_source") != ("original" if split == "val" else "injected"):
        errors.append(f"{folder.parent / 'run_config.json'}: {split} annotation_source mismatch")
    if summary.get("config") != run_config.get("thresholds"):
        errors.append(f"{folder / 'summary.json'}: thresholds differ from run_config")
    return dict(counts, excluded_candidates=len(candidates) - len(usable),
                positive_targets=label_counts["1"], negative_targets=label_counts["0"],
                calibration_labels_available=bool(targets) if split == "val" else None,
                unconfirmed_image_ids=sorted(unconfirmed), candidate_inference_counts=dict(inference_counts),
                null_counts={field: nulls[field] for field in sorted(FIELDS["candidates"])},
                event_count=len(events), event_outcomes=dict(outcomes), errors=errors)


def validate_inputs(input_dir):
    report = {"valid": False, "splits": {}, "errors": [], "notes": [
        "Unconfirmed candidates are excluded from usable counts.",
        "Val has original annotations and no supervised calibration labels.",
        "A negative target means no linked known injected event; real label errors may still exist.",
        "Unlinked events remain in event totals for downstream evaluation.",
    ]}
    try:
        config = read_object(input_dir / "run_config.json")
        if (not isinstance(config.get("thresholds"), dict)
                or not isinstance(config.get("splits"), dict)
                or any(not isinstance(config["splits"].get(split), dict) for split in SPLITS)):
            raise ValueError(f"{input_dir / 'run_config.json'}: expected thresholds and all three split objects")
        for split in SPLITS:
            result = validate_split(input_dir / split, split, config)
            report["splits"][split] = result
            report["errors"].extend(result["errors"])
    except (OSError, ValueError, TypeError, AttributeError) as error:
        report["errors"].append(str(error))
    report["valid"] = not report["errors"]
    return report


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Validate TV2 matching inputs for TV3 ranking.")
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data/matching")
    parser.add_argument("--output", type=Path, default=ROOT / "results/ranking/input_validation.json")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.input_dir.resolve()):
        parser.error("--output must be outside the input directory")
    report = validate_inputs(args.input_dir)
    write_report(args.output, report)
    for split, result in report["splits"].items():
        print(f"{split}: {result['usable_candidates']}/{result['rows']} usable, "
              f"{result['positive_targets']} positive, {result['negative_targets']} negative, "
              f"{len(result['errors'])} errors")
    print(f"{'PASS' if report['valid'] else 'FAIL'}: {args.output}")
    for error in report["errors"][:10]:
        print(error)
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
