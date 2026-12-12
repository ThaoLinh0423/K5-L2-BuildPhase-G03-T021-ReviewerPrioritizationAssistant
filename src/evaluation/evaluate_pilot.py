"""TV5 Pilot Timing Log Analyzer (Hypothesis H2 & Empirical Economic Update).

Reads exported CSV logs from TV4's web backend:
  GET /api/v1/review-sessions/{id}/export/logs
  Columns: session_id,image_id,action,duration_ms,created_at,event_data

Computes median, IQR, min-max range of review time per image (overall, clean t_c,
erroneous t_e) comparing SEQUENTIAL (blind) vs PRIORITY (overlay + shortcuts),
and plugs measured median (t_c, t_e) directly into the economic trade-off model.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evaluate_test import compute_economic_table

ROOT = Path(__file__).resolve().parents[2]
FINAL_ACTIONS = {"APPROVED", "CORRECTED", "FIXED", "CONFIRMED", "REVIEWED", "DONE", "SUBMIT"}


def _summary_stats(values_sec: list[float]) -> dict[str, float]:
    if not values_sec:
        return {"n": 0, "median_sec": 0.0, "p25_sec": 0.0, "p75_sec": 0.0, "iqr_sec": 0.0, "min_sec": 0.0, "max_sec": 0.0, "mean_sec": 0.0}
    arr = np.array(values_sec, dtype=float)
    p25 = float(np.percentile(arr, 25))
    p75 = float(np.percentile(arr, 75))
    return {
        "n": int(len(arr)),
        "median_sec": round(float(np.median(arr)), 2),
        "p25_sec": round(p25, 2),
        "p75_sec": round(p75, 2),
        "iqr_sec": round(p75 - p25, 2),
        "min_sec": round(float(np.min(arr)), 2),
        "max_sec": round(float(np.max(arr)), 2),
        "mean_sec": round(float(np.mean(arr)), 2),
    }


def parse_session_csv(csv_path: Path, error_lookup: dict[str, int]) -> list[dict[str, Any]]:
    """Parse TV4 exported log CSV and return final per-image timing records."""
    latest_by_image: dict[str, dict[str, Any]] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            iid = row.get("image_id", "").strip()
            action = row.get("action", "").strip().upper()
            if not iid or action in {"OPEN", "NAVIGATE", "LOAD", "UNDO", "UNDO_RESULT", "SKIPPED"}:
                continue
            dur_ms = float(row.get("duration_ms", 0) or 0)
            if dur_ms <= 0:
                continue
            has_err = error_lookup.get(iid)
            if has_err is None:
                # Fallback: inspect event_data JSON for confirmed_errors
                try:
                    ev = json.loads(row.get("event_data", "{}") or "{}")
                    has_err = 1 if len(ev.get("confirmed_errors", [])) > 0 else 0
                except Exception:
                    has_err = 0
            latest_by_image[iid] = {
                "image_id": iid,
                "action": action,
                "duration_sec": dur_ms / 1000.0,
                "has_error": int(has_err),
            }
    return list(latest_by_image.values())


def evaluate_pilot(
    manifest_csv: Path,
    assignment_json: Path = ROOT / "results/pilot_logs/pilot_assignment.json",
    test_eval_json: Path = ROOT / "results/evaluation/test_evaluation_summary.json",
    output_dir: Path = ROOT / "results/pilot_logs",
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    error_lookup: dict[str, int] = {}
    if assignment_json.exists():
        assign = json.loads(assignment_json.read_text(encoding="utf-8"))
        for b_rows in assign.get("batches", {}).values():
            for r in b_rows:
                error_lookup[r["image_id"]] = int(r["has_injected_error"])

    by_mode_all: dict[str, list[float]] = defaultdict(list)
    by_mode_clean: dict[str, list[float]] = defaultdict(list)
    by_mode_error: dict[str, list[float]] = defaultdict(list)
    per_reviewer: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    sessions_parsed = []

    with manifest_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            csv_file = Path(row["csv_file"].strip())
            if not csv_file.is_absolute():
                csv_file = manifest_csv.parent / csv_file
            if not csv_file.exists():
                raise FileNotFoundError(f"Missing pilot log CSV: {csv_file}")
            mode = row["mode"].strip().upper()
            rev = row["reviewer_id"].strip()
            recs = parse_session_csv(csv_file, error_lookup)
            for r in recs:
                sec = r["duration_sec"]
                by_mode_all[mode].append(sec)
                per_reviewer[rev][mode].append(sec)
                if r["has_error"] == 1:
                    by_mode_error[mode].append(sec)
                else:
                    by_mode_clean[mode].append(sec)
            sessions_parsed.append(
                {
                    "reviewer_id": rev,
                    "batch": row["batch"].strip(),
                    "mode": mode,
                    "n_images": len(recs),
                    "median_sec": _summary_stats([r["duration_sec"] for r in recs])["median_sec"],
                }
            )

    seq_all = _summary_stats(by_mode_all["SEQUENTIAL"])
    pri_all = _summary_stats(by_mode_all["PRIORITY"])
    seq_clean = _summary_stats(by_mode_clean["SEQUENTIAL"])
    seq_err = _summary_stats(by_mode_error["SEQUENTIAL"])
    pri_clean = _summary_stats(by_mode_clean["PRIORITY"])
    pri_err = _summary_stats(by_mode_error["PRIORITY"])

    speedup_pct = (
        ((seq_all["median_sec"] - pri_all["median_sec"]) / seq_all["median_sec"]) * 100.0
        if seq_all["median_sec"] > 0
        else 0.0
    )

    # Plug empirical Pilot medians into the Economic Model
    empirical_econ = []
    if test_eval_json.exists() and pri_clean["median_sec"] > 0 and pri_err["median_sec"] > 0:
        te = json.loads(test_eval_json.read_text(encoding="utf-8"))
        m_risk = te["methods"]["LightGBM V7.4 (Risk)"]["event_level"]
        recalls = {
            0.10: m_risk["recall_at_10"],
            0.20: m_risk["recall_at_20"],
            0.30: m_risk["recall_at_30"],
            0.50: m_risk["recall_at_50"],
            1.00: 1.0,
        }
        # Full review uses SEQUENTIAL (t_c, t_e); Priority review uses PRIORITY (t_c, t_e)
        t_c_seq = seq_clean["median_sec"] or pri_clean["median_sec"]
        t_e_seq = seq_err["median_sec"] or pri_err["median_sec"]
        t_c_pri = pri_clean["median_sec"]
        t_e_pri = pri_err["median_sec"]
        for p_label, p_val in [("prod_p15", 0.15), ("test_p30", te["dataset"]["injected_image_error_rate"])]:
            t_full = 1000 * ((1.0 - p_val) * t_c_seq + p_val * t_e_seq)
            for k, rec in recalls.items():
                pi_k = min(1.0, (rec * p_val) / k)
                t_prior = k * 1000 * ((1.0 - pi_k) * t_c_pri + pi_k * t_e_pri)
                empirical_econ.append(
                    {
                        "scenario": p_label,
                        "budget_k": k,
                        "recall_at_k": round(rec, 4),
                        "t_full_seq_sec_per_1000": round(t_full, 1),
                        "t_prior_pilot_sec_per_1000": round(t_prior, 1),
                        "empirical_time_saved_pct": round((1.0 - t_prior / t_full) * 100.0, 2) if t_full > 0 else 0.0,
                        "remaining_errors_pct": round((1.0 - rec) * 100.0, 2),
                    }
                )
        with (output_dir / "pilot_economic_table.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(empirical_econ[0].keys()))
            w.writeheader()
            for row in empirical_econ:
                w.writerow(row)

    # Chart: Pilot timing comparison (H2)
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.0, 4.8), dpi=300)
    bp = ax.boxplot(
        [by_mode_all["SEQUENTIAL"], by_mode_all["PRIORITY"]],
        tick_labels=["Tuần tự (Blind)\n(Không overlay)", "Hàng đợi ưu tiên\n(Overlay + Phím tắt)"],
        patch_artist=True,
        widths=0.42,
    )
    bp["boxes"][0].set_facecolor("#e5e7eb")
    bp["boxes"][1].set_facecolor("#bbf7d0")
    ax.set_ylabel("Thời gian duyệt mỗi ảnh (giây)")
    ax.set_title("Kết quả Pilot (Quan sát ban đầu — H2): Thời gian trung vị mỗi ảnh", fontweight="bold")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(charts_dir / "pilot_timing_h2.png", bbox_inches="tight")
    plt.close(fig)

    summary = {
        "note": "Quan sát ban đầu từ thử nghiệm Pilot thiết kế chéo (mẫu nhỏ, báo cáo trung vị và khoảng, không khẳng định ý nghĩa thống kê).",
        "n_reviewers": len(per_reviewer),
        "sessions": sessions_parsed,
        "overall_by_mode": {"SEQUENTIAL": seq_all, "PRIORITY": pri_all},
        "clean_images_by_mode": {"SEQUENTIAL": seq_clean, "PRIORITY": pri_clean},
        "error_images_by_mode": {"SEQUENTIAL": seq_err, "PRIORITY": pri_err},
        "median_time_reduction_pct": round(speedup_pct, 2),
        "per_reviewer": {
            rev: {m: _summary_stats(vals) for m, vals in m_dict.items()}
            for rev, m_dict in per_reviewer.items()
        },
        "empirical_economic_model": empirical_econ,
    }
    (output_dir / "pilot_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="Manifest CSV listing pilot log files")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/pilot_logs")
    args = parser.parse_args()
    summary = evaluate_pilot(args.manifest, output_dir=args.output_dir)
    print(f"Pilot summary ({summary['n_reviewers']} reviewers): Sequential median={summary['overall_by_mode']['SEQUENTIAL']['median_sec']}s vs Priority median={summary['overall_by_mode']['PRIORITY']['median_sec']}s ({summary['median_time_reduction_pct']:+.1f}%)")


if __name__ == "__main__":
    main()
