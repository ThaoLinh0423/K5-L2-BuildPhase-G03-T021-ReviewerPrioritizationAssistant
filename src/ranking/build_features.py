import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile

from validate_inputs import ROOT, SPLITS, validate_inputs


GROUP_A = ["has_label", "has_prediction", "class_mismatch", "iou", "confidence",
           "model_variance", "num_models_agreed", "label_class_id", "pred_class_id"]
GEOMETRY = ["width", "height", "area", "aspect_ratio", "center_x", "center_y", "bottom_y"]
GROUP_D = [f"{side}_{field}" for side in ("label", "pred") for field in GEOMETRY]
GROUP_D += ["center_distance", "width_log_ratio", "height_log_ratio", "area_log_ratio"]
GROUP_D += [f"{side}_{field}_zscore" for side in ("label", "pred") for field in ("log_area", "log_aspect")]
FEATURE_COLUMNS = GROUP_A + GROUP_D
IDENTITY_COLUMNS = ["image_id", "candidate_index", "split", "annotation_source", "session_id", "video_id"]
NON_FEATURE_COLUMNS = IDENTITY_COLUMNS + ["status", "is_injected"]


def rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            yield json.loads(line)


def geometry(box):
    if box is None:
        return dict.fromkeys(GEOMETRY)
    x1, y1, x2, y2 = box
    width, height = x2 - x1, y2 - y1
    return dict(width=width, height=height, area=width * height, aspect_ratio=width / height,
                center_x=(x1 + x2) / 2, center_y=(y1 + y2) / 2, bottom_y=y2)


def fit_reference(candidates, fit_image_ids):
    moments = defaultdict(lambda: [0, 0.0, 0.0])
    classes = set()
    for row in candidates:
        if row["image_id"] not in fit_image_ids or row["inference"] == "unconfirmed":
            continue
        for side in ("label", "pred"):
            box = row[f"{side}_bbox"]
            if box is None:
                continue
            category = row[f"{side}_class"]
            classes.add(category)
            shape = geometry(box)
            for field, value in (("log_area", math.log(shape["area"])),
                                 ("log_aspect", math.log(shape["aspect_ratio"]))):
                for group in (category, "__all__"):
                    key = json.dumps([side, group, field])
                    state = moments[key]
                    state[0] += 1
                    delta = value - state[1]
                    state[1] += delta / state[0]
                    state[2] += delta * (value - state[1])
    if not classes:
        raise ValueError("Reference fit requires usable Meta-Train boxes")
    statistics = {key: dict(count=count, mean=mean, std=math.sqrt(max(0.0, m2 / count)))
                  for key, (count, mean, m2) in sorted(moments.items())}
    return {"classes": {name: index for index, name in enumerate(sorted(classes))},
            "statistics": statistics, "fit_image_ids": sorted(fit_image_ids)}


def zscore(value, side, category, field, reference):
    statistics = reference["statistics"]
    state = statistics.get(json.dumps([side, category, field]))
    if state is None or state["count"] < 2:
        state = statistics.get(json.dumps([side, "__all__", field]))
    if state is None or state["std"] <= 1e-12:
        return None
    return (value - state["mean"]) / state["std"]


def extract_features(row, reference):
    label = geometry(row["label_bbox"])
    pred = geometry(row["pred_bbox"])
    has_label = row["label_bbox"] is not None
    has_pred = row["pred_bbox"] is not None
    paired = has_label and has_pred
    features = dict(has_label=int(has_label), has_prediction=int(has_pred),
                    class_mismatch=int(row["label_class"] != row["pred_class"]) if paired else None)
    for field in ("iou", "confidence", "model_variance", "num_models_agreed"):
        features[field] = row[field]
    for side, shape in (("label", label), ("pred", pred)):
        category = row[f"{side}_class"]
        features[f"{side}_class_id"] = reference["classes"].get(category, -1)
        features.update({f"{side}_{field}": value for field, value in shape.items()})
        for field, original in (("log_area", "area"), ("log_aspect", "aspect_ratio")):
            value = shape[original]
            features[f"{side}_{field}_zscore"] = (
                zscore(math.log(value), side, category, field, reference) if value is not None else None)
    features["center_distance"] = math.hypot(label["center_x"] - pred["center_x"],
                                               label["center_y"] - pred["center_y"]) if paired else None
    for field in ("width", "height", "area"):
        features[f"{field}_log_ratio"] = math.log(label[field] / pred[field]) if paired else None
    if any(value is not None and not math.isfinite(value) for value in features.values()):
        raise ValueError(f"Nonfinite feature for {row['image_id']}, candidate {row['candidate_index']}")
    return features


