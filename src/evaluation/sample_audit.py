"""TV5 Stratified 250-Image Real-Error Audit Sampler & Blind Reviewer Templates.

Selects a deterministic, stratified sample of 250 images from the 6,655 Test images
covering:
  1. Risk Queue Tiers:
     - head_top20  (Top 20% of risk queue): 100 images
     - mid_20_50   (20% - 50% of risk queue): 75 images
     - tail_50_100 (50% - 100% of risk queue): 75 images (tail error-rate estimation)
  2. Environmental & Scene Strata within each tier:
     - timeofday_group: daytime vs low_light (night / dawn/dusk / undefined)
     - weather_group: clear_or_mild vs adverse (rainy / snowy / foggy)
     - density_group: low vs high (split by median original box count)

Outputs:
  - results/audit/audit_sample_250.json          (master metadata + sampling weights + model top reason)
  - results/audit/audit_sample_250.csv           (master summary table)
  - results/audit/audit_reviewer_tv5_template.csv (BLIND sheet for TV5)
  - results/audit/audit_reviewer_tv1_template.csv (BLIND sheet for TV1)
  - results/audit/audit_consensus_template.csv    (adjudication sheet after resolving disagreements)
  - results/audit/audit_guidelines.md             (Vietnamese audit instructions)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _timeofday_group(val: str | None) -> str:
    return "daytime" if val == "daytime" else "low_light"


def _weather_group(val: str | None) -> str:
    return "adverse" if val in {"rainy", "snowy", "foggy"} else "clear_or_mild"


def _top_model_reason(boxes: list[dict[str, Any]]) -> tuple[str, float, str]:
    """Return (top_status, top_prob, top_category) among non-OK boxes (or OK if none)."""
    non_ok = [b for b in boxes if b.get("status") != "OK"]
    if not non_ok:
        return "OK", 0.0, ""
    best = max(non_ok, key=lambda b: float(b.get("error_probability", 0.0)))
    return str(best["status"]), float(best.get("error_probability", 0.0)), str(best.get("category_name", ""))


def allocate_proportional(counts: dict[str, int], target: int) -> dict[str, int]:
    """Largest-remainder proportional allocation bounded by stratum population."""
    total = sum(counts.values())
    if total < target:
        raise ValueError(f"Population {total} smaller than target {target}")
    raw = {k: (v / total) * target for k, v in counts.items()}
    alloc = {k: min(counts[k], int(math.floor(raw[k]))) for k in counts}
    rem = target - sum(alloc.values())
    order = sorted(counts.keys(), key=lambda k: (-(raw[k] - alloc[k]), k))
    idx = 0
    while rem > 0:
        k = order[idx % len(order)]
        if alloc[k] < counts[k]:
            alloc[k] += 1
            rem -= 1
        idx += 1
    return alloc


def build_audit_sample(
    data_dir: Path = ROOT / "data",
    output_dir: Path = ROOT / "results/audit",
    n_head: int = 100,
    n_mid: int = 75,
    n_tail: int = 75,
    seed: int = 2026,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    risk_queue = json.loads((data_dir / "queue/test_risk.json").read_text(encoding="utf-8"))
    safety_queue = json.loads((data_dir / "queue/test_safety.json").read_text(encoding="utf-8"))
    noisy = json.loads((data_dir / "injected/test_noisy.json").read_text(encoding="utf-8"))

    n_total = len(risk_queue)
    safety_rank_map = {item["image_id"]: int(item["rank"]) for item in safety_queue}

    box_counts = [len(noisy[item["image_id"]].get("boxes", [])) for item in risk_queue]
    median_boxes = float(np.median(box_counts))

    c20 = math.ceil(n_total * 0.20)
    c50 = math.ceil(n_total * 0.50)

    tier_defs = [
        ("head_top20", 1, c20, n_head),
        ("mid_20_50", c20 + 1, c50, n_mid),
        ("tail_50_100", c50 + 1, n_total, n_tail),
    ]

    rng = np.random.default_rng(seed)
    selected_records: list[dict[str, Any]] = []
    tier_summary: dict[str, Any] = {}

    for tier_name, r_start, r_end, target_n in tier_defs:
        tier_items = [item for item in risk_queue if r_start <= int(item["rank"]) <= r_end]
        pop_size = len(tier_items)
        by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in tier_items:
            iid = item["image_id"]
            meta = noisy[iid]
            t_grp = _timeofday_group(meta.get("timeofday"))
            w_grp = _weather_group(meta.get("weather"))
            d_grp = "high_density" if len(meta.get("boxes", [])) >= median_boxes else "low_density"
            stratum = f"{t_grp}|{w_grp}|{d_grp}"
            by_stratum[stratum].append(item)

        alloc = allocate_proportional({k: len(v) for k, v in by_stratum.items()}, target_n)
        tier_weight = pop_size / target_n
        chosen_in_tier = 0
        for stratum in sorted(by_stratum.keys()):
            pool = sorted(by_stratum[stratum], key=lambda x: x["image_id"])
            k_pick = alloc[stratum]
            if k_pick <= 0:
                continue
            chosen_idx = rng.choice(len(pool), size=k_pick, replace=False)
            for idx in sorted(chosen_idx):
                item = pool[int(idx)]
                iid = item["image_id"]
                meta = noisy[iid]
                top_status, top_prob, top_cat = _top_model_reason(item["boxes"])
                selected_records.append(
                    {
                        "image_id": iid,
                        "image_path": item["image_path"],
                        "risk_rank": int(item["rank"]),
                        "safety_rank": safety_rank_map[iid],
                        "risk_score": float(item["risk_score"]),
                        "safety_score": float(item["safety_score"]),
                        "risk_tier": tier_name,
                        "tier_population": pop_size,
                        "tier_sample_size": target_n,
                        "sampling_weight": tier_weight,
                        "stratum": stratum,
                        "timeofday": meta.get("timeofday", "undefined"),
                        "weather": meta.get("weather", "undefined"),
                        "scene": meta.get("scene", "undefined"),
                        "difficulty": meta.get("difficulty", "undefined"),
                        "num_boxes": len(meta.get("boxes", [])),
                        "model_top_reason": top_status,
                        "model_top_prob": round(top_prob, 6),
                        "model_top_category": top_cat,
                    }
                )
                chosen_in_tier += 1
        tier_summary[tier_name] = {
            "rank_range": [r_start, r_end],
            "population": pop_size,
            "sample_size": chosen_in_tier,
            "sampling_weight": round(tier_weight, 4),
        }

    # Assign a BLIND shuffled presentation order so reviewers do not see risk rank order
    blind_rng = np.random.default_rng(seed + 777)
    perm = blind_rng.permutation(len(selected_records))
    for order_idx, rec_idx in enumerate(perm, 1):
        selected_records[int(rec_idx)]["blind_order"] = order_idx

    selected_records.sort(key=lambda r: r["risk_rank"])

    master = {
        "seed": seed,
        "total_test_population": n_total,
        "total_audit_sample": len(selected_records),
        "median_box_count_threshold": median_boxes,
        "tiers": tier_summary,
        "distributions": {
            "timeofday": dict(Counter(r["timeofday"] for r in selected_records)),
            "weather": dict(Counter(r["weather"] for r in selected_records)),
            "scene": dict(Counter(r["scene"] for r in selected_records)),
            "difficulty": dict(Counter(r["difficulty"] for r in selected_records)),
        },
        "samples": selected_records,
    }

    (output_dir / "audit_sample_250.json").write_text(
        json.dumps(master, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    master_cols = [
        "blind_order",
        "image_id",
        "image_path",
        "risk_tier",
        "risk_rank",
        "safety_rank",
        "risk_score",
        "safety_score",
        "sampling_weight",
        "timeofday",
        "weather",
        "scene",
        "num_boxes",
        "model_top_reason",
        "model_top_prob",
        "model_top_category",
    ]
    with (output_dir / "audit_sample_250.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=master_cols, extrasaction="ignore")
        w.writeheader()
        for rec in selected_records:
            w.writerow(rec)

    # Create BLIND reviewer templates sorted by blind_order (no risk score / no model hint!)
    blind_records = sorted(selected_records, key=lambda r: r["blind_order"])
    template_cols = [
        "blind_order",
        "image_id",
        "image_path",
        "timeofday",
        "weather",
        "scene",
        "has_real_error",
        "primary_error_type",
        "all_error_types",
        "has_critical_error",
        "error_count",
        "notes",
    ]
    for fname in [
        "audit_reviewer_tv5_template.csv",
        "audit_reviewer_tv1_template.csv",
        "audit_consensus_template.csv",
    ]:
        with (output_dir / fname).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=template_cols)
            w.writeheader()
            for rec in blind_records:
                w.writerow(
                    {
                        "blind_order": rec["blind_order"],
                        "image_id": rec["image_id"],
                        "image_path": rec["image_path"],
                        "timeofday": rec["timeofday"],
                        "weather": rec["weather"],
                        "scene": rec["scene"],
                        "has_real_error": "",
                        "primary_error_type": "",
                        "all_error_types": "",
                        "has_critical_error": "",
                        "error_count": "",
                        "notes": "",
                    }
                )

    guidelines = f"""# Hướng dẫn Audit Độc lập 250 Ảnh Lỗi Thật (TV5 & TV1)

