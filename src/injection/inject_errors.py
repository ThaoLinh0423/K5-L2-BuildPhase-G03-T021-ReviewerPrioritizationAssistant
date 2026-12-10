"""Sinh nhãn lỗi tổng hợp cho TV2 (BDD100K 50k hoặc 10k).

Chạy mặc định:
    python src/injection/inject_errors.py

Chạy với bộ 50k:
    python src/injection/inject_errors.py \
        --gt data/annotations/gt_annotations_50k.json \
        --splits data/splits/splits_video_mapping.csv \
        --output data/injected

Bốn loại lỗi: MISSING (thiếu nhãn), EXTRA (nhãn thừa), CLASS (sai lớp),
LOOSE (lệch khung). Mỗi loại có nhiều biến thể con (``subtype``) để tránh
việc LightGBM học vẹt một shortcut hình học duy nhất.
"""

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TYPES = ("MISSING", "EXTRA", "CLASS", "LOOSE")
MIN_SIDE = 0.004

# Xác suất chọn loại lỗi theo thứ tự TYPES, trên các ảnh được chọn.
PROFILES = {
    "meta_train": dict(seed=42, fraction=0.35, weights=(35, 20, 25, 20),
                       missing=0.10, missing_max=5, multi_prob=0.15,
                       loose_iou=(0.40, 0.70), hard_boost=1.0),
    "val": dict(seed=999, fraction=0.25, weights=(30, 20, 25, 25),
                missing=0.15, missing_max=5, multi_prob=0.20,
                loose_iou=(0.35, 0.68), hard_boost=1.0),
    "test": dict(seed=2026, fraction=0.30, weights=(25, 20, 30, 25),
                 missing=0.18, missing_max=6, multi_prob=0.25,
                 loose_iou=(0.30, 0.65), hard_boost=1.15),
}

# Ma trận nhầm lẫn ngữ nghĩa phủ đủ 10 lớp BDD100K.
CONFUSIONS = {
    "car": [("truck", 0.85), ("bus", 0.15)],
    "truck": [("car", 0.60), ("bus", 0.40)],
    "bus": [("truck", 0.75), ("car", 0.25)],
    "train": [("bus", 0.70), ("truck", 0.30)],
    "person": [("rider", 1.0)],
    "rider": [("person", 0.60), ("bicycle", 0.20), ("motorcycle", 0.20)],
    "bicycle": [("motorcycle", 0.75), ("rider", 0.25)],
    "motorcycle": [("bicycle", 0.75), ("rider", 0.25)],
    "traffic light": [("traffic sign", 1.0)],
    "traffic sign": [("traffic light", 1.0)],
}

# Lớp dùng để sinh box "thừa" trên nền (background false positive).
BG_CLASSES = ("car", "person", "traffic sign", "traffic light", "truck")


# --------------------------------------------------------------------- hình học
def iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0.0 else 0.0


def area(box):
    x1, y1, x2, y2 = box
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def valid_box(box, min_side=0.0):
    """Hợp lệ trong [0,1] và có diện tích dương.

    ``min_side`` chỉ áp cho box TỰ SINH (EXTRA / LOOSE). Box GT gốc của BDD có
    thể mỏng hơn MIN_SIDE (ví dụ 0.0029 chuẩn hóa ~ 3.7px) nên phải được chấp nhận.
    """
    if not isinstance(box, list) or len(box) != 4:
        return False
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in box):
        return False
    x1, y1, x2, y2 = box
    if not (0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0):
        return False
    return (x2 - x1) >= min_side - 1e-9 and (y2 - y1) >= min_side - 1e-9


def round_box(x1, y1, x2, y2):
    """Chuẩn hóa về [0,1], 6 chữ số thập phân, giữ cạnh tối thiểu MIN_SIDE."""
    x1, x2 = min(max(x1, 0.0), 1.0), min(max(x2, 0.0), 1.0)
    y1, y2 = min(max(y1, 0.0), 1.0), min(max(y2, 0.0), 1.0)
    x1, y1, x2, y2 = (round(v, 6) for v in (x1, y1, x2, y2))
    # đích hơi rộng hơn MIN_SIDE để sai số float không kéo cạnh xuống dưới ngưỡng
    target = MIN_SIDE * 1.2
    if x2 - x1 < target:
        x2 = round(min(1.0, x1 + target), 6)
        if x2 - x1 < target:
            x1 = round(max(0.0, x2 - target), 6)
    if y2 - y1 < target:
        y2 = round(min(1.0, y1 + target), 6)
        if y2 - y1 < target:
            y1 = round(max(0.0, y2 - target), 6)
    return [x1, y1, x2, y2]


