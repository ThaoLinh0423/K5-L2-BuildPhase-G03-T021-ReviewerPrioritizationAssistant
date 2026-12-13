import csv
import hashlib
import json
import math
import shutil
from pathlib import Path

import pytest

from agent import evaluation_tools as module
from agent.adapter import AdapterService
from agent.context import ContextError, parse_snapshot_payload
from agent.evaluation_tools import EvaluationTools
from agent.tools import AgentTools, EVALUATION_TOOL_NAMES, TOOL_NAMES, ToolInputError

ROOT = Path(__file__).resolve().parents[3]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def write_csv(path, rows, columns=None, bom=False, delimiter=","):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns or list(rows[0]), delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def evidence(tmp_path):
    shutil.copytree(ROOT / "results/evaluation", tmp_path / "evaluation", ignore=shutil.ignore_patterns("charts", "*.png", "*.csv"))
    samples = []
    for index in range(250):
        tier = "head_top20" if index < 100 else "mid_20_50" if index < 175 else "tail_50_100"
        samples.append({"image_id": f"test-only-audit-{index}", "blind_order": index + 1, "risk_tier": tier, "tier_population": 1000, "sampling_weight": 10, "risk_rank": index * 26 + 1, "model_top_reason": "MISSING"})
    write_json(tmp_path / "audit/audit_sample_250.json", {"seed": 2026, "total_test_population": 6655, "total_audit_sample": 250, "tiers": {"test_only": {"sample_size": 250, "population": 6655, "sampling_weight": 26.62}}, "distributions": {"test_only": 250}, "samples": samples})
    assignment = {"seed": 1, "design": "TEST ONLY crossover", "batch_size": 30, "batches": {b: [{"image_id": f"test-only-{b}-{i}", "has_injected_error": int(i < 9)} for i in range(30)] for b in "AB"}, "schedule": []}
    manifest = []
    for reviewer, first_batch, first_mode in (("R1", "A", "SEQUENTIAL"), ("R2", "A", "PRIORITY"), ("R3", "B", "SEQUENTIAL")):
        schedule = {"reviewer_id": reviewer}
        for order in (1, 2):
            batch = first_batch if order == 1 else ("B" if first_batch == "A" else "A")
            mode = first_mode if order == 1 else ("PRIORITY" if first_mode == "SEQUENTIAL" else "SEQUENTIAL")
            file_name = f"test-only-{reviewer}-{order}.csv"
            schedule[f"session_{order}"] = {"batch": batch, "mode": mode, "csv_filename": file_name}
            manifest.append({"reviewer_id": reviewer, "session_order": str(order), "batch": batch, "mode": mode, "csv_file": file_name})
        assignment["schedule"].append(schedule)
    write_json(tmp_path / "pilot_logs/pilot_assignment.json", assignment)
    return EvaluationTools(tmp_path), samples, assignment, manifest


def audit_rows(samples, changed=False):
    return [{"blind_order": r["blind_order"], "image_id": r["image_id"], "has_real_error": "1" if i % 2 or (changed and i == 0) else "0", "primary_error_type": "MISSING" if i % 2 or (changed and i == 0) else "OK", "all_error_types": "MISSING" if i % 2 or (changed and i == 0) else "", "has_critical_error": "0", "error_count": "1" if i % 2 or (changed and i == 0) else "0", "notes": "TEST ONLY"} for i, r in enumerate(samples)]


def audits(evidence, consensus=True):
    engine, samples, _, _ = evidence
    for key in ("tv5", "tv1"):
        write_csv(engine.results_dir / f"audit/audit_reviewer_{key}.csv", audit_rows(samples, changed=key == "tv1"))
    if consensus:
        write_csv(engine.results_dir / "audit/audit_consensus.csv", audit_rows(samples))


@pytest.fixture
def finalized_audit():
    return {"status": "ok", "sample": {"total_audit_sample": 250, "seed": 1, "total_test_population": 6655, "tiers": {}}, "sheets": {
        "tv5": {"exists": True, "completed": 250, "total_expected": 250, "error_images": 34, "error_total": 37, "critical_images": 0},
        "tv1": {"exists": True, "completed": 250, "total_expected": 250, "error_images": 52, "error_total": 85, "critical_images": 0},
        "consensus": {"exists": True, "completed": 250, "total_expected": 250, "error_images": 53, "error_total": 78, "critical_images": 0},
    }, "agreement": {"binary_cohen_kappa": 0.499, "primary_type_cohen_kappa": 0.3, "binary_agreement_pct": 85.6, "num_disagreements": 39}, "next_step": "complete", "real_error_metrics": {
        "horvitz_thompson_image_recall": {"k_20": .3066}, "horvitz_thompson_image_lift": {"k_20": 1.533}, "horvitz_thompson_event_recall": {"k_20": .4144},
        "kpi_real_recall20_ge_40pct": False, "kpi_real_lift20_ge_2x": False, "explanation_precision_real": {"explanation_precision": .75},
    }}