def load_mapping(path):
    mapping = {}
    session_splits = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"image_id", "split", "session_id", "video_id"}
        if not required <= set(reader.fieldnames or []):
            raise ValueError(f"{path}: missing image/split/session/video columns")
        for line_number, row in enumerate(reader, 2):
            if any(not row.get(field) for field in required) or row["image_id"] in mapping:
                raise ValueError(f"{path}:{line_number}: empty field or duplicate image_id")
            session = row["session_id"]
            if session in session_splits and session_splits[session] != row["split"]:
                raise ValueError(f"{path}:{line_number}: session {session} spans multiple splits")
            session_splits[session] = row["split"]
            mapping[row["image_id"]] = row
    return mapping


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def build_dataset(input_dir, mapping_path, output, fit_ids=None):
    output = output.resolve()
    if output.is_relative_to(input_dir.resolve()) or output == mapping_path.resolve():
        raise ValueError("Output must be separate from the source matching data and split mapping")
    source_paths = [mapping_path, input_dir / "run_config.json"]
    source_paths += [input_dir / split / name for split in SPLITS
                     for name in ("images.jsonl", "candidates.jsonl", "targets.jsonl", "events.jsonl", "summary.json")]
    fingerprints = {str(path.resolve()): digest(path) for path in source_paths}
    validation = validate_inputs(input_dir)
    if not validation["valid"]:
        raise ValueError("Input validation failed:\n" + "\n".join(validation["errors"][:10]))
    mapping = load_mapping(mapping_path)
    images = {}
    for split in SPLITS:
        images[split] = list(rows(input_dir / split / "images.jsonl"))
        expected_ids = {image_id for image_id, item in mapping.items() if item["split"] == split}
        if {row["image_id"] for row in images[split]} != expected_ids:
            raise ValueError(f"{split}: image membership differs from split mapping")
    eligible = {row["image_id"] for row in images["meta_train"] if row["inference"] != "unconfirmed"}
    selected = eligible if fit_ids is None else set(fit_ids)
    if not selected or not selected <= eligible:
        raise ValueError("Fit image IDs must be a nonempty subset of confirmed Meta-Train images")
    reference = fit_reference(rows(input_dir / "meta_train/candidates.jsonl"), selected)
    manifest = dict(schema_version=1, feature_columns=FEATURE_COLUMNS,
                    feature_groups={"A": GROUP_A, "D": GROUP_D},
                    categorical_features=["label_class_id", "pred_class_id"],
                    non_feature_columns=NON_FEATURE_COLUMNS, target="is_injected",
                    reference=reference, source_sha256=fingerprints, splits={},
                    conventions={"missing": "SQL NULL; class IDs use -1 for absent or unseen classes",
                                 "geometry": "normalized XYXY; width/height aspect ratio in normalized coordinates",
                                 "log_ratios": "log(label geometry / prediction geometry)",
                                 "zscore": "signed population z-score of log geometry by side and class; global side fallback for absent/singleton class; NULL for zero variance",
                                 "reference_fit": "Meta-Train only; refit using --fit-image-ids for each internal validation fold",
                                 "val_target": "is_injected from Val Profile V for probability calibration and tuning"})
    output.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(dir=output.parent, suffix=".sqlite.tmp")
    os.close(handle)
    temporary = Path(temporary_name)
    try:
        connection = sqlite3.connect(temporary)
        try:
            connection.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("CREATE TABLE images (image_id TEXT PRIMARY KEY, split TEXT, session_id TEXT, video_id TEXT, inference TEXT, usable_candidates INTEGER)")
            for split in SPLITS:
                definitions = ["image_id TEXT NOT NULL", "candidate_index INTEGER NOT NULL", "split TEXT NOT NULL",
                               "annotation_source TEXT NOT NULL", "session_id TEXT NOT NULL", "video_id TEXT NOT NULL",
                               "status TEXT NOT NULL", "is_injected INTEGER"]
                definitions += [f"{field} REAL" for field in FEATURE_COLUMNS]
                definitions.append("PRIMARY KEY (image_id, candidate_index)")
                connection.execute(f"CREATE TABLE {split} ({', '.join(definitions)})")
                targets = {(row["image_id"], row["candidate_index"]): row["is_injected"]
                           for row in rows(input_dir / split / "targets.jsonl")}
                counts = defaultdict(int)
                null_counts = dict.fromkeys(FEATURE_COLUMNS, 0)
                positive = 0
                placeholders = ", ".join("?" for _ in NON_FEATURE_COLUMNS + FEATURE_COLUMNS)
                for row in rows(input_dir / split / "candidates.jsonl"):
                    if row["inference"] == "unconfirmed":
                        continue
                    image_id = row["image_id"]
                    identity = mapping[image_id]
                    target = targets.get((image_id, row["candidate_index"]))
                    features = extract_features(row, reference)
                    record = [image_id, row["candidate_index"], split, row["annotation_source"],
                              identity["session_id"], identity["video_id"], row["status"], target]
                    record += [features[field] for field in FEATURE_COLUMNS]
                    connection.execute(f"INSERT INTO {split} VALUES ({placeholders})", record)
                    counts[image_id] += 1
                    positive += target == 1
                    for field, value in features.items():
                        null_counts[field] += value is None
                for row in images[split]:
                    identity = mapping[row["image_id"]]
                    connection.execute("INSERT INTO images VALUES (?, ?, ?, ?, ?, ?)",
                                       (row["image_id"], split, identity["session_id"], identity["video_id"],
                                        row["inference"], counts[row["image_id"]]))
                row_count = sum(counts.values())
                if row_count != validation["splits"][split]["usable_candidates"]:
                    raise ValueError(f"{split}: feature count differs from validated candidate count")
                manifest["splits"][split] = dict(rows=row_count, images=len(images[split]),
                                                positive_targets=positive, feature_null_counts=null_counts,
                                                excluded_candidates=validation["splits"][split]["excluded_candidates"])
            for path in source_paths:
                if digest(path) != fingerprints[str(path.resolve())]:
                    raise ValueError(f"Source changed during feature extraction: {path}")
            connection.execute("INSERT INTO metadata VALUES (?, ?)", ("manifest", json.dumps(manifest, allow_nan=False)))
            connection.commit()
        finally:
            connection.close()
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Build TV3 A/D features and fit Meta-Train geometry references.")
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data/matching")
    parser.add_argument("--mapping", type=Path, default=ROOT / "data/splits/splits_video_mapping.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data/features/box_features.sqlite")
    parser.add_argument("--fit-image-ids", type=Path, help="JSON array of Meta-Train IDs used to fit references for an internal training fold")
    args = parser.parse_args()
    try:
        fit_ids = None
        if args.fit_image_ids:
            fit_ids = json.loads(args.fit_image_ids.read_text(encoding="utf-8-sig"))
            if not isinstance(fit_ids, list) or not all(isinstance(value, str) for value in fit_ids):
                raise ValueError("--fit-image-ids must contain a JSON array of strings")
        manifest = build_dataset(args.input_dir, args.mapping, args.output, fit_ids)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Feature extraction failed: {error}\n")
    for split, summary in manifest["splits"].items():
        print(f"{split}: {summary['rows']} rows, {summary['positive_targets']} positive targets")
    print(f"Saved {len(FEATURE_COLUMNS)} features to {args.output}")


if __name__ == "__main__":
    main()
