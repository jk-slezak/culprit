import json
from pathlib import Path
from typing import Any

import pytest

EXAMPLE_PATH = Path(__file__).parents[1] / "examples" / "windows-laptop.json"


@pytest.fixture
def batch() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    return data
