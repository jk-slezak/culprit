# culprit-contracts

The format of the data that the agent sends to the backend.

> **Status: draft.** Pydantic models validate [snapshots](src/culprit_contracts/snapshot.py) and [capabilities](src/culprit_contracts/capabilities.py). The model for the batch is not implemented yet; the [example](examples/windows-laptop.json) shows the whole format.

## Structure

The agent measures the machine every second and sends a batch about every 30 seconds.

```
batch
├── capabilities       what the agent can measure on this machine
└── snapshots[]        one measurement period
    ├── time           start and end of the period
    ├── host           the whole machine
    │   └── gpus[]     one entry per graphics card, with its engines[]
    └── apps[]         the most active applications, and <other>
        └── gpus[]     one entry per card that the application uses
```

Applications are part of the host. Their usage must not be added to the host usage.

## Rules

- **Units** are part of the field name: `_pct`, `_bytes`, `_celsius`.
- **Percentages** describe the whole device. A CPU value of 100% means that all cores are busy.
- **Percentages must be at least 0 and below 101.** The usage of an application is a sum over its processes, so rounding and measurement noise can push it slightly above 100, for example to 100.3. The small margin keeps such a sample, while a clearly wrong value such as 9000 is rejected. The dashboard should show at most 100%.
- **Times** are in UTC, in ISO 8601 format.
- **`null` means "not measured".** Zero is a measured value. A sleeping graphics card has an engine usage of `0` and a temperature of `null`.
- **Every field must be present.** An unmeasured value is sent as `null`, never left out, so a forgotten field is an error.
- **CPU usage** is an average over the period of the snapshot.
- **Snapshots** must not overlap, but gaps are allowed, for example after the computer was asleep.
- **Applications don't add up to the host.** Part of the CPU usage can't be assigned to a process, and the system and shared memory use RAM too. The agent does not hide this difference.

## Fields

### Batch

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `schema_version` | integer | constant in this package | never | reading batches from older agents |
| `batch_id` | UUIDv7 | agent, created once per batch | never | ignoring a batch that was sent twice |
| `host_id` | text | agent configuration | never | separating data from different machines |
| `agent_version` | text | agent package | never | diagnosing problems |
| `sent_at` | UTC time | system clock | never | measuring the delivery delay |
| `capabilities` | object | agent | never | telling a missing sensor from a failed read |
| `snapshots` | list | agent | never | all charts and the spike analysis |

`batch_id` stays the same when a batch is sent again.

### Capabilities

Some metrics have no source on some machines. `capabilities` tells such a metric from one whose read failed:

| Flag | Value in a snapshot | Meaning | Shown to the user |
|---|---|---|---|
| `false` | `null` | the agent has no source for this metric | not available on this computer |
| `true` | `null` | there is no value for this period | a gap in the chart, "no measurement" |
| `true` | a number | measured | the chart |
| `false` | a number | a bug in the agent | |

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `cpu_temperature_celsius` | true or false | agent | never | hiding the CPU temperature chart |
| `gpus` | list | agent | never, a machine without a card has an empty list | flags of each card |
| `gpus[].gpu_id` | text | same as in the snapshots | never | matching the flags to a card |
| `gpus[].temperature_celsius` | true or false | agent | never | hiding the temperature chart of a card |

- `false` does not mean that the hardware has no sensor. An Intel card has the value `false` because the agent reads card temperatures only through NVML, which supports only NVIDIA.
- A flag describes the source, not the current state. A sleeping NVIDIA card keeps `true`, although its temperature is `null`.
- When the agent can't check whether a source exists, for example because NVML failed to start, it must not report `false` as if the source did not exist.
- Every card in the snapshots must be described here, exactly once.
- Only these metrics have a flag. For the other metrics, `null` always means that the read failed. Engines need no flag, because the host lists only those that exist.

### Snapshot

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `time.start`, `time.end` | UTC time | system clock | never | chart axis, selecting a time range |

### Host

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `cpu_pct` | % of all cores | Windows counters, 100% minus idle time | the read failed | CPU chart, spike detection |
| `mem_bytes` | bytes of RAM in use | `psutil` | the read failed | RAM chart, spike detection |
| `mem_total_bytes` | bytes of RAM that Windows can use | `psutil` | the read failed | showing RAM usage as a percentage |
| `cpu_temperature_celsius` | °C | Windows thermal zone | there is no zone, or the read failed | temperature chart, spike detection |
| `gpus` | list | Windows counters | never, a machine without a card has an empty list | GPU charts |

The thermal zone refreshes every 2 seconds, so values repeat. Its name does not say where the sensor is. See [Windows sensors](../docs/research/windows-sensors.md).

### Application

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `app_key` | text | executable name | never | following one application over time |
| `display_name` | text | not decided yet | never | labels in the dashboard |
| `tags` | list | agent rules | never, may be empty | filters: `self` is culprit, `virtualization` is WSL and Docker |
| `cpu_pct` | % of all cores | Windows counters | the read failed | ranking, explaining spikes |
| `mem_bytes` | bytes of RAM | Windows counters, private working set | the read failed | ranking, explaining spikes |
| `gpus` | list | Windows counters | never, empty if no card is used | ranking, explaining spikes |

- One entry covers all processes of an application, so it has no process ID.
- `app_key` is `<other>` for the sum of the measured applications that are not listed separately. A file name in Windows can't contain `<`, so it can't be confused with a real program.

### Graphics card

The same fields describe a card in `host` and in an application, except for the temperature, which only the host has.

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `gpu_id` | text | not decided yet | never | matching application usage to a card |
| `mem_dedicated_bytes` | bytes of the card's own memory | Windows counters | the read failed | GPU memory chart |
| `mem_shared_bytes` | bytes of RAM used by the card | Windows counters | the read failed | GPU memory chart, mainly for integrated cards |
| `engines` | list | Windows counters | never | GPU charts, explaining spikes |
| `temperature_celsius` | °C | NVML, NVIDIA only | the card is not in use, is not from NVIDIA, or the read failed | temperature chart, spike detection |

An integrated card has little or no memory of its own and uses RAM instead. `mem_shared_bytes` is part of the RAM, so it must not be added to the RAM usage of the host.

### Graphics card engine

A card has several engines that work in parallel, such as 3D, copy or video decode.

| Field | Unit | Source | `null` when | Used for |
|---|---|---|---|---|
| `engine_index` | integer | Windows counters | never | matching application usage to an engine |
| `kind` | text | Windows counters, set by the driver | Windows gives no name | chart labels |
| `usage_pct` | % of the engine | Windows counters | the read failed | GPU charts, explaining spikes |

- The host lists every engine of a card, also those with a usage of `0`. An engine that is not on the list does not exist.
- An application lists only the engines that it uses.
- When a read fails, the host still lists the known engines, with a `usage_pct` of `null`. An empty list would mean that the card has no engines.
- `engine_index` is unique within a card. `kind` is not: a card can have several copy engines.
- Usage must not be added across engines. Usage of one engine, with the same `gpu_id` and `engine_index`, can be added across applications.

## Open questions

- Which engine does video encoding use on an Intel card? It has no engine named `VideoEncode`, but it has several engines without a name.
- What is a permanent `gpu_id` for a card that is not from NVIDIA?
- Where does `display_name` come from?
- Does `sent_at` change when a batch is sent again?
- Does the backend reject, ignore or log unknown fields?
- How large can a batch be?

## Tests

```
uv run pytest contracts
```
