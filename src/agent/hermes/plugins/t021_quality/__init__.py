from __future__ import annotations

import atexit
import json
import os
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

TOOLSET_NAME = "t021_quality"
CAPABILITY_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{24,128}$")
DEMO_TOKEN = "demo-local-scope"
DEFAULT_BRIDGE_TIMEOUT = 30.0
MCP_PROTOCOL_VERSION = "2024-11-05"

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "explain_risk",
        "description": "Explain precomputed risk and safety scores and normalized box evidence for a scoped image.",
        "parameters": {
            "type": "object",
            "properties": {
                "context_token": {"type": "string"},
                "image_id": {"type": "string"},
                "box_id": {"type": ["string", "null"]},
            },
            "required": ["context_token", "image_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "audit_dataset",
        "description": "Audit candidate boxes and error statuses across images within the authorized session scope.",
        "parameters": {
            "type": "object",
            "properties": {
                "context_token": {"type": "string"},
                "class_name": {"type": ["string", "null"]},
                "statuses": {"type": ["array", "null"], "items": {"type": "string"}},
                "reviewed": {"type": ["boolean", "null"]},
                "sort_by": {"type": "string", "enum": ["risk", "safety"]},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
            "required": ["context_token"],
            "additionalProperties": False,
        },
    },
    {
        "name": "optimize_budget",
        "description": "Plan prioritized review queue subsets by percentage, minutes, or image count within session scope.",
        "parameters": {
            "type": "object",
            "properties": {
                "context_token": {"type": "string"},
                "percent": {"type": ["number", "null"]},
                "budget_minutes": {"type": ["number", "null"]},
                "max_images": {"type": ["integer", "null"]},
                "seconds_per_image": {"type": ["number", "null"]},
                "class_name": {"type": ["string", "null"]},
                "statuses": {"type": ["array", "null"], "items": {"type": "string"}},
                "exclude_reviewed": {"type": "boolean"},
                "sort_by": {"type": "string", "enum": ["risk", "safety"]},
            },
            "required": ["context_token"],
            "additionalProperties": False,
        },
    },
    {
        "name": "suggest_correction",
        "description": "Generate an advisory box correction proposal grounded in model evidence and current saved annotations.",
        "parameters": {
            "type": "object",
            "properties": {
                "context_token": {"type": "string"},
                "image_id": {"type": "string"},
                "box_id": {"type": "string"},
            },
            "required": ["context_token", "image_id", "box_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "generate_report",
        "description": "Summarize real session review progress and confirmed error counts without fabricating unavailable metrics.",
        "parameters": {
            "type": "object",
            "properties": {
                "context_token": {"type": "string"},
                "budget_percent": {"type": ["number", "null"]},
            },
            "required": ["context_token"],
            "additionalProperties": False,
        },
    },
]

TOOL_SPECS.extend([
    {
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": {"context_token": {"type": "string"}, **properties},
            "required": ["context_token"],
            "additionalProperties": False,
        },
    }
    for name, description, properties in (
        ("evaluation_results", "Use for measured test recall, lift, baselines, error types, safety, explanation precision and leakage. Injected errors are an upper bound; distinguish event from image recall.", {"topic": {"type": "string", "enum": ["overview", "recall", "error_types", "safety", "explanation", "leakage"]}}),
        ("economic_tradeoff", "Use for caught or missed errors, review hours and savings on the whole test queue. State assumptions; supply at most one percentage or hours budget. Never assume pilot times.", {**{key: {"type": ["number", "null"]} for key in ("budget_percent", "budget_hours", "error_rate_percent", "seconds_clean", "seconds_error")}, "image_count": {"type": ["integer", "null"]}, "ranking": {"type": "string", "enum": ["risk", "safety", "baseline3", "baseline2", "random"]}}),
        ("audit_progress", "Use for audit agreement, Kappa, disagreements and error totals from hai phiếu TV5 và TV1 nhóm đã chốt; make no claim about who scored or how. Agreement and totals are hidden until both original-label sheets are complete. Complete consensus provides error images/total, real-error image recall@20%, image lift and event recall@20%. Judge the image KPI only from kpi_real_recall20_ge_40pct and kpi_real_lift20_ge_2x, never event recall. Without consensus, real-error detection rate is unavailable; never estimate it. Ranks used planted-error labels, biasing rank-based real-error recall. Never reveal model evidence or planted-error hints for an individual audit image.", {"disagreement_limit": {"type": "integer", "minimum": 1, "maximum": 250}}),
        ("pilot_progress", "Use for six crossover sessions, missing timing logs, measured medians and IQR. Initial observation only; Luna must stay off during pilot.", {}),
        ("evaluation_report", "Use to prepare the deterministic Vietnamese TV5 report draft with separate injected-error and real-error columns. Summarize briefly and point to the download button, never paste the full report. Slides and demos are out of scope.", {}),
    )
])

TOOL_ALLOWED_ARGS: dict[str, set[str]] = {
    spec["name"]: set(spec["parameters"]["properties"].keys()) for spec in TOOL_SPECS
}
TOOL_REQUIRED_ARGS: dict[str, set[str]] = {
    spec["name"]: set(spec["parameters"]["required"]) for spec in TOOL_SPECS
}


def _load_local_config() -> dict[str, Any]:
    cfg_path = Path(__file__).resolve().parent / "plugin_config.json"
    if not cfg_path.is_file():
        return {}
    try:
        parsed = json.loads(cfg_path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _default_repo_root() -> Path:
    configured = os.environ.get("T021_REPO_ROOT", "").strip()
    if configured:
        return Path(configured).resolve()
    local_cfg = _load_local_config()
    cfg_root = local_cfg.get("repo_root")
    if isinstance(cfg_root, str) and cfg_root.strip():
        return Path(cfg_root.strip()).resolve()
    candidate = Path(__file__).resolve()
    for parent in candidate.parents:
        if (parent / "src" / "agent" / "mcp_server.py").is_file():
            return parent
    return candidate.parent


def _resolve_python_executable(repo_root: Path) -> str:
    configured = os.environ.get("T021_PYTHON_EXE", "").strip()
    if configured:
        return configured
    local_cfg = _load_local_config()
    cfg_py = local_cfg.get("python_exe")
    if isinstance(cfg_py, str) and cfg_py.strip():
        return cfg_py.strip()
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python"):
        candidate = repo_root / rel
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _validate_arguments(tool_name: str, args: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if not isinstance(args, dict):
        return None, {"status": "rejected", "code": "invalid_arguments", "tool": tool_name}
    allowed = TOOL_ALLOWED_ARGS[tool_name]
    unknown = set(args.keys()) - allowed
    if unknown:
        return None, {"status": "rejected", "code": "unknown_argument", "tool": tool_name}
    missing = [key for key in TOOL_REQUIRED_ARGS[tool_name] if key not in args or args[key] is None]
    if missing:
        return None, {"status": "rejected", "code": "missing_required_argument", "tool": tool_name}
    token = args.get("context_token")
    standalone = os.environ.get("T021_STANDALONE_DEMO", "").strip() == "1"
    valid_token = isinstance(token, str) and (
        bool(CAPABILITY_TOKEN_PATTERN.fullmatch(token)) or (standalone and token == DEMO_TOKEN)
    )
    if not valid_token:
        return None, {"status": "rejected", "code": "invalid_capability_token", "tool": tool_name}
    return {k: v for k, v in args.items() if v is not None}, None


class McpStdioBridge:
    def __init__(
        self,
        *,
        python_exe: str | None = None,
        repo_root: Path | None = None,
        timeout_seconds: float | None = None,
    ):
        self.repo_root = repo_root or _default_repo_root()
        self.python_exe = python_exe or _resolve_python_executable(self.repo_root)
        raw_timeout = timeout_seconds if timeout_seconds is not None else float(os.environ.get("T021_MCP_BRIDGE_TIMEOUT", str(DEFAULT_BRIDGE_TIMEOUT)))
        self.timeout_seconds = max(2.0, min(raw_timeout, 120.0))
        self._lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self._reader_thread: threading.Thread | None = None
        self._responses: dict[int, queue.Queue[dict[str, Any]]] = {}
        self._responses_lock = threading.Lock()
        self._next_id = 1
        self._initialized = False

    def _build_env(self) -> dict[str, str]:
        src_dir = str((self.repo_root / "src").resolve())
        env = dict(os.environ)
        env["PYTHONPATH"] = src_dir
        env["PYTHONIOENCODING"] = "utf-8"
        if "T021_STANDALONE_DEMO" not in env:
            env["T021_STANDALONE_DEMO"] = "0"
        return env

    def _reader_loop(self, proc: subprocess.Popen[str]) -> None:
        stdout = proc.stdout
        if stdout is None:
            return
        try:
            for line in stdout:
                text = line.strip()
                if not text:
                    continue
                try:
                    msg = json.loads(text)
                except json.JSONDecodeError:
                    continue
                msg_id = msg.get("id")
                if isinstance(msg_id, int):
                    with self._responses_lock:
                        waiter = self._responses.get(msg_id)
                    if waiter is not None:
                        waiter.put(msg)
        except Exception:
            return

    def _ensure_started_locked(self) -> None:
        if self._process is not None and self._process.poll() is None and self._initialized:
            return
        self._close_locked()
        src_dir = (self.repo_root / "src").resolve()
        if not (src_dir / "agent" / "mcp_server.py").is_file():
            raise RuntimeError("mcp_server_not_found")
        proc = subprocess.Popen(
            [self.python_exe, "-m", "agent.mcp_server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=str(src_dir),
            env=self._build_env(),
            text=True,
            encoding="utf-8",
            bufsize=1,
            shell=False,
        )
        self._process = proc
        self._reader_thread = threading.Thread(target=self._reader_loop, args=(proc,), daemon=True)
        self._reader_thread.start()
        init_response = self._rpc_locked(
            "initialize",
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "t021-hermes-plugin", "version": "1.0.0"},
            },
        )
        if "error" in init_response:
            self._close_locked()
            raise RuntimeError("mcp_initialize_failed")
        self._notify_locked("notifications/initialized", {})
        self._initialized = True

    def _notify_locked(self, method: str, params: dict[str, Any]) -> None:
        if self._process is None or self._process.stdin is None:
            raise RuntimeError("mcp_process_unavailable")
        payload = json.dumps({"jsonrpc": "2.0", "method": method, "params": params}, ensure_ascii=False)
        self._process.stdin.write(payload + "\n")
        self._process.stdin.flush()

    def _rpc_locked(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if self._process is None or self._process.stdin is None:
            raise RuntimeError("mcp_process_unavailable")
        req_id = self._next_id
        self._next_id += 1
        waiter: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=1)
        with self._responses_lock:
            self._responses[req_id] = waiter
        try:
            payload = json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}, ensure_ascii=False)
            self._process.stdin.write(payload + "\n")
            self._process.stdin.flush()
            return waiter.get(timeout=self.timeout_seconds)
        except queue.Empty as exc:
            self._close_locked()
            raise TimeoutError("mcp_bridge_timeout") from exc
        finally:
            with self._responses_lock:
                self._responses.pop(req_id, None)

    def warm_up(self) -> None:
        with self._lock:
            try:
                self._ensure_started_locked()
            except Exception:
                self._close_locked()

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            try:
                self._ensure_started_locked()
                response = self._rpc_locked("tools/call", {"name": tool_name, "arguments": arguments})
            except TimeoutError:
                return {"status": "unavailable", "code": "mcp_bridge_timeout", "tool": tool_name}
            except Exception:
                self._close_locked()
                return {"status": "unavailable", "code": "mcp_bridge_unavailable", "tool": tool_name}
        if "error" in response:
            return {"status": "unavailable", "code": "mcp_rpc_error", "tool": tool_name}
        result = response.get("result")
        if not isinstance(result, dict):
            return {"status": "unavailable", "code": "mcp_invalid_result", "tool": tool_name}
        if result.get("isError"):
            return {"status": "unavailable", "code": "mcp_tool_error", "tool": tool_name}
        content = result.get("content")
        if isinstance(content, list) and content:
            first = content[0]
            if isinstance(first, dict) and isinstance(first.get("text"), str):
                try:
                    parsed = json.loads(first["text"])
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    pass
        return {"status": "unavailable", "code": "mcp_empty_result", "tool": tool_name}

    def close(self) -> None:
        with self._lock:
            self._close_locked()

    def _close_locked(self) -> None:
        self._initialized = False
        proc = self._process
        self._process = None
        if proc is not None:
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


_default_bridge: McpStdioBridge | None = None
_default_bridge_lock = threading.Lock()


def _get_bridge() -> McpStdioBridge:
    global _default_bridge
    with _default_bridge_lock:
        if _default_bridge is None:
            _default_bridge = McpStdioBridge()
            atexit.register(_default_bridge.close)
        return _default_bridge


def _try_sdk_dispatch(ctx: Any, tool_name: str, arguments: dict[str, Any]) -> str | None:
    mode = os.environ.get("T021_PLUGIN_DISPATCH_MODE", "stdio").strip().lower()
    prefix = os.environ.get("T021_MCP_DISPATCH_PREFIX", "").strip()
    if mode != "sdk" or not prefix or not hasattr(ctx, "dispatch_tool"):
        return None
    target_name = f"{prefix}{tool_name}"
    if target_name == tool_name:
        return None
    try:
        dispatched = ctx.dispatch_tool(target_name, arguments)
        if isinstance(dispatched, str) and dispatched.strip():
            return dispatched
        if isinstance(dispatched, dict):
            return json.dumps(dispatched, ensure_ascii=False)
    except Exception:
        return None
    return None


def _make_handler(ctx: Any, tool_name: str, bridge: McpStdioBridge | None = None):
    def handler(args: dict[str, Any], **kwargs: Any) -> str:
        clean_args, err = _validate_arguments(tool_name, args)
        if err is not None:
            return json.dumps(err, ensure_ascii=False)
        assert clean_args is not None
        sdk_result = _try_sdk_dispatch(ctx, tool_name, clean_args)
        if sdk_result is not None:
            return sdk_result
        active_bridge = bridge if bridge is not None else _get_bridge()
        payload = active_bridge.call_tool(tool_name, clean_args)
        return json.dumps(payload, ensure_ascii=False)

    return handler


def register(ctx: Any, *, bridge: McpStdioBridge | None = None) -> None:
    for spec in TOOL_SPECS:
        schema = {
            "name": spec["name"],
            "description": spec["description"],
            "parameters": spec["parameters"],
        }
        ctx.register_tool(
            name=spec["name"],
            toolset=TOOLSET_NAME,
            schema=schema,
            handler=_make_handler(ctx, spec["name"], bridge=bridge),
        )
    if (
        bridge is None
        and os.environ.get("T021_PLUGIN_DISPATCH_MODE", "stdio").strip().lower() == "stdio"
        and os.environ.get("T021_INTERNAL_URL", "").strip()
    ):
        threading.Thread(target=_get_bridge().warm_up, daemon=True).start()
