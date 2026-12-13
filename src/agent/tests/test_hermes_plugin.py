import importlib.util
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[3]
PLUGIN_PATH = ROOT / "src" / "agent" / "hermes" / "plugins" / "t021_quality" / "__init__.py"
VALID_TOKEN = "pluginScopedCapabilityToken1234567"
EXPIRED_TOKEN = "pluginExpiredCapabilityToken123456"
EXPECTED_TOOLS = {"explain_risk", "audit_dataset", "optimize_budget", "suggest_correction", "generate_report", "evaluation_results", "economic_tradeoff", "audit_progress", "pilot_progress", "evaluation_report"}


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


def test_plugin_registers_exact_ten_tools_and_dispatches_real_mcp_stdio(monkeypatch):
    plugin = _load_plugin()
    allowed = ["596f3a17-49eb8bab"]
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

        explain_raw = ctx.registered["explain_risk"]["handler"]({"context_token": VALID_TOKEN, "image_id": "596f3a17-49eb8bab"})
        explain = json.loads(explain_raw)
        assert explain["status"] == "ok"
        assert explain["image_id"] == "596f3a17-49eb8bab"

        expired_raw = ctx.registered["explain_risk"]["handler"]({"context_token": EXPIRED_TOKEN, "image_id": "596f3a17-49eb8bab"})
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


def test_plugin_warms_default_bridge_without_blocking_or_duplicate_process(monkeypatch):
    plugin = _load_plugin()
    bridge = plugin.McpStdioBridge(repo_root=ROOT)
    monkeypatch.setattr(plugin, "_default_bridge", bridge)
    monkeypatch.setenv("T021_INTERNAL_URL", "http://internal")
    monkeypatch.delenv("T021_PLUGIN_DISPATCH_MODE", raising=False)
    proc = Mock(stdout=())
    proc.poll.return_value = None
    popen = Mock(return_value=proc)
    monkeypatch.setattr(plugin.subprocess, "Popen", popen)
    entered, release, registered, calling = (threading.Event() for _ in range(4))
    threads, results = [], []
    thread_type = threading.Thread

    def make_thread(*args, **kwargs):
        thread = thread_type(*args, **kwargs)
        threads.append(thread)
        return thread

    def rpc(method, params):
        if method == "initialize":
            entered.set()
            assert release.wait(5)
            return {}
        return {"result": {"content": [{"text": '{"status": "ok"}'}]}}

    def register():
        plugin.register(_FakeCtx())
        registered.set()

    def call_tool():
        calling.set()
        results.append(bridge.call_tool("audit_dataset", {"context_token": VALID_TOKEN}))

    monkeypatch.setattr(plugin.threading, "Thread", make_thread)
    monkeypatch.setattr(bridge, "_rpc_locked", rpc)
    try:
        make_thread(target=register).start()
        assert entered.wait(2)
        assert registered.wait(2)
        assert bridge._lock.locked()
        assert any(thread.daemon and thread.is_alive() for thread in threads)
        plugin.register(_FakeCtx())
        make_thread(target=call_tool).start()
        assert calling.wait(2)
        assert results == []
        release.set()
        for thread in threads:
            thread.join(5)
            assert not thread.is_alive()
        assert results == [{"status": "ok"}]
        assert popen.call_count == 1
        assert bridge._initialized
    finally:
        release.set()
        for thread in threads:
            thread.join(5)
        bridge.close()


@pytest.mark.parametrize(
    "url,mode,explicit",
    [(None, "stdio", False), (" ", "stdio", False), ("http://internal", "sdk", False), ("http://internal", "stdio", True)],
)
def test_plugin_skips_warm_up(monkeypatch, url, mode, explicit):
    def unexpected(*args, **kwargs):
        pytest.fail("unexpected warm-up")

    monkeypatch.setattr(threading, "Thread", unexpected)
    monkeypatch.setattr("subprocess.Popen", unexpected)
    monkeypatch.setenv("T021_PLUGIN_DISPATCH_MODE", mode)
    if url is None:
        monkeypatch.delenv("T021_INTERNAL_URL", raising=False)
    else:
        monkeypatch.setenv("T021_INTERNAL_URL", url)
    plugin = _load_plugin()
    monkeypatch.setattr(plugin, "_get_bridge", unexpected)
    plugin.register(_FakeCtx(), bridge=Mock() if explicit else None)


@pytest.mark.parametrize("fails_at", ["spawn", "initialize"])
def test_bridge_warm_up_cleans_up_failure_and_allows_retry(monkeypatch, capsys, fails_at):
    plugin = _load_plugin()
    bridge = plugin.McpStdioBridge(repo_root=ROOT)
    proc = Mock(stdout=())
    proc.poll.return_value = None
    failed_proc = Mock(stdout=())
    starts = [OSError("start failed"), proc] if fails_at == "spawn" else [failed_proc, proc]
    responses = [{}, {"result": {"content": [{"text": '{"status": "ok"}'}]}}]
    if fails_at == "initialize":
        responses.insert(0, {"error": {"code": -32603}})
    monkeypatch.setattr(plugin.subprocess, "Popen", Mock(side_effect=starts))
    monkeypatch.setattr(bridge, "_rpc_locked", Mock(side_effect=responses))
    try:
        bridge.warm_up()
        assert bridge._process is None
        assert not bridge._initialized
        if fails_at == "initialize":
            failed_proc.terminate.assert_called_once_with()
            bridge._reader_thread.join(5)
        assert bridge.call_tool("audit_dataset", {}) == {"status": "ok"}
        assert capsys.readouterr() == ("", "")
    finally:
        bridge.close()
        if bridge._reader_thread is not None:
            bridge._reader_thread.join(5)


@pytest.mark.parametrize("fails", [False, True])
@pytest.mark.parametrize("preload_fails", [False, True])
def test_mcp_main_preloads_queue_and_survives_load_error(monkeypatch, fixture_queue, fails, preload_fails):
    from agent import mcp_server

    cached = fixture_queue
    digest = Mock(wraps=mcp_server.queue_digest)
    monkeypatch.setattr(mcp_server, "queue_digest", digest)
    load = Mock(side_effect=mcp_server.QueueLoadError("queue_not_found")) if fails else Mock(return_value=cached)
    monkeypatch.setattr(mcp_server, "_cached_queue", None)
    monkeypatch.setattr(mcp_server, "load_queue", load)

    def preload():
        load.assert_called_once_with()
        if preload_fails:
            raise RuntimeError("evaluation preload failed")

    preloader = Mock(side_effect=preload)
    monkeypatch.setattr(mcp_server, "preload_dependencies", preloader)

    def run(*, transport):
        load.assert_called_once_with()
        preloader.assert_called_once_with()
        assert transport == "stdio"
        assert mcp_server._cached_queue is (None if fails else cached)
        if fails:
            digest.assert_not_called()
        else:
            digest.assert_called_once_with(cached)
            assert cached._queue_digest

    monkeypatch.setattr(mcp_server.mcp, "run", run)
    mcp_server.main()
    if fails:
        monkeypatch.setattr(mcp_server, "_resolve_mcp_context", lambda token: type("Context", (), {"scope": "session"})())
        assert mcp_server.audit_dataset(VALID_TOKEN) == {
            "status": "unavailable", "code": "queue_not_found", "tool": "audit_dataset",
        }
    else:
        assert mcp_server._queue() is cached
        load.assert_called_once_with()
