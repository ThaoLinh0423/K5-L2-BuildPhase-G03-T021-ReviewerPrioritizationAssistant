"""Export review queues using frozen model features and calibration."""
import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from build_features import ROOT, FEATURE_COLUMNS, digest, extract_features, load_mapping, rows
from validate_inputs import validate_inputs, write_report


def aggregate(probabilities, method="max", top_k=5, tail_k=20, tail_weight=0.5):
    if method == "tail_risk":
        ordered = sorted(probabilities, reverse=True)
        return (sum(ordered[:top_k]) + tail_weight * sum(ordered[top_k:tail_k])) / (top_k + tail_weight * (tail_k - top_k))
    if method == "max":
        return max(probabilities, default=0.0)
    if method == "noisy_or":
        return 1.0 - math.prod(1.0 - p for p in probabilities)
    raise ValueError(method)


def impact(category, box):
    """Geometric proximity proxy in [0,1], not physical distance."""
    x1, y1, x2, y2 = box
    near = (math.sqrt(max(0, (x2 - x1) * (y2 - y1))) + y2) / 2
    return (3.0 if category in {"person", "pedestrian", "rider"} else 1.0) * (0.5 + 0.5 * near)


def load_feature_config(model_dir):
    config = json.loads((model_dir / "feature_config.json").read_text(encoding="utf-8"))
    columns = config.get("features", config.get("feature_columns"))
    if not columns or len(columns) != len(set(columns)):
        raise ValueError("Feature configuration must contain unique feature names")
    config["feature_columns"] = columns
    if "reference" not in config:
        config["reference"] = json.loads((model_dir / "reference.json").read_text(encoding="utf-8"))
    return config


