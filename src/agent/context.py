from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import httpx

from .models import IMAGE_ID_PATTERN, QueueData, ReviewedItem

CAPABILITY_TOKEN_PATTERN = r"^[A-Za-z0-9_-]{24,128}$"
DEMO_TOKEN = "demo-local-scope"
DEMO_SCOPE_LIMIT = 20
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class ContextError(ValueError):
    def __init__(self, code: str, status: str = "rejected"):
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class ScopedContext:
    scope: str
    session_id: str | None
    queue_version: str | None
    allowed_image_ids: tuple[str, ...]
    reviewed_items: tuple[ReviewedItem, ...] | None = None
    reviewed_image_ids: tuple[str, ...] | None = None
    positive_durations_ms: tuple[float, ...] = ()
    review_status_available: bool = False
    focus_image_id: str | None = None
    focus_box_id: str | None = None
    current_annotations: list[dict[str, Any]] | None = None
    snapshot_hash: str | None = None
    budget_percent: float | None = None
    mode: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def validate_context_token(token: Any) -> str:
    if not isinstance(token, str) or not re.fullmatch(CAPABILITY_TOKEN_PATTERN, token):
        raise ContextError("invalid_capability_token", "rejected")
    return token


def validate_internal_base_url(url: str) -> str:
    raw = (url or "").strip().rstrip("/")
    if not raw:
        raise ContextError("internal_api_not_configured", "unavailable")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in LOOPBACK_HOSTS:
        raise ContextError("invalid_internal_url", "unavailable")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ContextError("invalid_internal_url", "unavailable")
    return raw


def parse_snapshot_payload(payload: dict[str, Any]) -> ScopedContext:
    if not isinstance(payload, dict):
        raise ContextError("invalid_snapshot", "unavailable")
    if payload.get("blind") is True:
        raise ContextError("blind_session_forbidden", "rejected")
    if payload.get("scope") == "evaluation":
        return ScopedContext(scope="evaluation", session_id="0", queue_version=None, allowed_image_ids=())
    raw_allowed = payload.get("allowed_image_ids")
    if not isinstance(raw_allowed, list) or not raw_allowed or not all(isinstance(item, str) and re.fullmatch(IMAGE_ID_PATTERN, item) for item in raw_allowed):
        raise ContextError("invalid_snapshot_scope", "rejected")
    allowed = tuple(dict.fromkeys(raw_allowed))
    allowed_set = set(allowed)
    session_raw = payload.get("session_id")
    session_id = str(session_raw) if session_raw is not None and str(session_raw).strip() else None
    queue_version = payload.get("queue_version")
    if queue_version is not None and not isinstance(queue_version, str):
        raise ContextError("invalid_snapshot", "unavailable")
    review_status_available = bool(payload.get("review_status_available", False))
    reviewed_items: tuple[ReviewedItem, ...] | None = None
    reviewed_image_ids: tuple[str, ...] | None = None
    positive_durations: list[float] = []
    if review_status_available:
        raw_items = payload.get("reviewed_items")
        if raw_items is None:
            raw_items = []
        if not isinstance(raw_items, list):
            raise ContextError("invalid_snapshot_reviews", "unavailable")
        parsed_items: list[ReviewedItem] = []
        for entry in raw_items:
            try:
                item = ReviewedItem.model_validate(entry)
            except Exception as exc:
                raise ContextError("invalid_snapshot_reviews", "unavailable") from exc
            if item.image_id not in allowed_set:
                raise ContextError("snapshot_review_outside_scope", "rejected")
            parsed_items.append(item)
            if item.review_status != "skipped" and item.duration_ms is not None and item.duration_ms > 0:
                positive_durations.append(float(item.duration_ms))
        reviewed_items = tuple(parsed_items)
        reviewed_image_ids = tuple(item.image_id for item in parsed_items if item.review_status != "skipped")
    raw_durations = payload.get("positive_durations_ms")
    if isinstance(raw_durations, list) and not positive_durations:
        for val in raw_durations:
            if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
                positive_durations.append(float(val))
    focus_image_id = payload.get("focus_image_id")
    if focus_image_id is not None:
        if not isinstance(focus_image_id, str) or focus_image_id not in allowed_set:
            raise ContextError("focus_image_outside_scope", "rejected")
    focus_box_id = payload.get("focus_box_id")
    if focus_box_id is not None and not isinstance(focus_box_id, str):
        raise ContextError("invalid_snapshot", "unavailable")
    current_annotations = payload.get("current_annotations")
    if current_annotations is not None and not isinstance(current_annotations, list):
        raise ContextError("invalid_snapshot", "unavailable")
    snapshot_hash = payload.get("snapshot_hash")
    if snapshot_hash is not None and not isinstance(snapshot_hash, str):
        raise ContextError("invalid_snapshot", "unavailable")
    budget_percent = payload.get("budget_percent")
    if budget_percent is not None and (isinstance(budget_percent, bool) or not isinstance(budget_percent, (int, float))):
        budget_percent = None
    mode = payload.get("mode") if isinstance(payload.get("mode"), str) else None
    return ScopedContext(
        scope="session",
        session_id=session_id,
        queue_version=queue_version,
        allowed_image_ids=allowed,
        reviewed_items=reviewed_items,
        reviewed_image_ids=reviewed_image_ids,
        positive_durations_ms=tuple(positive_durations),
        review_status_available=review_status_available,
        focus_image_id=focus_image_id,
        focus_box_id=focus_box_id,
        current_annotations=current_annotations,
        snapshot_hash=snapshot_hash,
        budget_percent=float(budget_percent) if budget_percent is not None else None,
        mode=mode,
        metadata={
            "source": "java_internal_snapshot",
            "dataset": payload.get("dataset"),
            "split": payload.get("split"),
            "schema_version": payload.get("schema_version"),
        },
    )