## 1. Mục tiêu
Xây dựng bộ chuẩn đối soát **lỗi nhãn thật ngoài đời** trên **nhãn gốc BDD100K** (KHÔNG dùng nhãn tiêm) cho **250 ảnh phân tầng** trích từ **6.655 ảnh Test**, phục vụ:
- Tính độ đồng thuận **Cohen's Kappa** giữa TV5 và TV1.
- Đo **Recall@20% lỗi thật** (KPI tối thiểu: ≥ 2 lần ngẫu nhiên, tức ≥ 40%).
- Đo **Explanation Precision** (tỷ lệ mã lý do khớp loại lỗi thật) và ước lượng tỷ lệ lỗi còn sót ở phần đuôi.

## 2. Cơ cấu mẫu phân tầng (`audit_sample_250.json`)
| Tầng hàng đợi | Khoảng hạng Test | Tổng số ảnh tầng | Số ảnh lấy mẫu | Trọng số Horvitz-Thompson |
| :--- | :---: | ---: | ---: | ---: |
| `head_top20` (Đầu 20%) | 1 – {c20} | {tier_summary['head_top20']['population']} | {tier_summary['head_top20']['sample_size']} | {tier_summary['head_top20']['sampling_weight']} |
| `mid_20_50` (Giữa 20–50%) | {c20+1} – {c50} | {tier_summary['mid_20_50']['population']} | {tier_summary['mid_20_50']['sample_size']} | {tier_summary['mid_20_50']['sampling_weight']} |
| `tail_50_100` (Đuôi 50–100%) | {c50+1} – {n_total} | {tier_summary['tail_50_100']['population']} | {tier_summary['tail_50_100']['sample_size']} | {tier_summary['tail_50_100']['sampling_weight']} |

