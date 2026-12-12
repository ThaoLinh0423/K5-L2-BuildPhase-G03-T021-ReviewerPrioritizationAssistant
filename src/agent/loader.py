from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from .models import QueueData

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUEUE = ROOT / "data" / "queue.json"


class QueueLoadError(RuntimeError):
    pass


def stable_hash(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@lru_cache(maxsize=2)
def load_queue(path: str | None = None) -> QueueData:
    target = Path(path) if path else DEFAULT_QUEUE
    if not target.is_file():
        raise QueueLoadError("queue_not_found")
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QueueLoadError("queue_unreadable") from exc
    try:
        return QueueData.model_validate(raw)
    except ValidationError as exc:
        raise QueueLoadError("queue_invalid_schema") from exc


def queue_digest(queue: QueueData) -> str:
    digest = getattr(queue, "_queue_digest", None)
    if digest is None:
        digest = stable_hash(queue.model_dump())
        object.__setattr__(queue, "_queue_digest", digest)
    return digest
