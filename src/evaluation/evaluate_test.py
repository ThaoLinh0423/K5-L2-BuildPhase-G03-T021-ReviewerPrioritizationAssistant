"""TV5 Independent Evaluation on Test Set (Injected Errors - Set B).

Computes all quantitative metrics required by the project specification:
- H1: 4-curve Recall@k (k=10%, 20%, 30%, full curve) and Lift Chart
  comparing LightGBM V7.4 (Risk mode) against 3 baselines:
    1. Random (analytical diagonal + Monte Carlo seed=42)
    2. Scene Complexity (box density + nighttime + adverse weather metadata)
    3. Single-Model Confidence (YOLOv8s Fold-0 uncertainty: sum(1 - conf))
- H3: Safety Mode vs Risk Mode comparison:
  - Severity-weighted Recall@k (both TV3 impact weight and 4-tier doc weights)
  - Median / IQR / Mean rank of critical errors (person, rider, near objects)
- H2 (proxy on injected): Per-error-type Recall@20% and Explanation Precision
- Economic Trade-off Model (Time Saved % vs Remaining Errors %) at k=10%, 20%, 30%, 50%, 100%
- High-DPI charts saved to results/evaluation/charts/
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

CRITICAL_CLASSES = {"person", "pedestrian", "rider"}
DOC_CLASS_WEIGHTS = {
    "person": 3.0,
    "pedestrian": 3.0,
    "rider": 3.0,
    "bicycle": 2.0,
    "motorcycle": 2.0,
    "car": 1.5,
    "bus": 1.5,
    "truck": 1.5,
}
K_POINTS = [0.10, 0.20, 0.30, 0.50]


def box_iou(a: list[float], b: list[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    denom = area_a + area_b - inter
    return inter / denom if denom > 0.0 else 0.0


def proximity_near(box: list[float]) -> float:
    x1, y1, x2, y2 = box
    area = max(0.0, (x2 - x1) * (y2 - y1))
    return (math.sqrt(area) + y2) / 2.0


def impact_weight_tv3(category: str, box: list[float]) -> float:
    """Exact impact weight formula from src/ranking/score_queue.py."""
    w_cls = 3.0 if category in CRITICAL_CLASSES else 1.0
    return w_cls * (0.5 + 0.5 * proximity_near(box))


def impact_weight_doc(category: str, box: list[float]) -> float:
    """4-tier impact weight from docs/ban-phac-thao-de-tai-ket-hop-v2.md Section 4.2."""
    w_cls = DOC_CLASS_WEIGHTS.get(category, 1.0)
    return w_cls * (0.5 + 0.5 * proximity_near(box))


def event_reference_box(event: dict[str, Any]) -> tuple[str, list[float]]:
    """Return canonical (category_name, bbox) for an injected error event."""
    et = event["error_type"]
    if et == "MISSING":
        ref = event["before"]
    elif et == "EXTRA":
        ref = event["after"]
    elif et == "CLASS":
        ref = event["before"]
    else:  # LOOSE
        ref = event["before"]
    return ref["category_name"], ref["bbox"]


def verify_zero_session_leakage(splits_csv: Path) -> dict[str, Any]:
    """Verify no session_id is shared between clean_train, meta_train, val, test."""
    if not splits_csv.exists():
        return {"checked": False, "reason": "splits_video_mapping.csv not found"}
    sessions_by_split: dict[str, set[str]] = defaultdict(set)
    with splits_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            sessions_by_split[row["split"]].add(row["session_id"])
    splits = sorted(sessions_by_split.keys())
    overlaps = {}
    for i, a in enumerate(splits):
        for b in splits[i + 1 :]:
            common = sessions_by_split[a] & sessions_by_split[b]
            if common:
                overlaps[f"{a}__{b}"] = len(common)
    return {
        "checked": True,
        "zero_leakage": len(overlaps) == 0,
        "splits_session_counts": {k: len(v) for k, v in sessions_by_split.items()},
        "overlaps": overlaps,
    }


def compute_curve(
    ordered_ids: list[str],
    image_weights: dict[str, float],
    grid_points: int = 100,
) -> tuple[list[float], list[float]]:
    """Compute cumulative recall curve over fractions k in [0, 1]."""
    n = len(ordered_ids)
    total = sum(image_weights.get(iid, 0.0) for iid in ordered_ids)
    if total <= 0.0 or n == 0:
        ks = [i / grid_points for i in range(grid_points + 1)]
        return ks, [0.0] * len(ks)
    cum = np.cumsum([image_weights.get(iid, 0.0) for iid in ordered_ids])
    ks = [0.0]
    recalls = [0.0]
    for step in range(1, grid_points + 1):
        frac = step / grid_points
        idx = min(n, math.ceil(n * frac))
        ks.append(frac)
        recalls.append(float(cum[idx - 1] / total))
    return ks, recalls


def recall_at_k(ordered_ids: list[str], image_weights: dict[str, float], k: float) -> float:
    n = len(ordered_ids)
    total = sum(image_weights.get(iid, 0.0) for iid in ordered_ids)
    if total <= 0.0 or n == 0:
        return 0.0
    cutoff = min(n, math.ceil(n * k))
    captured = sum(image_weights.get(iid, 0.0) for iid in ordered_ids[:cutoff])
    return float(captured / total)


def random_monte_carlo_recall(
    image_ids: list[str],
    image_weights: dict[str, float],
    k_values: list[float],
    trials: int = 200,
    seed: int = 42,
) -> dict[float, dict[str, float]]:
    rng = np.random.default_rng(seed)
    weights = np.array([image_weights.get(iid, 0.0) for iid in image_ids], dtype=float)
    total = float(weights.sum())
    n = len(image_ids)
    results = {k: [] for k in k_values}
    for _ in range(trials):
        perm = rng.permutation(n)
        cum = np.cumsum(weights[perm])
        for k in k_values:
            cutoff = min(n, math.ceil(n * k))
            results[k].append(float(cum[cutoff - 1] / total) if total > 0 else 0.0)
    return {
        k: {
            "mean": float(np.mean(vals)),
            "std": float(np.std(vals)),
            "analytical": k,
        }
        for k, vals in results.items()
    }


def compute_economic_table(
    recall_by_k: dict[float, float],
    error_rate_p: float,
    t_clean: float = 10.0,
    t_error: float = 30.0,
    n_images: int = 1000,
) -> list[dict[str, Any]]:
    """Analytical economic model from docs/ban-phac-thao-de-tai-ket-hop-v2.md Section 5.3.

    T_full  = N * [(1 - p) * t_c + p * t_e]
    pi_k    = min(1.0, (Recall@k * p) / k)
    T_prior = k * N * [(1 - pi_k) * t_c + pi_k * t_e]
    """
    t_full = n_images * ((1.0 - error_rate_p) * t_clean + error_rate_p * t_error)
    rows = []
    for k in sorted(recall_by_k.keys()):
        rec = recall_by_k[k]
        pi_k = min(1.0, (rec * error_rate_p) / k) if k > 0 else 0.0
        t_prior = k * n_images * ((1.0 - pi_k) * t_clean + pi_k * t_error)
        time_saved = 1.0 - (t_prior / t_full) if t_full > 0 else 0.0
        remaining_errors = 1.0 - rec
        rows.append(
            {
                "budget_k": k,
                "recall_at_k": rec,
                "lift_at_k": rec / k if k > 0 else 0.0,
                "error_density_pi_k": pi_k,
                "t_full_sec_per_1000": t_full,
                "t_prior_sec_per_1000": t_prior,
                "time_saved_pct": time_saved * 100.0,
                "remaining_errors_pct": remaining_errors * 100.0,
                "error_rate_p": error_rate_p,
                "t_clean_sec": t_clean,
                "t_error_sec": t_error,
            }
        )
    return rows


def evaluate_explanation_precision(
    risk_queue: list[dict[str, Any]],
    truth: dict[str, list[dict[str, Any]]],
    top_fraction: float = 0.20,
    prob_threshold: float = 0.50,
    iou_threshold: float = 0.30,
) -> dict[str, Any]:
    """Evaluate Explanation Precision on injected Test errors.

    For flagged non-OK boxes (p >= prob_threshold) inside top-k% images that correspond
    to an actual injected error event (IoU >= iou_threshold with event before/after bbox),
    measure how often the rule-based status matches the ground-truth error_type.
    """
    cutoff = math.ceil(len(risk_queue) * top_fraction)
    matched_total = 0
    matched_exact = 0
    flagged_total = 0
    by_pred_status: dict[str, Counter[str]] = defaultdict(Counter)
    by_true_type: dict[str, Counter[str]] = defaultdict(Counter)

    for item in risk_queue[:cutoff]:
        events = truth.get(item["image_id"], [])
        for box in item["boxes"]:
            status = box["status"]
            if status == "OK" or box["error_probability"] < prob_threshold:
                continue
            flagged_total += 1
            best_iou = 0.0
            best_event = None
            for ev in events:
                cand_boxes = []
                if ev.get("before") and ev["before"].get("bbox"):
                    cand_boxes.append(ev["before"]["bbox"])
                if ev.get("after") and ev["after"].get("bbox"):
                    cand_boxes.append(ev["after"]["bbox"])
                ev_iou = max((box_iou(box["coordinates"], cb) for cb in cand_boxes), default=0.0)
                if ev_iou > best_iou:
                    best_iou = ev_iou
                    best_event = ev
            if best_event is not None and best_iou >= iou_threshold:
                matched_total += 1
                true_type = best_event["error_type"]
                by_pred_status[status][true_type] += 1
                by_true_type[true_type][status] += 1
                if status == true_type:
                    matched_exact += 1

    per_status_precision = {}
    for st in ["MISSING", "EXTRA", "CLASS", "LOOSE"]:
        c = by_pred_status[st]
        tot = sum(c.values())
        per_status_precision[st] = {
            "exact_matches": c.get(st, 0),
            "matched_true_errors": tot,
            "explanation_precision": (c.get(st, 0) / tot) if tot > 0 else None,
        }

    return {
        "top_fraction": top_fraction,
        "prob_threshold": prob_threshold,
        "iou_threshold": iou_threshold,
        "flagged_non_ok_boxes": flagged_total,
        "matched_injected_error_boxes": matched_total,
        "exact_reason_matches": matched_exact,
        "explanation_precision_on_matched": (matched_exact / matched_total) if matched_total > 0 else 0.0,
        "box_error_precision_at_threshold": (matched_total / flagged_total) if flagged_total > 0 else 0.0,
        "by_predicted_status": per_status_precision,
    }


def evaluate_h3_safety(
    risk_queue: list[dict[str, Any]],
    safety_queue: list[dict[str, Any]],
    truth: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Compare Risk Mode vs Safety Mode for Hypothesis H3."""
    risk_order = [item["image_id"] for item in risk_queue]
    safety_order = [item["image_id"] for item in safety_queue]
    risk_rank = {iid: idx for idx, iid in enumerate(risk_order, 1)}
    safety_rank = {iid: idx for idx, iid in enumerate(safety_order, 1)}

    img_sev_tv3: dict[str, float] = {}
    img_sev_doc: dict[str, float] = {}
    img_crit_count: dict[str, float] = {}
    img_near_crit_count: dict[str, float] = {}

    crit_event_risk_ranks = []
    crit_event_safety_ranks = []
    near_crit_risk_ranks = []
    near_crit_safety_ranks = []

    for iid in risk_order:
        evs = truth.get(iid, [])
        sev3 = 0.0
        sevd = 0.0
        ccnt = 0.0
        nccnt = 0.0
        for ev in evs:
            cat, bbox = event_reference_box(ev)
            sev3 += impact_weight_tv3(cat, bbox)
            sevd += impact_weight_doc(cat, bbox)
            if cat in CRITICAL_CLASSES:
                ccnt += 1.0
                crit_event_risk_ranks.append(risk_rank[iid])
                crit_event_safety_ranks.append(safety_rank[iid])
                if proximity_near(bbox) >= 0.45:
                    nccnt += 1.0
                    near_crit_risk_ranks.append(risk_rank[iid])
                    near_crit_safety_ranks.append(safety_rank[iid])
        img_sev_tv3[iid] = sev3
        img_sev_doc[iid] = sevd
        img_crit_count[iid] = ccnt
        img_near_crit_count[iid] = nccnt

    def rank_stats(ranks: list[int]) -> dict[str, float]:
        if not ranks:
            return {"count": 0, "median": 0.0, "p25": 0.0, "p75": 0.0, "mean": 0.0}
        arr = np.array(ranks, dtype=float)
        return {
            "count": int(len(arr)),
            "median": float(np.median(arr)),
            "p25": float(np.percentile(arr, 25)),
            "p75": float(np.percentile(arr, 75)),
            "mean": float(np.mean(arr)),
        }

    def mode_metrics(order: list[str]) -> dict[str, Any]:
        return {
            "severity_weighted_recall_tv3": {
                f"k_{int(k*100)}": recall_at_k(order, img_sev_tv3, k) for k in K_POINTS
            },
            "severity_weighted_recall_doc": {
                f"k_{int(k*100)}": recall_at_k(order, img_sev_doc, k) for k in K_POINTS
            },
            "critical_class_recall": {
                f"k_{int(k*100)}": recall_at_k(order, img_crit_count, k) for k in K_POINTS
            },
            "near_critical_recall": {
                f"k_{int(k*100)}": recall_at_k(order, img_near_crit_count, k) for k in K_POINTS
            },
        }

    r_stats = rank_stats(crit_event_risk_ranks)
    s_stats = rank_stats(crit_event_safety_ranks)
    nr_stats = rank_stats(near_crit_risk_ranks)
    ns_stats = rank_stats(near_crit_safety_ranks)

    return {
        "risk_mode": mode_metrics(risk_order),
        "safety_mode": mode_metrics(safety_order),
        "critical_error_rank": {
            "risk_mode": r_stats,
            "safety_mode": s_stats,
            "median_rank_improvement": r_stats["median"] - s_stats["median"],
            "mean_rank_improvement": r_stats["mean"] - s_stats["mean"],
        },
        "near_critical_error_rank": {
            "risk_mode": nr_stats,
            "safety_mode": ns_stats,
            "median_rank_improvement": nr_stats["median"] - ns_stats["median"],
            "mean_rank_improvement": nr_stats["mean"] - ns_stats["mean"],
        },
        "curves": {
            "risk_sev_tv3": compute_curve(risk_order, img_sev_tv3),
            "safety_sev_tv3": compute_curve(safety_order, img_sev_tv3),
            "risk_crit": compute_curve(risk_order, img_crit_count),
            "safety_crit": compute_curve(safety_order, img_crit_count),
        },
        "raw_ranks": {
            "crit_risk": crit_event_risk_ranks,
            "crit_safety": crit_event_safety_ranks,
        },
    }


