import os

import httpx
import pytest

RUN_LIVE = os.environ.get("T021_RUN_LIVE_E2E", "").strip() == "1"
APPROVED_TOOLS = {"explain_risk", "audit_dataset", "optimize_budget", "suggest_correction", "generate_report"}
FORBIDDEN_PREFIXES = ("terminal", "shell", "file", "web", "browser", "memory", "code_execution", "vision", "cron", "delegate")


def _extract_enabled_tools(payload) -> set[str]:
    found: set[str] = set()

    def walk(node):
        if isinstance(node, list):
            for entry in node:
                if isinstance(entry, str):
                    found.add(_strip_prefix(entry))
                elif isinstance(entry, dict):
                    if entry.get("enabled", True) is False:
                        continue
                    if isinstance(entry.get("tools"), list):
                        walk(entry["tools"])
                    elif isinstance(entry.get("name"), str):
                        found.add(_strip_prefix(entry["name"]))
        elif isinstance(node, dict):
            for key in ("toolsets", "tools", "data"):
                if key in node:
                    walk(node[key])
                    return
            for key, value in node.items():
                if isinstance(value, dict):
                    if value.get("enabled", True) is False:
                        continue
                    if isinstance(value.get("tools"), list):
                        walk(value["tools"])
                    else:
                        found.add(_strip_prefix(key))
                elif isinstance(value, list):
                    walk(value)
                elif value is True:
                    found.add(_strip_prefix(key))

    walk(payload)
    return found


def _strip_prefix(name: str) -> str:
    clean = name.strip()
    for prefix in ("mcp__t021__", "mcp_t021_", "mcp_t021.", "t021_", "t021."):
        if clean.startswith(prefix):
            return clean[len(prefix) :]
    return clean


@pytest.mark.skipif(not RUN_LIVE, reason="Set T021_RUN_LIVE_E2E=1 to run live Hermes + Java backend E2E")
def test_live_hermes_toolsets_and_java_chat_e2e():
    hermes_url = os.environ["HERMES_BASE_URL"].rstrip("/")
    hermes_key = os.environ["API_SERVER_KEY"]
    backend_url = os.environ.get("T021_BACKEND_URL", "http://127.0.0.1:8080").rstrip("/")
    jwt = os.environ["T021_TEST_JWT"]
    session_id = int(os.environ["T021_TEST_SESSION_ID"])
    image_id = os.environ["T021_TEST_IMAGE_ID"]

    toolsets_resp = httpx.get(
        f"{hermes_url}/v1/toolsets",
        headers={"Authorization": f"Bearer {hermes_key}"},
        timeout=10.0,
    )
    assert toolsets_resp.status_code == 200
    enabled = _extract_enabled_tools(toolsets_resp.json())
    assert enabled == APPROVED_TOOLS
    assert not any(name.lower().startswith(FORBIDDEN_PREFIXES) for name in enabled)

    health_resp = httpx.get(
        f"{backend_url}/api/v1/agent/health",
        headers={"Authorization": f"Bearer {jwt}"},
        timeout=10.0,
    )
    assert health_resp.status_code == 200
    health = health_resp.json()
    assert health["mode"] == "hermes"
    assert health["hermes_toolset_verified"] is True
    assert health["hermes_healthy"] is True

    chat_resp = httpx.post(
        f"{backend_url}/api/v1/agent/chat",
        headers={"Authorization": f"Bearer {jwt}"},
        json={
            "session_id": session_id,
            "image_id": image_id,
            "message": "Giải thích rủi ro ảnh này bằng công cụ MCP.",
        },
        timeout=210.0,
    )
    assert chat_resp.status_code == 200
    body = chat_resp.json()
    assert body["mode"] == "hermes"
    assert body["status"] in {"ok", "insufficient_evidence"}
    assert len(body.get("traces", [])) >= 1
    assert hermes_key not in body.get("reply", "")
