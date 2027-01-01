from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

# True when the agent has a source for the metric on this machine, even if a read fails.
Supported = Annotated[bool, Field(strict=True)]


class GpuCapabilities(BaseModel):
    gpu_id: str
    temperature_celsius: Supported


class Capabilities(BaseModel):
    cpu_temperature_celsius: Supported
    gpus: list[GpuCapabilities]

    @model_validator(mode="after")
    def check_gpus_are_unique(self) -> Self:
        gpu_ids = [gpu.gpu_id for gpu in self.gpus]
        if len(gpu_ids) != len(set(gpu_ids)):
            raise ValueError("gpu_id must be unique")
        return self