def fetch_java_snapshot(
    context_token: str,
    *,
    internal_url: str | None = None,
    service_key: str | None = None,
    timeout: float = 5.0,
) -> ScopedContext:
    token = validate_context_token(context_token)
    base_url = validate_internal_base_url(internal_url if internal_url is not None else os.environ.get("T021_INTERNAL_URL", ""))
    key = (service_key if service_key is not None else os.environ.get("T021_INTERNAL_KEY", "")).strip()
    if not key:
        raise ContextError("internal_key_not_configured", "unavailable")
    try:
        response = httpx.get(
            f"{base_url}/internal/agent/snapshot",
            headers={"X-Agent-Service-Key": key, "X-Agent-Context-Token": token},
            timeout=timeout,
        )
    except httpx.TimeoutException as exc:
        raise ContextError("internal_snapshot_timeout", "unavailable") from exc
    except Exception as exc:
        raise ContextError("internal_snapshot_unavailable", "unavailable") from exc
    if response.status_code == 401:
        raise ContextError("capability_invalid_or_expired", "rejected")
    if response.status_code == 403:
        raise ContextError("capability_forbidden", "rejected")
    if response.status_code == 409:
        raise ContextError("capability_stale", "rejected")
    if response.status_code < 200 or response.status_code >= 300:
        raise ContextError("internal_snapshot_unavailable", "unavailable")
    try:
        payload = response.json()
    except Exception as exc:
        raise ContextError("invalid_snapshot", "unavailable") from exc
    return parse_snapshot_payload(payload)


def build_demo_context(queue: QueueData, limit: int = DEMO_SCOPE_LIMIT) -> ScopedContext:
    ordered = sorted(queue.images, key=lambda item: (-item.risk_score, item.original_order, item.image_id))
    ids = tuple(image.image_id for image in ordered[: max(1, min(limit, DEMO_SCOPE_LIMIT))])
    return ScopedContext(
        scope="demo",
        session_id="standalone-demo",
        queue_version=None,
        allowed_image_ids=ids,
        reviewed_items=None,
        reviewed_image_ids=None,
        positive_durations_ms=(),
        review_status_available=False,
        metadata={"source": "standalone_demo_scope", "demo_limit": len(ids)},
    )
