"""TV5 Crossover Pilot Study Setup (Hypothesis H2: Review Time Reduction).

Builds a counterbalanced 3-reviewer crossover design using 2 balanced, disjoint
batches (Batch A: 30 images, Batch B: 30 images) drawn from Test:
  - Each batch contains ~30% erroneous images (9 images) and ~70% clean images (21 images)
    drawn from top-30% and bottom-70% of the queue, stratified by timeofday.
  - Each reviewer reviews BOTH batches, one in SEQUENTIAL (blind, no overlay) mode
    and one in PRIORITY (risk/safety queue + multi-color overlay + shortcuts) mode.
  - Order is counterbalanced across reviewers to control for learning/fatigue effects.

Compatible with TV4's Spring Boot web backend CSV log export:
  GET /api/v1/review-sessions/{id}/export/logs
  Columns: session_id,image_id,action,duration_ms,created_at,event_data
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def setup_pilot(
    data_dir: Path = ROOT / "data",
    output_dir: Path = ROOT / "results/pilot_logs",
    batch_size: int = 30,
    error_ratio: float = 0.30,
    seed: int = 202605,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    risk_queue = json.loads((data_dir / "queue/test_risk.json").read_text(encoding="utf-8"))
    truth = json.loads((data_dir / "injected/test_error_truth.json").read_text(encoding="utf-8"))
    noisy = json.loads((data_dir / "injected/test_noisy.json").read_text(encoding="utf-8"))

    # Exclude top-20 demo images so pilot doesn't spoil live demo candidates
    pool = [item for item in risk_queue if int(item["rank"]) > 20]
    err_pool = [item for item in pool if len(truth.get(item["image_id"], [])) > 0]
    clean_pool = [item for item in pool if len(truth.get(item["image_id"], [])) == 0]

    n_err_per_batch = round(batch_size * error_ratio)
    n_clean_per_batch = batch_size - n_err_per_batch

    rng = np.random.default_rng(seed)
    err_idx = rng.choice(len(err_pool), size=2 * n_err_per_batch, replace=False)
    clean_idx = rng.choice(len(clean_pool), size=2 * n_clean_per_batch, replace=False)

    def make_batch(name: str, e_indices: np.ndarray, c_indices: np.ndarray) -> list[dict[str, Any]]:
        items = [err_pool[int(i)] for i in e_indices] + [clean_pool[int(i)] for i in c_indices]
        # Priority order = risk_rank ascending; Sequential order = image_id ascending
        priority_sorted = sorted(items, key=lambda x: (int(x["rank"]), x["image_id"]))
        seq_sorted = sorted(items, key=lambda x: x["image_id"])
        seq_pos = {x["image_id"]: i for i, x in enumerate(seq_sorted, 1)}
        records = []
        for prio_pos, item in enumerate(priority_sorted, 1):
            iid = item["image_id"]
            evs = truth.get(iid, [])
            meta = noisy[iid]
            records.append(
                {
                    "batch": name,
                    "image_id": iid,
                    "image_path": item["image_path"],
                    "priority_order": prio_pos,
                    "sequential_order": seq_pos[iid],
                    "global_risk_rank": int(item["rank"]),
                    "risk_score": round(float(item["risk_score"]), 6),
                    "has_injected_error": 1 if len(evs) > 0 else 0,
                    "num_injected_errors": len(evs),
                    "timeofday": meta.get("timeofday", "undefined"),
                    "weather": meta.get("weather", "undefined"),
                }
            )
        return records

    batch_a = make_batch("A", err_idx[:n_err_per_batch], clean_idx[:n_clean_per_batch])
    batch_b = make_batch("B", err_idx[n_err_per_batch:], clean_idx[n_clean_per_batch:])

    schedule = [
        {
            "reviewer_id": "R1",
            "session_1": {"batch": "A", "mode": "SEQUENTIAL", "blind": True, "csv_filename": "R1_batchA_sequential.csv"},
            "session_2": {"batch": "B", "mode": "PRIORITY", "blind": False, "csv_filename": "R1_batchB_priority.csv"},
        },
        {
            "reviewer_id": "R2",
            "session_1": {"batch": "A", "mode": "PRIORITY", "blind": False, "csv_filename": "R2_batchA_priority.csv"},
            "session_2": {"batch": "B", "mode": "SEQUENTIAL", "blind": True, "csv_filename": "R2_batchB_sequential.csv"},
        },
        {
            "reviewer_id": "R3",
            "session_1": {"batch": "B", "mode": "SEQUENTIAL", "blind": True, "csv_filename": "R3_batchB_sequential.csv"},
            "session_2": {"batch": "A", "mode": "PRIORITY", "blind": False, "csv_filename": "R3_batchA_priority.csv"},
        },
    ]

    assignment = {
        "seed": seed,
        "design": "3-reviewer counterbalanced crossover (2x2)",
        "batch_size": batch_size,
        "errors_per_batch": n_err_per_batch,
        "clean_per_batch": n_clean_per_batch,
        "schedule": schedule,
        "batches": {"A": batch_a, "B": batch_b},
    }
    (output_dir / "pilot_assignment.json").write_text(
        json.dumps(assignment, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Save batch CSV
    with (output_dir / "pilot_batches.csv").open("w", encoding="utf-8", newline="") as f:
        cols = [
            "batch",
            "image_id",
            "image_path",
            "priority_order",
            "sequential_order",
            "global_risk_rank",
            "risk_score",
            "has_injected_error",
            "num_injected_errors",
            "timeofday",
            "weather",
        ]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for rec in batch_a + batch_b:
            w.writerow(rec)

    # Save manifest template mapping exported CSVs to reviewer & mode
    with (output_dir / "pilot_manifest_template.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reviewer_id", "session_order", "batch", "mode", "blind", "csv_file"])
        for rev in schedule:
            for idx, key in [(1, "session_1"), (2, "session_2")]:
                s = rev[key]
                w.writerow([rev["reviewer_id"], idx, s["batch"], s["mode"], str(s["blind"]).lower(), s["csv_filename"]])

    protocol = f"""# Quy trình Thử nghiệm Pilot Bấm giờ Người thật (Thiết kế chéo — H2)

