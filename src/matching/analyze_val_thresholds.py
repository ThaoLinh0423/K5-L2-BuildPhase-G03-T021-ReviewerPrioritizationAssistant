"""Kiểm tra ngưỡng 0,30 và 0,75 trên Val (đối chiếu chéo Meta-Train, giữ Test độc lập)."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from match import DEFAULT_CONFIG, ROOT, iou, match, read, synthetic_links, write


def load_split_inputs(gt_path=None, confirmed=None):
    if gt_path is None:
        for name in ("gt_annotations_50k.json", "gt_annotations_10k.json"):
            for candidate in (ROOT / "data/annotations" / name, ROOT / name):
                if candidate.exists():
                    gt_path = candidate
                    break
            if gt_path is not None:
                break
    if gt_path is None:
        raise SystemExit("Không tìm thấy gt_annotations_*.json")
    gt = read(gt_path)
    confirmed = set(confirmed or ())
    injected = ROOT / "injected" if (ROOT / "injected").is_dir() else ROOT / "data/injected"

    def load_preds(name):
        preds = defaultdict(list)
        for p in read(ROOT / "data/predictions" / f"predictions_{name}_ensemble.json"):
            preds[p["image_id"]].append(p)
        return preds

    val_gt = {i: x for i, x in gt.items() if x["split"] == "val"}
    val_preds = load_preds("val")
    mt_noisy = read(injected / "meta_train_noisy.json")
    mt_truth = read(injected / "meta_train_error_truth.json")
    mt_preds = load_preds("meta_train")
    return gt, val_gt, val_preds, mt_noisy, mt_truth, mt_preds, confirmed


def eval_val(val_gt, val_preds, match_iou=0.50, weak_iou=0.30, tight_iou=0.75):
    counts = Counter()
    alerts_per_img = []
    rows_by_img = {}
    for iid, img in sorted(val_gt.items()):
        preds = val_preds.get(iid, [])
        if not preds:
            continue
        rows = match(img["boxes"], preds, known=True,
                     match_iou=match_iou, weak_iou=weak_iou, tight_iou=tight_iou)
        rows_by_img[iid] = rows
        img_alerts = 0
        for _, _, _, status in rows:
            counts[status] += 1
            if status != "OK":
                img_alerts += 1
        alerts_per_img.append(img_alerts)
    alerts_per_img.sort()
    n = len(alerts_per_img)
    total_alerts = sum(alerts_per_img)
    return dict(
        counts=dict(counts),
        total_alerts=total_alerts,
        alerts_per_image=dict(
            confirmed_images=n,
            min=alerts_per_img[0],
            p10=alerts_per_img[int(0.10 * (n - 1))],
            p25=alerts_per_img[int(0.25 * (n - 1))],
            median=alerts_per_img[n // 2],
            mean=round(total_alerts / n, 3),
            p75=alerts_per_img[int(0.75 * (n - 1))],
            p90=alerts_per_img[int(0.90 * (n - 1))],
            max=alerts_per_img[-1],
        ),
        rows_by_img=rows_by_img,
    )


def summarize_band(items):
    n = len(items)
    if not n:
        return dict(count=0)
    return dict(
        count=n,
        agreed_1=sum(1 for x in items if x["num_models_agreed"] == 1),
        agreed_3=sum(1 for x in items if x["num_models_agreed"] == 3),
        conf_lt_025=sum(1 for x in items if x["confidence"] < 0.25),
        conf_ge_050=sum(1 for x in items if x["confidence"] >= 0.50),
        crowded_ge_25=sum(1 for x in items if x["num_labels"] >= 25),
        by_class=dict(Counter(x["label_class"] for x in items)),
    )


def eval_meta_train(mt_noisy, mt_truth, mt_preds, match_iou=0.50, weak_iou=0.30, tight_iou=0.75):
    by_type = {s: Counter() for s in ("MISSING", "EXTRA", "CLASS", "LOOSE")}
    for iid, img in mt_noisy.items():
        preds = mt_preds.get(iid, [])
        if not preds:
            continue
        rows = match(img["boxes"], preds, known=True,
                     match_iou=match_iou, weak_iou=weak_iou, tight_iou=tight_iou)
        events = mt_truth[iid]
        links = synthetic_links(rows, preds, events)
        for e, ev in enumerate(events):
            k = links.get(e)
            outcome = "unlinked" if k is None else ("correct" if rows[k][3] == ev["error_type"] else "wrong_status")
            by_type[ev["error_type"]][outcome] += 1
        for _, _, _, status in rows:
            if status != "OK":
                by_type[status]["alerts"] += 1
    total_correct = sum(c["correct"] for c in by_type.values())
    total_alerts = sum(c["alerts"] for c in by_type.values())
    return dict(
        weak_iou=weak_iou,
        tight_iou=tight_iou,
        by_type={k: dict(v) for k, v in by_type.items()},
        correct=total_correct,
        alerts=total_alerts,
        precision=round(total_correct / total_alerts, 6),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "matching")
    parser.add_argument("--samples-per-group", type=int, default=5)
    parser.add_argument("--gt", type=Path, default=None,
                        help="Đường dẫn gt_annotations_*.json (mặc định tự dò 50k rồi 10k)")
    parser.add_argument("--confirmed-empty", type=Path, default=None,
                        help="JSON list các ảnh TV1 xác nhận suy luận ra 0 box")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)

    confirmed = set(read(args.confirmed_empty)) if args.confirmed_empty else set()
    gt, val_gt, val_preds, mt_noisy, mt_truth, mt_preds, confirmed = load_split_inputs(
        args.gt, confirmed)
    base = eval_val(val_gt, val_preds, **{"match_iou": DEFAULT_CONFIG["match_iou"],
                                          "weak_iou": DEFAULT_CONFIG["weak_iou"],
                                          "tight_iou": DEFAULT_CONFIG["tight_iou"]})
    rows_by_img = base.pop("rows_by_img")

    weak_sweep = []
    for weak in (0.25, 0.30, 0.35, 0.40, 0.50):
        res = eval_val(val_gt, val_preds, weak_iou=weak)
        weak_sweep.append(dict(weak_iou=weak, counts=res["counts"],
                               total_alerts=res["total_alerts"],
                               mean_alerts_per_image=res["alerts_per_image"]["mean"]))

    tight_sweep = []
    for tight in (0.65, 0.70, 0.75, 0.80):
        res = eval_val(val_gt, val_preds, tight_iou=tight)
        tight_sweep.append(dict(tight_iou=tight, counts=res["counts"],
                                total_alerts=res["total_alerts"],
                                mean_alerts_per_image=res["alerts_per_image"]["mean"]))

    bands = defaultdict(list)
    crowded_stats = {"crowded_ge_25": Counter(), "non_crowded_lt_25": Counter()}
    weak_overlap_other_gt = 0
    weak_total = 0

    for iid, rows in sorted(rows_by_img.items()):
        img = val_gt[iid]
        labels = img["boxes"]
        preds = val_preds[iid]
        bucket = "crowded_ge_25" if len(labels) >= 25 else "non_crowded_lt_25"
        crowded_stats[bucket]["images"] += 1

        extras, missings = [], []
        for i, j, score, status in rows:
            crowded_stats[bucket][status] += 1
            if status == "EXTRA":
                extras.append((i, labels[i]))
            elif status == "MISSING":
                missings.append((j, preds[j]))
            if score is None or labels[i]["category_name"] != preds[j]["category_name"]:
                continue
            item = dict(
                image_id=iid, weather=img["weather"], scene=img["scene"], timeofday=img["timeofday"],
                num_labels=len(labels), label_index=i, pred_index=j, status=status, iou=round(score, 6),
                label_class=labels[i]["category_name"], pred_class=preds[j]["category_name"],
                label_bbox=labels[i]["bbox"], pred_bbox=preds[j]["bbox"],
                confidence=preds[j]["confidence"], num_models_agreed=preds[j]["num_models_agreed"],
            )
            if 0.30 <= score < 0.35:
                bands["above_030_weak_loose"].append(item)
            if 0.70 <= score < 0.75:
                bands["below_075_loose"].append(item)
            if 0.75 <= score < 0.80:
                bands["above_075_ok"].append(item)
            if 0.30 <= score < 0.50:
                weak_total += 1
                max_other = max((iou(lab2["bbox"], preds[j]["bbox"])
                                 for i2, lab2 in enumerate(labels) if i2 != i), default=0.0)
                if max_other >= 0.15:
                    weak_overlap_other_gt += 1
                    if len(labels) >= 25 and max_other >= 0.20:
                        bands["crowded_weak_overlap"].append(dict(item, max_other_gt_iou=round(max_other, 6)))

        for i, lab in extras:
            for j, pred in missings:
                if lab["category_name"] == pred["category_name"]:
                    sc = iou(lab["bbox"], pred["bbox"])
                    if 0.25 <= sc < 0.30:
                        bands["below_030_residual_same_class"].append(dict(
                            image_id=iid, weather=img["weather"], scene=img["scene"], timeofday=img["timeofday"],
                            num_labels=len(labels), label_index=i, pred_index=j,
                            status="EXTRA+MISSING", iou=round(sc, 6),
                            label_class=lab["category_name"], pred_class=pred["category_name"],
                            label_bbox=lab["bbox"], pred_bbox=pred["bbox"],
                            confidence=pred["confidence"], num_models_agreed=pred["num_models_agreed"],
                        ))

    mt_crosscheck = [
        eval_meta_train(mt_noisy, mt_truth, mt_preds, weak_iou=w, tight_iou=t)
        for w, t in [(0.30, 0.70), (0.30, 0.75), (0.30, 0.80), (0.25, 0.75), (0.35, 0.75), (0.50, 0.75)]
    ]

    unconfirmed = []
    for split in ("meta_train", "val", "test"):
        split_ids = {i for i, x in gt.items() if x["split"] == split}
        pred_ids = {p["image_id"] for p in read(ROOT / "data/predictions" / f"predictions_{split}_ensemble.json")}
        for iid in sorted(split_ids - pred_ids - confirmed):
            img = gt[iid]
            unconfirmed.append(dict(
                image_id=iid, split=split, session_id=img["session_id"],
                weather=img["weather"], scene=img["scene"], timeofday=img["timeofday"],
                num_boxes=len(img["boxes"]),
                class_counts=dict(Counter(b["category_name"] for b in img["boxes"])),
                boxes=img["boxes"],
            ))

    report = dict(
        gt_path=str(Path(args.gt).as_posix()) if args.gt else None,
        confirmed_empty=sorted(confirmed),
        baseline_thresholds=dict(weak_iou=0.30, match_iou=0.50, tight_iou=0.75),
        val_summary=base,
        val_weak_sweep=weak_sweep,
        val_tight_sweep=tight_sweep,
        val_boundaries={k: summarize_band(bands[k]) for k in (
            "below_030_residual_same_class", "above_030_weak_loose", "below_075_loose", "above_075_ok"
        )},
        val_crowded_analysis=dict(
            crowded_ge_25=dict(crowded_stats["crowded_ge_25"]),
            non_crowded_lt_25=dict(crowded_stats["non_crowded_lt_25"]),
            weak_matched_total=weak_total,
            weak_matched_overlaps_other_gt_ge_015=weak_overlap_other_gt,
        ),
        meta_train_crosscheck=mt_crosscheck,
        decision=dict(
            keep_thresholds=dict(weak_iou=0.30, match_iou=0.50, tight_iou=0.75, eval_iou=0.50),
            note="Giữ ngưỡng chuẩn (0.30 / 0.50 / 0.75); không dùng tập Test để chỉnh ngưỡng.",
        ),
    )

    samples = {k: bands[k][:args.samples_per_group] for k in (
        "below_030_residual_same_class",
        "above_030_weak_loose",
        "crowded_weak_overlap",
        "below_075_loose",
        "above_075_ok",
    )}

    write(args.output / "val_threshold_report.json", report)
    write(args.output / "val_review_samples.json", samples)
    write(args.output / "unconfirmed_images.json", unconfirmed)
    print("Saved val_threshold_report.json, val_review_samples.json, unconfirmed_images.json")


if __name__ == "__main__":
    main()
