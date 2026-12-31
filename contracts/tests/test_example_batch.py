from collections import Counter
from datetime import datetime
from itertools import pairwise
from typing import Any

ROUNDING_TOLERANCE_PCT = 0.05


def snapshot_periods(batch: dict[str, Any]) -> list[tuple[datetime, datetime]]:
    times = [snapshot["time"] for snapshot in batch["snapshots"]]
    return [
        (datetime.fromisoformat(time["start"]), datetime.fromisoformat(time["end"]))
        for time in times
    ]


def engine_usage(sample: dict[str, Any]) -> Counter[tuple[str, int]]:
    return Counter(
        {
            (gpu["gpu_id"], engine["engine_index"]): engine["usage_pct"]
            for gpu in sample["gpus"]
            for engine in gpu["engines"]
        }
    )


def test_app_usage_does_not_exceed_host_usage(batch: dict[str, Any]) -> None:
    for snapshot in batch["snapshots"]:
        assert snapshot["host"]["cpu_pct"] + ROUNDING_TOLERANCE_PCT >= sum(
            app["cpu_pct"] for app in snapshot["apps"]
        )


def test_app_engine_usage_does_not_exceed_host_usage(batch: dict[str, Any]) -> None:
    for snapshot in batch["snapshots"]:
        host_usage = engine_usage(snapshot["host"])
        apps_usage: Counter[tuple[str, int]] = Counter()
        for app in snapshot["apps"]:
            apps_usage.update(engine_usage(app))
        assert apps_usage
        for engine, usage_pct in apps_usage.items():
            assert usage_pct <= host_usage[engine] + ROUNDING_TOLERANCE_PCT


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
