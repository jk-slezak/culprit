from datetime import timedelta

import pytest
from culprit_contracts.snapshot import Period
from pydantic import ValidationError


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
