from __future__ import annotations

import csv
import functools
import importlib
import io
import json
import math
import os
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path
from typing import Any

_LOCK = threading.RLock()
_MODULES = None
_METHODS = {
    "risk": "LightGBM V7.4 (Risk)",
    "safety": "LightGBM V7.4 (Safety)",
    "baseline3": "Baseline 3: Single-Model Conf (Fold 0)",
    "baseline2": "Baseline 2: Scene Complexity",
    "random": "Baseline 1: Random",
}
_KS = (10, 20, 30, 50)
_TYPES = {"OK", "MISSING", "EXTRA", "CLASS", "LOOSE"}
_AUDIT_COLUMNS = {"blind_order", "image_id", "has_real_error", "primary_error_type", "all_error_types", "has_critical_error", "error_count", "notes"}
_SKIP_ACTIONS = {"OPEN", "NAVIGATE", "LOAD", "UNDO", "UNDO_RESULT", "SKIPPED"}
_INJECTED = "Các số đo trên lỗi cài là giới hạn trên; chưa thay thế audit lỗi thật."
_AUDIT_LIMIT = "Audit phải dùng nhãn gốc BDD100K; hàng đợi trong web chứa lỗi cài."
_AUDIT_RANK_LIMIT = "Thứ hạng ảnh được tính trên nhãn đã cài lỗi nên tỷ lệ bắt lỗi thật tính từ thứ hạng này bị lệch."
_PILOT_LIMIT = "Pilot chỉ là quan sát ban đầu, chưa khẳng định ý nghĩa thống kê. Tắt Luna trong pilot vì giao thức không bao gồm Luna."
_ECON_LIMIT = "Recall được đo trên toàn bộ hàng đợi test 6655 ảnh, không phải phạm vi công việc của một reviewer."


class _EvidenceError(ValueError):
    pass


def _dependencies():
    global _MODULES
    with _LOCK:
        if _MODULES is None:
            location = str(Path(__file__).resolve().parents[1] / "evaluation")
            if location not in sys.path:
                sys.path.insert(0, location)
            _MODULES = tuple(importlib.import_module(name) for name in ("evaluate_audit", "evaluate_pilot", "evaluate_test"))
    return _MODULES


def preload_dependencies():
    return _dependencies()


def _strict(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): _strict(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_strict(v) for v in value]
    return value


def _tool(scope, limitations):
    def decorate(method):
        @functools.wraps(method)
        def wrapped(self, *args, **kwargs):
            base = {"status": "ok", "tool": method.__name__, "evidence_scope": scope, "limitations": list(limitations)}
            try:
                base.update(method(self, *args, **kwargs))
            except (ImportError, ModuleNotFoundError):
                base.update(status="unavailable", code="evaluation_dependencies_missing")
            except _EvidenceError as exc:
                base.update(status="insufficient_evidence", code=str(exc))
            except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError, RuntimeError, csv.Error) as exc:
                from .tools import ToolInputError
                if isinstance(exc, ToolInputError):
                    raise
                code = {"evaluation_results": "test_summary_corrupt", "economic_tradeoff": "test_summary_corrupt", "audit_progress": "audit_sample_corrupt", "pilot_progress": "pilot_assignment_corrupt", "evaluation_report": "report_evidence_corrupt"}[method.__name__]
                base.update(status="insufficient_evidence", code=code)
            return _strict(base)
        return wrapped
    return decorate


def _validate(value, name, minimum, maximum, integer=False, exclusive=False):
    from .tools import ToolInputError
    if isinstance(value, bool) or not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value)) or (integer and not isinstance(value, int)):
        raise ToolInputError("invalid_" + name)
    if value > maximum or value < minimum or (exclusive and value == minimum):
        raise ToolInputError("invalid_" + name)
    return value


def _csv(path, columns):
    try:
        content = path.read_text(encoding="utf-8-sig")
        reader = csv.DictReader(io.StringIO(content, newline=""))
        if not columns <= set(reader.fieldnames or []):
            raise _EvidenceError("unsupported_format" if ";" in content.splitlines()[0] else "missing_columns")
        rows = list(reader)
        if any(None in row or any(value is None for value in row.values()) for row in rows):
            raise _EvidenceError("unsupported_format")
        return rows
    except _EvidenceError:
        raise
    except (OSError, UnicodeError, csv.Error, IndexError) as exc:
        raise _EvidenceError("unreadable_file") from exc