def pilot_logs(evidence, count=6):
    engine, _, assignment, manifest = evidence
    for i, row in enumerate(manifest[:count]):
        logs = [{"session_id": str(i + 1), "image_id": image["image_id"], "action": "AGENT_ACCEPTED", "duration_ms": (30000 if image["has_injected_error"] else 10000) * (2 if row["mode"] == "SEQUENTIAL" else 1), "event_data": "{}"} for image in assignment["batches"][row["batch"]]]
        write_csv(engine.results_dir / "pilot_logs" / row["csv_file"], logs)
    return manifest


@pytest.mark.parametrize("topic", ["overview", "recall", "error_types", "safety", "explanation", "leakage"])
def test_results_match_summary(evidence, topic):
    engine, _, _, _ = evidence
    result = engine.evaluation_results(topic)
    assert result["status"] == "ok"
    assert result["evidence_scope"] == "injected_errors_upper_bound"
    json.dumps(result, allow_nan=False)
    summary = engine._summary()
    if topic == "recall":
        for method in result["methods"].values():
            for level in ("event_level", "image_level"):
                for row in method[level]:
                    assert row["recall_pct"] == round(summary["methods"][method["name"]][level][f"recall_at_{row['budget_percent']}"] * 100, 2)
    if topic == "overview":
        assert result["methods"]["risk"]["event_level"][1]["recall_pct"] == 60.02
        assert result["methods"]["risk"]["event_level"][1]["lift"] == 3.0
        assert result["methods"]["risk"]["event_level"][2]["recall_pct"] == 72.07


def test_economy_reuses_tv5_and_default_sources(evidence):
    engine, _, _, _ = evidence
    result = engine.economic_tradeoff(budget_percent=20)
    test = module._dependencies()[2]
    recall = engine._summary()["methods"]["LightGBM V7.4 (Risk)"]["event_level"]["recall_at_20"]
    expected = test.compute_economic_table({.2: recall}, .15, 10, 30, n_images=6655)[0]
    assert result["hours_selected"] == round(expected["t_prior_sec_per_1000"] / 3600, 2)
    assert result["hours_full"] == round(expected["t_full_sec_per_1000"] / 3600, 2)
    assert result["time_saved_pct"] == 70.76
    assert result["missed_errors_pct"] == 39.98
    assert all(a["source"] == "tv5_report_assumption" for a in result["assumptions"])
    assert [r["budget_percent"] for r in result["table"]] == [10, 20, 30, 50, 100]
    assert "budget_percent" not in engine.economic_tradeoff()
    full = engine.economic_tradeoff(budget_percent=100)
    assert (full["caught_errors_pct"], full["missed_errors_pct"], full["time_saved_pct"]) == (100, 0, 0)


def test_safety_topic_shows_overall_tradeoff_on_real_results():
    engine = EvaluationTools(ROOT / "results")
    result = engine.evaluation_results("safety")
    assert result["status"] == "ok"
    assert result["evidence_scope"] == "injected_errors_upper_bound"
    assert set(result["methods"]) == {"risk", "safety"}
    summary = engine._summary()
    for mode, name in (("risk", "LightGBM V7.4 (Risk)"), ("safety", "LightGBM V7.4 (Safety)")):
        points = result["methods"][mode]["event_level"]
        assert [row["budget_percent"] for row in points] == [10, 20, 30, 50]
        for row in points:
            k = row["budget_percent"]
            assert row["recall_pct"] == round(summary["methods"][name]["event_level"][f"recall_at_{k}"] * 100, 2)
            assert row["lift"] == round(summary["methods"][name]["event_level"][f"lift_at_{k}"], 2)
    assert result["methods"]["risk"]["event_level"][1]["recall_pct"] == 60.02
    assert result["methods"]["safety"]["event_level"][1]["recall_pct"] == 57.05
    assert result["overall_event_recall20_delta_points"] == -2.97
    assert result["safety"]["risk"]["critical_recall_pct"]["20"] == 58.33
    assert result["safety"]["safety"]["critical_recall_pct"]["20"] == 75.60


