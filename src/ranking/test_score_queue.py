import unittest
from score_queue import aggregate, impact


class ScoreTests(unittest.TestCase):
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
