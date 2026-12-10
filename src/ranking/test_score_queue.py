import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from score_queue import aggregate, impact, feature_matrix


class ScoreTests(unittest.TestCase):
    def test_tail_risk_uses_only_top_twenty_and_fixed_normalization(self):
        self.assertEqual(aggregate([], "tail_risk"), 0)
        self.assertEqual(aggregate([1] * 30, "tail_risk"), 1)
        self.assertAlmostEqual(aggregate([0.2] * 15 + [0.8] * 5 + [0.1] * 3, "tail_risk"), 5.5 / 12.5)
        self.assertAlmostEqual(aggregate([0.8], "tail_risk"), 0.8 / 12.5)

    def test_feature_file_aligns_identities_and_model_columns(self):
        config = {"features": ["confidence", "label_class_id"],
                  "feature_columns": ["confidence", "label_class_id"],
                  "categorical_features": ["label_class_id"]}
        candidates = [{"image_id": "a", "candidate_index": 0}, {"image_id": "b", "candidate_index": 1}]
        frame = pd.DataFrame({"image_id": ["b", "a"], "candidate_index": [1, 0],
                              "label_class_id": [2, -1], "confidence": [0.9, 0.2]})
        with patch("score_queue.pd.read_csv", return_value=frame):
            matrix = feature_matrix(candidates, config, Path("test.csv"))
        self.assertEqual(list(matrix), config["features"])
        self.assertEqual(matrix.label_class_id.tolist(), [-1, 2])
        self.assertAlmostEqual(matrix.confidence.iloc[0], 0.2)
        with patch("score_queue.pd.read_csv", return_value=pd.concat([frame, frame])):
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                feature_matrix(candidates, config, Path("test.csv"))

    def test_aggregation(self):
        self.assertEqual(aggregate([]), 0)
        self.assertEqual(aggregate([], "noisy_or"), 0)
        self.assertEqual(aggregate([0.2, 0.5]), 0.5)
        self.assertAlmostEqual(aggregate([0.2, 0.5], "noisy_or"), 0.6)
        self.assertEqual(aggregate([0, 1], "noisy_or"), 1)

    def test_safety_weights_and_proximity(self):
        far = [0, 0, 0.1, 0.1]
        near = [0, 0, 1, 1]
        self.assertAlmostEqual(impact("person", far), 3 * impact("car", far))
        self.assertGreater(impact("car", near), impact("car", far))
        self.assertEqual(impact("rider", near), 3)
