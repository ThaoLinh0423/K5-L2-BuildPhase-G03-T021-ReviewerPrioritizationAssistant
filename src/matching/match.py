"""Ghép ensemble TV1 với nhãn TV2. Tất cả tọa độ là XYXY chuẩn hóa."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import json
from pathlib import Path

def find_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "data" / "predictions").is_dir():
            return parent
    return here.parents[1]


ROOT = find_root()
DEFAULT_CONFIG = dict(match_iou=0.50, weak_iou=0.30, tight_iou=0.75, eval_iou=0.50)
COLORS = dict(MISSING="#FF0000", EXTRA="#FF8C00", CLASS="#FFD700", LOOSE="#800080", OK="#008000")
DESCRIPTIONS = dict(MISSING="Có dự đoán nhưng thiếu nhãn tương ứng.",
                    EXTRA="Nhãn chưa có dự đoán tương ứng.", CLASS="Vị trí khớp nhưng khác lớp.",
                    LOOSE="Cùng lớp nhưng hai khung lệch nhau.", OK="Khung và lớp phù hợp.")


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def iou(a, b):
    x, y, r, s = a
    u, v, w, z = b
    overlap = max(0.0, min(r, w) - max(x, u)) * max(0.0, min(s, z) - max(y, v))
    if overlap <= 0.0:
        return 0.0
    area_a = max(0.0, r - x) * max(0.0, s - y)
    area_b = max(0.0, w - u) * max(0.0, z - v)
    union = area_a + area_b - overlap
    return overlap / union if union > 0.0 else 0.0


def greedy(edges):
    used_left, used_right = set(), set()
    for score, left, right in sorted(edges, key=lambda e: (-e[0], e[1], e[2])):
        if left not in used_left and right not in used_right:
            used_left.add(left)
            used_right.add(right)
            yield score, left, right


def match(labels, preds, known=True, match_iou=0.50, weak_iou=0.30, tight_iou=0.75):
    if not known:
        return [(i, None, None, None) for i in range(len(labels))]
    edges = []
    for i, lab in enumerate(labels):
        for j, pred in enumerate(preds):
            score = iou(lab["bbox"], pred["bbox"])
            if score >= match_iou or (score >= weak_iou and lab["category_name"] == pred["category_name"]):
                edges.append((score, i, j))
    rows = []
    for score, i, j in greedy(edges):
        if labels[i]["category_name"] != preds[j]["category_name"]:
            status = "CLASS"
        else:
            status = "OK" if score >= tight_iou else "LOOSE"
        rows.append((i, j, score, status))
    used_labels = {i for i, _, _, _ in rows}
    used_preds = {j for _, j, _, _ in rows}
    rows.extend((i, None, None, "EXTRA") for i in range(len(labels)) if i not in used_labels)
    rows.extend((None, j, None, "MISSING") for j in range(len(preds)) if j not in used_preds)
    return rows


def synthetic_links(rows, preds, events, eval_iou=0.50):
    """Map event index to candidate index. Each prediction can explain one deletion."""
    by_index = {i: k for k, (i, _, _, _) in enumerate(rows) if i is not None}
    links, edges = {}, []
    for e, event in enumerate(events):
        if event["error_type"] != "MISSING":
            links[e] = by_index[event["noisy_index"]]
            continue
        before = event["before"]
        for k, (_, j, _, status) in enumerate(rows):
            if status == "MISSING" and preds[j]["category_name"] == before["category_name"]:
                score = iou(before["bbox"], preds[j]["bbox"])
                if score >= eval_iou:
                    edges.append((score, e, k))
    links.update((e, k) for _, e, k in greedy(edges))
    return links


def audit_links(overlays, events, eval_iou=0.50):
    edges = []
    for k, overlay in enumerate(overlays):
        if overlay and overlay["status"] != "OK":
            for e, event in enumerate(events):
                if overlay["status"] == event["error_type"]:
                    score = iou(overlay["coordinates"], event["bbox"])
                    if score >= eval_iou:
                        edges.append((score, e, k))
    return {e: k for _, e, k in greedy(edges)}


def process(name, images, predictions, truth, confirmed, out, examples, config=None):
    cfg = dict(DEFAULT_CONFIG, **(config or {}))
    folder = out / name
    folder.mkdir(exist_ok=True, parents=True)
    audit = name == "audit"
    source = "original" if audit else "injected"
    stats = Counter()
    pending = []
    by_type = {s: Counter() for s in COLORS if s != "OK"}
    files = ["images", "candidates", "overlays", "targets", "events"]
    with ExitStack() as stack:
        streams = {f: stack.enter_context((folder / (f+".jsonl")).open("w", encoding="utf-8"))
                   for f in files}

        def emit(file, row):
            streams[file].write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

        for image_id, image in sorted(images.items()):
            labels = image["boxes"]
            preds = predictions.get(image_id, [])
            known = bool(preds) or image_id in confirmed
            if not known:
                pending.append(image_id)
            rows = match(labels, preds, known, match_iou=cfg["match_iou"],
                         weak_iou=cfg["weak_iou"], tight_iou=cfg["tight_iou"])
            base = dict(image_id=image_id, split=image["split"], annotation_source=source)
            coverage = "observed" if preds else ("confirmed_empty" if known else "unconfirmed")
            emit("images", dict(**base, inference=coverage, labels=len(labels),
                                predictions=len(preds) if known else None, rows=len(rows)))
            overlays = []
            for k, (i, j, score, status) in enumerate(rows):
                lab = labels[i] if i is not None else {}
                pred = preds[j] if j is not None else {}
                emit("candidates", dict(**base, candidate_index=k, label_index=i, pred_index=j,
                                        label_class=lab.get("category_name"), pred_class=pred.get("category_name"),
                                        label_bbox=lab.get("bbox"), pred_bbox=pred.get("bbox"), iou=score,
                                        confidence=pred.get("confidence"), model_variance=pred.get("model_variance"),
                                        num_models_agreed=pred.get("num_models_agreed"), status=status, inference=coverage))
                overlay = None
                if status:
                    overlay = dict(candidate_index=k, status=status, coordinates=(lab or pred)["bbox"],
                                   color_code=COLORS[status], description=DESCRIPTIONS[status])
                    if status == "CLASS":
                        overlay["description"] += f" Nhãn {lab['category_name']}, dự đoán {pred['category_name']}."
                    examples.setdefault(status, dict(**base, **overlay))
                overlays.append(overlay)
            emit("overlays", dict(**base, inference=coverage, boxes=[o for o in overlays if o]))
            stats.update(images=1, label_boxes=len(labels), prediction_boxes=len(preds),
                         rows=len(rows), usable_candidates=len(rows) if known else 0)
            if truth is None or image_id not in truth:
                continue
            events = truth[image_id]
            links = {}
            if known:
                links = (audit_links(overlays, events, eval_iou=cfg["eval_iou"])
                         if audit else synthetic_links(rows, preds, events, eval_iou=cfg["eval_iou"]))
            reverse = {k: e for e, k in links.items()}
            for e, event in enumerate(events):
                kind = event["error_type"]
                if kind not in by_type:
                    raise ValueError(f"Unsupported error_type {kind!r} in {image_id}")
                k = links.get(e)
                outcome = "unconfirmed" if not known else "unlinked"
                if k is not None:
                    outcome = "correct" if rows[k][3] == kind else "wrong_status"
                by_type[kind][outcome] += 1
                emit("events", dict(**base, event_index=e, error_type=kind, candidate_index=k, outcome=outcome))
            if known:
                for k, (_, _, _, status) in enumerate(rows):
                    e = reverse.get(k)
                    kind = events[e]["error_type"] if e is not None else None
                    if not audit:
                        emit("targets", dict(**base, candidate_index=k, event_index=e,
                                             injected_error=kind, is_injected=int(kind is not None)))
                    if status != "OK":
                        by_type[status]["alerts"] += 1
    summary = dict(stats, unconfirmed=pending, config=cfg)
    if truth is not None:
        for counts in by_type.values():
            counts["precision"] = counts["correct"] / counts["alerts"] if counts["alerts"] else None
        total = sum(c["alerts"] for c in by_type.values())
        correct = sum(c["correct"] for c in by_type.values())
        summary.update(by_type=by_type, alerts=total, correct=correct,
                       explanation_precision=correct / total if total else None)
    write(folder / "summary.json", summary)
    return summary


def resolve_gt(explicit=None):
    """Tìm tệp GT: ưu tiên --gt, sau đó bộ 50k, cuối cùng bộ 10k."""
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            raise SystemExit(f"Không tìm thấy GT: {path}")
        return path
    for name in ("gt_annotations_50k.json", "gt_annotations_10k.json"):
        for candidate in (ROOT / name, ROOT / "data/annotations" / name):
            if candidate.exists():
                return candidate
    raise SystemExit("Không tìm thấy gt_annotations_*.json (đã thử 50k và 10k).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/"data"/"matching")
    parser.add_argument("--gt", default=None, help="Đường dẫn gt_annotations_*.json (mặc định tự dò 50k rồi 10k)")
    parser.add_argument("--confirmed-empty", type=Path, help="JSON list of IDs confirmed empty by TV1")
    parser.add_argument("--audit-ids", type=Path, help="JSON list of test image IDs")
    parser.add_argument("--audit-truth", type=Path, help="Adjudicated image_id -> [{error_type,bbox}]")
    parser.add_argument("--match-iou", type=float, default=DEFAULT_CONFIG["match_iou"])
    parser.add_argument("--weak-iou", type=float, default=DEFAULT_CONFIG["weak_iou"])
    parser.add_argument("--tight-iou", type=float, default=DEFAULT_CONFIG["tight_iou"])
    parser.add_argument("--eval-iou", type=float, default=DEFAULT_CONFIG["eval_iou"])
    args = parser.parse_args()
    if not (0.0 <= args.weak_iou <= args.match_iou <= args.tight_iou <= 1.0):
        parser.error("Thresholds must satisfy 0 <= weak_iou <= match_iou <= tight_iou <= 1")
    if not (0.0 <= args.eval_iou <= 1.0):
        parser.error("eval_iou must be in [0, 1]")
    gt_path = resolve_gt(args.gt)
    gt = read(gt_path)
    injected = ROOT/"injected" if (ROOT/"injected").is_dir() else ROOT/"data/injected"
    confirmed = set(read(args.confirmed_empty)) if args.confirmed_empty else set()
    if confirmed - {i for i, x in gt.items() if x["split"] in ("meta_train","val","test")}:
        parser.error("Unknown confirmed-empty ID")
    if args.audit_truth and not args.audit_ids:
        parser.error("--audit-truth requires --audit-ids")
    run_thresholds = dict(match_iou=args.match_iou, weak_iou=args.weak_iou,
                          tight_iou=args.tight_iou, eval_iou=args.eval_iou)
    args.output.mkdir(exist_ok=True, parents=True)
    examples = {}
    splits_run = {}
    for name in ("meta_train", "val", "test"):
        original = {i: x for i, x in gt.items() if x["split"] == name}
        pred_path = ROOT/"data/predictions"/f"predictions_{name}_ensemble.json"
        predictions = defaultdict(list)
        for p in read(pred_path):
            key = p["image_id"]
            if key not in original or key in confirmed:
                raise ValueError(f"Unexpected prediction for {key}")
            predictions[key].append(p)
        images = read(injected/f"{name}_noisy.json")
        truth = read(injected/f"{name}_error_truth.json")
        if images.keys() != original.keys() or truth.keys() != original.keys():
            raise ValueError(f"Image IDs differ for {name}")
        summary = process(name, images, predictions, truth, confirmed, args.output,
                          examples, config=run_thresholds)
        splits_run[name] = dict(annotation_source="injected",
                                predictions=pred_path.relative_to(ROOT).as_posix(),
                                unconfirmed=summary["unconfirmed"])
        print(name, summary["rows"], summary["unconfirmed"])
        if name == "test" and args.audit_ids:
            ids = read(args.audit_ids)
            audit_truth = read(args.audit_truth) if args.audit_truth else None
            if audit_truth is not None and set(audit_truth) != set(ids):
                parser.error("Audit truth must cover exactly the selected images; use [] for reviewed clean images")
            audit_summary = process("audit", {i: original[i] for i in ids}, predictions, audit_truth,
                                    confirmed, args.output, examples, config=run_thresholds)
            splits_run["audit"] = dict(annotation_source="original",
                                       audit_ids=len(ids),
                                       has_truth=audit_truth is not None,
                                       unconfirmed=audit_summary["unconfirmed"])
    write(args.output/"overlay_examples.json", examples)
    write(args.output/"run_config.json", dict(
        thresholds=run_thresholds,
        gt_path=gt_path.relative_to(ROOT).as_posix(),
        injected_dir=injected.relative_to(ROOT).as_posix(),
        confirmed_empty=sorted(confirmed),
        audit_ids=str(args.audit_ids) if args.audit_ids else None,
        audit_truth=str(args.audit_truth) if args.audit_truth else None,
        splits=splits_run,
    ))


if __name__ == "__main__":
    main()
