# /// script
# requires-python = ">=3.15"
# dependencies = ["pywin32==312"]
# ///
"""Spike: do the Windows thermal zones say anything useful about CPU temperature?

Usage: uv run spikes/probe_thermal_zones.py [samples]
"""

import sys
import time

import win32pdh

TEMPERATURE_PATH = r"\Thermal Zone Information(*)\High Precision Temperature"
PASSIVE_LIMIT_PATH = r"\Thermal Zone Information(*)\% Passive Limit"
CPU_PATH = r"\Processor Information(_Total)\% Processor Time"

DEFAULT_SAMPLES = 5
INTERVAL_SECONDS = 1.0
KELVIN_OFFSET = 273.15


def to_celsius(tenths_of_kelvin: float) -> float:
    return tenths_of_kelvin / 10 - KELVIN_OFFSET


def format_zones(temperatures: dict[str, float], passive_limits: dict[str, float]) -> str:
    """Format every zone. A passive limit below 100% means the system slows the CPU down."""
    return "  ".join(
        f"{zone}: {to_celsius(value):.1f} C, limit {passive_limits.get(zone, 0):.0f}%"
        for zone, value in temperatures.items()
    )


def main() -> None:
    samples = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SAMPLES
    query = win32pdh.OpenQuery()
    try:
        # Counter names are translated on non-English Windows, so ask for the English ones.
        temperature, passive_limit, cpu = (
            win32pdh.AddEnglishCounter(query, path)
            for path in (TEMPERATURE_PATH, PASSIVE_LIMIT_PATH, CPU_PATH)
        )
        win32pdh.CollectQueryData(query)  # CPU usage needs two samples
        for _ in range(samples):
            time.sleep(INTERVAL_SECONDS)
            started = time.perf_counter()
            win32pdh.CollectQueryData(query)
            temperatures = win32pdh.GetFormattedCounterArray(temperature, win32pdh.PDH_FMT_DOUBLE)
            limits = win32pdh.GetFormattedCounterArray(passive_limit, win32pdh.PDH_FMT_DOUBLE)
            cpu_pct = win32pdh.GetFormattedCounterValue(cpu, win32pdh.PDH_FMT_DOUBLE)[1]
            read_ms = (time.perf_counter() - started) * 1000
            print(f"CPU {cpu_pct:5.1f}%  {format_zones(temperatures, limits)}  ({read_ms:.1f} ms)")
    except win32pdh.error as error:
        print(f"Thermal zones are not available on this machine: {error}")
    finally:
        win32pdh.CloseQuery(query)


if __name__ == "__main__":
    main()
