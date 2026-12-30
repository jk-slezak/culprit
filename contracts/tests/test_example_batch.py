import json
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

EXAMPLE_PATH = Path(__file__).parents[1] / "examples" / "windows-laptop.json"
ROUNDING_TOLERANCE_PCT = 0.05


@pytest.fixture
def batch() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    return data


def snapshot_periods(batch: dict[str, Any]) -> list[tuple[datetime, datetime]]:
    times = [snapshot["time"] for snapshot in batch["snapshots"]]
    return [
        (datetime.fromisoformat(time["start"]), datetime.fromisoformat(time["end"]))
        for time in times
    ]


def test_app_usage_does_not_exceed_host_usage(batch: dict[str, Any]) -> None:
    for snapshot in batch["snapshots"]:
        assert snapshot["host"]["cpu_pct"] + ROUNDING_TOLERANCE_PCT >= sum(
            app["cpu_pct"] for app in snapshot["apps"]
        )


def test_every_snapshot_starts_before_it_ends(batch: dict[str, Any]) -> None:
    for start, end in snapshot_periods(batch):
        assert start < end


def test_snapshots_do_not_overlap(batch: dict[str, Any]) -> None:
    for (_, previous_end), (next_start, _) in pairwise(snapshot_periods(batch)):
        assert previous_end <= next_start


def test_batch_is_sent_after_all_snapshots_end(batch: dict[str, Any]) -> None:
    sent_at = datetime.fromisoformat(batch["sent_at"])
    for _, end in snapshot_periods(batch):
        assert end <= sent_at
