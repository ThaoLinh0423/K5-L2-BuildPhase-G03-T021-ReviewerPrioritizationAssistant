"""Kiểm thử bộ tiêm lỗi TV2. Chạy: python -B src/injection/test_inject_errors.py"""

import random
import unittest
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from inject_errors import (  # noqa: E402
    CONFUSIONS, MIN_SIDE, PROFILES, TYPES, allocate, area, build_bg_pool, iou,
    inject_image, make_extra_box, missing_weight, perturb_loose_box, round_box,
    select_images, valid_box,
)

CLASSES = ["person", "rider", "bicycle", "motorcycle", "car",
           "bus", "truck", "train", "traffic light", "traffic sign"]
CLASS_IDS = {c: i for i, c in enumerate(CLASSES)}


def box(x1=0.10, y1=0.10, x2=0.30, y2=0.35, category="car", **extra):
    return dict(bbox=[x1, y1, x2, y2], category_name=category,
                class_id=CLASS_IDS[category], **extra)


def mixed_boxes(n=10):
    names = ["car", "truck", "bus", "person", "rider", "bicycle",
             "motorcycle", "traffic light", "traffic sign", "train"]
    out = []
    for i in range(n):
        x = 0.02 + (i % 5) * 0.18
        y = 0.05 + (i // 5) * 0.35
        out.append(box(x, y, x + 0.12, y + 0.22, names[i % len(names)]))
    return out


class HelperTests(unittest.TestCase):
    def test_box_helpers(self):
        self.assertTrue(valid_box([0.0, 0.0, 1.0, 1.0]))
        self.assertFalse(valid_box([0.5, 0.0, 0.5, 1.0]))       # bề rộng 0
        self.assertFalse(valid_box([0.0, 0.0, 0.001, 0.5], MIN_SIDE))  # quá nhỏ khi sinh mới
        self.assertTrue(valid_box([0.0, 0.0, 0.001, 0.5]))            # box GT gốc mỏng vẫn nhận
        self.assertTrue(valid_box([0.30609, 0.532028, 0.309014, 0.551091]))
        self.assertFalse(valid_box([0.0, 0.0, 1.2, 1.0]))       # ngoài [0,1]
        self.assertAlmostEqual(iou([0, 0, 1, 1], [0, 0, 1, 1]), 1.0)
        self.assertAlmostEqual(area([0.1, 0.1, 0.3, 0.4]), 0.06, places=9)

    def test_round_box_clamps_and_keeps_min_side(self):
        b = round_box(-0.5, -0.5, 1.5, 1.5)
        self.assertEqual(b, [0.0, 0.0, 1.0, 1.0])
        b2 = round_box(0.5, 0.5, 0.5001, 0.5001)
        self.assertTrue(valid_box(b2))
        self.assertGreaterEqual(b2[2] - b2[0], MIN_SIDE - 1e-9)

    def test_missing_weight_without_occluded_key(self):
        # GT 50k KHÔNG có khóa "occluded" -> phải không crash
        w = missing_weight(box(0.10, 0.10, 0.20, 0.20))
        self.assertGreater(w, 0)
        # box sát biên được ưu tiên hơn box giữa ảnh cùng diện tích
        edge = missing_weight(box(0.0, 0.10, 0.10, 0.20))
        center = missing_weight(box(0.45, 0.40, 0.55, 0.50))
        self.assertGreater(edge, center)
        # occluded=True tăng trọng số (cùng toạ độ)
        same = box(0.10, 0.10, 0.20, 0.20)
        self.assertGreater(missing_weight(dict(same, occluded=True)), missing_weight(same))

    def test_allocate_respects_caps(self):
        alloc = allocate({"hard": 10.0, "simple": 1.0}, total=50,
                         caps={"hard": 5, "simple": 100})
        self.assertLessEqual(alloc["hard"], 5)
        self.assertEqual(sum(alloc.values()), 50)   # trần hard chặn phần dư
        self.assertEqual(alloc["hard"], 5)
        # trần đủ lớn -> chia đúng tổng yêu cầu
        roomy = allocate({"a": 1.0, "b": 1.0}, total=10, caps={"a": 100, "b": 100})
        self.assertEqual(sum(roomy.values()), 10)
        self.assertEqual(roomy, {"a": 5, "b": 5})


class ExtraTests(unittest.TestCase):
    def test_all_three_subtypes_reachable(self):
        rng = random.Random(7)
        boxes = mixed_boxes(10)
        pool = build_bg_pool({"i": {"boxes": mixed_boxes(10)}}, ["i"], rng, limit=1000)
        seen = Counter()
        for _ in range(400):
            extra, sub = make_extra_box(boxes, pool, rng)
            seen[sub] += 1
            self.assertTrue(valid_box(extra["bbox"]), extra["bbox"])
            self.assertIn(extra["category_name"], CLASS_IDS)
        self.assertIn("near_dup", seen)
        self.assertIn("bg_fp", seen)
        self.assertIn("exact_dup", seen)

    def test_near_dup_iou_band(self):
        rng = random.Random(11)
        boxes = [box(0.20, 0.20, 0.50, 0.60)]
        for _ in range(200):
            extra, sub = make_extra_box(boxes, [], rng)
            if sub != "near_dup":
                continue
            score = iou(boxes[0]["bbox"], extra["bbox"])
            self.assertGreaterEqual(score, 0.40)
            self.assertLessEqual(score, 0.90)

    def test_bg_fp_does_not_overlap_labels(self):
        rng = random.Random(13)
        boxes = [box(0.05, 0.05, 0.35, 0.45), box(0.55, 0.10, 0.90, 0.50)]
        pool = [(b["category_name"], b["class_id"],
                 b["bbox"][2] - b["bbox"][0], b["bbox"][3] - b["bbox"][1], b["bbox"][3])
                for b in boxes]
        # pool nhỏ (2 mẫu) để vẫn có chỗ đặt box trên nền trống
        found = 0
        for _ in range(3000):
            extra, sub = make_extra_box(boxes, pool, rng)
            if sub != "bg_fp":
                continue
            found += 1
            for b in boxes:
                self.assertLess(iou(extra["bbox"], b["bbox"]), 0.06)
        self.assertGreater(found, 0)


class LooseTests(unittest.TestCase):
    def test_subtypes_and_iou_band_both_directions(self):
        rng = random.Random(21)
        src = box(0.30, 0.30, 0.60, 0.65)
        seen = Counter()
        ratios = []
        for _ in range(600):
            cand, sub = perturb_loose_box(src["bbox"], (0.30, 0.65), rng)
            seen[sub] += 1
            self.assertTrue(valid_box(cand), cand)
            score = iou(src["bbox"], cand)
            self.assertGreaterEqual(score, 0.30 - 1e-6)
            self.assertLessEqual(score, 0.65 + 1e-6)
            ratios.append(area(cand) / area(src["bbox"]))
        for name in ("shrink", "expand", "shift"):
            self.assertIn(name, seen)
        # phá shortcut: area phải có cả tăng và giảm
        self.assertTrue(any(r < 0.97 for r in ratios))
        self.assertTrue(any(r > 1.03 for r in ratios))

    def test_edge_box_still_valid(self):
        rng = random.Random(23)
        for src in (box(0.0, 0.0, 0.05, 0.05), box(0.95, 0.95, 1.0, 1.0),
                    box(0.0, 0.40, 0.03, 0.60)):
            cand, _ = perturb_loose_box(src["bbox"], (0.30, 0.65), rng)
            self.assertTrue(valid_box(cand), (src["bbox"], cand))


class ClassTests(unittest.TestCase):
    def test_confusion_matrix_covers_all_ten_classes(self):
        self.assertEqual(set(CONFUSIONS), set(CLASSES))
        for name, targets in CONFUSIONS.items():
            self.assertTrue(targets, name)
            for target, weight in targets:
                self.assertIn(target, CLASS_IDS)
                self.assertGreater(weight, 0)
            self.assertAlmostEqual(sum(w for _, w in targets), 1.0, places=6)

    def test_class_event_changes_label_only(self):
        rng = random.Random(31)
        for _ in range(100):
            boxes = [box(0.20, 0.20, 0.40, 0.50, "traffic light")]
            noisy, events = inject_image(boxes, PROFILES["val"], CLASS_IDS, [], rng)
            for event in events:
                if event["error_type"] != "CLASS":
                    continue
                self.assertEqual(event["after"]["bbox"], event["before"]["bbox"])
                self.assertNotEqual(event["after"]["category_name"],
                                    event["before"]["category_name"])


class InjectionTests(unittest.TestCase):
    def test_no_occluded_key_and_valid_output(self):
        rng = random.Random(41)
        boxes = mixed_boxes(8)
        for _ in range(150):
            noisy, events = inject_image(
                [dict(b) for b in boxes], PROFILES["meta_train"], CLASS_IDS, [], rng)
            for b in noisy:
                self.assertTrue(valid_box(b["bbox"]), b["bbox"])
            for event in events:
                if event["error_type"] == "MISSING":
                    self.assertIsNone(event["noisy_index"])
                    self.assertIsNone(event["after"])
                else:
                    self.assertEqual(noisy[event["noisy_index"]], event["after"])

    def test_noisy_index_integrity_with_multi_error(self):
        """Ảnh đa lỗi: chỉ số noisy_index phải trỏ đúng box sau khi xóa MISSING."""
        rng = random.Random(43)
        boxes = mixed_boxes(12)
        multi_seen = 0
        for _ in range(300):
            noisy, events = inject_image(
                [dict(b) for b in boxes], PROFILES["test"], CLASS_IDS, [], rng)
            kinds = {e["error_type"] for e in events}
            if len(events) > 1:
                multi_seen += 1
            # đếm box: số box gốc - số MISSING + số EXTRA
            n_missing = sum(1 for e in events if e["error_type"] == "MISSING")
            n_extra = sum(1 for e in events if e["error_type"] == "EXTRA")
            self.assertEqual(len(noisy), len(boxes) - n_missing + n_extra,
                             f"kinds={kinds}")
            for event in events:
                if event["error_type"] == "MISSING":
                    continue
                self.assertEqual(noisy[event["noisy_index"]], event["after"])
            # không có 2 event cùng sửa 1 box gốc
            originals = [e["original_index"] for e in events
                         if e["original_index"] is not None]
            self.assertEqual(len(originals), len(set(originals)))
        self.assertGreater(multi_seen, 0, "phải có ảnh đa lỗi")

    def test_single_kind_when_few_boxes(self):
        rng = random.Random(47)
        boxes = mixed_boxes(3)
        for _ in range(100):
            _, events = inject_image([dict(b) for b in boxes], PROFILES["test"],
                                     CLASS_IDS, [], rng)
            self.assertEqual(len(events), 1)

    def test_empty_image_untouched(self):
        rng = random.Random(53)
        noisy, events = inject_image([], PROFILES["val"], CLASS_IDS, [], rng)
        self.assertEqual((noisy, events), ([], []))

    def test_deterministic_given_seed(self):
        profile = PROFILES["test"]
        runs = []
        for _ in range(2):
            rng = random.Random(profile["seed"])
            boxes = mixed_boxes(10)
            out = []
            for _ in range(20):
                noisy, events = inject_image([dict(b) for b in boxes],
                                             profile, CLASS_IDS, [], rng)
                out.append((noisy, events))
            runs.append(out)
        self.assertEqual(runs[0], runs[1])

    def test_every_event_type_reachable(self):
        rng = random.Random(59)
        seen = Counter()
        boxes = mixed_boxes(10)
        for _ in range(600):
            _, events = inject_image([dict(b) for b in boxes], PROFILES["test"],
                                     CLASS_IDS, [], rng)
            for event in events:
                seen[event["error_type"]] += 1
                self.assertIn(event["error_type"], TYPES)
        for kind in TYPES:
            self.assertGreater(seen[kind], 0, f"{kind} chưa bao giờ được sinh")


class SamplingTests(unittest.TestCase):
    def test_select_images_keeps_difficulty_ratio_and_caps(self):
        rng = random.Random(61)
        gt = {}
        for i in range(400):
            diff = ("hard", "medium", "simple")[i % 3]
            gt[f"img{i}"] = dict(split="meta_train", difficulty=diff,
                                 boxes=[box()] if i % 20 else [])
        ids = sorted(gt)
        chosen = select_images(ids, gt, PROFILES["meta_train"], rng)
        # không chọn ảnh rỗng
        for image_id in chosen:
            self.assertTrue(gt[image_id]["boxes"])
        # ~35% của 400 = 140, sai số nhỏ do quota nguyên và trần nhóm
        self.assertLessEqual(abs(len(chosen) - 140), 3)
        self.assertEqual(len(chosen), len(set(chosen)))

    def test_select_images_hard_boost(self):
        rng_a, rng_b = random.Random(67), random.Random(67)
        gt = {}
        for i in range(300):
            gt[f"i{i}"] = dict(split="test",
                               difficulty="hard" if i < 100 else "simple",
                               boxes=[box()])
        prof = dict(PROFILES["test"])
        prof["fraction"] = 0.30
        base = select_images(sorted(gt), gt, dict(prof, hard_boost=1.0), rng_a)
        boosted = select_images(sorted(gt), gt, dict(prof, hard_boost=1.15), rng_b)
        n_hard_base = sum(1 for i in base if gt[i]["difficulty"] == "hard")
        n_hard_boost = sum(1 for i in boosted if gt[i]["difficulty"] == "hard")
        self.assertGreater(n_hard_boost, n_hard_base)


if __name__ == "__main__":
    unittest.main(verbosity=2)