*Lưu ý chống thiên kiến (Blind Review):* File chấm của TV5 và TV1 đã được xáo trộn thứ tự (`blind_order`) và **ẩn hoàn toàn** `risk_score`, `risk_rank`, `model_top_reason`.

## 3. Quy trình thực hiện 4 bước
1. **TV5** sao chép `audit_reviewer_tv5_template.csv` → `audit_reviewer_tv5.csv` và tự rà soát độc lập toàn bộ 250 ảnh (xem ảnh `.jpg` kèm nhãn gốc BDD100K).
2. **TV1** sao chép `audit_reviewer_tv1_template.csv` → `audit_reviewer_tv1.csv` và rà soát độc lập, **không trao đổi** với TV5 trong lúc chấm.
3. Chạy lệnh kiểm tra bất đồng & tính Cohen's Kappa:
   ```powershell
   python src/evaluation/evaluate_audit.py --tv5 results/audit/audit_reviewer_tv5.csv --tv1 results/audit/audit_reviewer_tv1.csv
   ```
   Script sẽ tự xuất danh sách các ảnh bất đồng ra `results/audit/audit_disagreements.csv`.
4. TV5 và TV1 họp thống nhất các ảnh bất đồng, điền kết quả cuối vào `results/audit/audit_consensus.csv`, rồi chạy lại:
   ```powershell
   python src/evaluation/evaluate_audit.py `
       --tv5 results/audit/audit_reviewer_tv5.csv `
       --tv1 results/audit/audit_reviewer_tv1.csv `
       --consensus results/audit/audit_consensus.csv
   ```

## 4. Quy ước điền cột trong file CSV
| Cột | Giá trị hợp lệ | Giải thích |
| :--- | :--- | :--- |
| `has_real_error` | `0` hoặc `1` | `1` nếu nhãn gốc BDD100K có ít nhất 1 lỗi thật; `0` nếu ảnh sạch |
| `primary_error_type` | `OK`, `MISSING`, `EXTRA`, `CLASS`, `LOOSE` | Nếu `has_real_error=0` điền `OK`; nếu có nhiều lỗi, chọn lỗi nghiêm trọng nhất (`MISSING > CLASS > EXTRA > LOOSE`) |
| `all_error_types` | Chuỗi ngăn cách bằng `;` | Ví dụ: `MISSING;CLASS` (để trống nếu `OK`) |
| `has_critical_error` | `0` hoặc `1` | `1` nếu có lỗi thật liên quan đến `person` hoặc `rider` |
| `error_count` | Số nguyên ≥ 0 | Tổng số box bị lỗi thật trong ảnh |
| `notes` | Văn bản tự do | Ghi chú ngắn (ví dụ: "thiếu 1 người đi bộ góc phải") |
"""
    (output_dir / "audit_guidelines.md").write_text(guidelines, encoding="utf-8")
    return master


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/audit")
    parser.add_argument("--n-head", type=int, default=100)
    parser.add_argument("--n-mid", type=int, default=75)
    parser.add_argument("--n-tail", type=int, default=75)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    master = build_audit_sample(args.data_dir, args.output_dir, args.n_head, args.n_mid, args.n_tail, args.seed)
    print(f"Audit sample generated: {master['total_audit_sample']} images from {master['total_test_population']} Test images")
    for t, info in master["tiers"].items():
        print(f"  {t:12s}: {info['sample_size']:3d} / {info['population']:4d} (weight={info['sampling_weight']})")


if __name__ == "__main__":
    main()
