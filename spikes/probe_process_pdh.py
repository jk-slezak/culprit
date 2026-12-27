# /// script
# requires-python = ">=3.15"
# dependencies = ["psutil==7.2.2", "pywin32==312"]
# ///
"""Spike: can the Process V2 counters replace psutil for per-application CPU and memory?

Usage: uv run spikes/probe_process_pdh.py [seconds]
"""

import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import psutil
import win32pdh

PROCESS_CPU_PATH = r"\Process V2(*)\% Processor Time"  # 100% means one full core
PROCESS_MEMORY_PATH = r"\Process V2(*)\Working Set - Private"
HOST_PATHS = {
    "CPU time": r"\Processor Information(_Total)\% Processor Time",
    "CPU utility": r"\Processor Information(_Total)\% Processor Utility",
    "Interrupts": r"\Processor Information(_Total)\% Interrupt Time",
    "Deferred interrupts": r"\Processor Information(_Total)\% DPC Time",
}

DEFAULT_INTERVAL_SECONDS = 2.0
TOP_COUNT = 10
IDLE_PID = 0
MIB = 1024**2
# Without NOCAP100, a process that uses several cores would be cut to 100%.
VALUE_FORMAT = win32pdh.PDH_FMT_DOUBLE | win32pdh.PDH_FMT_NOCAP100


@dataclass(frozen=True)
class ProcessReading:
    name: str
    pid: int
    cpu_pct: float  # of the whole machine
    memory_bytes: float


@dataclass(frozen=True)
class AppUsage:
    cpu_pct: float
    memory_bytes: float
    process_count: int


@dataclass(frozen=True)
class Sample:
    host: dict[str, float]
    process_cpu: dict[str, float]
    process_memory: dict[str, float]
    read_ms: float


def parse_instance(instance: str) -> tuple[str, int] | None:
    """Split an instance such as `chrome:1234` into a name and a PID."""
    name, separator, pid = instance.rpartition(":")
    return (name, int(pid)) if separator and pid.isdecimal() else None


def parse_processes(
    cpu: Mapping[str, float], memory: Mapping[str, float], core_count: int
) -> list[ProcessReading]:
    readings = []
    for instance in cpu.keys() & memory.keys():
        parsed = parse_instance(instance)
        if parsed is None or parsed[1] == IDLE_PID:
            continue
        name, pid = parsed
        readings.append(ProcessReading(name, pid, cpu[instance] / core_count, memory[instance]))
    return readings


def group_by_name(readings: Iterable[ProcessReading]) -> dict[str, AppUsage]:
    groups: defaultdict[str, list[ProcessReading]] = defaultdict(list)
    for reading in readings:
        groups[reading.name].append(reading)
    return {
        name: AppUsage(
            sum(r.cpu_pct for r in group), sum(r.memory_bytes for r in group), len(group)
        )
        for name, group in groups.items()
    }


def collect_sample(interval_seconds: float) -> Sample:
    query = win32pdh.OpenQuery()
    try:
        # Counter names are translated on non-English Windows, so ask for the English ones.
        cpu = win32pdh.AddEnglishCounter(query, PROCESS_CPU_PATH)
        memory = win32pdh.AddEnglishCounter(query, PROCESS_MEMORY_PATH)
        host = {
            label: win32pdh.AddEnglishCounter(query, path) for label, path in HOST_PATHS.items()
        }
        win32pdh.CollectQueryData(query)  # percentages need two samples
        time.sleep(interval_seconds)
        started = time.perf_counter()
        win32pdh.CollectQueryData(query)
        return Sample(
            host={
                label: win32pdh.GetFormattedCounterValue(counter, VALUE_FORMAT)[1]
                for label, counter in host.items()
            },
            process_cpu=win32pdh.GetFormattedCounterArray(cpu, VALUE_FORMAT),
            process_memory=win32pdh.GetFormattedCounterArray(memory, VALUE_FORMAT),
            read_ms=(time.perf_counter() - started) * 1000,
        )
    finally:
        win32pdh.CloseQuery(query)


def count_paths(pids: Iterable[int]) -> Counter[str]:
    """Look up executable paths, which the counters do not provide."""
    results: Counter[str] = Counter()
    for pid in pids:
        try:
            results["readable" if psutil.Process(pid).exe() else "empty"] += 1
        except psutil.Error as error:
            results[type(error).__name__] += 1
    return results


def print_apps(apps: Mapping[str, AppUsage], core_count: int) -> None:
    for name in sorted(apps, key=lambda name: apps[name].cpu_pct, reverse=True)[:TOP_COUNT]:
        app = apps[name]
        print(
            f"  {app.cpu_pct:6.2f}% = {app.cpu_pct * core_count / 100:5.2f} cores"
            f"  {app.memory_bytes / MIB:6.0f} MiB  {name} ({app.process_count})"
        )


def main() -> None:
    interval_seconds = float(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INTERVAL_SECONDS
    core_count = psutil.cpu_count() or 1
    sample = collect_sample(interval_seconds)
    processes = parse_processes(sample.process_cpu, sample.process_memory, core_count)

    started = time.perf_counter()
    paths = count_paths(process.pid for process in processes)
    paths_ms = (time.perf_counter() - started) * 1000

    attributed_pct = sum(process.cpu_pct for process in processes)
    print(f"Average over {interval_seconds:g} s, {len(processes)} processes")
    print(f"Counter read: {sample.read_ms:.0f} ms; all paths, needed once: {paths_ms:.0f} ms")
    print(f"Paths: {dict(paths)}")
    for label, value in sample.host.items():
        print(f"{label}: {value:.1f}%")
    print(f"Attributed to processes: {attributed_pct:.1f}%")
    print(f"Unattributed: {sample.host['CPU time'] - attributed_pct:.1f}%")
    print("Applications:")
    print_apps(group_by_name(processes), core_count)


if __name__ == "__main__":
    main()