def test_interpolation_and_hours(evidence):
    engine, _, _, _ = evidence
    summary = engine._summary()["methods"]["LightGBM V7.4 (Risk)"]["event_level"]
    between = engine.economic_tradeoff(budget_percent=25, image_count=1000, seconds_clean=12, seconds_error=24, error_rate_percent=20)
    assert between["caught_errors_pct"] == round((summary["recall_at_20"] + summary["recall_at_30"]) * 50, 2)
    assert between["recall_interpolated"] is True
    assert all(a["source"] == "user_supplied" for a in between["assumptions"])
    hours = engine.economic_tradeoff(budget_hours=7)
    assert hours["hours_selected"] <= 7
    assert hours["budget_percent"] == round(hours["budget_percent"], 2)
    selected_percent = hours["selected_images"] / 6655 * 100
    selected = engine.economic_tradeoff(budget_percent=selected_percent)
    assert selected["hours_selected"] <= 7
    next_percent = (hours["selected_images"] + 1) / 6655 * 100
    summary_points = [(0, 0), *((k, summary[f"recall_at_{k}"]) for k in (10, 20, 30, 50)), (100, 1)]
    def raw_hours(percent):
        for (a, x), (b, y) in zip(summary_points, summary_points[1:]):
            if a <= percent <= b:
                recall = x + (y - x) * (percent - a) / (b - a)
                return module._dependencies()[2].compute_economic_table({percent / 100: recall}, .15, 10, 30, n_images=6655)[0]["t_prior_sec_per_1000"] / 3600
    assert raw_hours(selected_percent) <= 7
    assert raw_hours(next_percent) > 7
    assert engine.economic_tradeoff(budget_hours=0.0001)["selected_images"] == 0
    assert engine.economic_tradeoff(budget_hours=10000)["budget_percent"] == 100


@pytest.mark.parametrize("kwargs", [{"budget_percent": 0}, {"budget_percent": 101}, {"budget_percent": True}, {"budget_percent": math.nan}, {"budget_hours": 0}, {"budget_hours": 10001}, {"budget_percent": 20, "budget_hours": 1}, {"image_count": 1.5}, {"image_count": True}, {"image_count": 1000001}, {"error_rate_percent": .01}, {"seconds_clean": 0}, {"seconds_error": math.inf}, {"ranking": "../x"}, {"ranking": []}])
def test_invalid_economy_args(evidence, kwargs):
    with pytest.raises(ToolInputError):
        evidence[0].economic_tradeoff(**kwargs)


def test_audit_blind_gating_and_consensus(evidence):
    engine, samples, _, _ = evidence
    empty = engine.audit_progress()
    assert empty["next_step"] == "start_reviews"
    write_csv(engine.results_dir / "audit/audit_reviewer_tv5.csv", audit_rows(samples))
    write_csv(engine.results_dir / "audit/audit_consensus.csv", audit_rows(samples))
    result = engine.audit_progress()
    assert result["agreement"] is None and result["disagreements"] == [] and result["real_error_metrics"] is None
    for reviewer in ("tv5", "tv1"):
        assert not {"error_images", "error_total", "critical_images", "primary_type_counts"} & result["sheets"][reviewer].keys()
    write_csv(engine.results_dir / "audit/audit_reviewer_tv1.csv", audit_rows(samples)[:249])
    result = engine.audit_progress()
    assert result["agreement_blocked_reason"] == "independent_audit_in_progress"
    for reviewer in ("tv5", "tv1"):
        assert not {"error_images", "error_total", "critical_images", "primary_type_counts"} & result["sheets"][reviewer].keys()
    assert result["sheets"]["tv1"]["invalid_rows"] == [{"blind_order": 250, "issue_code": "missing_image_id"}]
    audits(evidence, consensus=False)
    (engine.results_dir / "audit/audit_consensus.csv").unlink()
    result = engine.audit_progress()
    assert result["agreement"]["num_disagreements"] == 1
    assert result["real_error_metrics"] is None
    assert result["next_step"] == "resolve_disagreements"
    assert "risk_rank" not in json.dumps(result) and "model_top_reason" not in json.dumps(result)


def test_full_audit_matches_tv5_functions(evidence):
    engine, _, _, _ = evidence
    audits(evidence)
    result = engine.audit_progress()
    audit = module._dependencies()[0]
    root = engine.results_dir / "audit"
    expected, disagreements = audit.compute_inter_annotator(audit.load_audit_csv(root / "audit_reviewer_tv5.csv"), audit.load_audit_csv(root / "audit_reviewer_tv1.csv"))
    assert result["agreement"] == expected
    assert len(result["disagreements"]) == len(disagreements)
    assert result["real_error_metrics"] == audit.evaluate_real_errors(audit.load_audit_csv(root / "audit_consensus.csv"), engine._json("audit/audit_sample_250.json", "sample"))
    assert result["next_step"] == "complete"


