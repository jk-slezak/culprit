# /// script
# requires-python = ">=3.15"
# dependencies = ["nvidia-ml-py==13.620.70"]
# ///
"""Spike: which NVIDIA GPU metrics does NVML provide, and what does a read cost?

Usage: uv run spikes/probe_nvml.py [samples]
"""

import sys
import time
from collections.abc import Callable, Mapping
from typing import Any

import pynvml

DEFAULT_SAMPLES = 3
INTERVAL_SECONDS = 1.0
MIB = 1024**2

type Reader = Callable[[Any], object]

# Fixed properties of the card, read once.
IDENTITY: dict[str, Reader] = {
    "name": pynvml.nvmlDeviceGetName,
    "uuid": pynvml.nvmlDeviceGetUUID,
}

METRICS: dict[str, Reader] = {
    "temperature_celsius": lambda gpu: pynvml.nvmlDeviceGetTemperature(
        gpu, pynvml.NVML_TEMPERATURE_GPU
    ),
    "gpu_util_pct": lambda gpu: pynvml.nvmlDeviceGetUtilizationRates(gpu).gpu,
    "encoder_util_pct": lambda gpu: pynvml.nvmlDeviceGetEncoderUtilization(gpu)[0],
    "decoder_util_pct": lambda gpu: pynvml.nvmlDeviceGetDecoderUtilization(gpu)[0],
    "memory_used_mib": lambda gpu: pynvml.nvmlDeviceGetMemoryInfo(gpu).used // MIB,
    "memory_total_mib": lambda gpu: pynvml.nvmlDeviceGetMemoryInfo(gpu).total // MIB,
    "power_watts": lambda gpu: pynvml.nvmlDeviceGetPowerUsage(gpu) / 1000,
    "clock_mhz": lambda gpu: pynvml.nvmlDeviceGetClockInfo(gpu, pynvml.NVML_CLOCK_GRAPHICS),
    "performance_state": pynvml.nvmlDeviceGetPerformanceState,  # 0 is the fastest
    "slowdown_threshold_celsius": lambda gpu: pynvml.nvmlDeviceGetTemperatureThreshold(
        gpu, pynvml.NVML_TEMPERATURE_THRESHOLD_SLOWDOWN
    ),
    "graphics_processes": lambda gpu: summarize_processes(
        pynvml.nvmlDeviceGetGraphicsRunningProcesses(gpu)
    ),
    "process_utilization": lambda gpu: len(pynvml.nvmlDeviceGetProcessUtilization(gpu, 0)),
}


def summarize_processes(processes: list[Any]) -> str:
    with_memory = sum(process.usedGpuMemory is not None for process in processes)
    return f"{len(processes)} listed, {with_memory} with memory usage"


def read_or_error(read: Reader, gpu: Any) -> object:
    """Return the value, or the NVML error, so that one missing metric does not hide the rest."""
    try:
        return read(gpu)
    except pynvml.NVMLError as error:
        return f"unavailable: {error}"


def read_all(readers: Mapping[str, Reader], gpu: Any) -> dict[str, object]:
    return {label: read_or_error(read, gpu) for label, read in readers.items()}


def elapsed_ms(started: float) -> float:
    return (time.perf_counter() - started) * 1000


def print_values(values: Mapping[str, object]) -> None:
    for label, value in values.items():
        print(f"  {label}: {value}")


def main() -> None:
    samples = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SAMPLES
    started = time.perf_counter()
    try:
        pynvml.nvmlInit()
    except pynvml.NVMLError as error:
        print(f"NVML is not available on this machine: {error}")
        return
    try:
        gpus = [
            pynvml.nvmlDeviceGetHandleByIndex(index) for index in range(pynvml.nvmlDeviceGetCount())
        ]
        print(f"NVIDIA cards: {len(gpus)}, initialization took {elapsed_ms(started):.0f} ms")
        for gpu in gpus:
            print_values(read_all(IDENTITY, gpu))
        for number in range(1, samples + 1):
            time.sleep(INTERVAL_SECONDS)
            for gpu in gpus:
                started = time.perf_counter()
                values = read_all(METRICS, gpu)
                print(f"Sample {number}, read took {elapsed_ms(started):.1f} ms")
                print_values(values)
    finally:
        pynvml.nvmlShutdown()


if __name__ == "__main__":
    main()
