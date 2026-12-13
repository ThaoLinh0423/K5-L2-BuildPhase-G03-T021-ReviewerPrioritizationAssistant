import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
FIXTURE = Path(__file__).parent / "fixtures" / "queue_test.json"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent.loader import load_queue


@pytest.fixture
def fixture_data():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def fixture_queue():
    return load_queue(str(FIXTURE))


@pytest.fixture
def fixture_tools(fixture_queue):
    from agent.tools import AgentTools

    return AgentTools(fixture_queue)
