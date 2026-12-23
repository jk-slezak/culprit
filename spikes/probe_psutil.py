# /// script
# requires-python = ">=3.15"
# dependencies = ["psutil==7.2.2"]
# ///
"""Spike: which host and process metrics can psutil read without admin rights?"""

import time
from collections import Counter
from dataclasses import dataclass

import psutil

INTERVAL_SECONDS = 2.0
TOP_COUNT = 8
IDLE_PID = 0  # Windows reports idle time as a process
MIB = 1024**2


@dataclass(frozen=True)
class ProcessReading:
    name: str
    cpu_seconds: float
    working_set_bytes: int
    private_bytes: int


# A PID can be reused, so the start time is part of the identity.
type ProcessKey = tuple[int, float]
type Snapshot = dict[ProcessKey, ProcessReading]


def machine_cpu_pct(cpu_seconds: float, elapsed_seconds: float, core_count: int) -> float:
    """Convert CPU time to a percentage of the whole machine."""
    return 100 * cpu_seconds / (elapsed_seconds * core_count)


def cpu_usage(
    before: Snapshot, after: Snapshot, elapsed_seconds: float, core_count: int
) -> dict[ProcessKey, float]:
    """Return CPU usage of the processes present in both snapshots."""
    return {
        key: machine_cpu_pct(
            after[key].cpu_seconds - before[key].cpu_seconds, elapsed_seconds, core_count
        )
        for key in before.keys() & after.keys()
    }


def read_process(process: psutil.Process) -> tuple[ProcessKey, ProcessReading]:
    with process.oneshot():
        cpu = process.cpu_times()
        memory = process.memory_info()
        reading = ProcessReading(process.name(), cpu.user + cpu.system, memory.rss, memory.private)
        return (process.pid, process.create_time()), reading


def take_snapshot() -> tuple[Snapshot, Counter[str]]:
    snapshot: Snapshot = {}
    errors: Counter[str] = Counter()
    for process in psutil.process_iter():
        if process.pid == IDLE_PID:
            continue
        try:
            key, reading = read_process(process)
            snapshot[key] = reading
        except psutil.Error as error:
            errors[type(error).__name__] += 1
    return snapshot, errors


def count_exe_access() -> Counter[str]:
    """Count processes by whether their executable path is readable."""
    results: Counter[str] = Counter()
    for process in psutil.process_iter():
        try:
            results["readable" if process.exe() else "empty"] += 1
        except psutil.Error as error:
            results[type(error).__name__] += 1
    return results


def print_host(total_pct: float, core_pcts: list[float]) -> None:
    memory = psutil.virtual_memory()
    print(f"CPU total: {total_pct:.1f}%  cores: {core_pcts}")
    print(f"RAM used: {memory.used / MIB:.0f} of {memory.total / MIB:.0f} MiB")
    print(f"Swap used: {psutil.swap_memory().used / MIB:.0f} MiB")
    print(f"Temperature API available: {hasattr(psutil, 'sensors_temperatures')}")


def print_top(usage: dict[ProcessKey, float], snapshot: Snapshot) -> None:
    for key in sorted(usage, key=lambda key: usage[key], reverse=True)[:TOP_COUNT]:
        reading = snapshot[key]
        print(
            f"{usage[key]:6.2f}%  {reading.working_set_bytes / MIB:7.0f} MiB working set"
            f"  {reading.private_bytes / MIB:7.0f} MiB private  {reading.name}"
        )


def main() -> None:
    core_count = psutil.cpu_count() or 1
    psutil.cpu_percent()  # the first call only primes the counter
    psutil.cpu_percent(percpu=True)

    started = time.monotonic()
    before, _ = take_snapshot()
    snapshot_seconds = time.monotonic() - started
    time.sleep(INTERVAL_SECONDS)
    total_pct = psutil.cpu_percent()
    core_pcts = psutil.cpu_percent(percpu=True)
    elapsed = time.monotonic() - started
    after, errors = take_snapshot()

    usage = cpu_usage(before, after, elapsed, core_count)
    print_host(total_pct, core_pcts)
    print(f"Logical cores: {core_count}, one snapshot took {snapshot_seconds * 1000:.0f} ms")
    print(f"Processes read: {len(after)}, errors: {dict(errors)}")
    print(
        f"Started: {len(after.keys() - before.keys())}, ended: {len(before.keys() - after.keys())}"
    )
    print(f"Executable path: {dict(count_exe_access())}")
    print(f"Sum of process CPU: {sum(usage.values()):.1f}% (compare with CPU total)")
    print_top(usage, after)


if __name__ == "__main__":
    main()