def test_complete_audit_sheet_summaries_and_evidence_limits(evidence):
    engine, samples, _, _ = evidence
    audits(evidence, consensus=False)
    rows = audit_rows(samples)
    rows[1]["error_count"] = "4"
    rows[1]["has_critical_error"] = "1"
    write_csv(engine.results_dir / "audit/audit_reviewer_tv5.csv", rows)
    result = engine.audit_progress()
    assert result["status"] == "ok"
    tv5, tv1 = result["sheets"]["tv5"], result["sheets"]["tv1"]
    assert (tv5["error_images"], tv5["error_total"], tv5["critical_images"]) == (125, 128, 1)
    assert tv5["primary_type_counts"] == {"OK": 125, "MISSING": 125}
    assert (tv1["error_images"], tv1["error_total"], tv1["critical_images"]) == (126, 126, 0)
    assert tv1["primary_type_counts"] == {"OK": 124, "MISSING": 126}
    assert result["real_error_metrics"] is None
    assert result["real_error_metrics_blocked_reason"] == "consensus_incomplete"
    assert module._AUDIT_LIMIT in result["limitations"]
    assert module._AUDIT_RANK_LIMIT in result["limitations"]


@pytest.mark.parametrize("complete,consensus", [(False, False), (True, False), (True, True)])
def test_validated_audit_summary_gate(monkeypatch, complete, consensus):
    engine = EvaluationTools()
    samples = [{"image_id": f"test-only-summary-{i}", "blind_order": i + 1} for i in range(250)]
    sample = {"samples": samples, "seed": 1, "total_test_population": 6655, "total_audit_sample": 250, "tiers": {}, "distributions": {}}
    records = {}
    for name in ("tv5", "tv1"):
        records[name] = {row["image_id"]: {**row, "has_real_error": int(i % 2 == 1 or (name == "tv1" and i == 0)), "error_count": int(i % 2 == 1 or (name == "tv1" and i == 0)), "has_critical_error": 0, "primary_error_type": "MISSING" if i % 2 == 1 or (name == "tv1" and i == 0) else "OK", "all_error_types": [], "notes": "TEST ONLY"} for i, row in enumerate(samples)}
    records["audit_consensus"] = records["tv1"]
    def sheet(name, sample):
        key = name.removeprefix("audit_reviewer_")
        ready = key == "tv5" or (key == "tv1" and complete) or (key == "audit_consensus" and consensus)
        count = 250 if ready else 249 if key == "tv1" else 0
        return {"exists": key != "audit_consensus" or consensus, "complete": ready, "completed": count, "total_expected": 250, "invalid_count": 0, "invalid_rows": []}, records.get(key, {})
    monkeypatch.setattr(engine, "_json", lambda *args: sample)
    monkeypatch.setattr(engine, "_audit_sheet", sheet)
    if consensus:
        from types import SimpleNamespace
        audit, pilot, test = module._dependencies()
        monkeypatch.setattr(module, "_dependencies", lambda: (SimpleNamespace(compute_inter_annotator=audit.compute_inter_annotator, evaluate_real_errors=lambda *args: {"n_audited_consensus": 250}), pilot, test))
    result = engine.audit_progress()
    assert result["status"] == "ok"
    for name, count in (("tv5", 125), ("tv1", 126)):
        actual = result["sheets"][name]
        if complete:
            assert (actual["error_images"], actual["error_total"], actual["critical_images"]) == (count, count, 0)
            assert actual["primary_type_counts"] == {"OK": 250 - count, "MISSING": count}
        else:
            assert not {"error_images", "error_total", "critical_images", "primary_type_counts"} & actual.keys()
    if complete:
        expected, _ = module._dependencies()[0].compute_inter_annotator(records["tv5"], records["tv1"])
        assert result["agreement"] == expected
        assert result["next_step"] == ("complete" if consensus else "resolve_disagreements")
    else:
        assert result["agreement"] is None
    if consensus:
        assert result["sheets"]["consensus"]["error_images"] == 126
        assert result["sheets"]["consensus"]["error_total"] == 126
        assert result["real_error_metrics"] == {"n_audited_consensus": 250}
    else:
        assert result["real_error_metrics"] is None


