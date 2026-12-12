import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.adapter import AdapterService, create_app, start_http_server

FIXTURE = Path(__file__).parent / "fixtures" / "queue_test.json"
VALID_TOKEN = "validCapabilityToken1234567890abcd"
EXPIRED_TOKEN = "expiredCapabilityToken1234567890ab"
FOREIGN_TOKEN = "foreignCapabilityToken1234567890ab"


def _start_mock_java(state: dict):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: dict):
            data = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != "/internal/agent/snapshot":
                self._send(404, {"code": "not_found"})
                return
            if self.headers.get("X-Agent-Service-Key") != "svc-secret":
                self._send(403, {"code": "forbidden"})
                return
            token = self.headers.get("X-Agent-Context-Token")
            if token == EXPIRED_TOKEN:
                self._send(401, {"code": "expired"})
                return
            if token == FOREIGN_TOKEN:
                self._send(403, {"code": "foreign"})
                return
            if token != VALID_TOKEN:
                self._send(401, {"code": "invalid"})
                return
            self._send(200, state["snapshot"])

        def do_POST(self):
            if self.path != "/internal/agent/trace":
                self._send(404, {"code": "not_found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            state["traces"].append(json.loads(raw.decode("utf-8")))
            self._send(200, {"accepted": True})

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


@pytest.fixture
def mock_java():
    state = {
        "snapshot": {
            "session_id": "5",
            "queue_version": "v1",
            "blind": False,
            "allowed_image_ids": ["aaaaaaaa-11111111"],
            "review_status_available": True,
            "reviewed_items": [],
            "positive_durations_ms": [12000.0, 18000.0],
            "budget_percent": 20,
            "mode": "standard",
        },
        "traces": [],
    }
    server = _start_mock_java(state)
    yield f"http://127.0.0.1:{server.server_port}", state
    server.shutdown()
    server.server_close()


def test_health_requires_adapter_key():
    service = AdapterService(adapter_key="adapter-secret", queue_path=str(FIXTURE))
    client = TestClient(create_app(service))
    assert client.get("/health").status_code == 403
    assert client.get("/health", headers={"X-Adapter-Key": "wrong"}).status_code == 403
    ok = client.get("/health", headers={"X-Adapter-Key": "adapter-secret"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "ok"
    assert body["queue_loaded"] is True
    assert body["total_queue_images"] == 2


def test_health_fails_closed_when_key_unconfigured():
    service = AdapterService(adapter_key="", queue_path=str(FIXTURE))
    client = TestClient(create_app(service))
    response = client.get("/health", headers={"X-Adapter-Key": "anything"})
    assert response.status_code == 503
    assert response.json()["code"] == "adapter_key_not_configured"


def test_execute_fetches_scoped_java_snapshot_and_enforces_scope(mock_java):
    base_url, state = mock_java
    service = AdapterService(
        adapter_key="adapter-secret",
        internal_url=base_url,
        internal_key="svc-secret",
        queue_path=str(FIXTURE),
    )
    client = TestClient(create_app(service))
    ok = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "explain_risk",
            "arguments": {"image_id": "aaaaaaaa-11111111", "box_id": "0"},
            "context_token": VALID_TOKEN,
            "request_id": "req-1",
        },
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "ok"
    assert body["result"]["image_id"] == "aaaaaaaa-11111111"
    assert body["result"]["provenance"]["scope"] == "session"
    assert len(state["traces"]) == 1

    outside = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "explain_risk",
            "arguments": {"image_id": "bbbbbbbb-22222222"},
            "context_token": VALID_TOKEN,
            "request_id": "req-2",
        },
    )
    assert outside.status_code == 400
    assert outside.json()["code"] == "image_not_found"


def test_execute_rejects_malformed_expired_and_foreign_capabilities(mock_java):
    base_url, _ = mock_java
    service = AdapterService(
        adapter_key="adapter-secret",
        internal_url=base_url,
        internal_key="svc-secret",
        queue_path=str(FIXTURE),
    )
    client = TestClient(create_app(service))
    malformed = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={"tool": "audit_dataset", "arguments": {}, "context_token": "../bad", "request_id": "r1"},
    )
    assert malformed.status_code == 403
    assert malformed.json()["code"] == "invalid_capability_token"

    expired = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={"tool": "audit_dataset", "arguments": {}, "context_token": EXPIRED_TOKEN, "request_id": "r2"},
    )
    assert expired.status_code == 403
    assert expired.json()["code"] == "capability_invalid_or_expired"

    foreign = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={"tool": "audit_dataset", "arguments": {}, "context_token": FOREIGN_TOKEN, "request_id": "r3"},
    )
    assert foreign.status_code == 403
    assert foreign.json()["code"] == "capability_forbidden"


