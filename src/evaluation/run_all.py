"""Master runner for TV5 Evaluation, Audit, and Pilot analysis pipelines."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate_audit import run_audit_evaluation
from evaluate_pilot import evaluate_pilot
from evaluate_test import run_evaluation
from sample_audit import build_audit_sample
from setup_pilot import setup_pilot


def main() -> None:
    print("[1/5] Running independent Test set evaluation (Injected Errors - Set B)...")
    test_summary = run_evaluation()
    r20 = test_summary["methods"]["LightGBM V7.4 (Risk)"]["event_level"]["recall_at_20"]
    print(f"      -> Full Model Event Recall@20% = {r20*100:.2f}% | Charts: {len(test_summary['charts'])}")

    print("[2/5] Ensuring stratified 250-image Audit sample & blind templates exist...")
    if not (ROOT / "results/audit/audit_sample_250.json").exists():
        build_audit_sample()
        print("      -> Created results/audit/audit_sample_250.json + templates")
    else:
        print("      -> Found existing results/audit/audit_sample_250.json (preserved)")

    print("[3/5] Ensuring 3-reviewer Crossover Pilot assignment & protocol exist...")
    if not (ROOT / "results/pilot_logs/pilot_assignment.json").exists():
        setup_pilot()
        print("      -> Created results/pilot_logs/pilot_assignment.json + protocol")
    else:
        print("      -> Found existing results/pilot_logs/pilot_assignment.json (preserved)")

    tv5_csv = ROOT / "results/audit/audit_reviewer_tv5.csv"
    tv1_csv = ROOT / "results/audit/audit_reviewer_tv1.csv"
    cons_csv = ROOT / "results/audit/audit_consensus.csv"
    if tv5_csv.exists() and tv1_csv.exists():
        print("[4/5] Running Real-Error Audit Evaluation (Cohen's Kappa & Real Recall@k)...")
        run_audit_evaluation(tv5_csv, tv1_csv, consensus_csv=cons_csv if cons_csv.exists() else None)
    else:
        print("[4/5] Skipping Real-Error Audit Evaluation (waiting for audit_reviewer_tv5.csv & audit_reviewer_tv1.csv)")

    manifest_csv = ROOT / "results/pilot_logs/pilot_manifest.csv"
    if manifest_csv.exists():
        print("[5/5] Running Crossover Pilot Timing & Empirical Economic Analysis...")
        evaluate_pilot(manifest_csv)
    else:
        print("[5/5] Skipping Pilot Analysis (waiting for results/pilot_logs/pilot_manifest.csv)")


if __name__ == "__main__":
    main()
