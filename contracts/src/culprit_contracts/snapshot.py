from datetime import UTC, datetime
from typing import Annotated, Self

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, model_validator


def to_utc(time: datetime) -> datetime:
    return time.astimezone(UTC)


UtcDatetime = Annotated[AwareDatetime, AfterValidator(to_utc)]
Percent = Annotated[float | None, Field(ge=0, lt=101)]
Bytes = Annotated[int | None, Field(ge=0)]


class Period(BaseModel):
    start: UtcDatetime
    end: UtcDatetime

    @model_validator(mode="after")
    def check_end_is_after_start(self) -> Self:
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self


class GpuUsage(BaseModel):
    gpu_id: str
    mem_bytes: Bytes
    engine_3d_pct: Percent
    engine_copy_pct: Percent
    engine_video_decode_pct: Percent
    engine_video_encode_pct: Percent
