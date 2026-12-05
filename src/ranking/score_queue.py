"""Fit isotonic calibration on injected Val labels and export a Test review queue."""
import argparse
import json
import math
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss

from build_features import ROOT, digest, extract_features, load_mapping, rows
from validate_inputs import validate_inputs, write_report


def aggregate(probabilities, method="max"):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregation", choices=["max", "noisy_or"], default="max")
    parser.add_argument("--output", type=Path, default=ROOT / "data/queue")
    args = parser.parse_args()
    matching = ROOT / "data/matching"
    model_dir = ROOT / "models/lightgbm"
    validation = validate_inputs(matching)
    if not validation["valid"]:
        raise ValueError(validation["errors"][:10])
    config = json.loads((model_dir / "feature_config.json").read_text())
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
        matrix = pd.DataFrame([extract_features(r, config["reference"]) for r in candidates], columns=config["feature_columns"])
        matrix[config["categorical_features"]] = matrix[config["categorical_features"]].astype("int32")
        scores = model.predict(matrix, num_threads=2)
        if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
            raise ValueError("Invalid model probabilities")
        return candidates, scores

    val, raw_val = predict("val")
    targets = {(r["image_id"], r["candidate_index"]): r["is_injected"] for r in rows(matching / "val/targets.jsonl")}
    labels = [targets[(r["image_id"], r["candidate_index"])] for r in val]
    if set(labels) != {0, 1}:
        raise ValueError("Val calibration requires both classes")
    calibrator = IsotonicRegression(out_of_bounds="clip").fit(raw_val, labels)
    artifact = dict(method="isotonic", label_semantics="injected errors on Val; not reviewer-confirmed natural errors",
                    x=calibrator.X_thresholds_.tolist(), y=calibrator.y_thresholds_.tolist(),
                    model_sha256=digest(model_dir / "model.txt"),
                    feature_config_sha256=digest(model_dir / "feature_config.json"),
                    val_candidates_sha256=digest(matching / "val/candidates.jsonl"),
                    val_targets_sha256=digest(matching / "val/targets.jsonl"))
    candidates, raw = predict("test")
    probabilities = np.interp(raw, artifact["x"], artifact["y"])
    np.testing.assert_allclose(probabilities, calibrator.predict(raw))
    overlays = {r["image_id"]: r for r in rows(matching / "test/overlays.jsonl")}
    images = {r["image_id"]: dict(image_id=r["image_id"], image_path=mapping[r["image_id"]]["image_name"],
              risk_score=0.0, safety_score=0.0, boxes=[], score_status="calibrated_on_injected_val")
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
        item["risk_score"] = aggregate([b["error_probability"] for b in item["boxes"]], args.aggregation)
        item["safety_score"] = sum(b["error_probability"] * b["impact_weight"] for b in item["boxes"])
    # Validate the actual TV4 contract before writing any artifacts.
    import sys
    sys.path.insert(0, str(ROOT / "app/backend"))
    from app.schemas import QueueImageItem
    for item in images.values():
        QueueImageItem.model_validate(item)
    write_report(model_dir / "calibrator.json", artifact)
    for name, field in [("risk", "risk_score"), ("safety", "safety_score")]:
        queue = sorted(images.values(), key=lambda r: (-r[field], r["image_id"]))
        write_report(args.output / f"test_{name}.json", [dict(item, rank=i) for i, item in enumerate(queue, 1)])
    write_report(ROOT / "data/predictions/lightgbm/test_calibrated_scores.json", scored)
    report = dict(images=len(images), candidates=len(candidates), calibration_rows=len(labels), calibration_positives=sum(labels),
                  aggregation=args.aggregation, risk_semantics="aggregate of calibrated box probabilities; image probability not separately calibrated",
                  safety_formula="sum(p * class_weight * (0.5 + 0.5 * near))", proximity="near = (sqrt(normalized area) + normalized bottom_y) / 2",
                  coordinates="normalized XYXY", class_weights={"person": 3, "pedestrian": 3, "rider": 3, "default": 1},
                  val_brier_raw=brier_score_loss(labels, raw_val), val_brier_calibrated=brier_score_loss(labels, calibrator.predict(raw_val)),
                  metric_scope="Val calibration-fit diagnostics, not independent evaluation", excluded_unconfirmed=validation["splits"]["test"]["excluded_candidates"],
                  missing_local_images=sum(not (ROOT / "data/images" / item["image_path"]).is_file() for item in images.values()),
                  test_candidates_sha256=digest(matching / "test/candidates.jsonl"))
    write_report(ROOT / "results/ranking/queue_report.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
