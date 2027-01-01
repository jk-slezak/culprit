from typing import Any

import pytest
from culprit_contracts.capabilities import Capabilities
from pydantic import ValidationError


@pytest.fixture
def capabilities(batch: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = batch["capabilities"]
    return data


def test_example_capabilities_are_valid(capabilities: dict[str, Any]) -> None:
    Capabilities.model_validate(capabilities)


@pytest.mark.parametrize("field", ["cpu_temperature_celsius", "gpus"])
def test_missing_capability_is_rejected(capabilities: dict[str, Any], field: str) -> None:
    del capabilities[field]
    with pytest.raises(ValidationError, match=field):
        Capabilities.model_validate(capabilities)


@pytest.mark.parametrize("field", ["gpu_id", "temperature_celsius"])
def test_missing_gpu_capability_is_rejected(capabilities: dict[str, Any], field: str) -> None:
    del capabilities["gpus"][0][field]
    with pytest.raises(ValidationError, match=rf"gpus\.0\.{field}"):
        Capabilities.model_validate(capabilities)


@pytest.mark.parametrize("value", ["yes", 1])
def test_non_boolean_capability_is_rejected(capabilities: dict[str, Any], value: object) -> None:
    capabilities["cpu_temperature_celsius"] = value
    with pytest.raises(ValidationError, match="cpu_temperature_celsius"):
        Capabilities.model_validate(capabilities)


@pytest.mark.parametrize("value", ["yes", 1])
def test_non_boolean_gpu_capability_is_rejected(
    capabilities: dict[str, Any], value: object
) -> None:
    capabilities["gpus"][0]["temperature_celsius"] = value
    with pytest.raises(ValidationError, match=r"gpus\.0\.temperature_celsius"):
        Capabilities.model_validate(capabilities)


def test_duplicate_gpu_is_rejected(capabilities: dict[str, Any]) -> None:
    capabilities["gpus"].append(capabilities["gpus"][0])
    with pytest.raises(ValidationError, match="gpu_id must be unique"):
        Capabilities.model_validate(capabilities)
