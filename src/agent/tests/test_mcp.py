import asyncio
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pytest.importorskip("mcp")

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
TOOL_NAMES = {"explain_risk", "audit_dataset", "optimize_budget", "suggest_correction", "generate_report", "evaluation_results", "economic_tradeoff", "audit_progress", "pilot_progress", "evaluation_report"}
VALID_TOKEN = "mcpScopedCapabilityToken1234567890"
EXPIRED_TOKEN = "mcpExpiredCapabilityToken123456789"


def _start_snapshot_server(allowed_ids: list[str], *, snapshot: dict | None = None):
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
            if self.headers.get("X-Agent-Service-Key") != "mcp-svc-key":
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
                snapshot if snapshot is not None else {
                    "session_id": "11",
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


@pytest.mark.asyncio
async def test_mcp_discovery_and_scoped_execution():
    allowed = ["596f3a17-49eb8bab"]
    server, state = _start_snapshot_server(allowed)
    try:
        env = {
            **os.environ,
            "PYTHONPATH": str(SRC),
            "T021_INTERNAL_URL": f"http://127.0.0.1:{server.server_port}",
            "T021_INTERNAL_KEY": "mcp-svc-key",
            "T021_STANDALONE_DEMO": "0",
        }
        params = StdioServerParameters(command=sys.executable, args=["-m", "agent.mcp_server"], cwd=str(SRC), env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                names = {tool.name for tool in listed.tools}
                assert names == TOOL_NAMES

                scoped = await session.call_tool("audit_dataset", {"context_token": VALID_TOKEN, "limit": 5})
                assert not scoped.isError
                payload = json.loads(scoped.content[0].text)
                assert payload["status"] == "ok"
                assert payload["total_images"] == 1
                assert payload["scope"] == "session"
                assert payload["provenance"]["context_source"] == "java_internal_snapshot"

                budget = await session.call_tool("optimize_budget", {"context_token": VALID_TOKEN, "budget_minutes": 1.0})
                budget_payload = json.loads(budget.content[0].text)
                assert budget_payload["status"] == "ok"
                assert budget_payload["time_source"] == "median_reviewed_duration"
                assert budget_payload["selected_image_ids"] == allowed

                bad = await session.call_tool("explain_risk", {"context_token": "../bad", "image_id": "596f3a17-49eb8bab"})
                bad_payload = json.loads(bad.content[0].text)
                assert bad_payload["status"] == "rejected"
                assert bad_payload["code"] == "invalid_capability_token"

                expired = await session.call_tool("explain_risk", {"context_token": EXPIRED_TOKEN, "image_id": "596f3a17-49eb8bab"})
                expired_payload = json.loads(expired.content[0].text)
                assert expired_payload["status"] == "rejected"
                assert expired_payload["code"] == "capability_invalid_or_expired"

                assert len(state["traces"]) >= 2
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_mcp_evaluation_tools_respond_over_stdio():
    server, state = _start_snapshot_server([], snapshot={"scope": "evaluation"})
    try:
        env = {
            **os.environ,
            "PYTHONPATH": str(SRC),
            "T021_INTERNAL_URL": f"http://127.0.0.1:{server.server_port}",
            "T021_INTERNAL_KEY": "mcp-svc-key",
            "T021_STANDALONE_DEMO": "0",
            "T021_RESULTS_DIR": str(ROOT / "results"),
        }
        params = StdioServerParameters(command=sys.executable, args=["-m", "agent.mcp_server"], cwd=str(SRC), env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), timeout=20)
                for tool, arguments in (
                    ("evaluation_results", {}),
                    ("economic_tradeoff", {"budget_percent": 20}),
                    ("audit_progress", {}),
                    ("pilot_progress", {}),
                    ("evaluation_report", {}),
                ):
                    response = await asyncio.wait_for(session.call_tool(tool, {"context_token": VALID_TOKEN, **arguments}), timeout=20)
                    assert not response.isError
                    payload = json.loads(response.content[0].text)
                    assert payload["status"] == "ok", payload
                    if tool == "economic_tradeoff":
                        assert payload["caught_errors_pct"] == 60.02
                response = await asyncio.wait_for(session.call_tool("audit_dataset", {"context_token": VALID_TOKEN}), timeout=20)
                payload = json.loads(response.content[0].text)
                assert payload["status"] == "rejected"
                assert payload["code"] == "session_required"
                assert len(state["traces"]) == 6
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_mcp_standalone_demo_scope_isolated():
    env = {
        **os.environ,
        "PYTHONPATH": str(SRC),
        "T021_INTERNAL_URL": "",
        "T021_INTERNAL_KEY": "",
        "T021_STANDALONE_DEMO": "1",
    }
    params = StdioServerParameters(command=sys.executable, args=["-m", "agent.mcp_server"], cwd=str(SRC), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            demo = await session.call_tool("audit_dataset", {"context_token": "demo-local-scope", "limit": 5})
            payload = json.loads(demo.content[0].text)
            assert payload["status"] == "ok"
            assert payload["scope"] == "demo"
            assert payload["total_images"] == 20
            assert payload["review_status_available"] is False

            rejected = await session.call_tool("audit_dataset", {"context_token": "other-token-value-1234567890", "limit": 5})
            rejected_payload = json.loads(rejected.content[0].text)
            assert rejected_payload["status"] == "unavailable"