@pytest.mark.parametrize("next_step", ["resolve_disagreements", "finish_consensus"])
def test_report_audit_has_summaries_and_next_step(monkeypatch, next_step):
    engine = EvaluationTools()
    audit = {"sample": {"total_audit_sample": 250, "seed": 1, "total_test_population": 6655, "tiers": {}}, "sheets": {"tv5": {"exists": True, "completed": 250, "total_expected": 250, "error_images": 34, "error_total": 37, "critical_images": 0}, "tv1": {"exists": True, "completed": 250, "total_expected": 250, "error_images": 52, "error_total": 85, "critical_images": 0}, "consensus": {"exists": False}}, "agreement": {"binary_cohen_kappa": 0.499, "primary_type_cohen_kappa": 0.3, "binary_agreement_pct": 85.6, "num_disagreements": 39}, "real_error_metrics": None, "next_step": next_step}
    monkeypatch.setattr(engine, "audit_progress", lambda: audit)
    monkeypatch.setattr(engine, "pilot_progress", lambda: {"complete": False, "results": None})
    result = engine.evaluation_report()
    assert result["status"] == "ok"
    section = result["report_markdown"].split("## 6. Audit lỗi thật", 1)[1].split("## 7.", 1)[0]
    assert "TV5: 34 ảnh có lỗi / 37 lỗi" in section
    assert "TV1: 52 ảnh có lỗi / 85 lỗi" in section
    assert "Kappa nhị phân 0,50" in section
    assert "đồng thuận 85,60%" in section
    assert "bất đồng 39 ảnh" in section
    assert "hai phiếu TV5 và TV1 nhóm đã chốt" in section
    assert module._AUDIT_RANK_LIMIT in section
    assert "điền đủ 250 dòng hợp lệ trong bảng chốt chung" in section
    if next_step == "resolve_disagreements":
        assert "giải quyết bất đồng" in section
    else:
        assert "giải quyết bất đồng" not in section
    assert "hoàn thành hai bảng độc lập" not in section
    assert "TV5 và TV1 hoàn thành độc lập" not in section
    assert "Tỷ lệ bắt lỗi thật chưa có vì chưa có bảng chốt chung" in section


@pytest.mark.parametrize("recall_met,lift_met", [(False, False), (True, False), (False, True), (True, True)])
def test_report_complete_consensus_uses_image_kpi_flags(monkeypatch, finalized_audit, recall_met, lift_met):
    engine = EvaluationTools()
    finalized_audit["real_error_metrics"].update(kpi_real_recall20_ge_40pct=recall_met, kpi_real_lift20_ge_2x=lift_met)
    monkeypatch.setattr(engine, "audit_progress", lambda: finalized_audit)
    monkeypatch.setattr(engine, "pilot_progress", lambda: {"complete": False, "results": None})
    report = engine.evaluation_report()
    assert report["status"] == "ok"
    assert report["pending_sections"] == ["pilot"]
    section = report["report_markdown"].split("## 6.", 1)[1].split("## 7.", 1)[0]
    assert "Bảng chốt chung: 53/250 ảnh có lỗi, 78 lỗi; đã hoàn tất" in section
    assert "Recall ảnh 30,66%, Lift ảnh 1,53; Recall sự kiện 41,44%" in section
    expected = "đạt" if recall_met and lift_met else "chưa đạt"
    assert f"KPI ảnh @20% (Recall ≥ 40,00%, Lift ≥ 2,00): {expected};" in section
    assert "Recall sự kiện không dùng để đánh giá KPI ảnh" in section
    assert "hai phiếu TV5 và TV1 nhóm đã chốt" in section
    assert module._AUDIT_RANK_LIMIT in section
    assert "chưa có bảng chốt chung" not in section.lower()
    assert "Bước tiếp theo" not in section
    assert "| Recall ảnh @20% (%) | 49,65 | 30,66 |" in section
    assert "| Recall sự kiện @20% (%) | 60,02 | 41,44 |" in section
    assert "| Lift ảnh @20% | 2,48 | 1,53 |" in section


@pytest.mark.parametrize("variation", ["mixed_case_types", "blank_all_types", "blank_clean_critical"])
def test_audit_accepts_tv5_supported_values(evidence, variation):
    engine, samples, _, _ = evidence
    audits(evidence)
    path = engine.results_dir / "audit/audit_reviewer_tv5.csv"
    rows = audit_rows(samples)
    if variation == "mixed_case_types":
        for row in rows:
            row["primary_error_type"] = row["primary_error_type"].lower()
            row["all_error_types"] = row["all_error_types"].capitalize()
    elif variation == "blank_all_types":
        for row in rows:
            row["all_error_types"] = ""
    else:
        for row in rows:
            if row["has_real_error"] == "0":
                row["has_critical_error"] = ""
    write_csv(path, rows)
    result = engine.audit_progress()
    audit = module._dependencies()[0]
    expected, _ = audit.compute_inter_annotator(audit.load_audit_csv(path), audit.load_audit_csv(path.parent / "audit_reviewer_tv1.csv"))
    assert result["sheets"]["tv5"]["complete"] is True
    assert result["sheets"]["tv5"]["invalid_count"] == 0
    assert result["agreement"] == expected