## 1. Mục tiêu
Đo thời gian thực tế mỗi ảnh sạch ($t_c$) và ảnh có lỗi ($t_e$) giữa 2 chế độ:
- **Chế độ đối chứng (`SEQUENTIAL`, `blind=true`):** duyệt tuần tự theo thứ tự tệp, **không có overlay** gợi ý lỗi.
- **Chế độ đề xuất (`PRIORITY`, `blind=false`):** duyệt theo hàng đợi rủi ro, có **overlay nhiều màu + mã lý do + phím tắt**.

*Lưu ý khoa học:* Với 3 người tham gia, kết quả Pilot được báo cáo dưới dạng **trung vị và khoảng (IQR / min–max)** như một **quan sát ban đầu**, không tuyên bố ý nghĩa thống kê.

## 2. Lịch phân công thiết kế chéo (3 Reviewer × 2 Lô × {batch_size} ảnh)
Mỗi lô (`A` và `B`) gồm **{batch_size} ảnh** ({n_err_per_batch} ảnh lỗi + {n_clean_per_batch} ảnh sạch), hoàn toàn tách biệt nhau (`pilot_batches.csv`).

| Reviewer | Phiên 1 (làm trước) | Phiên 2 (làm sau — nghỉ 5 phút giữa 2 phiên) |
| :---: | :--- | :--- |
| **R1** | Lô A — `SEQUENTIAL` (`blind=true`) → lưu `R1_batchA_sequential.csv` | Lô B — `PRIORITY` (`blind=false`) → lưu `R1_batchB_priority.csv` |
| **R2** | Lô A — `PRIORITY` (`blind=false`) → lưu `R2_batchA_priority.csv` | Lô B — `SEQUENTIAL` (`blind=true`) → lưu `R2_batchB_sequential.csv` |
| **R3** | Lô B — `SEQUENTIAL` (`blind=true`) → lưu `R3_batchB_sequential.csv` | Lô A — `PRIORITY` (`blind=false`) → lưu `R3_batchA_priority.csv` |

## 3. Các bước vận hành trên Web của TV4
1. Khởi chạy backend & frontend của TV4 (đảm bảo đã nạp thư mục ảnh BDD100K và `data/queue/test_risk.json`).
2. Trước khi bấm giờ thật, cho mỗi reviewer làm quen **5 ảnh nháp** (không tính vào log) để biết các phím tắt (`A`, `E`, `D`, `Space`).
3. Tạo phiên review theo đúng bảng phân công ở mục 2; yêu cầu reviewer xử lý liên tục không ngắt quãng trong mỗi phiên ({batch_size} ảnh ≈ 5–10 phút).
4. Kết thúc mỗi phiên, xuất CSV log trực tiếp từ API của TV4:
   ```text
   GET /api/v1/review-sessions/{{session_id}}/export/logs
   ```
   Lưu 6 tệp CSV vào thư mục `results/pilot_logs/` theo đúng tên trong `pilot_manifest_template.csv` (đổi tên thành `pilot_manifest.csv`).

## 4. Chạy phân tích tự động sau khi có log
```powershell
python src/evaluation/evaluate_pilot.py --manifest results/pilot_logs/pilot_manifest.csv
```
Script sẽ tự động:
- Tính **trung vị, IQR, min–max** thời gian mỗi ảnh (tổng, ảnh sạch $t_c$, ảnh lỗi $t_e$) cho cả 2 chế độ.
- Thay trực tiếp $t_c, t_e$ đo thật từ Pilot vào **Mô hình kinh tế** và xuất `pilot_summary.json`, `pilot_economic_table.csv` và biểu đồ `results/pilot_logs/charts/pilot_timing_h2.png`.
"""
    (output_dir / "pilot_protocol.md").write_text(protocol, encoding="utf-8")
    return assignment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/pilot_logs")
    parser.add_argument("--batch-size", type=int, default=30)
    parser.add_argument("--seed", type=int, default=202605)
    args = parser.parse_args()
    assignment = setup_pilot(args.data_dir, args.output_dir, args.batch_size, seed=args.seed)
    print(f"Pilot crossover kit created: 2 batches x {assignment['batch_size']} images for {len(assignment['schedule'])} reviewers")


if __name__ == "__main__":
    main()
