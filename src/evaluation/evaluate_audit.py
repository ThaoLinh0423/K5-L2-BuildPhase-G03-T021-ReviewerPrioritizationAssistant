"""TV5 Real-Error Audit Analyzer: Cohen's Kappa, Real Recall@k & Explanation Precision.

Processes completed independent audit sheets from TV5 and TV1 (and optional consensus
ground truth) against results/audit/audit_sample_250.json and results/evaluation/test_evaluation_summary.json.

Produces:
  - Cohen's Kappa (binary error presence + 5-class primary error type + confusion matrix)
  - Disagreement adjudication list (results/audit/audit_disagreements.csv)
  - Real-Error Recall@10%/20%/30% and Lift@20% (Horvitz-Thompson population-weighted + sample unweighted)
  - Explanation Precision on real errors (H2)
  - Tail Real Error Rate (remaining missed real errors when stopping at 20% budget)
  - Mandatory Two-Column Comparison CSV & Chart (Injected Errors Set B vs Real Errors Audit)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import cohen_kappa_score, confusion_matrix

ROOT = Path(__file__).resolve().parents[2]
VALID_TYPES = ["OK", "MISSING", "EXTRA", "CLASS", "LOOSE"]


def load_audit_csv(path: Path) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            iid = row["image_id"].strip()
            has_err_raw = str(row.get("has_real_error", "")).strip()
            if has_err_raw == "":
                continue
            has_err = int(has_err_raw)
            if has_err not in (0, 1):
                raise ValueError(f"Invalid has_real_error={has_err_raw} for {iid}")
            ptype = str(row.get("primary_error_type", "")).strip().upper()
            if not ptype:
                ptype = "OK" if has_err == 0 else "MISSING"
            if ptype not in VALID_TYPES:
                raise ValueError(f"Invalid primary_error_type={ptype} for {iid}")
            all_types_raw = str(row.get("all_error_types", "")).strip()
            all_types = [t.strip().upper() for t in all_types_raw.split(";") if t.strip()] if all_types_raw else ([] if ptype == "OK" else [ptype])
            crit_raw = str(row.get("has_critical_error", "0")).strip() or "0"
            cnt_raw = str(row.get("error_count", "0")).strip() or ("1" if has_err == 1 else "0")
            records[iid] = {
                "image_id": iid,
                "has_real_error": has_err,
                "primary_error_type": ptype,
                "all_error_types": all_types,
                "has_critical_error": int(crit_raw),
                "error_count": int(cnt_raw),
                "notes": row.get("notes", "").strip(),
            }
    return records


def interpret_kappa(k: float) -> str:
    if math.isnan(k):
        return "Không xác định (1 lớp duy nhất)"
    if k < 0.20:
        return "Kém (Slight)"
    if k < 0.40:
        return "Trung bình thấp (Fair)"
    if k < 0.60:
        return "Trung bình (Moderate)"
    if k < 0.80:
        return "Khá tốt (Substantial)"
    return "Rất cao (Almost Perfect)"


def compute_inter_annotator(
    tv5: dict[str, dict[str, Any]],
    tv1: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    common_ids = sorted(set(tv5.keys()) & set(tv1.keys()))
    if not common_ids:
        raise ValueError("No overlapping audited image_ids between TV5 and TV1")

    y5_bin = [tv5[i]["has_real_error"] for i in common_ids]
    y1_bin = [tv1[i]["has_real_error"] for i in common_ids]
    y5_type = [tv5[i]["primary_error_type"] for i in common_ids]
    y1_type = [tv1[i]["primary_error_type"] for i in common_ids]

    kappa_bin = float(cohen_kappa_score(y5_bin, y1_bin)) if len(set(y5_bin) | set(y1_bin)) > 1 else 1.0
    kappa_type = float(cohen_kappa_score(y5_type, y1_type, labels=VALID_TYPES)) if len(set(y5_type) | set(y1_type)) > 1 else 1.0

    bin_agree = sum(a == b for a, b in zip(y5_bin, y1_bin)) / len(common_ids)
    type_agree = sum(a == b for a, b in zip(y5_type, y1_type)) / len(common_ids)
    cm_bin = confusion_matrix(y5_bin, y1_bin, labels=[0, 1]).tolist()
    cm_type = confusion_matrix(y5_type, y1_type, labels=VALID_TYPES).tolist()

    disagreements = []
    for iid in common_ids:
        r5, r1 = tv5[iid], tv1[iid]
        if r5["has_real_error"] != r1["has_real_error"] or r5["primary_error_type"] != r1["primary_error_type"]:
            disagreements.append(
                {
                    "image_id": iid,
                    "tv5_has_error": r5["has_real_error"],
                    "tv1_has_error": r1["has_real_error"],
                    "tv5_primary_type": r5["primary_error_type"],
                    "tv1_primary_type": r1["primary_error_type"],
                    "tv5_notes": r5["notes"],
                    "tv1_notes": r1["notes"],
                }
            )

    report = {
        "n_common_audited": len(common_ids),
        "binary_agreement_pct": round(bin_agree * 100.0, 2),
        "binary_cohen_kappa": round(kappa_bin, 4),
        "binary_kappa_interpretation": interpret_kappa(kappa_bin),
        "binary_confusion_matrix_tv5_vs_tv1": {"labels": [0, 1], "matrix": cm_bin},
        "primary_type_agreement_pct": round(type_agree * 100.0, 2),
        "primary_type_cohen_kappa": round(kappa_type, 4),
        "primary_type_kappa_interpretation": interpret_kappa(kappa_type),
        "primary_type_confusion_matrix_tv5_vs_tv1": {"labels": VALID_TYPES, "matrix": cm_type},
        "num_disagreements": len(disagreements),
    }
    return report, disagreements


def evaluate_real_errors(
    consensus: dict[str, dict[str, Any]],
    sample_meta: dict[str, Any],
) -> dict[str, Any]:
    """Compute Horvitz-Thompson population-weighted and unweighted Recall@k on real errors."""
    n_pop = int(sample_meta["total_test_population"])
    samples_by_id = {r["image_id"]: r for r in sample_meta["samples"]}
    audited = [samples_by_id[iid] for iid in consensus.keys() if iid in samples_by_id]
    if not audited:
        raise ValueError("Consensus file has no image_ids matching audit_sample_250.json")

    # Compute Horvitz-Thompson weighted population estimates using exact risk_rank cutoffs
    total_ht_err_imgs = 0.0
    total_ht_err_events = 0.0
    total_ht_pop = 0.0
    by_tier_rates: dict[str, dict[str, float]] = {}

    for tier in ["head_top20", "mid_20_50", "tail_50_100"]:
        tier_rows = [r for r in audited if r["risk_tier"] == tier]
        if not tier_rows:
            continue
        err_cnt = sum(consensus[r["image_id"]]["has_real_error"] for r in tier_rows)
        ev_cnt = sum(consensus[r["image_id"]]["error_count"] for r in tier_rows)
        rate = err_cnt / len(tier_rows)
        pop_t = int(tier_rows[0]["tier_population"])
        by_tier_rates[tier] = {
            "audited": len(tier_rows),
            "real_error_images": err_cnt,
            "real_error_rate": round(rate, 4),
            "real_error_events": ev_cnt,
            "estimated_population_error_images": round(rate * pop_t, 2),
        }

    for r in audited:
        w = float(r["sampling_weight"])
        c = consensus[r["image_id"]]
        total_ht_pop += w
        total_ht_err_imgs += w * c["has_real_error"]
        total_ht_err_events += w * c["error_count"]

    ht_recall_image: dict[str, float] = {}
    ht_lift_image: dict[str, float] = {}
    ht_recall_event: dict[str, float] = {}
    unweighted_recall_image: dict[str, float] = {}

    audited_sorted_risk = sorted(audited, key=lambda r: int(r["risk_rank"]))
    unw_total_err = sum(consensus[r["image_id"]]["has_real_error"] for r in audited_sorted_risk)

    for k in [0.10, 0.20, 0.30, 0.50]:
        rank_cutoff = math.ceil(n_pop * k)
        cap_ht_img = sum(
            float(r["sampling_weight"]) * consensus[r["image_id"]]["has_real_error"]
            for r in audited
            if int(r["risk_rank"]) <= rank_cutoff
        )
        cap_ht_ev = sum(
            float(r["sampling_weight"]) * consensus[r["image_id"]]["error_count"]
            for r in audited
            if int(r["risk_rank"]) <= rank_cutoff
        )
        r_img = (cap_ht_img / total_ht_err_imgs) if total_ht_err_imgs > 0 else 0.0
        r_ev = (cap_ht_ev / total_ht_err_events) if total_ht_err_events > 0 else 0.0
        ht_recall_image[f"k_{int(k*100)}"] = round(r_img, 4)
        ht_lift_image[f"k_{int(k*100)}"] = round(r_img / k, 4)
        ht_recall_event[f"k_{int(k*100)}"] = round(r_ev, 4)

        unw_cut = math.ceil(len(audited_sorted_risk) * k)
        unw_cap = sum(consensus[r["image_id"]]["has_real_error"] for r in audited_sorted_risk[:unw_cut])
        unweighted_recall_image[f"k_{int(k*100)}"] = round((unw_cap / unw_total_err) if unw_total_err > 0 else 0.0, 4)

    # Explanation Precision on real errors: when model flags a non-OK top reason AND image has real error
    flagged_and_err = 0
    reason_matches = 0
    flagged_total = 0
    for r in audited:
        pred_reason = r.get("model_top_reason", "OK")
        c = consensus[r["image_id"]]
        if pred_reason != "OK":
            flagged_total += 1
            if c["has_real_error"] == 1:
                flagged_and_err += 1
                if pred_reason == c["primary_error_type"] or pred_reason in c["all_error_types"]:
                    reason_matches += 1

    # Tail missed error rate (outside top 20%)
    tail_rows = [r for r in audited if int(r["risk_rank"]) > math.ceil(n_pop * 0.20)]
    tail_ht_pop = sum(float(r["sampling_weight"]) for r in tail_rows)
    tail_ht_err = sum(float(r["sampling_weight"]) * consensus[r["image_id"]]["has_real_error"] for r in tail_rows)
    tail_err_rate = (tail_ht_err / tail_ht_pop) if tail_ht_pop > 0 else 0.0

    # Real error type breakdown
    type_counts = Counter(consensus[r["image_id"]]["primary_error_type"] for r in audited)

    return {
        "n_audited_consensus": len(audited),
        "estimated_population_real_error_rate": round(total_ht_err_imgs / total_ht_pop, 4) if total_ht_pop > 0 else 0.0,
        "by_tier": by_tier_rates,
        "horvitz_thompson_image_recall": ht_recall_image,
        "horvitz_thompson_image_lift": ht_lift_image,
        "horvitz_thompson_event_recall": ht_recall_event,
        "unweighted_sample_image_recall": unweighted_recall_image,
        "kpi_real_recall20_ge_40pct": ht_recall_image["k_20"] >= 0.40,
        "kpi_real_lift20_ge_2x": ht_lift_image["k_20"] >= 2.0,
        "tail_outside_top20_error_rate": round(tail_err_rate, 4),
        "remaining_real_errors_at_20pct": round(1.0 - ht_recall_image["k_20"], 4),
        "explanation_precision_real": {
            "flagged_non_ok_images": flagged_total,
            "flagged_images_with_real_error": flagged_and_err,
            "exact_reason_matches": reason_matches,
            "explanation_precision": round((reason_matches / flagged_and_err) if flagged_and_err > 0 else 0.0, 4),
        },
        "primary_error_type_counts": dict(type_counts),
    }


def export_two_column_comparison(
    real_eval: dict[str, Any],
    injected_summary_path: Path,
    output_dir: Path,
) -> None:
    """Export mandatory two-column comparison (Injected Errors Set B vs Real Errors Audit)."""
    if not injected_summary_path.exists():
        return
    inj = json.loads(injected_summary_path.read_text(encoding="utf-8"))
    m_risk = inj["methods"]["LightGBM V7.4 (Risk)"]

    rows = [
        ("Recall@10% (Image)", f"{m_risk['image_level']['recall_at_10']*100:.2f}%", f"{real_eval['horvitz_thompson_image_recall']['k_10']*100:.2f}%"),
        ("Recall@20% (Image)", f"{m_risk['image_level']['recall_at_20']*100:.2f}%", f"{real_eval['horvitz_thompson_image_recall']['k_20']*100:.2f}%"),
        ("Recall@30% (Image)", f"{m_risk['image_level']['recall_at_30']*100:.2f}%", f"{real_eval['horvitz_thompson_image_recall']['k_30']*100:.2f}%"),
        ("Lift@20% (Image)", f"{m_risk['image_level']['lift_at_20']:.2f}x", f"{real_eval['horvitz_thompson_image_lift']['k_20']:.2f}x"),
        ("Recall@20% (Event)", f"{m_risk['event_level']['recall_at_20']*100:.2f}%", f"{real_eval['horvitz_thompson_event_recall']['k_20']*100:.2f}%"),
        ("Explanation Precision", f"{inj['explanation_precision_injected']['explanation_precision_on_matched']*100:.2f}%", f"{real_eval['explanation_precision_real']['explanation_precision']*100:.2f}%"),
    ]
    with (output_dir / "injected_vs_real_comparison.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric", "injected_errors_set_b", "real_errors_audit_ht"])
        for row in rows:
            w.writerow(row)

    # Chart comparing Injected vs Real Recall@10/20/30
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    ks = ["k=10%", "k=20%", "k=30%"]
    inj_vals = [m_risk["image_level"][f"recall_at_{k}"] * 100 for k in (10, 20, 30)]
    real_vals = [real_eval["horvitz_thompson_image_recall"][f"k_{k}"] * 100 for k in (10, 20, 30)]
    rand_vals = [10.0, 20.0, 30.0]

    x = np.arange(len(ks))
    w = 0.25
    fig, ax = plt.subplots(figsize=(8.2, 4.8), dpi=300)
    ax.bar(x - w, inj_vals, width=w, color="#1d4ed8", label="Lỗi tiêm (Bộ B — Giới hạn trên)")
    ax.bar(x, real_vals, width=w, color="#059669", label="Lỗi thật (Audit 250 ảnh — Bằng chứng chính)")
    ax.bar(x + w, rand_vals, width=w, color="#9ca3af", label="Chọn ngẫu nhiên")
    ax.set_xticks(x)
    ax.set_xticklabels(ks)
    ax.set_ylabel("Recall@k mức ảnh (%)")
    ax.set_ylim(0, 100)
    ax.set_title("So sánh hai cột tách biệt: Lỗi tiêm (Bộ B) vs. Lỗi thật (Audit)", fontweight="bold")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(charts_dir / "injected_vs_real_recall.png", bbox_inches="tight")
    plt.close(fig)


def run_audit_evaluation(
    tv5_csv: Path,
    tv1_csv: Path,
    sample_json: Path = ROOT / "results/audit/audit_sample_250.json",
    consensus_csv: Path | None = None,
    injected_summary_path: Path = ROOT / "results/evaluation/test_evaluation_summary.json",
    output_dir: Path = ROOT / "results/audit",
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    tv5 = load_audit_csv(tv5_csv)
    tv1 = load_audit_csv(tv1_csv)
    iaa, disagreements = compute_inter_annotator(tv5, tv1)

    with (output_dir / "audit_disagreements.csv").open("w", encoding="utf-8", newline="") as f:
        cols = ["image_id", "tv5_has_error", "tv1_has_error", "tv5_primary_type", "tv1_primary_type", "tv5_notes", "tv1_notes"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for d in disagreements:
            w.writerow(d)

    report: dict[str, Any] = {"inter_annotator_agreement": iaa}

    if consensus_csv is not None and consensus_csv.exists():
        sample_meta = json.loads(sample_json.read_text(encoding="utf-8"))
        consensus = load_audit_csv(consensus_csv)
        real_eval = evaluate_real_errors(consensus, sample_meta)
        report["real_error_evaluation"] = real_eval
        export_two_column_comparison(real_eval, injected_summary_path, output_dir)

    (output_dir / "audit_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tv5", type=Path, required=True, help="Completed TV5 audit CSV")
    parser.add_argument("--tv1", type=Path, required=True, help="Completed TV1 audit CSV")
    parser.add_argument("--consensus", type=Path, default=None, help="Optional adjudicated consensus CSV")
    parser.add_argument("--sample", type=Path, default=ROOT / "results/audit/audit_sample_250.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/audit")
    args = parser.parse_args()
    report = run_audit_evaluation(args.tv5, args.tv1, args.sample, args.consensus, output_dir=args.output_dir)
    iaa = report["inter_annotator_agreement"]
    print(f"Audit IAA (n={iaa['n_common_audited']}): Binary Kappa={iaa['binary_cohen_kappa']} ({iaa['binary_kappa_interpretation']}), Disagreements={iaa['num_disagreements']}")
    if "real_error_evaluation" in report:
        re = report["real_error_evaluation"]
        print(f"Real-Error Recall@20% (HT) = {re['horvitz_thompson_image_recall']['k_20']*100:.2f}% (Lift = {re['horvitz_thompson_image_lift']['k_20']:.2f}x)")


if __name__ == "__main__":
    main()