def test_error_rows_still_require_valid_critical_flag(evidence):
    engine, samples, _, _ = evidence
    rows = audit_rows(samples)
    rows[1]["has_critical_error"] = ""
    write_csv(engine.results_dir / "audit/audit_reviewer_tv5.csv", rows)
    result = engine.audit_progress()
    assert result["sheets"]["tv5"]["complete"] is False
    assert {"blind_order": 2, "issue_code": "invalid_has_critical_error"} in result["sheets"]["tv5"]["invalid_rows"]


@pytest.mark.parametrize("field,value,code", [("has_real_error", "2", "invalid_has_real_error"), ("primary_error_type", "CLASS", "invalid_primary_error_type"), ("all_error_types", "SECRET", "invalid_all_error_types"), ("has_critical_error", "2", "invalid_has_critical_error"), ("error_count", "1", "invalid_error_count"), ("blind_order", "9", "invalid_blind_order"), ("image_id", "test-only-outside", "image_not_in_sample")])
def test_invalid_audit_rows_do_not_echo_values(evidence, field, value, code):
    engine, samples, _, _ = evidence
    rows = audit_rows(samples)
    rows[0][field] = value
    write_csv(engine.results_dir / "audit/audit_reviewer_tv5.csv", rows)
    result = engine.audit_progress()
    assert code in {r["issue_code"] for r in result["sheets"]["tv5"]["invalid_rows"]}
    assert all(set(r) == {"blind_order", "issue_code"} for r in result["sheets"]["tv5"]["invalid_rows"])
    assert result["next_step"] == "fix_invalid_rows"


def test_audit_duplicate_bom_delimiter_columns_and_cap(evidence):
    engine, samples, _, _ = evidence
    audits(evidence)
    path = engine.results_dir / "audit/audit_reviewer_tv5.csv"
    write_csv(path, audit_rows(samples), bom=True)
    assert engine.audit_progress()["agreement"] is not None
    write_csv(path, audit_rows(samples), delimiter=";")
    assert engine.audit_progress()["sheets"]["tv5"]["code"] == "unsupported_format"
    write_csv(path, [{"image_id": "test-only"}])
    assert engine.audit_progress()["sheets"]["tv5"]["code"] == "missing_columns"
    write_csv(path, audit_rows(samples) + audit_rows(samples))
    result = engine.audit_progress()
    assert len(result["sheets"]["tv5"]["invalid_rows"]) == 30
    assert result["sheets"]["tv5"]["completed"] == 0
    assert result["agreement"] is None


def test_consensus_invalid_gates_only_real_metrics(evidence):
    engine, samples, _, _ = evidence
    audits(evidence)
    rows = audit_rows(samples)
    rows[1]["error_count"] = "0"
    write_csv(engine.results_dir / "audit/audit_consensus.csv", rows)
    result = engine.audit_progress()
    assert result["agreement"] is not None
    assert result["real_error_metrics"] is None
    assert result["next_step"] == "fix_invalid_rows"


def test_pilot_absent_partial_full_matches_tv5(evidence, tmp_path):
    engine, _, _, _ = evidence
    assert engine.pilot_progress()["results"] is None
    pilot_logs(evidence, 3)
    assert engine.pilot_progress()["results"] is None
    manifest = pilot_logs(evidence)
    result = engine.pilot_progress()
    assert result["status"] == "ok" and result["complete"] is True
    assert all(s["images_timed"] == 30 for s in result["sessions"])
    assert "has_injected_error" not in json.dumps(result)
    path = engine.results_dir / "pilot_logs/pilot_manifest.csv"
    write_csv(path, manifest, bom=True)
    assert engine.pilot_progress()["results"] == result["results"]
    write_csv(path, manifest)
    expected = module._dependencies()[1].evaluate_pilot(path, assignment_json=path.parent / "pilot_assignment.json", test_eval_json=engine.results_dir / "evaluation/test_evaluation_summary.json", output_dir=tmp_path / "test-only-output")
    expected["empirical_economic_model"] = [{**row, "evidence_scope": "injected_errors_upper_bound", "timing_evidence_scope": "pilot_observation"} for row in expected["empirical_economic_model"]]
    assert result["results"] == expected