def test_execute_rejects_untrusted_scope_arguments_and_busy_limit(mock_java):
    base_url, _ = mock_java
    service = AdapterService(
        adapter_key="adapter-secret",
        internal_url=base_url,
        internal_key="svc-secret",
        queue_path=str(FIXTURE),
        max_concurrency=1,
    )
    client = TestClient(create_app(service))
    untrusted = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "optimize_budget",
            "arguments": {"percent": 20, "reviewed_durations_ms": [5000]},
            "context_token": VALID_TOKEN,
            "request_id": "r4",
        },
    )
    assert untrusted.status_code == 400
    assert untrusted.json()["code"] == "untrusted_scope_argument"

    assert service.semaphore.acquire(blocking=False)
    try:
        busy = client.post(
            "/execute",
            headers={"X-Adapter-Key": "adapter-secret"},
            json={"tool": "audit_dataset", "arguments": {}, "context_token": VALID_TOKEN, "request_id": "r5"},
        )
        assert busy.status_code == 429
        assert busy.json()["code"] == "adapter_busy"
    finally:
        service.semaphore.release()


def test_execute_allows_bool_reviewed_on_audit_but_rejects_model_review_records(mock_java):
    base_url, state = mock_java
    state["snapshot"]["allowed_image_ids"] = ["aaaaaaaa-11111111", "bbbbbbbb-22222222"]
    state["snapshot"]["reviewed_items"] = [
        {"image_id": "aaaaaaaa-11111111", "review_status": "confirmed", "duration_ms": 12000.0, "confirmed_errors": []}
    ]
    service = AdapterService(
        adapter_key="adapter-secret",
        internal_url=base_url,
        internal_key="svc-secret",
        queue_path=str(FIXTURE),
    )
    client = TestClient(create_app(service))
    unreviewed = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "audit_dataset",
            "arguments": {"reviewed": False, "limit": 5},
            "context_token": VALID_TOKEN,
            "request_id": "r-audit-false",
        },
    )
    assert unreviewed.status_code == 200
    assert unreviewed.json()["result"]["inspected_images"] == 1
    assert unreviewed.json()["result"]["top_images"][0]["image_id"] == "bbbbbbbb-22222222"

    reviewed_true = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "audit_dataset",
            "arguments": {"reviewed": True, "limit": 5},
            "context_token": VALID_TOKEN,
            "request_id": "r-audit-true",
        },
    )
    assert reviewed_true.status_code == 200
    assert reviewed_true.json()["result"]["inspected_images"] == 1
    assert reviewed_true.json()["result"]["top_images"][0]["image_id"] == "aaaaaaaa-11111111"

    bad_audit = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "audit_dataset",
            "arguments": {"reviewed": [{"image_id": "aaaaaaaa-11111111"}]},
            "context_token": VALID_TOKEN,
            "request_id": "r-audit-bad",
        },
    )
    assert bad_audit.status_code == 400
    assert bad_audit.json()["code"] == "untrusted_scope_argument"

    bad_report = client.post(
        "/execute",
        headers={"X-Adapter-Key": "adapter-secret"},
        json={
            "tool": "generate_report",
            "arguments": {"reviewed": [{"image_id": "aaaaaaaa-11111111", "review_status": "confirmed"}]},
            "context_token": VALID_TOKEN,
            "request_id": "r-report-bad",
        },
    )
    assert bad_report.status_code == 400
    assert bad_report.json()["code"] == "untrusted_scope_argument"


def test_http_server_refuses_non_loopback():
    with pytest.raises(ValueError, match="adapter_must_bind_loopback"):
        start_http_server(host="0.0.0.0", port=0, service=AdapterService(adapter_key="k", queue_path=str(FIXTURE)))
