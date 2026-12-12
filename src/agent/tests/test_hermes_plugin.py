import importlib.util
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PLUGIN_PATH = ROOT / "src" / "agent" / "hermes" / "plugins" / "t021_quality" / "__init__.py"
VALID_TOKEN = "pluginScopedCapabilityToken1234567"
EXPIRED_TOKEN = "pluginExpiredCapabilityToken123456"
EXPECTED_TOOLS = {"explain_risk", "audit_dataset", "optimize_budget", "suggest_correction", "generate_report"}


def _load_plugin():
    spec = importlib.util.spec_from_file_location("t021_quality_plugin_test", PLUGIN_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeCtx:
    def __init__(self, dispatch_fn=None):
        self.registered = {}
        self._dispatch_fn = dispatch_fn

    def register_tool(self, *, name, toolset, schema, handler):
        self.registered[name] = {"toolset": toolset, "schema": schema, "handler": handler}

    def dispatch_tool(self, name, arguments):
        if self._dispatch_fn is None:
            raise RuntimeError("dispatch_not_configured")
        return self._dispatch_fn(name, arguments)


def _start_mock_java(allowed_ids: list[str]):
    state = {"traces": []}

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: dict):
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self):
            if self.path != "/internal/agent/snapshot":
                self._send(404, {"code": "not_found"})
                return
            if self.headers.get("X-Agent-Service-Key") != "plugin-svc-key":
                self._send(403, {"code": "forbidden"})
                return
            token = self.headers.get("X-Agent-Context-Token")
            if token == EXPIRED_TOKEN:
                self._send(401, {"code": "expired"})
                return
            if token != VALID_TOKEN:
                self._send(401, {"code": "invalid"})
                return
            self._send(
                200,
                {
                    "session_id": "19",
                    "queue_version": "q-real",
                    "blind": False,
                    "allowed_image_ids": allowed_ids,
                    "review_status_available": True,
                    "reviewed_items": [],
                    "positive_durations_ms": [15000.0],
                    "budget_percent": 20,
                    "mode": "standard",
                },
            )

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
    return server, state


def test_plugin_registers_exact_five_tools_and_dispatches_real_mcp_stdio(monkeypatch):
    plugin = _load_plugin()
    allowed = ["06e4a00e-9ed56776"]
    server, state = _start_mock_java(allowed)
    bridge = None
    try:
        monkeypatch.setenv("T021_INTERNAL_URL", f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("T021_INTERNAL_KEY", "plugin-svc-key")
        monkeypatch.setenv("T021_STANDALONE_DEMO", "0")
        monkeypatch.setenv("T021_PLUGIN_DISPATCH_MODE", "stdio")
        bridge = plugin.McpStdioBridge(python_exe=sys.executable, repo_root=ROOT, timeout_seconds=30.0)
        ctx = _FakeCtx()
        plugin.register(ctx, bridge=bridge)

        assert set(ctx.registered.keys()) == EXPECTED_TOOLS
        for name, entry in ctx.registered.items():
            assert entry["toolset"] == "t021_quality"
            assert "context_token" in entry["schema"]["parameters"]["required"]
            assert entry["schema"]["parameters"]["additionalProperties"] is False

        audit_raw = ctx.registered["audit_dataset"]["handler"]({"context_token": VALID_TOKEN, "limit": 5})
        audit = json.loads(audit_raw)
        assert audit["status"] == "ok"
        assert audit["scope"] == "session"
        assert audit["total_images"] == 1

        explain_raw = ctx.registered["explain_risk"]["handler"]({"context_token": VALID_TOKEN, "image_id": "06e4a00e-9ed56776"})
        explain = json.loads(explain_raw)
        assert explain["status"] == "ok"
        assert explain["image_id"] == "06e4a00e-9ed56776"

        expired_raw = ctx.registered["explain_risk"]["handler"]({"context_token": EXPIRED_TOKEN, "image_id": "06e4a00e-9ed56776"})
        expired = json.loads(expired_raw)
        assert expired["status"] == "rejected"
        assert expired["code"] == "capability_invalid_or_expired"

        bad_token = json.loads(ctx.registered["audit_dataset"]["handler"]({"context_token": "../bad"}))
        assert bad_token["status"] == "rejected"
        assert bad_token["code"] == "invalid_capability_token"

        unknown_arg = json.loads(ctx.registered["audit_dataset"]["handler"]({"context_token": VALID_TOKEN, "shell": "whoami"}))
        assert unknown_arg["status"] == "rejected"
        assert unknown_arg["code"] == "unknown_argument"

        assert len(state["traces"]) >= 2
    finally:
        if bridge is not None:
            bridge.close()
        server.shutdown()
        server.server_close()


def test_plugin_uses_sdk_dispatch_when_explicitly_enabled_with_prefix(monkeypatch):
    plugin = _load_plugin()
    dispatched = []

    def fake_dispatch(name, arguments):
        dispatched.append((name, arguments))
        return json.dumps({"status": "ok", "dispatched": name})

    monkeypatch.setenv("T021_PLUGIN_DISPATCH_MODE", "sdk")
    monkeypatch.setenv("T021_MCP_DISPATCH_PREFIX", "mcp-t021_")
    ctx = _FakeCtx(dispatch_fn=fake_dispatch)
    plugin.register(ctx)
    result = json.loads(ctx.registered["generate_report"]["handler"]({"context_token": VALID_TOKEN, "budget_percent": 20}))
    assert result["status"] == "ok"
    assert result["dispatched"] == "mcp-t021_generate_report"
    assert dispatched == [("mcp-t021_generate_report", {"context_token": VALID_TOKEN, "budget_percent": 20})]