def test_pilot_zero_duration_and_unknown_actions(evidence):
    engine, _, _, manifest = evidence
    pilot_logs(evidence)
    path = engine.results_dir / "pilot_logs" / manifest[0]["csv_file"]
    rows = module._csv(path, {"image_id"})
    rows[0]["duration_ms"] = "0"
    rows[1]["action"] = "OPEN"
    rows[1]["duration_ms"] = "0"
    rows.append({**rows[2], "duration_ms": "0"})
    write_csv(path, rows)
    result = engine.pilot_progress()
    assert result["complete"] is False and result["results"] is not None
    session = result["sessions"][0]
    assert session["images_timed"] == 28
    assert session["zero_duration_images"] == [rows[0]["image_id"]]
    assert len(session["missing_image_ids"]) == 2


def test_pilot_outside_duplicate_and_traversal(evidence):
    engine, _, _, manifest = evidence
    pilot_logs(evidence)
    root = engine.results_dir / "pilot_logs"
    path = root / manifest[0]["csv_file"]
    rows = module._csv(path, {"image_id"})
    write_csv(path, [*rows, {**rows[0], "image_id": "test-only-outside"}])
    assert engine.pilot_progress()["results_blocked_reason"] == "logs_contain_other_images"
    write_csv(path, rows)
    second = root / manifest[1]["csv_file"]
    write_csv(second, [{**r, "session_id": "1"} for r in module._csv(second, {"image_id"})])
    assert engine.pilot_progress()["results_blocked_reason"] == "duplicate_session_id"
    manifest[0]["csv_file"] = "../test-only-escape.csv"
    write_csv(root / "pilot_manifest.csv", manifest)
    assert engine.pilot_progress()["code"] == "pilot_path_outside_results"


def test_pilot_template_bom_unreadable_and_invalid_manifest(evidence):
    engine, _, _, manifest = evidence
    pilot_logs(evidence)
    root = engine.results_dir / "pilot_logs"
    write_csv(root / "pilot_manifest_template.csv", manifest, bom=True)
    first = root / manifest[0]["csv_file"]
    rows = module._csv(first, {"image_id"})
    write_csv(first, rows, bom=True)
    assert engine.pilot_progress()["complete"] is True
    write_csv(first, [{"image_id": "test-only"}])
    result = engine.pilot_progress()
    assert result["results"] is None and result["sessions"][0]["code"] == "pilot_log_unreadable"
    manifest[0]["csv_file"] = str(engine.results_dir.parent / "test-only-escape.csv")
    write_csv(root / "pilot_manifest_template.csv", manifest)
    assert engine.pilot_progress()["code"] == "pilot_path_outside_results"
    write_csv(root / "pilot_manifest.csv", manifest[:5])
    assert engine.pilot_progress()["code"] == "invalid_pilot_manifest"


def test_full_tools_leave_result_files_unchanged(evidence):
    engine, _, _, _ = evidence
    audits(evidence)
    pilot_logs(evidence)
    def hashes():
        return {str(p.relative_to(engine.results_dir)): hashlib.sha256(p.read_bytes()).hexdigest() for p in engine.results_dir.rglob("*") if p.is_file()}
    before = hashes()
    for name in EVALUATION_TOOL_NAMES:
        assert getattr(engine, name)()["status"] == "ok"
    assert hashes() == before


def test_report_pending_and_completed(evidence):
    engine, _, _, _ = evidence
    pending = engine.evaluation_report()
    assert pending["file_name"] == "bao-cao-tv5-nhap.md"
    assert {"pilot", "audit_real", "audit_agreement"} <= set(pending["pending_sections"])
    assert "60,02" in pending["report_markdown"] and "Chưa có dữ liệu" in pending["report_markdown"]
    assert "giới hạn trên" in pending["report_markdown"]
    audits(evidence)
    pilot_logs(evidence)
    report = engine.evaluation_report()
    assert report["pending_sections"] == []
    assert report == engine.evaluation_report()


@pytest.mark.parametrize("complete", [False, True])
def test_report_tables_and_facts_are_separated(evidence, complete):
    engine, _, _, _ = evidence
    if complete:
        audits(evidence)
        pilot_logs(evidence)
    result = engine.evaluation_report()
    assert result["status"] == "ok"
    lines = result["report_markdown"].splitlines()
    for index, line in enumerate(lines):
        if line.startswith("|"):
            assert index == 0 or not lines[index - 1] or lines[index - 1].startswith("|")
            assert index == len(lines) - 1 or not lines[index + 1] or lines[index + 1].startswith("|")
    markdown = result["report_markdown"]
    assert "Chế độ chuẩn (risk)" in markdown
    assert "Chế độ an toàn (safety)" in markdown
    assert "Bảng chốt chung" in markdown if complete else "Chưa có bảng chốt chung" in markdown
    assert "consensus" not in markdown
    assert "1049,5;" in markdown
    assert "1575." in markdown
    assert "1049,50" not in markdown and "1575,00" not in markdown
    assert "60,02%" in markdown and "Lift 3,00" in markdown
    assert any(line.startswith("- Chế độ chuẩn") for line in lines)
    if complete:
        assert "- Tuần tự (không gợi ý):" in markdown
        assert "- Hàng đợi ưu tiên:" in markdown
        assert "SEQUENTIAL" not in markdown and "PRIORITY" not in markdown
    else:
        assert "| Chưa có dữ liệu |" in markdown


