"""Unit & end-to-end tests for TV5 evaluation, audit, and pilot pipelines."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate_audit import run_audit_evaluation
from evaluate_pilot import evaluate_pilot
from evaluate_test import (
    box_iou,
    compute_economic_table,
    impact_weight_tv3,
    recall_at_k,
)
from sample_audit import allocate_proportional

ROOT = Path(__file__).resolve().parents[2]


class TestTV5Evaluation(unittest.TestCase):
    def test_box_iou_and_impact(self) -> None:
        self.assertAlmostEqual(box_iou([0.0, 0.0, 0.5, 0.5], [0.0, 0.0, 0.5, 0.5]), 1.0)
        self.assertAlmostEqual(box_iou([0.0, 0.0, 0.2, 0.2], [0.5, 0.5, 0.7, 0.7]), 0.0)
        w_person = impact_weight_tv3("person", [0.2, 0.4, 0.4, 0.8])
        w_car = impact_weight_tv3("car", [0.2, 0.4, 0.4, 0.8])
        self.assertAlmostEqual(w_person / w_car, 3.0)

    def test_recall_and_economic_formula(self) -> None:
        order = ["a", "b", "c", "d", "e"]
        weights = {"a": 2.0, "b": 1.0, "c": 1.0, "d": 0.0, "e": 0.0}
        self.assertAlmostEqual(recall_at_k(order, weights, 0.20), 0.50)
        self.assertAlmostEqual(recall_at_k(order, weights, 0.40), 0.75)
        # Verify analytical example from ban-phac-thao-de-tai-ket-hop-v2.md Section 5.3:
        # p=0.15, t_c=10, t_e=30, k=0.20, Recall@20%=0.60 -> pi_k=0.45, T_prior=3.8N, saved=70.77%, remaining=40%
        rows = compute_economic_table({0.20: 0.60}, error_rate_p=0.15, t_clean=10.0, t_error=30.0, n_images=1000)
        self.assertAlmostEqual(rows[0]["error_density_pi_k"], 0.45, places=4)
        self.assertAlmostEqual(rows[0]["t_prior_sec_per_1000"], 3800.0, places=2)
        self.assertAlmostEqual(rows[0]["time_saved_pct"], 70.7692, places=2)
        self.assertAlmostEqual(rows[0]["remaining_errors_pct"], 40.0, places=2)

    def test_proportional_allocation(self) -> None:
        alloc = allocate_proportional({"a": 100, "b": 50, "c": 25}, 35)
        self.assertEqual(sum(alloc.values()), 35)
        self.assertEqual(alloc["a"], 20)
        self.assertEqual(alloc["b"], 10)
        self.assertEqual(alloc["c"], 5)

    def test_generated_real_artifacts_integrity(self) -> None:
        summary = json.loads((ROOT / "results/evaluation/test_evaluation_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["dataset"]["total_images"], 6655)
        self.assertEqual(summary["dataset"]["total_injected_events"], 4035)
        self.assertTrue(summary["leakage_check"]["zero_leakage"])
        self.assertTrue(summary["dataset"]["kpi_injected_recall20_achieved"])
        for rel in summary["charts"]:
            self.assertTrue((ROOT / rel).exists(), f"Missing chart {rel}")

        audit_meta = json.loads((ROOT / "results/audit/audit_sample_250.json").read_text(encoding="utf-8"))
        self.assertEqual(audit_meta["total_audit_sample"], 250)
        ids = [r["image_id"] for r in audit_meta["samples"]]
        self.assertEqual(len(ids), len(set(ids)))

        pilot_assign = json.loads((ROOT / "results/pilot_logs/pilot_assignment.json").read_text(encoding="utf-8"))
        a_ids = {r["image_id"] for r in pilot_assign["batches"]["A"]}
        b_ids = {r["image_id"] for r in pilot_assign["batches"]["B"]}
        self.assertEqual(len(a_ids), 30)
        self.assertEqual(len(b_ids), 30)
        self.assertEqual(len(a_ids & b_ids), 0)

    def test_audit_evaluator_end_to_end_in_tempdir(self) -> None:
        sample_path = ROOT / "results/audit/audit_sample_250.json"
        meta = json.loads(sample_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            tv5_p = tmp_dir / "tv5.csv"
            tv1_p = tmp_dir / "tv1.csv"
            cons_p = tmp_dir / "cons.csv"
            cols = ["blind_order", "image_id", "image_path", "timeofday", "weather", "scene", "has_real_error", "primary_error_type", "all_error_types", "has_critical_error", "error_count", "notes"]
            for p, flip_every in [(tv5_p, 0), (tv1_p, 15), (cons_p, 0)]:
                with p.open("w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=cols)
                    w.writeheader()
                    for idx, rec in enumerate(meta["samples"]):
                        # Synthetic test fixture ONLY inside tempdir to verify code paths
                        err = 1 if (rec["risk_tier"] == "head_top20" and idx % 2 == 0) or (rec["risk_tier"] == "tail_50_100" and idx % 10 == 0) else 0
                        if flip_every and idx % flip_every == 0:
                            err = 1 - err
                        ptype = rec["model_top_reason"] if (err == 1 and rec["model_top_reason"] != "OK") else ("MISSING" if err == 1 else "OK")
                        w.writerow({
                            "blind_order": rec["blind_order"],
                            "image_id": rec["image_id"],
                            "image_path": rec["image_path"],
                            "timeofday": rec["timeofday"],
                            "weather": rec["weather"],
                            "scene": rec["scene"],
                            "has_real_error": err,
                            "primary_error_type": ptype,
                            "all_error_types": "" if ptype == "OK" else ptype,
                            "has_critical_error": 0,
                            "error_count": err,
                            "notes": "",
                        })
            rep = run_audit_evaluation(tv5_p, tv1_p, sample_path, cons_p, output_dir=tmp_dir / "out")
            self.assertEqual(rep["inter_annotator_agreement"]["n_common_audited"], 250)
            self.assertGreater(rep["inter_annotator_agreement"]["binary_cohen_kappa"], 0.6)
            self.assertGreater(rep["real_error_evaluation"]["horvitz_thompson_image_recall"]["k_20"], 0.4)
            self.assertTrue((tmp_dir / "out/injected_vs_real_comparison.csv").exists())
            self.assertTrue((tmp_dir / "out/charts/injected_vs_real_recall.png").exists())

    def test_pilot_evaluator_end_to_end_in_tempdir(self) -> None:
        assign_path = ROOT / "results/pilot_logs/pilot_assignment.json"
        assign = json.loads(assign_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            manifest_p = tmp_dir / "manifest.csv"
            with manifest_p.open("w", encoding="utf-8", newline="") as mf:
                mw = csv.writer(mf)
                mw.writerow(["reviewer_id", "session_order", "batch", "mode", "blind", "csv_file"])
                for rev in assign["schedule"]:
                    for idx, key in [(1, "session_1"), (2, "session_2")]:
                        s = rev[key]
                        csv_p = tmp_dir / s["csv_filename"]
                        mw.writerow([rev["reviewer_id"], idx, s["batch"], s["mode"], str(s["blind"]).lower(), s["csv_filename"]])
                        with csv_p.open("w", encoding="utf-8", newline="") as lf:
                            lw = csv.writer(lf)
                            lw.writerow(["session_id", "image_id", "action", "duration_ms", "created_at", "event_data"])
                            for rec in assign["batches"][s["batch"]]:
                                is_err = rec["has_injected_error"] == 1
                                dur = (26000 if is_err else 9500) if s["mode"] == "SEQUENTIAL" else (18000 if is_err else 6500)
                                lw.writerow([1, rec["image_id"], "CORRECTED" if is_err else "APPROVED", dur, "2026-12-12T09:00:00Z", "{}"])
            summary = evaluate_pilot(manifest_p, assign_path, output_dir=tmp_dir / "out")
            self.assertEqual(summary["n_reviewers"], 3)
            self.assertGreater(summary["median_time_reduction_pct"], 20.0)
            self.assertTrue((tmp_dir / "out/pilot_economic_table.csv").exists())
            self.assertTrue((tmp_dir / "out/charts/pilot_timing_h2.png").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
