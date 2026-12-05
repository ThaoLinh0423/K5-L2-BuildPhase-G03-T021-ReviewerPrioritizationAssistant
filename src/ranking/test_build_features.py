import csv
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from build_features import FEATURE_COLUMNS, ROOT, SPLITS, build_dataset, extract_features, fit_reference, geometry

sys.path.insert(0, str(ROOT / "src/matching"))
from match import DEFAULT_CONFIG, process


def candidate(label=None, pred=None, image_id="train"):
    return dict(image_id=image_id, inference="observed", candidate_index=0,
                label_bbox=label, pred_bbox=pred, label_class="car" if label else None,
                pred_class="car" if pred else None, iou=0.5 if label and pred else None,
                confidence=0.8 if pred else None, model_variance=0.01 if pred else None,
                num_models_agreed=3 if pred else None)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.small = [0.1, 0.2, 0.3, 0.4]
        self.large = [0.1, 0.2, 0.5, 0.6]
        self.training = [candidate(self.small, self.small), candidate(self.large, self.large)]
        self.reference = fit_reference(self.training, {"train"})

    def test_geometry_and_pair_differences(self):
        shape = geometry(self.small)
        self.assertAlmostEqual(shape["area"], 0.04)
        self.assertAlmostEqual(shape["aspect_ratio"], 1)
        features = extract_features(candidate(self.small, self.small), self.reference)
        self.assertEqual(set(features), set(FEATURE_COLUMNS))
        self.assertAlmostEqual(features["center_distance"], 0)
        self.assertAlmostEqual(features["area_log_ratio"], 0)
        self.assertAlmostEqual(features["label_log_area_zscore"], -1)

    def test_missing_sides(self):
        missing = extract_features(candidate(pred=self.small), self.reference)
        extra = extract_features(candidate(label=self.small), self.reference)
        self.assertEqual(missing["has_label"], 0)
        self.assertEqual(extra["has_prediction"], 0)
        self.assertIsNone(missing["label_area"])
        self.assertIsNone(extra["confidence"])
        self.assertIsNone(missing["class_mismatch"])
        self.assertIsNone(extra["area_log_ratio"])

    def test_reference_excludes_holdout(self):
        holdout = candidate([0, 0, 1, 1], [0, 0, 1, 1], "holdout")
        holdout["label_class"] = "bus"
        updated = fit_reference(self.training + [holdout], {"train"})
        self.assertEqual(updated, self.reference)
        self.assertEqual(extract_features(holdout, updated)["label_class_id"], -1)

    def test_target_and_status_do_not_change_features(self):
        row = candidate(self.small, self.large)
        expected = extract_features(row, self.reference)
        row.update(status="CLASS", is_injected=1, event_index=12, injected_error="LOOSE")
        self.assertEqual(extract_features(row, self.reference), expected)

    def test_zero_variance(self):
        reference = fit_reference([self.training[0]], {"train"})
        self.assertIsNone(extract_features(self.training[0], reference)["label_log_area_zscore"])


class DatasetTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.input_dir = self.root / "matching"
        self.input_dir.mkdir()
        self.output = self.root / "features.sqlite"
        self.mapping = self.root / "mapping.csv"
        config = {"thresholds": DEFAULT_CONFIG, "splits": {}}
        mapping_rows = []
        box = dict(bbox=[0.1, 0.1, 0.5, 0.5], category_name="car", confidence=0.8,
                   model_variance=0.01, num_models_agreed=3)
        for split in SPLITS:
            image_id = f"{split}_known"
            unknown = f"{split}_unknown"
            images = {image_id: dict(split=split, boxes=[box]), unknown: dict(split=split, boxes=[box])}
            truth = {image_id: [], unknown: []} if split != "val" else None
            summary = process(split, images, {image_id: [box]}, truth, set(), self.input_dir, {})
            config["splits"][split] = dict(annotation_source="original" if split == "val" else "injected",
                                            unconfirmed=summary["unconfirmed"])
            for name in images:
                mapping_rows.append(dict(image_id=name, split=split, session_id=split, video_id=name))
        (self.input_dir / "run_config.json").write_text(json.dumps(config), encoding="utf-8")
        with self.mapping.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["image_id", "split", "session_id", "video_id"])
            writer.writeheader()
            writer.writerows(mapping_rows)

    def test_dataset_schema_targets_exclusion_and_repeatability(self):
        manifest = build_dataset(self.input_dir, self.mapping, self.output)
        with closing(sqlite3.connect(self.output)) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM images").fetchone()[0], 6)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM meta_train").fetchone()[0], 1)
            self.assertIsNone(connection.execute("SELECT is_injected FROM val").fetchone()[0])
            self.assertEqual(connection.execute("SELECT is_injected FROM meta_train").fetchone()[0], 0)
            stored = json.loads(connection.execute("SELECT value FROM metadata WHERE key='manifest'").fetchone()[0])
            self.assertEqual(stored, manifest)
            self.assertFalse(set(manifest["feature_columns"]) & set(manifest["non_feature_columns"]))
        self.assertEqual(build_dataset(self.input_dir, self.mapping, self.output), manifest)

    def test_invalid_input_preserves_previous_dataset(self):
        build_dataset(self.input_dir, self.mapping, self.output)
        original = self.output.read_bytes()
        (self.input_dir / "meta_train/targets.jsonl").write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Input validation failed"):
            build_dataset(self.input_dir, self.mapping, self.output)
        self.assertEqual(self.output.read_bytes(), original)

    def test_holdout_ids_cannot_fit_reference(self):
        with self.assertRaisesRegex(ValueError, "Meta-Train"):
            build_dataset(self.input_dir, self.mapping, self.output, {"test_known"})


if __name__ == "__main__":
    unittest.main()
