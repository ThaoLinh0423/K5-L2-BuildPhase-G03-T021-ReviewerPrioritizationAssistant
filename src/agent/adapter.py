from __future__ import annotations

import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

from .context import (
    ContextError,
    ScopedContext,
    fetch_java_snapshot,
    parse_snapshot_payload,
    validate_context_token,
)
from .loader import QueueData, QueueLoadError, load_queue
from .tools import TOOL_NAMES, AgentTools, ToolInputError
from .tracing import report_tool

MAX_BODY_BYTES = 1_048_576
SAFE_TOOLS_ARG_DENYLIST = {
    "reviewed_image_ids",
    "reviewed_durations_ms",
    "session_id",
    "total_images",
    "queue_version",
}


class AdapterService:
    def __init__(
        self,
        *,
        adapter_key: str | None = None,
        internal_url: str | None = None,
        internal_key: str | None = None,
        queue_path: str | None = None,
        max_concurrency: int | None = None,
        snapshot_timeout: float = 5.0,
    ):
        self.adapter_key = (adapter_key if adapter_key is not None else os.environ.get("T021_ADAPTER_KEY", "")).strip()
        self.internal_url = (internal_url if internal_url is not None else os.environ.get("T021_INTERNAL_URL", "")).strip()
        self.internal_key = (internal_key if internal_key is not None else os.environ.get("T021_INTERNAL_KEY", "")).strip()
        self.queue_path = queue_path
        limit = max_concurrency if max_concurrency is not None else int(os.environ.get("T021_ADAPTER_MAX_CONCURRENCY", "4"))
        self.semaphore = threading.Semaphore(max(1, min(limit, 32)))
        self.snapshot_timeout = max(1.0, min(snapshot_timeout, 15.0))
        self._queue: QueueData | None = None
        self._queue_error: str | None = None
        self._queue_lock = threading.Lock()
        self._load_initial_queue()

    def _load_initial_queue(self) -> QueueData | None:
        with self._queue_lock:
            if self._queue is not None:
                return self._queue
            try:
                self._queue = load_queue(self.queue_path)
                self._queue_error = None
                return self._queue
            except QueueLoadError as exc:
                self._queue_error = str(exc)
                return None

    def check_key(self, supplied: str | None) -> tuple[int, dict[str, Any]] | None:
        if not self.adapter_key:
            return 503, {"status": "unavailable", "mode": "fallback", "code": "adapter_key_not_configured"}
        if not supplied or not hmac.compare_digest(self.adapter_key, supplied):
            return 403, {"status": "rejected", "mode": "fallback", "code": "adapter_unauthorized"}
        return None

    def health(self, supplied_key: str | None) -> tuple[int, dict[str, Any]]:
        auth_error = self.check_key(supplied_key)
        if auth_error is not None:
            return auth_error
        queue = self._load_initial_queue()
        if queue is None:
            return 503, {
                "status": "unavailable",
                "mode": "fallback",
                "code": self._queue_error or "queue_unavailable",
                "queue_loaded": False,
            }
        return 200, {
            "status": "ok",
            "mode": "fallback",
            "queue_loaded": True,
            "schema_version": queue.schema_version,
            "total_queue_images": queue.total_images,
            "tools": list(TOOL_NAMES),
        }

    def _resolve_context(self, context_token: str, snapshot: Any) -> ScopedContext:
        token = validate_context_token(context_token)
        if snapshot is not None:
            return parse_snapshot_payload(snapshot)
        return fetch_java_snapshot(
            token,
            internal_url=self.internal_url,
            service_key=self.internal_key,
            timeout=self.snapshot_timeout,
        )

    def execute(self, payload: Any, supplied_key: str | None) -> tuple[int, dict[str, Any]]:
        auth_error = self.check_key(supplied_key)
        if auth_error is not None:
            return auth_error
        if not self.semaphore.acquire(timeout=0.25):
            return 429, {"status": "unavailable", "mode": "fallback", "code": "adapter_busy"}
        started = time.monotonic()
        try:
            if not isinstance(payload, dict):
                return 400, {"status": "rejected", "mode": "fallback", "code": "invalid_adapter_request"}
            tool = payload.get("tool")
            arguments = payload.get("arguments", {})
            context_token = payload.get("context_token")
            request_id = payload.get("request_id", "")
            snapshot = payload.get("snapshot")
            if not isinstance(tool, str) or tool not in TOOL_NAMES:
                return 400, {"status": "rejected", "mode": "fallback", "code": "unknown_tool"}
            if not isinstance(arguments, dict):
                return 400, {"status": "rejected", "mode": "fallback", "code": "invalid_arguments"}
            if any(key in SAFE_TOOLS_ARG_DENYLIST for key in arguments):
                return 400, {"status": "rejected", "mode": "fallback", "code": "untrusted_scope_argument"}
            if "reviewed" in arguments:
                reviewed_arg = arguments.get("reviewed")
                if tool != "audit_dataset" or (reviewed_arg is not None and not isinstance(reviewed_arg, bool)):
                    return 400, {"status": "rejected", "mode": "fallback", "code": "untrusted_scope_argument"}
            if not isinstance(request_id, str) or len(request_id) > 80:
                return 400, {"status": "rejected", "mode": "fallback", "code": "invalid_request_id"}
            queue = self._load_initial_queue()
            try:
                scoped = self._resolve_context(context_token, snapshot)
            except ContextError as exc:
                code_status = 403 if exc.status == "rejected" else 503
                return code_status, {"status": exc.status, "mode": "fallback", "tool": tool, "code": exc.code}
            if queue is None and scoped.scope != "evaluation":
                return 503, {"status": "unavailable", "mode": "fallback", "code": self._queue_error or "queue_unavailable"}
            tools = AgentTools(queue=queue, context=scoped)
            try:
                result = tools.run(tool, arguments)
            except ToolInputError as exc:
                latency = int((time.monotonic() - started) * 1000)
                if self.internal_url and self.internal_key and snapshot is None:
                    report_tool(
                        tool,
                        arguments,
                        {"status": "rejected", "code": exc.code},
                        exc.code,
                        context_token=context_token,
                        request_id=request_id,
                        latency_ms=latency,
                        internal_url=self.internal_url,
                        service_key=self.internal_key,
                    )
                return 400, {"status": "rejected", "mode": "fallback", "tool": tool, "code": exc.code, "latency_ms": latency}
            latency = int((time.monotonic() - started) * 1000)
            if self.internal_url and self.internal_key and snapshot is None:
                report_tool(
                    tool,
                    arguments,
                    result,
                    None,
                    context_token=context_token,
                    request_id=request_id,
                    latency_ms=latency,
                    internal_url=self.internal_url,
                    service_key=self.internal_key,
                )
            result_status = result.get("status", "ok") if isinstance(result, dict) else "ok"
            return 200, {
                "status": result_status,
                "mode": "fallback",
                "tool": tool,
                "result": result,
                "latency_ms": latency,
            }
        except QueueLoadError as exc:
            return 503, {"status": "unavailable", "mode": "fallback", "code": str(exc)}
        except Exception:
            return 500, {"status": "unavailable", "mode": "fallback", "code": "adapter_internal_error"}
        finally:
            self.semaphore.release()


