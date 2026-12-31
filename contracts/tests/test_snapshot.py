from datetime import timedelta
from typing import Any

import pytest
from culprit_contracts.snapshot import Period, Snapshot
from pydantic import ValidationError

GPU_USAGE_FIELDS = [
    "mem_dedicated_bytes",
    "mem_shared_bytes",
    "engine_3d_pct",
    "engine_copy_pct",
    "engine_video_decode_pct",
    "engine_video_encode_pct",
]


def test_time_without_zone_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Period.model_validate({"start": "2026-12-28T12:31:00", "end": "2026-12-28T12:31:01Z"})


def test_time_is_converted_to_utc() -> None:
    period = Period.model_validate(
        {"start": "2026-12-28T13:31:00+01:00", "end": "2026-12-28T12:31:01Z"}
    )
    assert period.start.utcoffset() == timedelta(0)


@pytest.mark.parametrize("end", ["2026-12-30T13:20:00Z", "2026-12-30T13:21:00Z"])
def test_period_must_end_after_it_starts(end: str) -> None:
    with pytest.raises(ValidationError):
        Period.model_validate({"start": "2026-12-30T13:21:00Z", "end": end})


def test_example_snapshots_are_valid(batch: dict[str, Any]) -> None:
    for snapshot in batch["snapshots"]:
        Snapshot.model_validate(snapshot)


def test_missing_field_is_rejected(batch: dict[str, Any]) -> None:
    del batch["snapshots"][0]["host"]["cpu_pct"]
    with pytest.raises(ValidationError, match="cpu_pct"):
        Snapshot.model_validate(batch["snapshots"][0])


def test_null_is_kept_and_differs_from_zero(batch: dict[str, Any]) -> None:
    snapshot = batch["snapshots"][0]
    snapshot["host"]["cpu_pct"] = None
    assert Snapshot.model_validate(snapshot).host.cpu_pct is None
    snapshot["host"]["cpu_pct"] = 0
    assert Snapshot.model_validate(snapshot).host.cpu_pct == 0


@pytest.mark.parametrize("pct", [-1, 101, float("nan"), float("inf"), "1.4", True])
def test_invalid_cpu_usage_is_rejected(batch: dict[str, Any], pct: object) -> None:
    batch["snapshots"][0]["host"]["cpu_pct"] = pct
    with pytest.raises(ValidationError, match="cpu_pct"):
        Snapshot.model_validate(batch["snapshots"][0])


@pytest.mark.parametrize("mem_usage", [-1, 0.1, float("nan"), float("inf"), "5"])
def test_invalid_mem_amount_is_rejected(batch: dict[str, Any], mem_usage: object) -> None:
    batch["snapshots"][0]["host"]["mem_bytes"] = mem_usage
    with pytest.raises(ValidationError, match="mem_bytes"):
        Snapshot.model_validate(batch["snapshots"][0])


@pytest.mark.parametrize("temp", [-51, 150, "67"])
def test_invalid_temperature_is_rejected(batch: dict[str, Any], temp: object) -> None:
    batch["snapshots"][0]["host"]["cpu_temperature_celsius"] = temp
    with pytest.raises(ValidationError, match="cpu_temperature_celsius"):
        Snapshot.model_validate(batch["snapshots"][0])


def test_invalid_tag_is_rejected(batch: dict[str, Any]) -> None:
    batch["snapshots"][0]["apps"][0]["tags"] = ["test"]
    with pytest.raises(ValidationError, match="tags"):
        Snapshot.model_validate(batch["snapshots"][0])


@pytest.mark.parametrize("field", GPU_USAGE_FIELDS)
def test_missing_gpu_field_is_rejected(batch: dict[str, Any], field: str) -> None:
    del batch["snapshots"][0]["host"]["gpus"][0][field]
    with pytest.raises(ValidationError, match=field):
        Snapshot.model_validate(batch["snapshots"][0])


@pytest.mark.parametrize("field", GPU_USAGE_FIELDS)
def test_negative_gpu_usage_is_rejected(batch: dict[str, Any], field: str) -> None:
    batch["snapshots"][0]["host"]["gpus"][0][field] = -1
    with pytest.raises(ValidationError, match=field):
        Snapshot.model_validate(batch["snapshots"][0])
