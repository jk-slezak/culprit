# /// script
# requires-python = ">=3.15"
# dependencies = ["nvidia-ml-py==13.620.70", "psutil==7.2.2", "pywin32==312"]
# ///
"""Proof of concept: one sample of the whole machine, combining all sources from the spike.

Usage: uv run spikes/sample_machine.py [seconds]
"""

import sys
import time
from collections.abc import Iterable, Mapping

import probe_gpu_pdh as gpu_probe
import probe_nvml as nvml_probe
import probe_process_pdh as process_probe
import probe_thermal_zones as thermal_probe
import psutil
import pynvml
import win32pdh

COUNTER_PATHS = {
    "process_cpu": process_probe.PROCESS_CPU_PATH,
    "process_memory": process_probe.PROCESS_MEMORY_PATH,
    "gpu_engines": gpu_probe.UTILIZATION_PATH,
    "thermal_zones": thermal_probe.TEMPERATURE_PATH,
}

DEFAULT_INTERVAL_SECONDS = 2.0
TOP_COUNT = 5
GIB = 1024**3
MIB = 1024**2


type Counters = dict[str, dict[str, float]]


def host_cpu_pct(process_cpu: Mapping[str, float], core_count: int) -> float:
    """Derive total CPU usage from the idle process.

    The dedicated total counter jumped between 0% and 7.5% on a quiet machine. The idle time
    comes from the same counter set as the processes, so the numbers add up.
    """
    idle = sum(
        value
        for instance, value in process_cpu.items()
        if (parsed := process_probe.parse_instance(instance))
        and parsed[1] == process_probe.IDLE_PID
    )
    return max(0.0, 100 - idle / core_count)


def read_array(counter: int) -> dict[str, float]:
    """Return all instances of a counter, or nothing if this machine does not have it."""
    try:
        return win32pdh.GetFormattedCounterArray(counter, process_probe.VALUE_FORMAT)
    except win32pdh.error:
        return {}


def collect_counters(interval_seconds: float) -> Counters:
    """Read all counters in one query, so that the values describe the same moment."""
    query = win32pdh.OpenQuery()
    try:
        counters = {
            label: win32pdh.AddEnglishCounter(query, path) for label, path in COUNTER_PATHS.items()
        }
        win32pdh.CollectQueryData(query)
        time.sleep(interval_seconds)
        win32pdh.CollectQueryData(query)
        return {label: read_array(counter) for label, counter in counters.items()}
    finally:
        win32pdh.CloseQuery(query)


def parse_gpu_readings(
    engines: Mapping[str, float], adapters: Mapping[int, str]
) -> list[gpu_probe.EngineReading]:
    parsed = (gpu_probe.parse_engine(instance, value) for instance, value in engines.items())
    return [r for r in parsed if r is not None and r.engine.adapter in adapters]


def is_nvidia_busy(
    readings: Iterable[gpu_probe.EngineReading], adapters: Mapping[int, str]
) -> bool:
    return any(
        reading.utilization_pct >= gpu_probe.MIN_VISIBLE_PCT
        and "NVIDIA" in adapters[reading.engine.adapter]
        for reading in readings
    )


def read_nvidia_temperatures() -> list[object]:
    """Read the temperatures. This wakes a sleeping card, so call it only when one is busy."""
    try:
        pynvml.nvmlInit()
    except pynvml.NVMLError as error:
        return [f"unavailable: {error}"]
    try:
        handles = map(pynvml.nvmlDeviceGetHandleByIndex, range(pynvml.nvmlDeviceGetCount()))
        read = nvml_probe.METRICS["temperature_celsius"]
        return [nvml_probe.read_or_error(read, handle) for handle in handles]
    finally:
        pynvml.nvmlShutdown()


def rank_apps(
    apps: Mapping[str, process_probe.AppUsage],
    gpu_usage: Mapping[gpu_probe.AppOnAdapter, Mapping[str, float]],
) -> list[str]:
    """Order applications by their highest usage of the CPU or of any GPU engine."""
    peaks = {name: app.cpu_pct for name, app in apps.items()}
    for (name, _), engines in gpu_usage.items():
        peaks[name] = max(peaks.get(name, 0.0), *engines.values())
    return sorted(peaks, key=lambda name: peaks[name], reverse=True)


def print_host(
    cpu_pct: float,
    thermal_zones: Mapping[str, float],
    readings: list[gpu_probe.EngineReading],
    adapters: Mapping[int, str],
) -> None:
    memory = psutil.virtual_memory()
    print(f"CPU: {cpu_pct:.1f}%")
    print(f"RAM: {memory.used / GIB:.1f} of {memory.total / GIB:.1f} GiB")
    for zone, value in thermal_zones.items():
        print(f"Thermal zone {zone}: {thermal_probe.to_celsius(value):.0f} C")
    gpu_probe.print_adapters(readings, adapters)
    if is_nvidia_busy(readings, adapters):
        print(f"NVIDIA temperature: {read_nvidia_temperatures()} C")
    else:
        print("NVIDIA temperature: not read, the card is not in use")


def print_apps(
    names: list[str],
    apps: Mapping[str, process_probe.AppUsage],
    gpu_usage: Mapping[gpu_probe.AppOnAdapter, Mapping[str, float]],
    adapters: Mapping[int, str],
) -> None:
    for name in names:
        if app := apps.get(name):
            print(
                f"  {name}: CPU {app.cpu_pct:.1f}%, RAM {app.memory_bytes / MIB:.0f} MiB,"
                f" {app.process_count} processes"
            )
        else:
            print(f"  {name}: no CPU or RAM reading")
        for (app_name, luid), engines in gpu_usage.items():
            if app_name == name and (usage := gpu_probe.format_engines(engines)):
                print(f"      {adapters[luid]}: {usage}")


def main() -> None:
    interval_seconds = float(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INTERVAL_SECONDS
    adapters = {
        luid: name
        for luid, name in gpu_probe.read_adapter_names().items()
        if name != gpu_probe.SOFTWARE_ADAPTER
    }
    counters = collect_counters(interval_seconds)
    core_count = psutil.cpu_count() or 1
    cpu_pct = host_cpu_pct(counters["process_cpu"], core_count)
    processes = process_probe.parse_processes(
        counters["process_cpu"], counters["process_memory"], core_count
    )
    apps = process_probe.group_by_name(processes)
    readings = parse_gpu_readings(counters["gpu_engines"], adapters)
    app_names = {reading.pid: f"unknown (PID {reading.pid})" for reading in readings}
    app_names |= {process.pid: process.name for process in processes}
    gpu_usage = gpu_probe.usage_by_app(readings, app_names)

    print_host(cpu_pct, counters["thermal_zones"], readings, adapters)
    ranked = rank_apps(apps, gpu_usage)
    print(f"Top {TOP_COUNT} applications:")
    print_apps(ranked[:TOP_COUNT], apps, gpu_usage, adapters)

    others = [apps[name] for name in ranked[TOP_COUNT:] if name in apps]
    attributed_pct = sum(app.cpu_pct for app in apps.values())
    print(
        f"Other {len(others)} applications: CPU {sum(app.cpu_pct for app in others):.1f}%,"
        f" RAM {sum(app.memory_bytes for app in others) / MIB:.0f} MiB"
    )
    print(f"Unattributed CPU: {cpu_pct - attributed_pct:.1f}%")


if __name__ == "__main__":
    main()
