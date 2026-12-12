import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from agent.loader import QueueLoadError, load_queue, queue_digest, stable_hash
from agent.models import QueueData


def test_fixture_loads(fixture_queue):
    assert fixture_queue.schema_version == "2.1-real"
    assert fixture_queue.total_images == 2
    assert sum(len(image.boxes) for image in fixture_queue.images) == 6


def test_missing_queue(tmp_path):
    with pytest.raises(QueueLoadError, match="queue_not_found"):
        load_queue(str(tmp_path / "missing.json"))


def test_corrupt_queue(tmp_path):
    path = tmp_path / "queue.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(QueueLoadError, match="queue_unreadable"):
        load_queue(str(path))


def test_duplicate_image_id(fixture_data, tmp_path):
    fixture_data["images"][1]["image_id"] = fixture_data["images"][0]["image_id"]
    path = tmp_path / "queue.json"
    path.write_text(json.dumps(fixture_data), encoding="utf-8")
    with pytest.raises(QueueLoadError, match="queue_invalid_schema"):
        load_queue(str(path))


def test_nonfinite_score(fixture_data, tmp_path):
    fixture_data["images"][0]["risk_score"] = float("nan")
    path = tmp_path / "queue.json"
    path.write_text(json.dumps(fixture_data, allow_nan=True), encoding="utf-8")
    with pytest.raises(QueueLoadError, match="queue_invalid_schema"):
        load_queue(str(path))


def test_path_traversal(fixture_data, tmp_path):
    fixture_data["images"][0]["image_path"] = "../secret.jpg"
    path = tmp_path / "queue.json"
    path.write_text(json.dumps(fixture_data), encoding="utf-8")
    with pytest.raises(QueueLoadError, match="queue_invalid_schema"):
        load_queue(str(path))


def test_absolute_path(fixture_data, tmp_path):
    fixture_data["images"][0]["image_path"] = "/etc/passwd"
    path = tmp_path / "queue.json"
    path.write_text(json.dumps(fixture_data), encoding="utf-8")
    with pytest.raises(QueueLoadError, match="queue_invalid_schema"):
        load_queue(str(path))


def test_invalid_box_area(fixture_data, tmp_path):
    fixture_data["images"][0]["boxes"][0]["predicted"]["coordinates"] = [0.5, 0.5, 0.5, 0.6]
    path = tmp_path / "queue.json"
    path.write_text(json.dumps(fixture_data), encoding="utf-8")
    with pytest.raises(QueueLoadError, match="queue_invalid_schema"):
        load_queue(str(path))


def test_fixture_is_not_runtime_data():
    runtime = Path(__file__).resolve().parents[3] / "data" / "queue.json"
    assert runtime.is_file()
    assert runtime.stat().st_size > 1000


def test_stable_hash_changes():
    assert stable_hash({"a": 1}) != stable_hash({"a": 2})
    assert len(stable_hash({"a": 1})) == 64


def test_queue_digest_is_cached_per_instance(monkeypatch, fixture_data):
    queue = QueueData.model_validate(fixture_data)
    equal_queue = QueueData.model_validate(fixture_data)
    expected = stable_hash(queue.model_dump())
    hashed = Mock(wraps=stable_hash)
    monkeypatch.setattr("agent.loader.stable_hash", hashed)
    assert queue_digest(queue) == queue_digest(queue) == expected
    hashed.assert_called_once_with(fixture_data)
    assert queue == equal_queue
    assert queue.model_dump() == fixture_data
    with pytest.raises(ValidationError):
        QueueData.model_validate({**fixture_data, "_queue_digest": expected})
    assert queue_digest(equal_queue) == expected
    assert hashed.call_count == 2
    different = queue.model_copy(update={"split": "other"})
    assert queue_digest(different) == stable_hash(different.model_dump()) != expected
    assert hashed.call_count == 3
