from agent.evaluate import evaluate_case, run
from agent.tools import ToolInputError


def test_evaluate_case_fails_on_unexpected_tool_input_error():
    case = evaluate_case("unexpected_rejection", "unit", "ok", lambda: (_ for _ in ()).throw(ToolInputError("bad")))
    assert case["passed"] is False
    assert case["actual"] == "rejected"


def test_evaluate_case_fails_on_wrong_rejection_code():
    case = evaluate_case(
        "wrong_code",
        "unit",
        "rejected",
        lambda: (_ for _ in ()).throw(ToolInputError("actual_code")),
        expected_code="expected_code",
    )
    assert case["passed"] is False


def test_evaluate_run_passes_all_cases():
    report = run()
    assert report["status"] == "ok"
    assert report["cases_executed"] >= 20
    assert report["cases_failed"] == 0
    assert report["human_evaluation_protocol"]["status"] == "pending"
    assert report["human_evaluation_protocol"]["pilot_completed"] is False
    assert report["suite_summary"]["real_queue_smoke"]["failed"] == 0
    assert report["suite_summary"]["security_and_validation"]["failed"] == 0
    assert report["suite_summary"]["synthetic_fixture_only"]["failed"] == 0
