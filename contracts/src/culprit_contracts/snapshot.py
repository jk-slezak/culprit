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


class EngineUsage(BaseModel):
    engine_index: Annotated[int, Field(ge=0, strict=True)]
    kind: Annotated[str | None, Field(min_length=1)]
    usage_pct: Percent


class GpuUsage(BaseModel):
    gpu_id: str
    mem_dedicated_bytes: Bytes
    mem_shared_bytes: Bytes
    engines: list[EngineUsage]

    @model_validator(mode="after")
    def check_engines_are_unique(self) -> Self:
        indexes = [engine.engine_index for engine in self.engines]
        if len(indexes) != len(set(indexes)):
            raise ValueError("engine_index must be unique within a card")
        return self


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