def feature_matrix(candidates, config, feature_file=None, context=None):
    columns = config["feature_columns"]
    if feature_file is None:
        unsupported = set(columns) - set(FEATURE_COLUMNS)
        if unsupported and context is None:
            raise ValueError(
                f"Local extractor cannot build {len(unsupported)} model features. "
                "Provide --test-features with the V7.4 Test CSV/Parquet generated "
                "by the training feature pipeline; missing features will not be filled with zeros."
            )
        matrix = pd.DataFrame([extract_features(r, config["reference"]) for r in candidates], columns=columns)
        if unsupported:
            from features_v74 import image_features, normalize
            groups = defaultdict(list)
            for row in candidates:
                groups[row["image_id"]].append(row)
            extra = {(r["image_id"], r["candidate_index"]): r for group in groups.values() for r in image_features(group)}
            records = []
            for row in candidates:
                image_id = row["image_id"]
                if image_id not in context:
                    raise ValueError(f"Missing scene context for {image_id}")
                record = dict(extra[(image_id, row["candidate_index"])])
                for field, vocabulary in config["context_vocab"].items():
                    for value in vocabulary:
                        key = re.sub(r"[^a-z0-9]+", "_", value).strip("_")
                        record[f"v69_{field}_{key}"] = int(normalize(context[image_id].get(field)) == value)
                missing = unsupported - record.keys()
                if missing:
                    raise ValueError(f"Unsupported model features: {sorted(missing)}")
                records.append(record)
            extras = pd.DataFrame(records)
            for column in unsupported:
                matrix[column] = extras[column]
    else:
        frame = pd.read_parquet(feature_file) if feature_file.suffix.lower() == ".parquet" else pd.read_csv(feature_file, dtype={"image_id": str})
        keys = ["image_id", "candidate_index"]
        missing = set(keys + columns) - set(frame.columns)
        if missing:
            raise ValueError(f"Feature file missing columns: {sorted(missing)}")
        if frame.duplicated(keys).any():
            raise ValueError("Duplicate candidate identities in feature file")
        if "split" in frame and not frame["split"].eq("test").all():
            raise ValueError("Test feature file contains non-Test rows")
        frame = frame.set_index(keys)
        identities = pd.MultiIndex.from_tuples([(r["image_id"], r["candidate_index"]) for r in candidates], names=keys)
        if len(frame) != len(identities) or not identities.isin(frame.index).all():
            raise ValueError("Feature file identities do not match Test candidates")
        matrix = frame.loc[identities, columns].reset_index(drop=True)
    matrix = matrix.apply(pd.to_numeric, errors="raise")
    if np.isinf(matrix.to_numpy(dtype=float)).any():
        raise ValueError("Infinite feature values")
    for column in config["categorical_features"]:
        values = matrix[column]
        if values.isna().any() or not values.eq(np.floor(values)).all():
            raise ValueError(f"Invalid categorical feature: {column}")
        matrix[column] = values.astype("int32")
    if "features" in config:
        for column in columns:
            if column not in config["categorical_features"]:
                matrix[column] = matrix[column].astype("float32")
    return matrix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregation", choices=["max", "noisy_or", "tail_risk"], default=None)
    parser.add_argument("--output", type=Path, default=ROOT / "data/queue")
    parser.add_argument("--test-features", type=Path, help="Optional matching Test CSV/Parquet")
    parser.add_argument("--context", type=Path, default=ROOT / "data/injected/test_noisy.json")
    args = parser.parse_args()
    matching = ROOT / "data/matching"
    model_dir = ROOT / "models/lightgbm"
    validation = validate_inputs(matching)
    if not validation["valid"]:
        raise ValueError(validation["errors"][:10])
    config = load_feature_config(model_dir)
    training = json.loads((model_dir / "training_config.json").read_text())
    aggregation = args.aggregation or ("tail_risk" if "features" in config else "max")
    aggregation_params = training.get("aggregation", {}) if aggregation == "tail_risk" else {}
    context = json.loads(args.context.read_text(encoding="utf-8")) if "features" in config and args.test_features is None else None
    model = lgb.Booster(model_file=str(model_dir / "model.txt"))
    if model.feature_name() != config["feature_columns"]:
        raise ValueError("Model feature order differs from configuration")
    mapping = load_mapping(ROOT / "data/splits/splits_video_mapping.csv")
    session_sets = {split: {r["session_id"] for r in mapping.values() if r["split"] == split}
                    for split in ("meta_train", "val", "test")}
    if any(session_sets[a] & session_sets[b] for a, b in [("meta_train", "val"), ("val", "test"), ("meta_train", "test")]):
        raise ValueError("Session leakage across splits")

    def predict(split):
        candidates = [r for r in rows(matching / split / "candidates.jsonl") if r["inference"] != "unconfirmed"]
        matrix = feature_matrix(candidates, config, args.test_features if split == "test" else None, context)
        scores = model.predict(matrix, num_threads=2)
        if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
            raise ValueError("Invalid model probabilities")
        return candidates, scores

    artifact = json.loads((model_dir / "calibrator.json").read_text())
    candidates, raw = predict("test")
    if artifact.get("method") == "identity":
        probabilities = raw.copy()
        score_status = "raw_model_probability"
    elif artifact.get("method") == "isotonic":
        for name in ("model", "feature_config"):
            filename = "model.txt" if name == "model" else "feature_config.json"
            if artifact.get(name + "_sha256") != digest(model_dir / filename):
                raise ValueError("Calibration artifact does not match " + filename)
        probabilities = np.interp(raw, artifact["x"], artifact["y"])
        score_status = "calibrated_on_injected_val"
    else:
        raise ValueError("Unsupported frozen calibration method")
    if not np.isfinite(probabilities).all() or ((probabilities < 0) | (probabilities > 1)).any():
        raise ValueError("Invalid calibrated probabilities")
    overlays = {r["image_id"]: r for r in rows(matching / "test/overlays.jsonl")}
    images = {r["image_id"]: dict(image_id=r["image_id"], image_path=mapping[r["image_id"]]["image_name"],
              risk_score=0.0, safety_score=0.0, boxes=[], score_status=score_status)
              for r in rows(matching / "test/images.jsonl") if r["inference"] != "unconfirmed"}
    overlay_lookup = {(image_id, b["candidate_index"]): b for image_id, row in overlays.items() for b in row["boxes"]}
    scored = []
    for candidate, score, probability in zip(candidates, raw, probabilities):
        key = candidate["image_id"], candidate["candidate_index"]
        box = dict(overlay_lookup[key])
        category = candidate.get("label_class") or candidate.get("pred_class")
        weight = impact(category, box["coordinates"])
        box.update(category_name=category, raw_score=float(score), error_probability=float(probability), impact_weight=weight)
        images[key[0]]["boxes"].append(box)
        scored.append(dict(image_id=key[0], candidate_index=key[1], raw_score=float(score), error_probability=float(probability), impact_weight=weight))
    for item in images.values():
        item["risk_score"] = aggregate([b["error_probability"] for b in item["boxes"]], aggregation, **aggregation_params)
        item["safety_score"] = sum(b["error_probability"] * b["impact_weight"] for b in item["boxes"])
    # Validate the actual TV4 contract before writing any artifacts.
    import sys
    sys.path.insert(0, str(ROOT / "app/backend"))
    from app.schemas import QueueImageItem
    for item in images.values():
        QueueImageItem.model_validate(item)
    for name, field in [("risk", "risk_score"), ("safety", "safety_score")]:
        queue = sorted(images.values(), key=lambda r: (-r[field], r["image_id"]))
        write_report(args.output / f"test_{name}.json", [dict(item, rank=i) for i, item in enumerate(queue, 1)])
    write_report(ROOT / "data/predictions/lightgbm/test_calibrated_scores.json", scored)
    report = dict(images=len(images), candidates=len(candidates),
                  aggregation=aggregation, aggregation_parameters=aggregation_params,
                  calibration=artifact.get("method"), score_status=score_status,
                  risk_semantics="Tail Risk divided by fixed maximum weight sum to preserve ranking in [0,1]; not an image probability" if aggregation == "tail_risk" else "aggregate box probabilities",
                  safety_formula="sum(p * class_weight * (0.5 + 0.5 * near))",
                  excluded_unconfirmed=validation["splits"]["test"]["excluded_candidates"],
                  missing_local_images=sum(not (ROOT / "data/images" / item["image_path"]).is_file() for item in images.values()),
                  model_sha256=digest(model_dir / "model.txt"),
                  feature_config_sha256=digest(model_dir / "feature_config.json"),
                  test_candidates_sha256=digest(matching / "test/candidates.jsonl"))
    write_report(ROOT / "results/ranking/queue_report.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
