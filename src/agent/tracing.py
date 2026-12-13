from __future__ import annotations

import os
from typing import Any

import httpx

from .context import ContextError, validate_internal_base_url


def report_tool(
    tool: str,
    arguments: dict[str, Any],
    result: Any,
    error: str | None = None,
    *,
    context_token: str | None = None,
    request_id: str | None = None,
    latency_ms: int = 0,
    internal_url: str | None = None,
    service_key: str | None = None,
) -> bool:
    raw_url = internal_url if internal_url is not None else os.environ.get("T021_INTERNAL_URL", "")
    key = (service_key if service_key is not None else os.environ.get("T021_INTERNAL_KEY", "")).strip()
    token = (context_token if context_token is not None else os.environ.get("T021_CONTEXT_TOKEN", "")).strip()
    req_id = (request_id if request_id is not None else os.environ.get("T021_REQUEST_ID", "")).strip()
    if not raw_url.strip() or not key or not token:
        return False
    try:
        base_url = validate_internal_base_url(raw_url)
    except ContextError:
        return False
    safe_args = {k: v for k, v in arguments.items() if k != "context_token"}
    payload = {
        "context_token": token,
        "request_id": req_id,
        "tool": tool,
        "arguments": safe_args,
        "result": result,
        "error": error,
        "latency_ms": max(0, int(latency_ms)),
    }
    try:
        response = httpx.post(
            f"{base_url}/internal/agent/trace",
            json=payload,
            headers={"X-Agent-Service-Key": key},
            timeout=2.0,
        )
        return 200 <= response.status_code < 300
    except Exception:
        return False