def make_charts(
    out_dir: Path,
    event_curves: dict[str, tuple[list[float], list[float]]],
    image_curves: dict[str, tuple[list[float], list[float]]],
    h3: dict[str, Any],
    error_type_recalls: dict[str, dict[str, float]],
    econ_test_p: list[dict[str, Any]],
    econ_prod_p: list[dict[str, Any]],
) -> list[str]:
    """Generate 5 high-DPI charts for TV5 report and slides."""
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.labelsize": 10.5,
            "legend.fontsize": 9.5,
            "figure.facecolor": "white",
            "axes.grid": True,
            "grid.alpha": 0.28,
        }
    )
    colors = {
        "LightGBM V7.4 (Risk)": "#1d4ed8",
        "LightGBM V7.4 (Safety)": "#0f766e",
        "Baseline 3: Single-Model Conf (Fold 0)": "#d97706",
        "Baseline 2: Scene Complexity": "#7c3aed",
        "Baseline 1: Random": "#6b7280",
    }
    styles = {
        "LightGBM V7.4 (Risk)": ("-", 2.6),
        "LightGBM V7.4 (Safety)": ("-.", 2.0),
        "Baseline 3: Single-Model Conf (Fold 0)": ("--", 1.9),
        "Baseline 2: Scene Complexity": (":", 1.9),
        "Baseline 1: Random": ("--", 1.5),
    }

    created = []

    # 1. Recall@k 4+ curves (Event-level & Image-level side by side)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=300)
    for ax, curves, title in [
        (axes[0], event_curves, "Recall@k mức sự kiện lỗi (4.035 lỗi tiêm - Bộ B)"),
        (axes[1], image_curves, "Recall@k mức ảnh lỗi (1.996 / 6.655 ảnh Test)"),
    ]:
        ax.axhspan(60.0, 75.0, color="#dbeafe", alpha=0.35, label="Vùng KPI mục tiêu (60%-75% @ k=20%)")
        for name, (ks, recs) in curves.items():
            ls, lw = styles[name]
            ax.plot([x * 100 for x in ks], [y * 100 for y in recs], linestyle=ls, linewidth=lw, color=colors[name], label=name)
        for kp in [10, 20, 30]:
            ax.axvline(kp, color="#9ca3af", linestyle=":", linewidth=1.0)
        # Annotate full model @ 20%
        ks_full, recs_full = curves["LightGBM V7.4 (Risk)"]
        r20 = recs_full[20] * 100
        ax.scatter([20], [r20], color=colors["LightGBM V7.4 (Risk)"], zorder=5, s=45)
        ax.annotate(f"{r20:.1f}%", xy=(20, r20), xytext=(24, r20 - 5), fontsize=9.5, fontweight="bold", color=colors["LightGBM V7.4 (Risk)"])
        ax.set_title(title, fontweight="bold")
        ax.set_xlabel("Tỷ lệ ảnh duyệt k (%)")
        ax.set_ylabel("Recall@k (%)")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 102)
        ax.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.92)
    fig.suptitle("So sánh 4 đường đối chứng Recall@k trên tập Test độc lập (H1)", fontsize=13.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    p1 = out_dir / "recall_at_k_4curves.png"
    fig.savefig(p1, bbox_inches="tight")
    plt.close(fig)
    created.append(str(p1.relative_to(ROOT)))

    # 2. Cumulative Lift Chart
    fig, ax = plt.subplots(figsize=(8.6, 5.2), dpi=300)
    for name, (ks, recs) in event_curves.items():
        ls, lw = styles[name]
        xs = [k * 100 for k in ks if k >= 0.05]
        lifts = [r / k for k, r in zip(ks, recs) if k >= 0.05]
        ax.plot(xs, lifts, linestyle=ls, linewidth=lw, color=colors[name], label=name)
    ax.axhline(2.0, color="#dc2626", linestyle=":", linewidth=1.3, label="Ngưỡng tối thiểu Audit (Lift = 2.0x)")
    ax.axvline(20, color="#9ca3af", linestyle=":", linewidth=1.1)
    r20_ev = event_curves["LightGBM V7.4 (Risk)"][1][20]
    lift20 = r20_ev / 0.20
    ax.scatter([20], [lift20], color=colors["LightGBM V7.4 (Risk)"], zorder=5, s=50)
    ax.annotate(f"Lift@20% = {lift20:.2f}x", xy=(20, lift20), xytext=(25, lift20 + 0.18), fontsize=10, fontweight="bold", color=colors["LightGBM V7.4 (Risk)"])
    ax.set_title("Biểu đồ Lift lũy tích so với chọn ngẫu nhiên — Tập Test (Bộ B)", fontweight="bold")
    ax.set_xlabel("Tỷ lệ ảnh duyệt k (%)")
    ax.set_ylabel("Lift = Recall@k / k (lần)")
    ax.set_xlim(5, 100)
    ax.set_ylim(0.5, max(5.2, lift20 + 1.5))
    ax.legend(loc="upper right", frameon=True, facecolor="white")
    fig.tight_layout()
    p2 = out_dir / "lift_chart.png"
    fig.savefig(p2, bbox_inches="tight")
    plt.close(fig)
    created.append(str(p2.relative_to(ROOT)))

    # 3. H3 Safety vs Risk Mode
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.0), dpi=300)
    # Left: Critical class (person + rider) Recall@k
    ks_r, rec_r = h3["curves"]["risk_crit"]
    ks_s, rec_s = h3["curves"]["safety_crit"]
    axes[0].plot([x * 100 for x in ks_r], [y * 100 for y in rec_r], color="#1d4ed8", linewidth=2.3, label="Chế độ chuẩn (Risk)")
    axes[0].plot([x * 100 for x in ks_s], [y * 100 for y in rec_s], color="#dc2626", linewidth=2.5, label="Chế độ an toàn (Safety)")
    axes[0].plot([0, 100], [0, 100], "--", color="#6b7280", linewidth=1.3, label="Ngẫu nhiên")
    axes[0].axvline(20, color="#9ca3af", linestyle=":", linewidth=1.0)
    axes[0].scatter([20, 20], [rec_r[20] * 100, rec_s[20] * 100], color=["#1d4ed8", "#dc2626"], zorder=5, s=45)
    axes[0].annotate(f"Safety @20%: {rec_s[20]*100:.1f}%", xy=(20, rec_s[20] * 100), xytext=(23, 86), color="#dc2626", fontweight="bold", arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.0))
    axes[0].annotate(f"Risk @20%: {rec_r[20]*100:.1f}%", xy=(20, rec_r[20] * 100), xytext=(24, 46), color="#1d4ed8", fontweight="bold", arrowprops=dict(arrowstyle="->", color="#1d4ed8", lw=1.0))
    axes[0].set_title("Recall@k lỗi nguy hiểm (person + rider)", fontweight="bold")
    axes[0].set_xlabel("Tỷ lệ ảnh duyệt k (%)")
    axes[0].set_ylabel("Recall lỗi person/rider (%)")
    axes[0].set_xlim(0, 100)
    axes[0].set_ylim(0, 102)
    axes[0].legend(loc="lower right")

    # Right: Boxplot of Critical Error Ranks (lower is better!)
    r_ranks = h3["raw_ranks"]["crit_risk"]
    s_ranks = h3["raw_ranks"]["crit_safety"]
    bp = axes[1].boxplot([r_ranks, s_ranks], tick_labels=["Chế độ chuẩn\n(Risk)", "Chế độ an toàn\n(Safety)"], patch_artist=True, widths=0.45)
    bp["boxes"][0].set_facecolor("#bfdbfe")
    bp["boxes"][1].set_facecolor("#fecaca")
    med_r = h3["critical_error_rank"]["risk_mode"]["median"]
    med_s = h3["critical_error_rank"]["safety_mode"]["median"]
    axes[1].annotate(f"Trung vị: hạng {med_r:.0f}", xy=(1.22, med_r), xytext=(1.28, med_r + 220), fontweight="bold", color="#1d4ed8")
    axes[1].annotate(f"Trung vị: hạng {med_s:.0f}", xy=(1.77, med_s), xytext=(1.26, med_s + 80), fontweight="bold", color="#dc2626", arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.0))
    axes[1].set_title("Phân bố thứ hạng lỗi person/rider (càng thấp càng tốt)", fontweight="bold")
    axes[1].set_ylabel("Thứ hạng trong hàng đợi (1 .. 6.655)")
    axes[1].invert_yaxis()
    fig.suptitle("Kiểm chứng Giả thuyết H3: Hiệu quả của Trọng số an toàn (Impact Weight)", fontsize=13.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    p3 = out_dir / "safety_vs_risk_h3.png"
    fig.savefig(p3, bbox_inches="tight")
    plt.close(fig)
    created.append(str(p3.relative_to(ROOT)))

    # 4. Per-Error-Type Recall@20%
    fig, ax = plt.subplots(figsize=(8.6, 4.8), dpi=300)
    etypes = ["MISSING", "CLASS", "LOOSE", "EXTRA"]
    x = np.arange(len(etypes))
    w = 0.25
    r_risk = [error_type_recalls[t]["risk_r20"] * 100 for t in etypes]
    r_safe = [error_type_recalls[t]["safety_r20"] * 100 for t in etypes]
    r_b3 = [error_type_recalls[t]["baseline3_r20"] * 100 for t in etypes]
    b1 = ax.bar(x - w, r_risk, width=w, color="#1d4ed8", label="LightGBM V7.4 (Risk)")
    b2 = ax.bar(x, r_safe, width=w, color="#0f766e", label="LightGBM V7.4 (Safety)")
    b3 = ax.bar(x + w, r_b3, width=w, color="#d97706", label="Baseline 3 (Single-Model Conf)")
    ax.axhline(20.0, color="#6b7280", linestyle="--", linewidth=1.2, label="Ngẫu nhiên (20%)")
    for bars in [b1, b2, b3]:
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{t}\n(n={error_type_recalls[t]['count']})" for t in etypes])
    ax.set_ylabel("Recall@20% (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Recall@20% theo từng loại lỗi trên tập Test (Bộ B)", fontweight="bold")
    ax.legend(loc="upper right")
    fig.tight_layout()
    p4 = out_dir / "error_type_recall.png"
    fig.savefig(p4, bbox_inches="tight")
    plt.close(fig)
    created.append(str(p4.relative_to(ROOT)))

    # 5. Economic Trade-off: Time Saved vs Remaining Errors
    fig, ax = plt.subplots(figsize=(8.8, 5.2), dpi=300)
    ks_plot = [r["budget_k"] * 100 for r in econ_prod_p]
    saved_prod = [r["time_saved_pct"] for r in econ_prod_p]
    rem_prod = [r["remaining_errors_pct"] for r in econ_prod_p]
    saved_test = [r["time_saved_pct"] for r in econ_test_p]
    ax.plot(ks_plot, saved_prod, "o-", color="#15803d", linewidth=2.4, label="Thời gian tiết kiệm (p=15% thực tế)")
    ax.plot(ks_plot, saved_test, "s--", color="#0f766e", linewidth=2.0, label="Thời gian tiết kiệm (p=30% Test Bộ B)")
    ax.plot(ks_plot, rem_prod, "^-", color="#dc2626", linewidth=2.4, label="Tỷ lệ lỗi còn sót (1 - Recall@k)")
    ax.axvline(20, color="#6b7280", linestyle=":", linewidth=1.2)
    for row in econ_prod_p:
        if abs(row["budget_k"] - 0.20) < 1e-6:
            ax.annotate(f"Tiết kiệm {row['time_saved_pct']:.1f}%", xy=(20, row["time_saved_pct"]), xytext=(24, row["time_saved_pct"] + 5), fontweight="bold", color="#15803d")
            ax.annotate(f"Còn sót {row['remaining_errors_pct']:.1f}%", xy=(20, row["remaining_errors_pct"]), xytext=(23, row["remaining_errors_pct"] + 2), fontweight="bold", color="#dc2626")
    ax.set_title("Đánh đổi kinh tế: Thời gian tiết kiệm vs. Lỗi còn sót (t_c=10s, t_e=30s)", fontweight="bold")
    ax.set_xlabel("Ngân sách duyệt ảnh k (%)")
    ax.set_ylabel("Tỷ lệ (%)")
    ax.set_xlim(5, 100)
    ax.set_ylim(0, 100)
    ax.legend(loc="center right", frameon=True, facecolor="white")
    fig.tight_layout()
    p5 = out_dir / "economic_tradeoff.png"
    fig.savefig(p5, bbox_inches="tight")
    plt.close(fig)
    created.append(str(p5.relative_to(ROOT)))

    return created


def run_evaluation(
    data_dir: Path = ROOT / "data",
    output_dir: Path = ROOT / "results/evaluation",
    t_clean: float = 10.0,
    t_error: float = 30.0,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)

    risk_queue = json.loads((data_dir / "queue/test_risk.json").read_text(encoding="utf-8"))
    safety_queue = json.loads((data_dir / "queue/test_safety.json").read_text(encoding="utf-8"))
    truth = json.loads((data_dir / "injected/test_error_truth.json").read_text(encoding="utf-8"))
    noisy = json.loads((data_dir / "injected/test_noisy.json").read_text(encoding="utf-8"))
    fold0 = json.loads((data_dir / "predictions/predictions_test_single_model_fold0.json").read_text(encoding="utf-8"))

    risk_ids = [r["image_id"] for r in risk_queue]
    safety_ids = [r["image_id"] for r in safety_queue]
    if set(risk_ids) != set(safety_ids) or set(risk_ids) != set(truth.keys()):
        raise ValueError("Mismatch in image_ids between test_risk, test_safety, and test_error_truth")

    # Build event-level and image-level ground-truth weights
    img_event_count = {iid: float(len(truth[iid])) for iid in risk_ids}
    img_has_error = {iid: (1.0 if len(truth[iid]) > 0 else 0.0) for iid in risk_ids}
    total_images = len(risk_ids)
    total_events = int(sum(img_event_count.values()))
    total_err_images = int(sum(img_has_error.values()))

    # Baseline 2: Scene Complexity (metadata only: box count + night/dawn + adverse weather)
    def complexity_score(iid: str) -> float:
        m = noisy[iid]
        tod = {"night": 1.0, "dawn/dusk": 0.5}.get(m.get("timeofday"), 0.0)
        weather = 0.5 if m.get("weather") in {"rainy", "snowy", "foggy"} else 0.0
        return len(m.get("boxes", [])) + 5.0 * tod + 3.0 * weather

    b2_ids = sorted(risk_ids, key=lambda iid: (-complexity_score(iid), iid))

    # Baseline 3: Single-Model Confidence (YOLOv8s Fold-0 uncertainty = sum(1 - conf))
    fold0_by_img: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pred in fold0:
        fold0_by_img[pred["image_id"]].append(pred)

    def single_model_uncertainty(iid: str) -> float:
        return sum(1.0 - float(p["confidence"]) for p in fold0_by_img[iid])

    b3_ids = sorted(risk_ids, key=lambda iid: (-single_model_uncertainty(iid), iid))

    # Baseline 1: Random (analytical + Monte Carlo)
    mc_event = random_monte_carlo_recall(risk_ids, img_event_count, K_POINTS, trials=200, seed=42)
    mc_image = random_monte_carlo_recall(risk_ids, img_has_error, K_POINTS, trials=200, seed=42)

    methods = {
        "LightGBM V7.4 (Risk)": risk_ids,
        "LightGBM V7.4 (Safety)": safety_ids,
        "Baseline 3: Single-Model Conf (Fold 0)": b3_ids,
        "Baseline 2: Scene Complexity": b2_ids,
    }

    event_curves = {}
    image_curves = {}
    method_metrics = {}

    for name, order in methods.items():
        event_curves[name] = compute_curve(order, img_event_count)
        image_curves[name] = compute_curve(order, img_has_error)
        method_metrics[name] = {
            "event_level": {
                f"recall_at_{int(k*100)}": recall_at_k(order, img_event_count, k) for k in K_POINTS
            }
            | {f"lift_at_{int(k*100)}": recall_at_k(order, img_event_count, k) / k for k in K_POINTS},
            "image_level": {
                f"recall_at_{int(k*100)}": recall_at_k(order, img_has_error, k) for k in K_POINTS
            }
            | {f"lift_at_{int(k*100)}": recall_at_k(order, img_has_error, k) / k for k in K_POINTS},
        }

    # Add analytical Random curve
    ks_diag = [i / 100.0 for i in range(101)]
    event_curves["Baseline 1: Random"] = (ks_diag, ks_diag)
    image_curves["Baseline 1: Random"] = (ks_diag, ks_diag)
    method_metrics["Baseline 1: Random"] = {
        "event_level": {f"recall_at_{int(k*100)}": k for k in K_POINTS}
        | {f"lift_at_{int(k*100)}": 1.0 for k in K_POINTS}
        | {f"mc_mean_at_{int(k*100)}": mc_event[k]["mean"] for k in K_POINTS}
        | {f"mc_std_at_{int(k*100)}": mc_event[k]["std"] for k in K_POINTS},
        "image_level": {f"recall_at_{int(k*100)}": k for k in K_POINTS}
        | {f"lift_at_{int(k*100)}": 1.0 for k in K_POINTS}
        | {f"mc_mean_at_{int(k*100)}": mc_image[k]["mean"] for k in K_POINTS}
        | {f"mc_std_at_{int(k*100)}": mc_image[k]["std"] for k in K_POINTS},
    }

    # Per-error-type Recall@20%
    error_type_recalls = {}
    for etype in ["MISSING", "CLASS", "LOOSE", "EXTRA"]:
        w_et = {iid: float(sum(1 for e in truth[iid] if e["error_type"] == etype)) for iid in risk_ids}
        error_type_recalls[etype] = {
            "count": int(sum(w_et.values())),
            "risk_r10": recall_at_k(risk_ids, w_et, 0.10),
            "risk_r20": recall_at_k(risk_ids, w_et, 0.20),
            "risk_r30": recall_at_k(risk_ids, w_et, 0.30),
            "safety_r20": recall_at_k(safety_ids, w_et, 0.20),
            "baseline3_r20": recall_at_k(b3_ids, w_et, 0.20),
        }

    # H3 Safety vs Risk
    h3 = evaluate_h3_safety(risk_queue, safety_queue, truth)

    # Explanation Precision on injected Test
    expl_prec = evaluate_explanation_precision(risk_queue, truth, top_fraction=0.20, prob_threshold=0.50)

    # Economic analysis (using event-level Recall@k and image-level Recall@k)
    econ_ks = [0.10, 0.20, 0.30, 0.50, 1.00]
    event_recalls_for_econ = {k: recall_at_k(risk_ids, img_event_count, k) for k in econ_ks}
    image_recalls_for_econ = {k: recall_at_k(risk_ids, img_has_error, k) for k in econ_ks}
    test_p = total_err_images / total_images

    econ_test_p_event = compute_economic_table(event_recalls_for_econ, error_rate_p=test_p, t_clean=t_clean, t_error=t_error)
    econ_prod_p_event = compute_economic_table(event_recalls_for_econ, error_rate_p=0.15, t_clean=t_clean, t_error=t_error)
    econ_test_p_image = compute_economic_table(image_recalls_for_econ, error_rate_p=test_p, t_clean=t_clean, t_error=t_error)
    econ_prod_p_image = compute_economic_table(image_recalls_for_econ, error_rate_p=0.15, t_clean=t_clean, t_error=t_error)

    # Leakage verification
    leakage = verify_zero_session_leakage(data_dir / "splits/splits_video_mapping.csv")

    # Top demo examples (pedestrian/rider MISSING errors near top of Safety & Risk queues)
    demo_candidates = []
    for item in safety_queue[:30]:
        iid = item["image_id"]
        evs = truth.get(iid, [])
        crit_missing = [e for e in evs if e["error_type"] == "MISSING" and e["before"]["category_name"] in CRITICAL_CLASSES]
        if crit_missing:
            demo_candidates.append(
                {
                    "image_id": iid,
                    "image_path": item["image_path"],
                    "safety_rank": item["rank"],
                    "safety_score": round(item["safety_score"], 4),
                    "risk_score": round(item["risk_score"], 4),
                    "timeofday": noisy[iid].get("timeofday"),
                    "weather": noisy[iid].get("weather"),
                    "scene": noisy[iid].get("scene"),
                    "num_truth_errors": len(evs),
                    "truth_error_types": dict(Counter(e["error_type"] for e in evs)),
                    "critical_missing_count": len(crit_missing),
                }
            )
        if len(demo_candidates) >= 8:
            break

    # Generate charts
    chart_paths = make_charts(
        output_dir / "charts",
        event_curves,
        image_curves,
        h3,
        error_type_recalls,
        econ_test_p_event,
        econ_prod_p_event,
    )

    # Save CSV tables
    with (output_dir / "recall_at_k_table.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "method",
                "event_recall_10",
                "event_recall_20",
                "event_recall_30",
                "event_lift_20",
                "image_recall_10",
                "image_recall_20",
                "image_recall_30",
                "image_lift_20",
            ]
        )
        for name, m in method_metrics.items():
            ev = m["event_level"]
            im = m["image_level"]
            writer.writerow(
                [
                    name,
                    f"{ev['recall_at_10']:.4f}",
                    f"{ev['recall_at_20']:.4f}",
                    f"{ev['recall_at_30']:.4f}",
                    f"{ev['lift_at_20']:.4f}",
                    f"{im['recall_at_10']:.4f}",
                    f"{im['recall_at_20']:.4f}",
                    f"{im['recall_at_30']:.4f}",
                    f"{im['lift_at_20']:.4f}",
                ]
            )

    with (output_dir / "h3_safety_comparison.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "risk_mode", "safety_mode", "delta_safety_minus_risk"])
        for label, r_val, s_val in [
            ("event_recall_20", method_metrics["LightGBM V7.4 (Risk)"]["event_level"]["recall_at_20"], method_metrics["LightGBM V7.4 (Safety)"]["event_level"]["recall_at_20"]),
            ("severity_weighted_recall_20_tv3", h3["risk_mode"]["severity_weighted_recall_tv3"]["k_20"], h3["safety_mode"]["severity_weighted_recall_tv3"]["k_20"]),
            ("severity_weighted_recall_20_doc", h3["risk_mode"]["severity_weighted_recall_doc"]["k_20"], h3["safety_mode"]["severity_weighted_recall_doc"]["k_20"]),
            ("critical_person_rider_recall_10", h3["risk_mode"]["critical_class_recall"]["k_10"], h3["safety_mode"]["critical_class_recall"]["k_10"]),
            ("critical_person_rider_recall_20", h3["risk_mode"]["critical_class_recall"]["k_20"], h3["safety_mode"]["critical_class_recall"]["k_20"]),
            ("near_critical_recall_20", h3["risk_mode"]["near_critical_recall"]["k_20"], h3["safety_mode"]["near_critical_recall"]["k_20"]),
            ("critical_median_rank_lower_better", h3["critical_error_rank"]["risk_mode"]["median"], h3["critical_error_rank"]["safety_mode"]["median"]),
            ("near_critical_median_rank_lower_better", h3["near_critical_error_rank"]["risk_mode"]["median"], h3["near_critical_error_rank"]["safety_mode"]["median"]),
        ]:
            writer.writerow([label, f"{r_val:.4f}", f"{s_val:.4f}", f"{s_val - r_val:+.4f}"])

    with (output_dir / "economic_analysis.csv").open("w", encoding="utf-8", newline="") as f:
        fieldnames = [
            "scenario",
            "budget_k",
            "recall_at_k",
            "lift_at_k",
            "error_density_pi_k",
            "t_full_sec_per_1000",
            "t_prior_sec_per_1000",
            "time_saved_pct",
            "remaining_errors_pct",
            "error_rate_p",
            "t_clean_sec",
            "t_error_sec",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for scenario, rows in [
            ("prod_p15_event_recall", econ_prod_p_event),
            ("test_p30_event_recall", econ_test_p_event),
            ("prod_p15_image_recall", econ_prod_p_image),
            ("test_p30_image_recall", econ_test_p_image),
        ]:
            for row in rows:
                writer.writerow({"scenario": scenario, **row})

    summary = {
        "dataset": {
            "split": "test",
            "total_images": total_images,
            "erroneous_images_injected": total_err_images,
            "injected_image_error_rate": test_p,
            "total_injected_events": total_events,
            "kpi_target_injected_recall20": [0.60, 0.75],
            "kpi_injected_recall20_achieved": method_metrics["LightGBM V7.4 (Risk)"]["event_level"]["recall_at_20"] >= 0.60,
        },
        "leakage_check": leakage,
        "methods": method_metrics,
        "error_type_recall": error_type_recalls,
        "h3_safety_vs_risk": {
            k: v for k, v in h3.items() if k not in {"curves", "raw_ranks"}
        },
        "explanation_precision_injected": expl_prec,
        "economic_analysis": {
            "assumptions": {"t_clean_sec": t_clean, "t_error_sec": t_error},
            "prod_p15_event_recall": econ_prod_p_event,
            "test_p30_event_recall": econ_test_p_event,
            "prod_p15_image_recall": econ_prod_p_image,
            "test_p30_image_recall": econ_test_p_image,
        },
        "demo_candidates_critical_missing": demo_candidates,
        "charts": chart_paths,
        "note_two_column_rule": "These metrics are for INJECTED errors (Set B - upper bound). Real-error metrics must be reported in a separate column via evaluate_audit.py after TV5+TV1 independent audit.",
    }

    (output_dir / "test_evaluation_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/evaluation")
    parser.add_argument("--t-clean", type=float, default=10.0)
    parser.add_argument("--t-error", type=float, default=30.0)
    args = parser.parse_args()
    summary = run_evaluation(args.data_dir, args.output_dir, args.t_clean, args.t_error)
    r20_ev = summary["methods"]["LightGBM V7.4 (Risk)"]["event_level"]["recall_at_20"]
    lift20 = summary["methods"]["LightGBM V7.4 (Risk)"]["event_level"]["lift_at_20"]
    med_imp = summary["h3_safety_vs_risk"]["critical_error_rank"]["median_rank_improvement"]
    print(f"Test Evaluation Complete: {summary['dataset']['total_images']} images, {summary['dataset']['total_injected_events']} injected errors")
    print(f"  H1 Full Model Event Recall@20% = {r20_ev*100:.2f}% (Lift = {lift20:.2f}x) | KPI >= 60%: {summary['dataset']['kpi_injected_recall20_achieved']}")
    print(f"  H3 Critical (person/rider) median rank improvement (Safety vs Risk): {med_imp:+.1f} positions")
    print(f"  Explanation Precision (injected, top-20%, p>=0.5): {summary['explanation_precision_injected']['explanation_precision_on_matched']*100:.2f}%")
    print(f"  Charts generated: {len(summary['charts'])}")


if __name__ == "__main__":
    main()
