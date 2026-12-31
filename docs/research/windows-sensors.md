# What Windows exposes about load and temperature

- Measured: 2026-12-23 to 2026-12-31
- Machine: ThinkPad X1 Extreme Gen 4, Core i7-11850H (16 logical cores), Intel UHD Graphics and NVIDIA RTX 3050 Ti, Windows 11
- Privileges: standard user, no administrator rights
- Scripts: [`spikes/`](../../spikes/). `sample_machine.py` combines all sources.

These are results from one machine. Temperatures have not been compared with HWiNFO yet.

## Summary

| Metric | Source | Works without admin | Notes |
|---|---|---|---|
| CPU, whole machine | `Process V2`, idle process | yes | 100% minus idle time |
| CPU per process | `Process V2`, `% Processor Time` | yes | 100% means one core, so divide by the core count |
| RAM per process | `Process V2`, `Working Set - Private` | yes | |
| RAM and swap, whole machine | `psutil` | yes | |
| Executable path | `psutil` | yes, except a few system processes | needed once per process |
| GPU load per process | `GPU Engine`, `Utilization Percentage` | yes | per card and per engine |
| GPU memory per process | `GPU Process Memory` | yes | dedicated and shared |
| GPU temperature, power, clock | NVML | yes, NVIDIA only | wakes a sleeping card |
| GPU load per process | NVML | no useful data | no processes were listed |
| CPU temperature | `Thermal Zone Information` | yes | one zone, delayed |
| CPU temperature per core | none found | no | needs kernel access |

## Cost

| Read | CPU time |
|---|---|
| All processes with `psutil` | 240 ms |
| All processes with `Process V2` | 6 ms |
| All Windows counters used by `sample_machine.py` | 7 ms |

Reading all counters every 2 seconds costs about 0.02% of the machine. The budget for the whole agent is 1%.

## Findings

### Processes

- One fully busy core should show as 6.25% of the machine. The counters reported 6.28% for a Windows process and 6.32% for a loop running in WSL.
- WSL appears as a single process, `vmmemWSL`.
- The private working set is the RAM used by one process only, so it can be summed. The sum of plain working sets was 8.2 GiB while only 6.9 GiB of RAM was in use, because shared memory is counted many times.
- The dedicated counter for total CPU is noisy. On a quiet machine it jumped between 0% and 7.5%, while the total derived from the idle process stayed between 1.1% and 3.9% and matched the sum of the processes.
- Task Manager shows CPU utility, which depends on the clock speed. In one test it was 23% while the cores were busy 13% of the time. We use the busy time, because it adds up over processes.

### Graphics cards

- The machine has two cards, and one process can use both at the same time. The data model must support any number of cards.
- A card has several engines that work in parallel, such as 3D, copy, video decode and video encode. Their percentages must not be added up.
- Decoding was visible in Chrome as `VideoDecode` and `VideoProcessing` on the Intel card. Encoding has not been observed yet, and the Intel card has no engine named `VideoEncode`.
- Windows lists 14 engines for the NVIDIA card, 6 of them named `Copy`, and 13 for the Intel card. 7 of the Intel engines have no name. A fixed set of engine fields would hide their load, so the data contract uses a list of engines.
- An integrated card has little or no dedicated memory and uses RAM, which Windows reports as shared memory.
- `dwm.exe` composes the desktop on behalf of other applications. It used 36% of the Intel card while a game was running, so ranking by usage alone can point at the wrong application.
- Windows also lists `Microsoft Basic Render Driver`, which renders on the CPU. It is not a real card and is filtered out.
- The adapter ID (LUID) used by the counters is not permanent. NVML provides a permanent UUID for NVIDIA cards.

### NVML and a sleeping card

Windows puts the NVIDIA card to sleep when nothing uses it. Its power state was checked about 43 times in each 14-second run:

| Activity | Checks with the card awake | Wake-ups |
|---|---|---|
| None (two runs) | 0 | 0 |
| NVML read about every 2 s | 21 | 7 |
| Windows GPU counters | 0 | 0 |

An NVML read took about 500 ms when the card was asleep and 5 ms when it was awake.

**Rule:** read NVML only when the Windows counters show that the card is in use. Otherwise report no measurement.

### CPU temperature

- The single zone, `THM0`, rose from 46°C to 94°C while 8 of 16 logical cores were busy for 15 seconds, and returned to 45°C within about 18 seconds.
- It updates every 2 seconds and lags behind the load by several seconds.
- The name does not say where the sensor is. It follows the CPU load, but this still has to be confirmed with HWiNFO.
- Other machines may report a constant value or no zone at all.

## Open questions

- How close is `THM0` to the CPU package temperature in HWiNFO?
- Which engine does video encoding use on the Intel card?
- Which engine and which process does Windows report for a dynamic camera background? It can load the integrated card while the NVIDIA card is almost idle.
- Does keeping NVML initialized, without reading from it, keep the card awake?
- What does the agent miss without administrator rights when it runs as a Windows service?
- What is the overhead of the complete agent? Only the counter reads were measured here.
