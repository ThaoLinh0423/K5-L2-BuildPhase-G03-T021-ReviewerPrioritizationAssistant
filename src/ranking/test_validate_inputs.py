import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from validate_inputs import ROOT, SPLITS, validate_inputs

sys.path.insert(0, str(ROOT / "src/matching"))
from match import DEFAULT_CONFIG, process


def box(category="car"):
    return dict(bbox=[0.1, 0.1, 0.5, 0.5], category_name=category,
                confidence=0.8, model_variance=0.01, num_models_agreed=3)


class InputValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "matching"
        self.root.mkdir()
        config = {"thresholds": DEFAULT_CONFIG, "splits": {}}
        for split in SPLITS:
            images = {
                "paired": {"split": split, "boxes": [box()]},
                "missing": {"split": split, "boxes": []},
                "extra": {"split": split, "boxes": [box()]},
                "unknown": {"split": split, "boxes": [box()]},
            }
            predictions = {"paired": [box()], "missing": [box()]}
            truth = {
                "paired": [dict(error_type="LOOSE", noisy_index=0)],
                "missing": [dict(error_type="MISSING", before=box()),
                            dict(error_type="MISSING", before=box())],
                "extra": [dict(error_type="EXTRA", noisy_index=0)],
                "unknown": [dict(error_type="CLASS", noisy_index=0)],
            }
            summary = process(split, images, predictions, None if split == "val" else truth,
                              {"extra"}, self.root, {})
            config["splits"][split] = dict(annotation_source="original" if split == "val" else "injected",
                                            unconfirmed=summary["unconfirmed"])
        (self.root / "run_config.json").write_text(json.dumps(config), encoding="utf-8")

    def mutate(self, kind, change, split="meta_train"):
        path = self.root / split / f"{kind}.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        change(rows)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def assert_invalid(self, message):
        report = validate_inputs(self.root)
        self.assertFalse(report["valid"])
        self.assertIn(message, "\n".join(report["errors"]))

    def test_valid_missing_extra_unconfirmed_and_positive_ok(self):
        report = validate_inputs(self.root)
        self.assertTrue(report["valid"], report["errors"])
        train = report["splits"]["meta_train"]
        self.assertEqual(train["usable_candidates"], 3)
        self.assertEqual(train["excluded_candidates"], 1)
        self.assertEqual(train["positive_targets"], 3)
        self.assertEqual(train["event_outcomes"], {"correct": 2, "unlinked": 1,
                                                   "wrong_status": 1, "unconfirmed": 1})
        self.assertFalse(report["splits"]["val"]["calibration_labels_available"])

    def test_duplicate_key(self):
        self.mutate("candidates", lambda rows: rows.append(rows[0].copy()))
        self.assert_invalid("duplicate candidates key")

    def test_missing_target(self):
        self.mutate("targets", lambda rows: rows.pop())
        self.assert_invalid("usable candidate missing target")

    def test_source_mismatch(self):
        self.mutate("targets", lambda rows: rows[0].update(annotation_source="original"))
        self.assert_invalid("annotation_source mismatch")

    def test_wrong_event_label(self):
        self.mutate("targets", lambda rows: rows[0].update(injected_error="CLASS"))
        self.assert_invalid("positive target/event link mismatch")

    def test_invalid_boxes(self):
        for value in ([0.5, 0.1, 0.2, 0.4], [0.1, 0.1, 1.1, 0.5], [0.1, 0.1, float("nan"), 0.5]):
            with self.subTest(value=value):
                self.mutate("candidates", lambda rows: rows[0].update(label_bbox=value))
                self.assert_invalid("invalid label index, bbox or class")

    def test_missing_side_fields(self):
        self.mutate("candidates", lambda rows: rows[0].update(confidence=0.8))
        self.assert_invalid("absent prediction must have null prediction fields")

    def test_unknown_target_excluded(self):
        self.mutate("targets", lambda rows: rows.append(dict(rows[0], image_id="unknown")))
        self.assert_invalid("target has no usable candidate")

    def test_missing_required_field(self):
        self.mutate("candidates", lambda rows: rows[0].pop("iou"))
        self.assert_invalid("candidates.jsonl:1: missing required fields")

    def test_malformed_json(self):
        path = self.root / "meta_train/targets.jsonl"
        path.write_text("{broken}\n", encoding="utf-8")
        self.assert_invalid("targets.jsonl:1: invalid JSON")

    def test_cli_report_and_exit_code(self):
        output = self.root.parent / "report.json"
        command = [sys.executable, "-B", str(ROOT / "src/ranking/validate_inputs.py"),
                   "--input-dir", str(self.root), "--output", str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["valid"])
        self.mutate("targets", lambda rows: rows.pop())
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse(json.loads(output.read_text(encoding="utf-8"))["valid"])


if __name__ == "__main__":
    unittest.main()