# ------------------------------------------------------------------ chọn lỗi con
def _weighted_choice(pairs, rng):
    names = [p[0] for p in pairs]
    weights = [p[1] for p in pairs]
    return rng.choices(names, weights=weights)[0]


def _sample_without_replacement(names, weights, k, rng):
    remaining = [(n, weights[n]) for n in names if weights[n] > 0]
    picked = []
    for _ in range(min(k, len(remaining))):
        labels = [n for n, _ in remaining]
        w = [x for _, x in remaining]
        choice = rng.choices(labels, weights=w)[0]
        picked.append(choice)
        remaining = [(n, x) for n, x in remaining if n != choice]
    return picked


def confusion_targets(name, class_ids):
    """Danh sách (lớp đích, trọng số) hợp lệ với class_ids hiện có."""
    if name not in CONFUSIONS:
        return []
    return [(t, w) for t, w in CONFUSIONS[name] if t in class_ids]


def missing_weight(box):
    """Ưu tiên box nhỏ, sát biên ảnh (và bị che khuất nếu có metadata)."""
    x1, y1, x2, y2 = box["bbox"]
    occ = 2.0 if box.get("occluded") else 1.0
    edge = 1.5 if (x1 < 0.03 or x2 > 0.97) else 1.0
    return (occ * edge) / (max(1e-6, area(box["bbox"])) ** 0.5)


# ------------------------------------------------------------------- sinh EXTRA
def _near_dup(boxes, rng):
    src = rng.choice(boxes)
    x1, y1, x2, y2 = src["bbox"]
    w, h = x2 - x1, y2 - y1
    for _ in range(25):
        nw = w * rng.uniform(0.90, 1.10)
        nh = h * rng.uniform(0.90, 1.10)
        cx = (x1 + x2) / 2 + rng.choice((-1, 1)) * rng.uniform(0.05, 0.15) * w
        cy = (y1 + y2) / 2 + rng.choice((-1, 1)) * rng.uniform(0.05, 0.15) * h
        cand = round_box(cx - nw / 2, cy - nh / 2, cx + nw / 2, cy + nh / 2)
        if not valid_box(cand, MIN_SIDE):
            continue
        score = iou(src["bbox"], cand)
        if 0.45 <= score <= 0.88:
            return dict(src, bbox=cand)
    return None


def _bg_fp(boxes, bg_pool, rng):
    if not bg_pool:
        return None
    name, class_id, w, h, y2_ref = bg_pool[rng.randrange(len(bg_pool))]
    if w >= 0.98 or h >= 0.98:
        return None
    for _ in range(30):
        cx = rng.uniform(w / 2, 1.0 - w / 2)
        # rải trên vùng đường (nửa dưới ảnh) thay vì neo cùng độ cao box gốc,
        # nhờ vậy mới tìm được vùng nền trống thực sự.
        y2 = rng.uniform(max(h + 0.01, 0.30), 0.98)
        cand = round_box(cx - w / 2, y2 - h, cx + w / 2, y2)
        if not valid_box(cand, MIN_SIDE):
            continue
        if all(iou(cand, b["bbox"]) < 0.05 for b in boxes):
            return {"bbox": cand, "category_name": name, "class_id": class_id}
    return None


def make_extra_box(boxes, bg_pool, rng):
    """Sinh box nhãn thừa. Trả về (box, subtype)."""
    roll = rng.random()
    if roll < 0.45:
        extra = _near_dup(boxes, rng)
        if extra is not None:
            return extra, "near_dup"
    elif roll < 0.85:
        extra = _bg_fp(boxes, bg_pool, rng)
        if extra is not None:
            return extra, "bg_fp"
    src = rng.choice(boxes)
    return dict(src), "exact_dup"