def create_app(service: AdapterService | None = None) -> FastAPI:
    runtime = service or AdapterService()
    application = FastAPI(title="T021 Quality Agent Adapter", docs_url=None, redoc_url=None, openapi_url=None)

    @application.get("/health")
    def get_health(x_adapter_key: str | None = Header(default=None)):
        status_code, body = runtime.health(x_adapter_key)
        return JSONResponse(status_code=status_code, content=body)

    @application.post("/execute")
    async def post_execute(request: Request, x_adapter_key: str | None = Header(default=None)):
        raw = await request.body()
        if len(raw) > MAX_BODY_BYTES:
            return JSONResponse(status_code=413, content={"status": "rejected", "mode": "fallback", "code": "payload_too_large"})
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return JSONResponse(status_code=400, content={"status": "rejected", "mode": "fallback", "code": "invalid_json"})
        status_code, body = runtime.execute(payload, x_adapter_key)
        return JSONResponse(status_code=status_code, content=body)

    return application


def _make_handler(runtime: AdapterService):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status_code: int, body: dict[str, Any]) -> None:
            encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self) -> None:
            if self.path != "/health":
                self._send(404, {"status": "rejected", "code": "not_found"})
                return
            status_code, body = runtime.health(self.headers.get("X-Adapter-Key"))
            self._send(status_code, body)

        def do_POST(self) -> None:
            if self.path != "/execute":
                self._send(404, {"status": "rejected", "code": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send(400, {"status": "rejected", "code": "invalid_content_length"})
                return
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send(413 if length > MAX_BODY_BYTES else 400, {"status": "rejected", "code": "payload_too_large" if length > MAX_BODY_BYTES else "empty_body"})
                return
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send(400, {"status": "rejected", "code": "invalid_json"})
                return
            status_code, body = runtime.execute(payload, self.headers.get("X-Adapter-Key"))
            self._send(status_code, body)

        def log_message(self, format: str, *args: Any) -> None:
            return

    return Handler


def start_http_server(host: str = "127.0.0.1", port: int = 8765, service: AdapterService | None = None) -> ThreadingHTTPServer:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("adapter_must_bind_loopback")
    runtime = service or AdapterService()
    return ThreadingHTTPServer((host, port), _make_handler(runtime))


app = create_app()


def main() -> int:
    host = os.environ.get("T021_ADAPTER_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("T021_ADAPTER_PORT", "8765"))
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Adapter host must be loopback")
    server = start_http_server(host=host, port=port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
