"""Sinh nhãn lỗi tổng hợp cho TV2. Chạy: python src/injection/inject_errors.py"""

import csv
import json
import random
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
SPLITS_PATH = DATA_DIR / "splits" / "splits_video_mapping.csv"
GT_PATH = DATA_DIR / "annotations" / "gt_annotations_10k.json"
OUTPUT = DATA_DIR / "injected"
TYPES = ("MISSING", "EXTRA", "CLASS", "LOOSE")
# Xác suất chọn loại lỗi theo thứ tự TYPES, trên các ảnh được chọn.
PROFILES = {
    "meta_train": dict(seed=42, fraction=0.35, weights=(4, 2, 2, 2),
                       missing=0.10, loose=(0.15, 0.25)),
    "val": dict(seed=999, fraction=0.25, weights=(3, 2, 3, 2),
                missing=0.15, loose=(0.20, 0.30)),
    "test": dict(seed=2026, fraction=0.30, weights=(2, 2, 3, 3),
                 missing=0.20, loose=(0.25, 0.35)),
}
CONFUSIONS = {"car": ["truck"], "truck": ["car", "bus"], "bus": ["truck"],
              "person": ["rider"], "rider": ["person"]}


def missing_weight(box):
    x1, y1, x2, y2 = box["bbox"]
    return (2 if box["occluded"] else 1) / ((x2 - x1) * (y2 - y1)) ** 0.5


def inject_image(boxes, profile, class_ids, rng):
    eligible = [i for i, box in enumerate(boxes) if box["category_name"] in CONFUSIONS]
    weights = list(profile["weights"])
    if not eligible:
        weights[TYPES.index("CLASS")] = 0
    kind = rng.choices(TYPES, weights=weights)[0]
    noisy = list(boxes)
    events = []

    def record(src, dst):
        events.append(dict(error_type=kind, original_index=src, noisy_index=dst,
                           before=boxes[src] if src is not None else None,
                           after=noisy[dst] if dst is not None else None))

    if kind == "MISSING":
        candidates = list(range(len(boxes)))
        count = max(1, round(profile["missing"] * len(boxes)))
        for _ in range(count):
            idx = rng.choices(candidates, weights=[missing_weight(boxes[i]) for i in candidates])[0]
            candidates.remove(idx)
            record(idx, None)
        noisy = [boxes[i] for i in candidates]
    elif kind == "EXTRA":
        # Box trùng chính xác là một nhãn thừa có thể xác nhận từ nhãn gốc.
        noisy.append(rng.choice(boxes).copy())
        record(None, len(noisy) - 1)
    elif kind == "CLASS":
        idx = rng.choice(eligible)
        name = rng.choice(CONFUSIONS[boxes[idx]["category_name"]])
        noisy[idx] = dict(boxes[idx], category_name=name, class_id=class_ids[name])
        record(idx, idx)
    else:
        idx = rng.randrange(len(boxes))
        x1, y1, x2, y2 = boxes[idx]["bbox"]
        shrink = rng.uniform(*profile["loose"])
        dx, dy = (x2 - x1) * shrink / 2, (y2 - y1) * shrink / 2
        noisy[idx] = dict(boxes[idx], bbox=[x1 + dx, y1 + dy, x2 - dx, y2 - dy])
        record(idx, idx)
    return noisy, events


def save_json(path, data):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))


def main():
    with SPLITS_PATH.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with GT_PATH.open(encoding="utf-8-sig") as stream:
        gt = json.load(stream)
    ids = [row["image_id"] for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(gt):
        raise ValueError("image_id bị trùng hoặc hai tệp không khớp.")
    for row in rows:
        image = gt[row["image_id"]]
        if image["split"] != row["split"] or len(image["boxes"]) != int(row["num_boxes"]):
            raise ValueError(f"Split hoặc số box không khớp ở {row['image_id']}")
    class_ids = {b["category_name"]: b["class_id"] for img in gt.values() for b in img["boxes"]}
    OUTPUT.mkdir(exist_ok=True)
    for split, profile in PROFILES.items():
        rng = random.Random(profile["seed"])
        subset = sorted(row["image_id"] for row in rows if row["split"] == split)
        candidates = [i for i in subset if gt[i]["boxes"]]
        selected = set(rng.sample(candidates, round(len(subset) * profile["fraction"])))
        annotations, truth = {}, {}
        for image_id in subset:
            image = gt[image_id]
            annotations[image_id] = image
            truth[image_id] = []
            if image_id in selected:
                noisy, events = inject_image(image["boxes"], profile, class_ids, rng)
                annotations[image_id] = dict(image, boxes=noisy)
                truth[image_id] = events
        save_json(OUTPUT / f"{split}_noisy.json", annotations)
        save_json(OUTPUT / f"{split}_error_truth.json", truth)
        counts = Counter(e["error_type"] for events in truth.values() for e in events)
        print(f"{split}: {len(selected)}/{len(subset)} images, events={dict(counts)}")


if __name__ == "__main__":
    main()
