from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, model_validator


def to_utc(time: datetime) -> datetime:
    return time.astimezone(UTC)


UtcDatetime = Annotated[AwareDatetime, AfterValidator(to_utc)]
Percent = Annotated[float | None, Field(ge=0, lt=101, strict=True)]
Bytes = Annotated[int | None, Field(ge=0, strict=True)]
Temperature = Annotated[float | None, Field(ge=-50, lt=150, strict=True)]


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
    mem_dedicated_bytes: Bytes
    mem_shared_bytes: Bytes
    engine_3d_pct: Percent
    engine_copy_pct: Percent
    engine_video_decode_pct: Percent
    engine_video_encode_pct: Percent


class HostGpu(GpuUsage):
    temperature_celsius: Temperature


class HostSample(BaseModel):
    cpu_pct: Percent
    cpu_temperature_celsius: Temperature
    mem_bytes: Bytes
    mem_total_bytes: Bytes
    gpus: list[HostGpu]


class AppSample(BaseModel):
    app_key: str
    cpu_pct: Percent
    display_name: str
    tags: list[Literal["self", "virtualization"]]
    mem_bytes: Bytes
    gpus: list[GpuUsage]


class Snapshot(BaseModel):
    time: Period
    host: HostSample
    apps: list[AppSample]
