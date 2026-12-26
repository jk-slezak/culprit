# /// script
# requires-python = ">=3.15"
# dependencies = ["psutil==7.2.2", "pywin32==312"]
# ///
"""Spike: can Windows performance counters tell how each application uses each GPU?

Usage: uv run spikes/probe_gpu_pdh.py [seconds]
"""

import re
import sys
import time
import winreg
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

import psutil
import win32pdh

UTILIZATION_PATH = r"\GPU Engine(*)\Utilization Percentage"
DEDICATED_MEMORY_PATH = r"\GPU Process Memory(*)\Dedicated Usage"
SHARED_MEMORY_PATH = r"\GPU Process Memory(*)\Shared Usage"
ADAPTERS_KEY = r"SOFTWARE\Microsoft\DirectX"
SOFTWARE_ADAPTER = "Microsoft Basic Render Driver"  # renders on the CPU, not a real GPU

DEFAULT_INTERVAL_SECONDS = 2.0
MIN_VISIBLE_PCT = 0.1
MIB = 1024**2

INSTANCE_PREFIX = r"pid_(?P<pid>\d+)_luid_(?P<high>0x[0-9A-Fa-f]+)_(?P<low>0x[0-9A-Fa-f]+)_"
MEMORY_INSTANCE = re.compile(INSTANCE_PREFIX)
ENGINE_INSTANCE = re.compile(INSTANCE_PREFIX + r"phys_\d+_eng_(?P<engine>\d+)_engtype_(?P<kind>.*)")

type AppOnAdapter = tuple[str, int]


@dataclass(frozen=True)
class Engine:
    adapter: int  # LUID: identifies the graphics card until the next restart
    number: int
    kind: str

    @property
    def label(self) -> str:
        return self.kind or f"unnamed #{self.number}"


@dataclass(frozen=True)
class EngineReading:
    pid: int
    engine: Engine
    utilization_pct: float


def parse_luid(match: re.Match[str]) -> int:
    return (int(match["high"], 16) << 32) | int(match["low"], 16)


def parse_engine(instance: str, utilization_pct: float) -> EngineReading | None:
    match = ENGINE_INSTANCE.match(instance)
    if match is None:
        return None
    engine = Engine(parse_luid(match), int(match["engine"]), match["kind"])
    return EngineReading(int(match["pid"]), engine, utilization_pct)


def total_by_engine(readings: Iterable[EngineReading]) -> dict[Engine, float]:
    """Sum the usage of each engine over all processes."""
    totals: defaultdict[Engine, float] = defaultdict(float)
    for reading in readings:
        totals[reading.engine] += reading.utilization_pct
    return dict(totals)


def busiest_by_label(totals: Mapping[Engine, float]) -> dict[str, float]:
    """Merge engines with the same label, such as several Copy engines, into the busiest one."""
    usage: dict[str, float] = {}
    for engine, value in totals.items():
        usage[engine.label] = max(usage.get(engine.label, 0.0), value)
    return usage


def usage_by_app(
    readings: Iterable[EngineReading], app_names: Mapping[int, str]
) -> dict[AppOnAdapter, dict[str, float]]:
    """Return usage of every engine type for each application on each adapter."""
    grouped: defaultdict[AppOnAdapter, list[EngineReading]] = defaultdict(list)
    for reading in readings:
        grouped[app_names[reading.pid], reading.engine.adapter].append(reading)
    return {key: busiest_by_label(total_by_engine(group)) for key, group in grouped.items()}


def memory_by_app(
    values: Mapping[str, float], app_names: Mapping[int, str]
) -> dict[AppOnAdapter, float]:
    usage: defaultdict[AppOnAdapter, float] = defaultdict(float)
    for instance, value in values.items():
        match = MEMORY_INSTANCE.match(instance)
        if match and int(match["pid"]) in app_names:
            usage[app_names[int(match["pid"])], parse_luid(match)] += value
    return dict(usage)


def format_engines(usage: Mapping[str, float]) -> str:
    visible = {label: value for label, value in usage.items() if value >= MIN_VISIBLE_PCT}
    ordered = sorted(visible, key=lambda label: visible[label], reverse=True)
    return "  ".join(f"{label} {visible[label]:.1f}%" for label in ordered)


def read_adapter_names() -> dict[int, str]:
    names: dict[int, str] = {}
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ADAPTERS_KEY) as root:
        for index in range(winreg.QueryInfoKey(root)[0]):
            with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                try:
                    luid = winreg.QueryValueEx(key, "AdapterLuid")[0]
                    names[luid] = winreg.QueryValueEx(key, "Description")[0]
                except FileNotFoundError:
                    continue  # not an adapter entry
    return names


def read_process_name(pid: int) -> str:
    try:
        return psutil.Process(pid).name()
    except psutil.Error:
        return f"unknown (PID {pid})"


def read_counters(interval_seconds: float) -> list[dict[str, float]]:
    """Return engine usage averaged over the interval, then dedicated and shared memory."""
    query = win32pdh.OpenQuery()
    try:
        # Counter names are translated on non-English Windows, so ask for the English ones.
        counters = [
            win32pdh.AddEnglishCounter(query, path)
            for path in (UTILIZATION_PATH, DEDICATED_MEMORY_PATH, SHARED_MEMORY_PATH)
        ]
        win32pdh.CollectQueryData(query)  # utilization needs two samples
        time.sleep(interval_seconds)
        win32pdh.CollectQueryData(query)
        return [
            win32pdh.GetFormattedCounterArray(counter, win32pdh.PDH_FMT_DOUBLE)
            for counter in counters
        ]
    finally:
        win32pdh.CloseQuery(query)


def print_adapters(readings: Iterable[EngineReading], adapters: Mapping[int, str]) -> None:
    totals = total_by_engine(readings)
    for luid, name in adapters.items():
        usage = busiest_by_label({e: value for e, value in totals.items() if e.adapter == luid})
        print(f"{name}: {format_engines(usage) or 'idle'}")


def print_apps(
    usage: Mapping[AppOnAdapter, Mapping[str, float]],
    adapters: Mapping[int, str],
    memory_mib: Callable[[AppOnAdapter], str],
) -> None:
    for key in sorted(usage, key=lambda key: max(usage[key].values()), reverse=True):
        engines = format_engines(usage[key])
        if engines:
            app, luid = key
            print(f"  {app} on {adapters[luid]}: {engines}  ({memory_mib(key)})")


def main() -> None:
    interval_seconds = float(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INTERVAL_SECONDS
    utilization, dedicated, shared = read_counters(interval_seconds)
    adapters = {
        luid: name for luid, name in read_adapter_names().items() if name != SOFTWARE_ADAPTER
    }

    parsed = [parse_engine(instance, value) for instance, value in utilization.items()]
    readings = [r for r in parsed if r is not None and r.engine.adapter in adapters]
    app_names = {pid: read_process_name(pid) for pid in {r.pid for r in readings}}
    dedicated_bytes = memory_by_app(dedicated, app_names)
    shared_bytes = memory_by_app(shared, app_names)

    def memory_mib(key: AppOnAdapter) -> str:
        return (
            f"{dedicated_bytes.get(key, 0) / MIB:.0f} MiB dedicated,"
            f" {shared_bytes.get(key, 0) / MIB:.0f} MiB shared"
        )

    print(f"Average over {interval_seconds:g} s, {parsed.count(None)} instances not parsed")
    print_adapters(readings, adapters)
    print("Applications:")
    print_apps(usage_by_app(readings, app_names), adapters, memory_mib)


if __name__ == "__main__":
    main()
