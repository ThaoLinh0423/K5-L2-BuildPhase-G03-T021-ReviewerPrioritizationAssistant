import unittest

from pathlib import Path
import tempfile
import unittest

from match import audit_links, iou, match, process, synthetic_links


def box(width=1, category="car"):
    return {"bbox": [0, 0, width, 1], "category_name": category}


class MatchingTests(unittest.TestCase):
    def test_boundaries(self):
        for width, status in [(0.299999, "EXTRA"), (0.30, "LOOSE"), (0.499999, "LOOSE"),
                              (0.50, "LOOSE"), (0.749999, "LOOSE"), (0.75, "OK")]:
            with self.subTest(width=width):
                self.assertEqual(match([box()], [box(width)])[0][3], status)
        self.assertEqual(match([box()], [box(0.5, "bus")])[0][3], "CLASS")
        self.assertEqual([r[3] for r in match([box()], [box(0.499999, "bus")])], ["EXTRA", "MISSING"])

    def test_strong_precedes_weak(self):
        rows = match([box(), box(0.4, "bus")], [box(0.4)])
        self.assertEqual([(i, j, s) for i, j, _, s in rows], [(1, 0, "CLASS"), (0, None, "EXTRA")])

    def test_duplicates_and_targets(self):
        rows = match([box(), box()], [box()])
        self.assertEqual(rows, [(0, 0, 1.0, "OK"), (1, None, None, "EXTRA")])
        self.assertEqual(synthetic_links(rows, [box()], [{"error_type":"EXTRA", "noisy_index":1}]), {0:1})

    def test_empty_and_unknown(self):
        self.assertEqual(match([], []), [])
        self.assertEqual(match([box()], []), [(0, None, None, "EXTRA")])
        self.assertEqual(match([box()], [], known=False), [(0, None, None, None)])
        self.assertEqual(match([], [box()]), [(None, 0, None, "MISSING")])

    def test_deleted_box_assignment(self):
        events = [{"error_type":"MISSING", "before":box()}] * 2
        self.assertEqual(synthetic_links(match([], [box()]), [box()], events), {0:0})
        self.assertEqual(synthetic_links(match([box()], [box()]), [box()], events), {})

    def test_audit_requires_position_type_and_unique_match(self):
        overlay = {"status":"EXTRA", "coordinates":box()["bbox"]}
        events = [{"error_type":"CLASS", "bbox":box()["bbox"]},
                  {"error_type":"EXTRA", "bbox":box(0.3)["bbox"]},
                  {"error_type":"EXTRA", "bbox":box()["bbox"]}]
        self.assertEqual(audit_links([overlay, overlay], events), {2:0})

    def test_zero_area_and_custom_thresholds(self):
        self.assertEqual(iou([0, 0, 0, 1], [0, 0, 1, 1]), 0.0)
        self.assertEqual(iou([0, 0, 0, 0], [0, 0, 0, 0]), 0.0)
        self.assertEqual(match([box()], [box(0.7)], tight_iou=0.70)[0][3], "OK")
        self.assertEqual(match([box()], [box(0.35)], weak_iou=0.40)[0][3], "EXTRA")

    def test_process_saves_config_and_audit_mode(self):
        images = {
            "img_ok": {"split": "test", "boxes": [box()]},
            "img_empty_confirmed": {"split": "test", "boxes": [box()]},
            "img_unconfirmed": {"split": "test", "boxes": [box()]},
        }
        preds = {"img_ok": [box(0.6)]}
        truth = {
            "img_ok": [{"error_type": "LOOSE", "bbox": box()["bbox"]}],
            "img_empty_confirmed": [],
            "img_unconfirmed": [{"error_type": "EXTRA", "bbox": box()["bbox"]}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            examples = {}
            summary = process("audit", images, preds, truth, {"img_empty_confirmed"},
                              Path(tmp), examples, config={"tight_iou": 0.70})
            self.assertEqual(summary["unconfirmed"], ["img_unconfirmed"])
            self.assertEqual(summary["config"]["tight_iou"], 0.70)
            self.assertEqual(summary["alerts"], 2)
            self.assertEqual(summary["correct"], 1)


if __name__ == "__main__":
    unittest.main()