class EvaluationTools:
    def __init__(self, results_dir=None):
        self.results_dir = Path(results_dir or os.environ.get("T021_RESULTS_DIR") or Path(__file__).resolve().parents[2] / "results").resolve()

    def _json(self, relative, code):
        try:
            value = json.loads((self.results_dir / relative).read_text(encoding="utf-8-sig"), parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except FileNotFoundError as exc:
            raise _EvidenceError(code + "_missing") from exc
        except (OSError, UnicodeError, ValueError) as exc:
            raise _EvidenceError(code + "_corrupt") from exc

    def _summary(self):
        summary = self._json("evaluation/test_evaluation_summary.json", "test_summary")
        try:
            for name in _METHODS.values():
                for level in ("event_level", "image_level"):
                    for k in _KS:
                        for metric in ("recall", "lift"):
                            value = summary["methods"][name][level][f"{metric}_at_{k}"]
                            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0 or (metric == "recall" and value > 1):
                                raise ValueError()
            for field in ("dataset", "h3_safety_vs_risk", "explanation_precision_injected", "leakage_check", "error_type_recall"):
                if not isinstance(summary[field], dict):
                    raise ValueError()
            dataset = summary["dataset"]
            for field in ("total_images", "total_injected_events", "erroneous_images_injected"):
                value = dataset[field]
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError()
            if dataset["total_images"] < 1 or dataset["erroneous_images_injected"] > dataset["total_images"]:
                raise ValueError()
        except (KeyError, TypeError, ValueError) as exc:
            raise _EvidenceError("test_summary_corrupt") from exc
        return summary

    @_tool("injected_errors_upper_bound", [_INJECTED])
    def evaluation_results(self, topic="overview"):
        from .tools import ToolInputError
        if not isinstance(topic, str) or topic not in {"overview", "recall", "error_types", "safety", "explanation", "leakage"}:
            raise ToolInputError("invalid_topic")
        _dependencies()
        s = self._summary()
        methods = {}
        for key, name in _METHODS.items():
            methods[key] = {"name": name}
            for level in ("event_level", "image_level"):
                m = s["methods"][name][level]
                methods[key][level] = [{"budget_percent": k, "recall_pct": round(m[f"recall_at_{k}"] * 100, 2), "lift": round(m[f"lift_at_{k}"], 2)} for k in _KS]
        h = s["h3_safety_vs_risk"]
        safety = {}
        for mode in ("risk", "safety"):
            safety[mode] = {
                "critical_recall_pct": {str(k): round(h[mode + "_mode"]["critical_class_recall"][f"k_{k}"] * 100, 2) for k in _KS},
                "near_critical_recall_pct": {str(k): round(h[mode + "_mode"]["near_critical_recall"][f"k_{k}"] * 100, 2) for k in _KS},
                "critical_ranks": h["critical_error_rank"][mode + "_mode"],
                "near_critical_ranks": h["near_critical_error_rank"][mode + "_mode"],
            }
        safety["limitations"] = ["Nhóm lỗi person/rider ở gần chỉ có n=9, quá nhỏ để khái quát."]
        ex = s["explanation_precision_injected"]
        explanation = {"precision_pct": round(ex["explanation_precision_on_matched"] * 100, 2), "box_precision_pct": round(ex["box_error_precision_at_threshold"] * 100, 2), "flagged_boxes": ex["flagged_non_ok_boxes"], "matched_boxes": ex["matched_injected_error_boxes"], "exact_matches": ex["exact_reason_matches"], "by_type": {key: {"precision_pct": round(value["explanation_precision"] * 100, 2), "matched": value["matched_true_errors"], "exact_matches": value["exact_matches"]} for key, value in ex["by_predicted_status"].items()}}
        error_types = {key: {("count" if field == "count" else field + "_pct"): (value if field == "count" else round(value * 100, 2)) for field, value in row.items()} for key, row in s["error_type_recall"].items()}
        if topic == "recall":
            return {"methods": methods}
        if topic == "error_types":
            return {"error_types": error_types}
        if topic == "safety":
            delta = (s["methods"][_METHODS["safety"]]["event_level"]["recall_at_20"] - s["methods"][_METHODS["risk"]]["event_level"]["recall_at_20"]) * 100
            return {"safety": safety, "methods": {key: methods[key] for key in ("risk", "safety")}, "overall_event_recall20_delta_points": round(delta, 2), "limitations": [_INJECTED, *safety["limitations"]]}
        if topic == "explanation":
            return {"explanation": explanation}
        if topic == "leakage":
            return {"leakage": s["leakage_check"]}
        baseline = max(("baseline3", "baseline2", "random"), key=lambda key: methods[key]["event_level"][1]["recall_pct"])
        gap = (s["methods"][_METHODS["risk"]]["event_level"]["recall_at_20"] - s["methods"][_METHODS[baseline]]["event_level"]["recall_at_20"]) * 100
        dataset = {k: v for k, v in s["dataset"].items() if k in {"split", "total_images", "total_injected_events", "erroneous_images_injected"}}
        return {"dataset": dataset, "methods": {k: methods[k] for k in ("risk", "safety")}, "image_recall20_pct": methods["risk"]["image_level"][1]["recall_pct"], "best_baseline20": {"method": baseline, **methods[baseline]["event_level"][1]}, "baseline_gap_points": round(gap, 2), "safety": safety, "explanation": explanation, "leakage": s["leakage_check"]}

    @_tool("injected_errors_upper_bound", [_INJECTED, _ECON_LIMIT])
    def economic_tradeoff(self, budget_percent=None, budget_hours=None, ranking="risk", image_count=None, error_rate_percent=None, seconds_clean=None, seconds_error=None):
        from .tools import ToolInputError
        if budget_percent is not None and budget_hours is not None:
            raise ToolInputError("conflicting_budgets")
        if not isinstance(ranking, str) or ranking not in _METHODS:
            raise ToolInputError("invalid_ranking")
        if budget_percent is not None:
            _validate(budget_percent, "budget_percent", 1, 100)
        if budget_hours is not None:
            _validate(budget_hours, "budget_hours", 0, 10000, exclusive=True)
        assumptions = []
        values = []
        for name, supplied, default, low, high, integer, exclusive in (
            ("image_count", image_count, 6655, 1, 1000000, True, False),
            ("error_rate_percent", error_rate_percent, 15, 0.1, 100, False, False),
            ("seconds_clean", seconds_clean, 10, 0, 3600, False, True),
            ("seconds_error", seconds_error, 30, 0, 3600, False, True),
        ):
            value = default if supplied is None else _validate(supplied, name, low, high, integer, exclusive)
            assumptions.append({"name": name, "value": value, "source": "tv5_report_assumption" if supplied is None else "user_supplied"})
            values.append(value)
        n, p, clean, error = values
        _, _, test = _dependencies()
        m = self._summary()["methods"][_METHODS[ranking]]["event_level"]
        points = [(0, 0), *((k, m[f"recall_at_{k}"]) for k in _KS), (100, 1)]

        def recall(k):
            for (a, x), (b, y) in zip(points, points[1:]):
                if a <= k <= b:
                    return x + (y - x) * (k - a) / (b - a)
            return 1.0

        def raw(k):
            return test.compute_economic_table({k / 100: recall(k)}, p / 100, clean, error, n_images=n)[0]

        def row(k, hours_budget=False):
            r = raw(k)
            return {"budget_percent": round(k, 2 if hours_budget else 6), "selected_images": math.floor(n * k / 100) if hours_budget else math.ceil(n * k / 100), "caught_errors_pct": round(recall(k) * 100, 2), "missed_errors_pct": round(r["remaining_errors_pct"], 2), "lift": round(r["lift_at_k"], 2), "hours_selected": round(r["t_prior_sec_per_1000"] / 3600, 2), "hours_full": round(r["t_full_sec_per_1000"] / 3600, 2), "time_saved_pct": round(r["time_saved_pct"], 2), "recall_interpolated": not any(math.isclose(k, point, abs_tol=1e-7) for point in (*_KS, 100))}

        table = [row(k) for k in (*_KS, 100)]
        result = {"ranking": ranking, "recall_level": "event", "assumptions": assumptions, "table": table}
        if budget_hours is not None:
            low, high = 0.0, 100.0
            for _ in range(80):
                middle = (low + high) / 2
                if raw(middle)["t_prior_sec_per_1000"] <= budget_hours * 3600:
                    low = middle
                else:
                    high = middle
            budget_percent = 100.0 if raw(100)["t_prior_sec_per_1000"] <= budget_hours * 3600 else low
            result["budget_hours"] = budget_hours
        if budget_percent is not None:
            result.update(row(budget_percent, hours_budget=budget_hours is not None))
        return result

    def _audit_sheet(self, name, sample):
        path = self.results_dir / "audit" / (name + ".csv")
        ids = {r["image_id"]: r["blind_order"] for r in sample["samples"]}
        result = {"file_name": path.name, "exists": path.is_file(), "total_expected": 250, "completed": 0, "remaining": 250, "invalid_rows": [], "invalid_count": 0, "complete": False}
        issues = []
        records = {}
        if not path.is_file():
            result["code"] = "audit_file_missing"
            return result, records
        try:
            rows = _csv(path, _AUDIT_COLUMNS)
        except _EvidenceError as exc:
            result["code"] = str(exc)
            return result, records
        seen = set()
        duplicates = {row["image_id"].strip() for row in rows if sum(other["image_id"].strip() == row["image_id"].strip() for other in rows) > 1}
        valid_rows = []
        for row in rows:
            iid = row["image_id"].strip()
            order = ids.get(iid)
            problems = []
            if iid not in ids:
                problems.append("image_not_in_sample")
            if iid in duplicates:
                problems.append("duplicate_image_id")
            seen.add(iid)
            if order is not None and row["blind_order"].strip() != str(order):
                problems.append("invalid_blind_order")
            has = row["has_real_error"].strip()
            if has:
                primary = row["primary_error_type"].strip().upper()
                types = [v.strip().upper() for v in row["all_error_types"].split(";") if v.strip()]
                if has == "1" and not types:
                    types = [primary]
                count = row["error_count"].strip()
                if has not in {"0", "1"}:
                    problems.append("invalid_has_real_error")
                if primary not in _TYPES or (has == "0" and primary != "OK") or (has == "1" and primary == "OK"):
                    problems.append("invalid_primary_error_type")
                if (count and (not count.isascii() or not count.isdigit())) or (has == "0" and count not in {"", "0"}) or (has == "1" and (not count.isdigit() or int(count) < 1)):
                    problems.append("invalid_error_count")
                if any(t not in _TYPES - {"OK"} for t in types) or (has == "1" and primary not in types) or (has == "0" and types):
                    problems.append("invalid_all_error_types")
                critical = row["has_critical_error"].strip()
                if has == "0" and not critical:
                    critical = "0"
                if critical not in {"0", "1"}:
                    problems.append("invalid_has_critical_error")
                row = {**row, "primary_error_type": primary, "all_error_types": ";".join(types), "has_critical_error": critical}
            issues.extend({"blind_order": order, "issue_code": code} for code in problems)
            if has and not problems:
                valid_rows.append(row)
        issues.extend({"blind_order": order, "issue_code": "missing_image_id"} for iid, order in ids.items() if iid not in seen)
        result.update(completed=len(valid_rows), remaining=250 - len(valid_rows), invalid_rows=issues[:30], invalid_count=len(issues))
        result["complete"] = len(valid_rows) == 250 and not issues
        if result["complete"]:
            audit, _, _ = _dependencies()
            with tempfile.TemporaryDirectory() as temp:
                normalized = Path(temp) / "audit.csv"
                with normalized.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=sorted(_AUDIT_COLUMNS))
                    writer.writeheader()
                    writer.writerows({key: row[key] for key in _AUDIT_COLUMNS} for row in valid_rows)
                records = audit.load_audit_csv(normalized)
        return result, records

    @_tool("real_errors_audit", [_AUDIT_LIMIT, _AUDIT_RANK_LIMIT])
    def audit_progress(self, disagreement_limit=20):
        _validate(disagreement_limit, "disagreement_limit", 1, 250, integer=True)
        sample = self._json("audit/audit_sample_250.json", "audit_sample")
        if len(sample.get("samples", [])) != 250 or len({r["image_id"] for r in sample["samples"]}) != 250:
            raise _EvidenceError("audit_sample_corrupt")
        if {r["blind_order"] for r in sample["samples"]} != set(range(1, 251)) or any(not isinstance(r["image_id"], str) or not r["image_id"] for r in sample["samples"]):
            raise _EvidenceError("audit_sample_corrupt")
        sheets, records = {}, {}
        for key, name in (("tv5", "audit_reviewer_tv5"), ("tv1", "audit_reviewer_tv1"), ("consensus", "audit_consensus")):
            sheets[key], records[key] = self._audit_sheet(name, sample)
        result = {"sample": {key: sample[key] for key in ("seed", "total_test_population", "total_audit_sample", "tiers", "distributions")}, "sheets": sheets, "agreement": None, "agreement_blocked_reason": "independent_audit_in_progress", "disagreements": [], "real_error_metrics": None, "real_error_metrics_blocked_reason": "independent_audit_in_progress"}
        independent = all(sheets[key]["complete"] for key in ("tv5", "tv1"))
        invalid = any(sheets[key]["invalid_count"] or sheets[key].get("code") not in {None, "audit_file_missing"} for key in ("tv5", "tv1"))
        if invalid:
            next_step = "fix_invalid_rows"
        elif not any(sheets[key]["exists"] for key in ("tv5", "tv1")):
            next_step = "start_reviews"
        else:
            next_step = "finish_reviews"
        if independent:
            for reviewer in ("tv5", "tv1", "consensus"):
                if not sheets[reviewer]["complete"]:
                    continue
                rows = list(records[reviewer].values())
                sheets[reviewer].update(error_images=sum(row["has_real_error"] for row in rows), error_total=sum(row["error_count"] for row in rows), critical_images=sum(row["has_critical_error"] for row in rows), primary_type_counts=dict(sorted(Counter(row["primary_error_type"] for row in rows).items())))
            audit, _, _ = _dependencies()
            agreement, disagreements = audit.compute_inter_annotator(records["tv5"], records["tv1"])
            result.update(agreement=agreement, agreement_blocked_reason=None, disagreements=[{key: value for key, value in row.items() if key not in {"tv5_notes", "tv1_notes"}} for row in disagreements[:disagreement_limit]], real_error_metrics_blocked_reason="consensus_incomplete")
            next_step = "resolve_disagreements" if disagreements else "finish_consensus"
            if sheets["consensus"]["invalid_count"] or sheets["consensus"].get("code") not in {None, "audit_file_missing"}:
                next_step = "fix_invalid_rows"
            if sheets["consensus"]["complete"]:
                result.update(real_error_metrics=audit.evaluate_real_errors(records["consensus"], sample), real_error_metrics_blocked_reason=None)
                next_step = "complete"
        result["next_step"] = next_step
        return result

    @_tool("pilot_observation", [_PILOT_LIMIT])
    def pilot_progress(self):
        assignment = self._json("pilot_logs/pilot_assignment.json", "pilot_assignment")
        root = (self.results_dir / "pilot_logs").resolve()
        schedule = assignment["schedule"]
        expected = []
        for reviewer in schedule:
            for order in (1, 2):
                entry = reviewer[f"session_{order}"]
                expected.append({"reviewer_id": reviewer["reviewer_id"], "session_order": str(order), "batch": entry["batch"], "mode": entry["mode"], "csv_file": entry["csv_filename"]})
        if len(expected) != 6 or len({r["reviewer_id"] for r in expected}) != 3 or assignment["batch_size"] != 30:
            raise _EvidenceError("pilot_assignment_corrupt")
        for reviewer in {r["reviewer_id"] for r in expected}:
            sessions = [r for r in expected if r["reviewer_id"] == reviewer]
            if {r["batch"] for r in sessions} != {"A", "B"} or {r["mode"] for r in sessions} != {"SEQUENTIAL", "PRIORITY"}:
                raise _EvidenceError("pilot_assignment_corrupt")
        manifest = root / "pilot_manifest.csv"
        source = manifest if manifest.exists() else root / "pilot_manifest_template.csv"
        rows = _csv(source, {"reviewer_id", "session_order", "batch", "mode", "csv_file"}) if source.exists() else expected
        key = lambda r: (r["reviewer_id"], str(r["session_order"]), r["batch"], r["mode"])
        if len(rows) != 6 or {key(r) for r in rows} != {key(r) for r in expected}:
            raise _EvidenceError("invalid_pilot_manifest")
        if set(assignment["batches"]) != {"A", "B"} or any(len(batch) != 30 or len({r["image_id"] for r in batch}) != 30 for batch in assignment["batches"].values()):
            raise _EvidenceError("pilot_assignment_corrupt")
        if {r["image_id"] for r in assignment["batches"]["A"]} & {r["image_id"] for r in assignment["batches"]["B"]}:
            raise _EvidenceError("pilot_assignment_corrupt")
        _, pilot, _ = _dependencies()
        sessions = []
        paths = []
        owners = {}
        for row in rows:
            path = (root / row["csv_file"].strip()).resolve()
            if not path.is_relative_to(root) or path == root:
                raise _EvidenceError("pilot_path_outside_results")
            if path in paths:
                raise _EvidenceError("duplicate_pilot_file")
            paths.append(path)
            batch = {r["image_id"]: int(r["has_injected_error"]) for r in assignment["batches"][row["batch"]]}
            session = {"reviewer": row["reviewer_id"], "order": int(row["session_order"]), "batch": row["batch"], "mode": row["mode"], "file_name": path.name, "exists": path.is_file(), "readable": False, "images_timed": 0, "images_missing": len(batch), "missing_image_ids": sorted(batch)[:30], "zero_duration_images": [], "outside_batch_images": 0, "duplicate_session_ids": []}
            try:
                logs = _csv(path, {"session_id", "image_id", "action", "duration_ms"})
                if any(not math.isfinite(float(r["duration_ms"] or 0)) for r in logs):
                    raise ValueError()
                with tempfile.TemporaryDirectory() as temp:
                    normalized = Path(temp) / "session.csv"
                    normalized.write_text(path.read_text(encoding="utf-8-sig"), encoding="utf-8")
                    parsed = pilot.parse_session_csv(normalized, batch)
                timed = {r["image_id"] for r in parsed}
                saved = {r["image_id"].strip() for r in logs if r["image_id"].strip() and r["action"].strip().upper() not in _SKIP_ACTIONS}
                zero = sorted((saved & set(batch)) - timed)
                for sid in {r["session_id"].strip() for r in logs if r["session_id"].strip()}:
                    owners.setdefault(sid, []).append(len(sessions))
                missing = sorted(set(batch) - timed)
                session.update(readable=True, images_timed=len(timed & set(batch)), images_missing=len(missing), missing_image_ids=missing[:30], zero_duration_images=zero[:30], outside_batch_images=len(saved - set(batch)))
            except (_EvidenceError, OSError, UnicodeError, ValueError, TypeError):
                session["code"] = "pilot_log_unreadable" if path.exists() else "pilot_log_missing"
            sessions.append(session)
        for sid, indices in owners.items():
            if len(indices) > 1:
                for index in indices:
                    sessions[index]["duplicate_session_ids"].append(sid)
        readable = all(s["readable"] for s in sessions)
        outside = any(s["outside_batch_images"] for s in sessions)
        duplicate = any(s["duplicate_session_ids"] for s in sessions)
        result = {"design": {"reviewers": 3, "batch_size": assignment["batch_size"], "design": assignment["design"], "schedule": [{k: v for k, v in r.items() if k != "csv_file"} for r in expected]}, "sessions": sessions, "complete": readable and not outside and not duplicate and all(s["images_missing"] == 0 for s in sessions), "results": None, "results_blocked_reason": "pilot_logs_pending"}
        if outside:
            result["results_blocked_reason"] = "logs_contain_other_images"
        elif duplicate:
            result["results_blocked_reason"] = "duplicate_session_id"
        elif readable:
            with _LOCK, tempfile.TemporaryDirectory() as temp:
                directory = Path(temp)
                normalized_rows = []
                for index, (row, path) in enumerate(zip(rows, paths)):
                    local = directory / f"session_{index}.csv"
                    local.write_text(path.read_text(encoding="utf-8-sig"), encoding="utf-8")
                    normalized_rows.append({**row, "csv_file": str(local)})
                local_manifest = directory / "manifest.csv"
                with local_manifest.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(normalized_rows[0]))
                    writer.writeheader()
                    writer.writerows(normalized_rows)
                result["results"] = pilot.evaluate_pilot(local_manifest, assignment_json=root / "pilot_assignment.json", test_eval_json=self.results_dir / "evaluation/test_evaluation_summary.json", output_dir=directory / "output")
                result["results"]["empirical_economic_model"] = [{**row, "evidence_scope": "injected_errors_upper_bound", "timing_evidence_scope": "pilot_observation"} for row in result["results"]["empirical_economic_model"]]
            result["results_blocked_reason"] = None
        if any(s["images_missing"] for s in sessions):
            result["limitations"] = [_PILOT_LIMIT, "Còn ảnh thiếu thời lượng dương; kết quả hiện tại chưa đủ cả sáu phiên."]
        return result

    @_tool("evaluation_report", [_INJECTED, _AUDIT_LIMIT, _AUDIT_RANK_LIMIT, _PILOT_LIMIT, _ECON_LIMIT])
    def evaluation_report(self):
        overview = self.evaluation_results()
        recall = self.evaluation_results("recall")
        types = self.evaluation_results("error_types")
        economy = self.economic_tradeoff()
        audit = self.audit_progress()
        pilot = self.pilot_progress()
        pending = []
        lines = ["# Báo cáo đánh giá TV5 — bản nháp", "", "Số đo lỗi cài là giới hạn trên. Lỗi thật được báo cáo riêng sau audit nhãn gốc BDD100K."]

        method_names = {"risk": "Chế độ chuẩn (risk)", "safety": "Chế độ an toàn (safety)", "baseline3": "Độ tin cậy một mô hình", "baseline2": "Độ phức tạp cảnh", "random": "Ngẫu nhiên"}
        tier_names = {"head_top20": "Đầu 20%", "mid_20_50": "Giữa 20–50%", "tail_50_100": "Đuôi 50–100%"}
        mode_names = {"SEQUENTIAL": "Tuần tự (không gợi ý)", "PRIORITY": "Hàng đợi ưu tiên"}

        def fmt(value, fixed=False):
            if value is None:
                return "Chưa có dữ liệu"
            if isinstance(value, float) or fixed:
                number = f"{value:.2f}"
                return (number if fixed else number.rstrip("0").rstrip(".")).replace(".", ",")
            return str(value)

        def missing(section, step):
            pending.append(section)
            lines.extend(["", "Chưa có dữ liệu. Bước tiếp theo: " + step + "."])

        def table(header, separator, rows):
            lines.extend(["", header, separator, *rows, ""])

        lines.extend(["", "## 1. Dữ liệu và rò rỉ", ""])
        if overview["status"] == "ok":
            lines.append(f"Test gồm {fmt(overview['dataset']['total_images'])} ảnh và {fmt(overview['dataset']['total_injected_events'])} sự kiện lỗi cài. Kiểm tra rò rỉ: " + ("không có giao nhau giữa các tập." if overview["leakage"].get("zero_leakage") else "chưa xác nhận không rò rỉ."))
        else:
            missing("data", "khôi phục test_evaluation_summary.json hợp lệ (" + overview.get("code", "unavailable") + ")")
        lines.extend(["", "## 2. Recall/Lift bốn đường và theo loại lỗi", "", "Bốn đường gồm chế độ chuẩn, độ tin cậy một mô hình, độ phức tạp cảnh và ngẫu nhiên. Chế độ an toàn được đối chiếu ở mục 3. Recall sự kiện khác Recall ảnh. Các số sau đo trên lỗi cài."])
        rows = []
        if recall["status"] == "ok":
            for key, method in recall["methods"].items():
                if key == "safety":
                    continue
                for event, image in zip(method["event_level"], method["image_level"]):
                    rows.append(f"| {method_names[key]} | {fmt(event['budget_percent'], True)} | {fmt(event['recall_pct'], True)} | {fmt(event['lift'], True)} | {fmt(image['recall_pct'], True)} | {fmt(image['lift'], True)} |")
        table("| Phương pháp | Ngân sách (%) | Recall sự kiện (%) | Lift sự kiện | Recall ảnh (%) | Lift ảnh |", "|---|---:|---:|---:|---:|---:|", rows)
        if recall["status"] != "ok":
            missing("recall", "khôi phục bản tổng hợp test hợp lệ")
        rows = [f"| {name} | {row['count']} | {fmt(row['risk_r20_pct'], True)}% | {fmt(row['safety_r20_pct'], True)}% | {fmt(row['baseline3_r20_pct'], True)}% |" for name, row in types.get("error_types", {}).items()]
        table("| Loại lỗi cài | Số sự kiện | Chế độ chuẩn @20% | Chế độ an toàn @20% | Độ tin cậy một mô hình @20% |", "|---|---:|---:|---:|---:|", rows)
        if types["status"] != "ok":
            missing("error_types", "khôi phục số đo theo loại lỗi trong bản tổng hợp test")
        lines.extend(["", "## 3. Chế độ an toàn", ""])
        if overview["status"] == "ok":
            for name, row in overview["safety"].items():
                if name == "limitations":
                    continue
                event = overview["methods"][name]["event_level"][1]
                lines.append(f"- {method_names[name]}: Recall sự kiện @20% {fmt(event['recall_pct'], True)}%, Lift {fmt(event['lift'], True)}.")
                lines.append(f"- {method_names[name]}: Recall@20% person/rider {fmt(row['critical_recall_pct']['20'], True)}%, n={row['critical_ranks']['count']}, hạng trung vị {fmt(row['critical_ranks']['median'])}; nhóm ở gần {fmt(row['near_critical_recall_pct']['20'], True)}%, n={row['near_critical_ranks']['count']}, hạng trung vị {fmt(row['near_critical_ranks']['median'])}.")
            lines.append("- Nhóm ở gần chỉ có n=9, quá nhỏ để khái quát.")
        else:
            missing("safety", "bổ sung số đo an toàn trong bản tổng hợp test")
        lines.extend(["", "## 4. Độ chính xác giải thích", ""])
        if overview["status"] == "ok":
            ex = overview["explanation"]
            lines.append(f"Trên lỗi cài, giải thích khớp {ex['exact_matches']}/{ex['matched_boxes']} hộp, độ chính xác {fmt(ex['precision_pct'], True)}%; độ chính xác hộp {fmt(ex['box_precision_pct'], True)}%.")
        else:
            missing("explanation", "bổ sung số đo giải thích trong bản tổng hợp test")
        lines.extend(["", "## 5. Kinh tế: giờ công và lỗi còn sót", ""])
        if economy["status"] == "ok":
            names = {"image_count": "số ảnh", "error_rate_percent": "tỷ lệ lỗi (%)", "seconds_clean": "giây/ảnh sạch", "seconds_error": "giây/ảnh lỗi"}
            lines.append("Giả định từ báo cáo TV5: " + "; ".join(f"{names[a['name']]}: {fmt(a['value'], a['name'] == 'error_rate_percent')}" for a in economy["assumptions"]) + ". Chưa tự dùng thời lượng pilot.")
            rows = ["| " + " | ".join(fmt(r[k], k in {"budget_percent", "time_saved_pct", "missed_errors_pct"}) for k in ("budget_percent", "hours_selected", "hours_full", "time_saved_pct", "missed_errors_pct")) + " |" for r in economy["table"]]
            table("| Ngân sách (%) | Giờ chọn | Giờ toàn bộ | Tiết kiệm (%) | Lỗi còn sót (%) |", "|---:|---:|---:|---:|---:|", rows)
        else:
            missing("economics", "khôi phục số đo recall test và các thư viện đánh giá")
        lines.extend(["", "## 6. Audit lỗi thật", "", "Hai lượt chấm trên nhãn gốc BDD100K; không audit trong web chứa lỗi cài.", ""])
        if audit.get("sample"):
            sample = audit["sample"]
            lines.append(f"- Mẫu {sample['total_audit_sample']} ảnh, seed {sample['seed']}, đại diện {sample['total_test_population']} ảnh test.")
            for name, tier in sample["tiers"].items():
                lines.append(f"- Tầng {tier_names.get(name, name)}: {tier['sample_size']}/{tier['population']} ảnh; trọng số HT {fmt(tier['sampling_weight'])}.")
            for name, sheet in audit["sheets"].items():
                if name == "consensus" and not sheet["exists"]:
                    lines.append("- Chưa có bảng chốt chung.")
                    continue
                label = name.upper() if name != "consensus" else "Bảng chốt chung"
                lines.append(f"- {label}: {sheet['completed']}/{sheet['total_expected']} ảnh hợp lệ.")
                if "error_images" in sheet:
                    lines.append(f"- {label}: {sheet['error_images']} ảnh có lỗi / {sheet['error_total']} lỗi; {sheet['critical_images']} ảnh có lỗi liên quan người đi bộ và người lái xe.")
        agreement = audit.get("agreement")
        real = audit.get("real_error_metrics")
        if agreement:
            lines.append("- Kết quả từ hai phiếu TV5 và TV1 nhóm đã chốt.")
            lines.append(f"- Kappa nhị phân {fmt(agreement['binary_cohen_kappa'], True)}; Kappa loại lỗi {fmt(agreement['primary_type_cohen_kappa'], True)}; tỷ lệ đồng thuận {fmt(agreement['binary_agreement_pct'], True)}%; bất đồng {agreement['num_disagreements']} ảnh.")
        else:
            missing("audit_agreement", "TV5 và TV1 hoàn thành độc lập đủ 250 dòng hợp lệ, sửa dòng lỗi nếu có")
        lines.append("- " + _AUDIT_RANK_LIMIT)
        if real:
            sheet = audit["sheets"]["consensus"]
            lines.append(f"- Bảng chốt chung: {sheet['error_images']}/{sheet['total_expected']} ảnh có lỗi, {sheet['error_total']} lỗi; đã hoàn tất.")
            lines.append(f"- Lỗi thật @20%: Recall ảnh {fmt(real['horvitz_thompson_image_recall']['k_20'] * 100, True)}%, Lift ảnh {fmt(real['horvitz_thompson_image_lift']['k_20'], True)}; Recall sự kiện {fmt(real['horvitz_thompson_event_recall']['k_20'] * 100, True)}%.")
            recall_met = real["kpi_real_recall20_ge_40pct"]
            lift_met = real["kpi_real_lift20_ge_2x"]
            lines.append(f"- KPI ảnh @20% (Recall ≥ 40,00%, Lift ≥ 2,00): {'đạt' if recall_met and lift_met else 'chưa đạt'}; Recall ảnh {'đạt' if recall_met else 'chưa đạt'}, Lift ảnh {'đạt' if lift_met else 'chưa đạt'}. Recall sự kiện không dùng để đánh giá KPI ảnh.")
        inj = overview.get("methods", {}).get("risk", {})
        comparisons = [("Recall sự kiện @20%", inj.get("event_level", [{}, {}])[1].get("recall_pct"), real["horvitz_thompson_event_recall"]["k_20"] * 100 if real else None), ("Recall ảnh @20%", overview.get("image_recall20_pct"), real["horvitz_thompson_image_recall"]["k_20"] * 100 if real else None), ("Độ chính xác giải thích", overview.get("explanation", {}).get("precision_pct"), real["explanation_precision_real"]["explanation_precision"] * 100 if real else None)]
        rows = [f"| {label} (%) | {fmt(injected, True)} | {fmt(measured, True)} |" for label, injected, measured in comparisons]
        rows.append(f"| Lift ảnh @20% | {fmt(inj.get('image_level', [{}, {}])[1].get('lift'), True)} | {fmt(real['horvitz_thompson_image_lift']['k_20'] if real else None, True)} |")
        rows.append(f"| Lỗi sự kiện còn sót @20% (%) | {fmt(economy.get('table', [{}, {}])[1].get('missed_errors_pct'), True)} | {fmt((1 - real['horvitz_thompson_event_recall']['k_20']) * 100 if real else None, True)} |")
        table("| Chỉ số | Lỗi cài — giới hạn trên | Lỗi thật — audit HT |", "|---|---:|---:|", rows)
        if not real:
            next_steps = {"start_reviews": "bắt đầu hai lượt chấm trên nhãn gốc BDD100K", "finish_reviews": "hoàn thành hai lượt chấm hợp lệ", "fix_invalid_rows": "sửa các dòng không hợp lệ rồi kiểm tra lại", "resolve_disagreements": "giải quyết bất đồng và điền đủ 250 dòng hợp lệ trong bảng chốt chung", "finish_consensus": "điền đủ 250 dòng hợp lệ trong bảng chốt chung"}
            missing("audit_real", next_steps.get(audit.get("next_step"), "kiểm tra dữ liệu audit và bảng chốt chung"))
            lines.append("Tỷ lệ bắt lỗi thật chưa có vì chưa đủ hai lượt chấm hợp lệ và bảng chốt chung đầy đủ." if audit.get("agreement") is None else "Tỷ lệ bắt lỗi thật chưa có vì chưa có bảng chốt chung đầy đủ; không ước lượng chỉ số này.")
        lines.extend(["", "## 7. Pilot", ""])
        if pilot.get("results"):
            for mode, stats in pilot["results"]["overall_by_mode"].items():
                lines.append(f"- {mode_names[mode]}: trung vị {fmt(stats['median_sec'])} giây; p25–p75 {fmt(stats['p25_sec'])}–{fmt(stats['p75_sec'])}; IQR {fmt(stats['iqr_sec'])}; min–max {fmt(stats['min_sec'])}–{fmt(stats['max_sec'])}; n={stats['n']}.")
                for key, label in (("clean_images_by_mode", "ảnh sạch"), ("error_images_by_mode", "ảnh có lỗi cài")):
                    subset = pilot["results"][key][mode]
                    lines.append(f"- {mode_names[mode]}, {label}: trung vị {fmt(subset['median_sec'])} giây, IQR {fmt(subset['iqr_sec'])}, n={subset['n']}.")
            for reviewer, modes in pilot["results"]["per_reviewer"].items():
                lines.append(f"- {reviewer}: " + "; ".join(f"{mode_names[mode]} trung vị {fmt(stats['median_sec'])} giây, n={stats['n']}" for mode, stats in modes.items()) + ".")
            lines.append(f"- Giảm thời gian trung vị: {fmt(pilot['results']['median_time_reduction_pct'], True)}% (quan sát ban đầu).")
        if not pilot.get("complete"):
            missing("pilot", "hoàn thành sáu phiên đúng batch, xuất log có thời lượng dương, sửa log ngoài batch hoặc trùng phiên nếu có")
        lines.extend(["", "## 8. Giới hạn", "", *("- " + limitation for limitation in (_INJECTED, _ECON_LIMIT, _AUDIT_LIMIT, _PILOT_LIMIT, "Recall sự kiện và Recall ảnh có mẫu số khác nhau; luôn ghi rõ mức đo."))])
        return {"report_markdown": "\n".join(lines) + "\n", "pending_sections": pending, "file_name": "bao-cao-tv5-nhap.md"}
