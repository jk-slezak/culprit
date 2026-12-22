# Existing monitoring tools

- Checked: 2026-12-22
- Method: documentation and source code only. Nothing here has been measured yet. Observations from running HWiNFO and Netdata on the development laptop will be added later.

## Question

Which existing tool can answer "what caused this load spike?" after the fact, on Windows?

## Summary

| | atop | below | Netdata | HWiNFO | Performance Monitor |
|---|---|---|---|---|---|
| Runs on Windows | no | no | yes | yes | yes |
| Keeps history | yes | yes | yes | yes, CSV log | yes, log files |
| Load per process or application | both | process and cgroup | both | not found | process |
| GPU load per process | NVIDIA, through a daemon | not documented | not documented | not found | yes, through GPU counters |
| CPU temperature | not documented | not documented | yes, on Windows with its optional driver | yes | not checked |
| Detects unusual load | highlights high usage | not documented | yes, machine learning per metric | not checked | fixed thresholds |
| Names the application behind a spike | no | no | no, it ranks metrics | no | no |

"Not documented" and "not found" mean that the sources below don't mention it. They don't prove that the feature is missing.

## Tools

### atop (Linux)

- Records system and process activity to a file. The packaged default is one sample every 10 minutes, kept for 28 days ([defaults](https://github.com/Atoptool/atop/blob/master/atop.default)).
- Includes processes that finished during the interval, and can sum usage per program name ([atoptool.nl](https://www.atoptool.nl/)).
- Collects NVIDIA GPU usage per process through the separate `atopgpud` daemon ([manual](https://github.com/Atoptool/atop/blob/master/man/atopgpud.8)).
- **Gap:** Linux only. The user has to find the right moment and interpret it.

### below (Linux)

- Records system data and replays it later, for example `below replay -t "3m ago"`. It is built around cgroups and requires cgroup v2 ([README](https://github.com/facebookincubator/below)).
- **Gap:** Linux only. It replays the past but doesn't explain it.

### Netdata (Linux, Windows and others)

This is the closest existing tool.

- Groups processes into applications, also on Windows, where it can use the friendly name of the program. It accounts for short-lived processes too ([apps.plugin](https://github.com/netdata/netdata/blob/master/src/collectors/apps.plugin/README.md)).
- Collects every second. By default it keeps per-second data for up to 14 days, per-minute data for 3 months and per-hour data for 2 years, with a size limit for each tier ([database](https://github.com/netdata/netdata/blob/master/src/database/CONFIGURATION.md)).
- Trains models for each metric to flag anomalies ([machine learning](https://github.com/netdata/netdata/blob/master/src/ml/README.md)). Anomaly Advisor then ranks metrics by anomaly severity for a selected time window ([Anomaly Advisor](https://learn.netdata.cloud/docs/ai-&-ml/anomaly-advisor)).
- Reads NVIDIA GPU load and temperature on Windows. The documented metrics are per GPU, not per process ([nvidia_smi](https://github.com/netdata/netdata/blob/master/src/go/plugin/go.d/collector/nvidia_smi/metadata.yaml)).
- Reads CPU temperature on Windows through its own optional kernel driver ([windows.plugin](https://github.com/netdata/netdata/blob/master/src/collectors/windows.plugin/metadata.yaml)).
- **Gap:** the result is a ranked list of metrics that the user has to interpret, not a statement such as "71% of this spike came from Chrome". No per-process GPU load was found in its documentation.

### HWiNFO (Windows)

- Logs hardware sensors, such as temperatures, power and clocks, to a CSV file ([logging guide by XMG](https://help.xmg.gg/hc/en-gb/articles/17824800029725)).
- We use it as the reference for temperature readings.
- **Gap:** the sources describe hardware sensors only, with no link to the applications causing the load. The official website could not be read automatically, so this needs checking in the program itself.

### Performance Monitor (Windows)

- Logs performance counters over time with data collector sets ([Microsoft guide](https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/troubleshoot-performance-problems-in-windows)).
- Has counters per process. On Windows 11 the `Process V2` set includes the process ID in the instance name, which avoids mixing up processes with the same name ([Collecting Performance Data](https://learn.microsoft.com/en-us/windows/win32/perfctrs/collecting-performance-data)).
- Exposes GPU load per process through `GPU Engine` instances that contain the process ID ([Microsoft Q&A](https://learn.microsoft.com/en-us/answers/questions/5641645/how-to-get-the-special-process-gpu-usage-with-the)).
- Can run a task when a counter crosses a fixed threshold ([logman create alert](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/logman-create-alert)).
- **Gap:** it provides raw counters. Grouping into applications and explaining a spike is left to the user.

## Conclusions

1. **History per application on Windows is not unique.** Netdata already has it.
2. **The gap is the explanation.** None of the five tools is documented to turn a spike into a short answer that names applications and their share of it.
3. **GPU load per application on Windows looks like a second gap.** Windows exposes the counters, but no checked tool combines them with application grouping and history.
4. **Reading CPU temperature on Windows needs kernel access.** Netdata uses its own driver for it, which confirms that a separate privileged component is a realistic design.
5. **`Process V2` is worth testing** in the Windows spike as a source of per-process data.

## To verify on the development laptop

- How Netdata groups common applications such as Chrome and Teams.
- Whether Netdata shows any GPU load per process.
- Whether an artificial CPU spike is easy to trace to its cause in Netdata.
- What HWiNFO writes to its CSV log, and whether anything in it relates to processes.