# ------------------------------------------------------------------- sinh LOOSE
def _apply_perturb(box, subtype, rng):
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    if subtype in ("shrink", "expand"):
        sides = rng.sample(("l", "t", "r", "b"), rng.randint(1, 4))
        amount = rng.uniform(0.08, 0.55 if subtype == "shrink" else 0.65)
        sign = 1.0 if subtype == "shrink" else -1.0
        nx1, ny1, nx2, ny2 = x1, y1, x2, y2
        if "l" in sides:
            nx1 = x1 + sign * amount * w
        if "r" in sides:
            nx2 = x2 - sign * amount * w
        if "t" in sides:
            ny1 = y1 + sign * amount * h
        if "b" in sides:
            ny2 = y2 - sign * amount * h
        return round_box(nx1, ny1, nx2, ny2)
    mode = rng.choice(("x", "y", "xy"))
    dx = rng.choice((-1, 1)) * rng.uniform(0.10, 0.55) * w if mode in ("x", "xy") else 0.0
    dy = rng.choice((-1, 1)) * rng.uniform(0.10, 0.55) * h if mode in ("y", "xy") else 0.0
    return round_box(x1 + dx, y1 + dy, x2 + dx, y2 + dy)


def perturb_loose_box(box, iou_range, rng):
    """Tạo box lệch khung với IoU trước/sau nằm trong iou_range. Trả về (box, subtype)."""
    lo, hi = iou_range
    main = rng.choices(("shrink", "expand", "shift"), weights=(0.35, 0.35, 0.30))[0]
    order = [main] + [s for s in ("shrink", "expand", "shift") if s != main]
    for subtype in order:
        attempts = 30 if subtype == main else 20
        for _ in range(attempts):
            cand = _apply_perturb(box, subtype, rng)
            if not valid_box(cand, MIN_SIDE):
                continue
            score = iou(box, cand)
            if lo <= score <= hi:
                return cand, subtype
    # fallback tất định: thu nhỏ đối xứng quanh tâm
    x1, y1, x2, y2 = box
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    scale = math.sqrt(max(1e-6, (lo + hi) / 2))
    w, h = (x2 - x1) * scale, (y2 - y1) * scale
    return round_box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), "shrink"


# ------------------------------------------------------------------ tiêm 1 ảnh
def inject_image(boxes, profile, class_ids, bg_pool, rng):
    """Tiêm lỗi trên 1 ảnh. Trả về (noisy_boxes, events)."""
    n = len(boxes)
    if n == 0:
        return [], []

    weights = dict(zip(TYPES, profile["weights"]))
    if not any(confusion_targets(b["category_name"], class_ids) for b in boxes):
        weights["CLASS"] = 0

    n_kinds = 2 if (n >= 6 and rng.random() < profile["multi_prob"]) else 1
    kinds = _sample_without_replacement(TYPES, weights, n_kinds, rng)

    events = []
    deleted = []
    if "MISSING" in kinds:
        cap = min(profile["missing_max"], max(1, n - 2))
        count = min(cap, max(1, int(round(profile["missing"] * n))))
        pool = list(range(n))
        for _ in range(min(count, n)):
            if not pool:
                break
            pick = rng.choices(pool, weights=[missing_weight(boxes[i]) for i in pool])[0]
            pool.remove(pick)
            deleted.append(pick)
            events.append(dict(error_type="MISSING", original_index=pick, noisy_index=None,
                               before=boxes[pick], after=None, subtype="missing"))

    deleted_set = set(deleted)
    remaining = [i for i in range(n) if i not in deleted_set]
    noisy = [dict(boxes[i]) for i in remaining]
    old_to_new = {old: new for new, old in enumerate(remaining)}
    touched = set(deleted)

    if "CLASS" in kinds:
        cands = [i for i in remaining
                 if i not in touched and confusion_targets(boxes[i]["category_name"], class_ids)]
        if cands:
            old_i = rng.choice(cands)
            new_i = old_to_new[old_i]
            target = _weighted_choice(
                confusion_targets(boxes[old_i]["category_name"], class_ids), rng)
            noisy[new_i] = dict(noisy[new_i], category_name=target, class_id=class_ids[target])
            events.append(dict(error_type="CLASS", original_index=old_i, noisy_index=new_i,
                               before=boxes[old_i], after=noisy[new_i],
                               subtype="class_confusion"))
            touched.add(old_i)

    if "LOOSE" in kinds:
        cands = [i for i in remaining if i not in touched and valid_box(boxes[i]["bbox"])]
        if cands:
            old_i = rng.choice(cands)
            new_i = old_to_new[old_i]
            new_box, subtype = perturb_loose_box(boxes[old_i]["bbox"], profile["loose_iou"], rng)
            noisy[new_i] = dict(noisy[new_i], bbox=new_box)
            events.append(dict(error_type="LOOSE", original_index=old_i, noisy_index=new_i,
                               before=boxes[old_i], after=noisy[new_i], subtype=subtype))
            touched.add(old_i)

    if "EXTRA" in kinds:
        extra, subtype = make_extra_box(noisy, bg_pool, rng)
        noisy.append(extra)
        index = len(noisy) - 1
        events.append(dict(error_type="EXTRA", original_index=None, noisy_index=index,
                           before=None, after=noisy[index], subtype=subtype))

    for event in events:
        if event["error_type"] == "MISSING":
            continue
        assert noisy[event["noisy_index"]] == event["after"], "noisy_index không khớp"
        assert valid_box(event["after"]["bbox"]), f"bbox sai: {event['after']['bbox']}"
    return noisy, events