def test_missing_corrupt_and_dependencies(tmp_path, monkeypatch):
    engine = EvaluationTools(tmp_path)
    assert engine.evaluation_results()["code"] == "test_summary_missing"
    write_json(tmp_path / "evaluation/test_evaluation_summary.json", {})
    assert engine.evaluation_results()["code"] == "test_summary_corrupt"
    (tmp_path / "evaluation/test_evaluation_summary.json").write_text('{"x":NaN}', encoding="utf-8")
    assert engine.evaluation_results()["code"] == "test_summary_corrupt"
    assert engine.audit_progress()["code"] == "audit_sample_missing"
    monkeypatch.setattr(module, "_MODULES", None)
    def fail(name):
        raise ImportError(name)
    monkeypatch.setattr(module.importlib, "import_module", fail)
    assert engine.evaluation_results()["code"] == "evaluation_dependencies_missing"


def test_evaluation_scope_rejects_session_tools_and_dispatches(evidence, monkeypatch):
    monkeypatch.setenv("T021_RESULTS_DIR", str(evidence[0].results_dir))
    context = parse_snapshot_payload({"scope": "evaluation"})
    engine = AgentTools(context=context)
    assert engine.images == {} and len(TOOL_NAMES) == 10
    for tool in set(TOOL_NAMES) - set(EVALUATION_TOOL_NAMES):
        with pytest.raises(ToolInputError, match="session_required"):
            engine.run(tool, {})
    for tool in EVALUATION_TOOL_NAMES:
        assert engine.run(tool, {})["status"] == "ok"
    with pytest.raises(ToolInputError, match="unknown_argument"):
        engine.run("evaluation_results", {"path": "bad"})
    with pytest.raises(ContextError, match="blind_session_forbidden"):
        parse_snapshot_payload({"scope": "evaluation", "blind": True})


def test_evaluation_adapter_and_mcp_without_queue(evidence, monkeypatch):
    from agent import mcp_server
    monkeypatch.setenv("T021_RESULTS_DIR", str(evidence[0].results_dir))
    adapter = AdapterService(adapter_key="test-only", queue_path="test-only-absent.json")
    status, result = adapter.execute({"tool": "evaluation_results", "arguments": {}, "context_token": "testOnlyEvaluationToken12345678", "request_id": "test-only", "snapshot": {"scope": "evaluation"}}, "test-only")
    assert status == 200 and result["result"]["status"] == "ok"
    monkeypatch.setattr(mcp_server, "_resolve_mcp_context", lambda _: parse_snapshot_payload({"scope": "evaluation"}))
    reported = []
    monkeypatch.setattr(mcp_server, "report_tool", lambda *args, **kwargs: reported.append(args))
    assert mcp_server.evaluation_results("test-only")["status"] == "ok"
    assert reported[0][0] == "evaluation_results"


@pytest.mark.parametrize("name,args", [("evaluation_results", {"topic": "bad"}), ("audit_progress", {"disagreement_limit": 0}), ("audit_progress", {"disagreement_limit": 251}), ("audit_progress", {"disagreement_limit": 2.5})])
def test_other_invalid_arguments(evidence, name, args):
    with pytest.raises(ToolInputError):
        getattr(evidence[0], name)(**args)


def test_real_results_read_only_and_strict_json():
    root = ROOT / "results"
    def hashes():
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
    before = hashes()
    engine = EvaluationTools(root)
    for tool in EVALUATION_TOOL_NAMES:
        result = getattr(engine, tool)()
        assert result["status"] == "ok"
        json.dumps(result, allow_nan=False)
    assert engine.economic_tradeoff(budget_percent=20)["time_saved_pct"] == 70.76
    markdown = engine.evaluation_report()["report_markdown"]
    assert "Tầng Đầu 20%" in markdown
    assert "Tầng Giữa 20–50%" in markdown
    assert "Tầng Đuôi 50–100%" in markdown
    assert "1049,5;" in markdown and "1575." in markdown
    assert "consensus" not in markdown
    lines = markdown.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("|"):
            assert not lines[index - 1] or lines[index - 1].startswith("|")
            assert not lines[index + 1] or lines[index + 1].startswith("|")
    assert hashes() == before