# --------------------------------------------------------------- chọn ảnh tiêm
def allocate(weights, total, caps):
    """Chia quota nguyên theo tỉ trọng, tôn trọng trần caps."""
    keys = list(weights)
    total_weight = sum(weights.values())
    if total_weight <= 0 or total <= 0:
        return {k: 0 for k in keys}
    raw = {k: total * weights[k] / total_weight for k in keys}
    caps = {k: max(0, int(caps.get(k, 0))) for k in keys}
    budget = min(total, sum(caps.values()))
    alloc = {k: min(int(math.floor(raw[k])), caps[k]) for k in keys}
    remaining = budget - sum(alloc.values())
    order = sorted(keys, key=lambda k: (-(raw[k] - math.floor(raw[k])), k))
    while remaining > 0:
        progressed = False
        for k in order:
            if remaining <= 0:
                break
            if alloc[k] < caps[k]:
                alloc[k] += 1
                remaining -= 1
                progressed = True
        if not progressed:
            break
    return alloc


def select_images(subset_ids, gt, profile, rng):
    """Chọn ảnh tiêm, giữ tỉ lệ difficulty của split (boost nhẹ cho 'hard')."""
    groups = defaultdict(list)
    for image_id in subset_ids:
        if not gt[image_id]["boxes"]:
            continue
        groups[gt[image_id].get("difficulty", "unknown")].append(image_id)
    pool_size = sum(len(v) for v in groups.values())
    target = min(int(round(len(subset_ids) * profile["fraction"])), pool_size)
    keys = sorted(groups)
    weights = {k: len(groups[k]) * (profile["hard_boost"] if k == "hard" else 1.0) for k in keys}
    caps = {k: len(groups[k]) for k in keys}
    alloc = allocate(weights, target, caps)
    chosen = set()
    for k in keys:
        chosen.update(rng.sample(sorted(groups[k]), alloc[k]))
    return chosen


# ------------------------------------------------------------------ xuất kết quả
def save_json(path, data):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))


def build_bg_pool(gt, split_ids, rng, limit=50000):
    pool = []
    for image_id in split_ids:
        for box in gt[image_id]["boxes"]:
            if box["category_name"] not in BG_CLASSES:
                continue
            w = box["bbox"][2] - box["bbox"][0]
            h = box["bbox"][3] - box["bbox"][1]
            if not valid_box(box["bbox"], MIN_SIDE) or w >= 0.95 or h >= 0.95:
                continue
            pool.append((box["category_name"], box["class_id"], w, h, box["bbox"][3]))
    if len(pool) > limit:
        pool = [pool[i] for i in sorted(rng.sample(range(len(pool)), limit))]
    return pool


def summarize_split(name, profile, selected, total, truth, gt):
    by_type, by_subtype, by_class, by_difficulty = Counter(), Counter(), Counter(), Counter()
    loose_iou, area_bucket = [], Counter()
    multi = 0
    for image_id, events in truth.items():
        if len(events) > 1:
            multi += 1
        for event in events:
            kind = event["error_type"]
            by_type[kind] += 1
            by_subtype[event.get("subtype", "-")] += 1
            subject = event["before"] if event["before"] is not None else event["after"]
            by_class[subject["category_name"]] += 1
            by_difficulty[gt[image_id].get("difficulty", "unknown")] += 1
            if kind == "LOOSE":
                score = iou(event["before"]["bbox"], event["after"]["bbox"])
                loose_iou.append(score)
                ratio = area(event["after"]["bbox"]) / max(1e-9, area(event["before"]["bbox"]))
                area_bucket["<1" if ratio < 0.97 else (">1" if ratio > 1.03 else "~1")] += 1
    return dict(
        split=name, images_total=total, images_injected=len(selected),
        fraction_target=profile["fraction"],
        fraction_actual=round(len(selected) / max(1, total), 4),
        multi_error_images=multi, events_total=sum(by_type.values()),
        by_type=dict(by_type), by_subtype=dict(by_subtype),
        by_class=dict(by_class), by_difficulty=dict(by_difficulty),
        loose_iou=dict(min=round(min(loose_iou), 4), max=round(max(loose_iou), 4),
                       mean=round(sum(loose_iou) / len(loose_iou), 4)) if loose_iou else None,
        loose_area_ratio=dict(area_bucket),
    )


def resolve_gt(explicit):
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            raise SystemExit(f"Không tìm thấy GT: {path}")
        return path
    candidates = [ROOT / "data/annotations/gt_annotations_50k.json",
                  ROOT / "gt_annotations_50k.json",
                  ROOT / "data/annotations/gt_annotations_10k.json",
                  ROOT / "gt_annotations_10k.json"]
    for path in candidates:
        if path.exists():
            return path
    raise SystemExit("Không tìm thấy tệp GT nào trong data/annotations/.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gt", default=None, help="Đường dẫn gt_annotations_*.json")
    parser.add_argument("--splits", type=Path, default=ROOT / "data/splits/splits_video_mapping.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data/injected")
    args = parser.parse_args()

    gt_path = resolve_gt(args.gt)
    print(f"GT: {gt_path}")
    splits_path = args.splits if args.splits.is_absolute() else ROOT / args.splits
    out_dir = args.output if args.output.is_absolute() else ROOT / args.output
    if not splits_path.exists():
        raise SystemExit(f"Không tìm thấy tệp split: {splits_path}")
    with splits_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with gt_path.open(encoding="utf-8-sig") as stream:
        gt = json.load(stream)

    ids = [row["image_id"] for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(gt):
        raise ValueError("image_id bị trùng hoặc hai tệp không khớp.")
    for row in rows:
        image = gt[row["image_id"]]
        if image["split"] != row["split"] or len(image["boxes"]) != int(row["num_boxes"]):
            raise ValueError(f"Split hoặc số box không khớp ở {row['image_id']}")

    class_ids = {b["category_name"]: b["class_id"] for img in gt.values() for b in img["boxes"]}
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = {"gt_path": str(gt_path.relative_to(ROOT).as_posix()),
               "splits_path": str(splits_path.relative_to(ROOT).as_posix()),
               "min_side": MIN_SIDE, "profiles": {}, "splits": {}}

    for split in ("meta_train", "val", "test"):
        profile = PROFILES[split]
        summary["profiles"][split] = {k: (list(v) if isinstance(v, tuple) else v)
                                      for k, v in profile.items()}
        rng = random.Random(profile["seed"])
        subset = sorted(row["image_id"] for row in rows if row["split"] == split)
        selected = select_images(subset, gt, profile, rng)
        bg_pool = build_bg_pool(gt, subset, rng)

        annotations, truth = {}, {}
        for image_id in subset:
            image = gt[image_id]
            annotations[image_id] = image
            truth[image_id] = []
            if image_id in selected:
                noisy, events = inject_image(image["boxes"], profile, class_ids, bg_pool, rng)
                annotations[image_id] = dict(image, boxes=noisy)
                truth[image_id] = events

        save_json(out_dir / f"{split}_noisy.json", annotations)
        save_json(out_dir / f"{split}_error_truth.json", truth)
        summary["splits"][split] = summarize_split(
            split, profile, selected, len(subset), truth, gt)
        item = summary["splits"][split]
        print(f"{split}: {item['images_injected']}/{item['images_total']} ảnh "
              f"({item['fraction_actual']:.1%}) | {item['events_total']} event "
              f"| multi={item['multi_error_images']} | {item['by_type']}")

    tag = gt_path.stem.replace("gt_annotations_", "")
    out_path = out_dir / f"injection_summary_{tag}.json"
    save_json(out_path, summary)
    print(f"Đã lưu: {out_path}")


if __name__ == "__main__":
    main()
