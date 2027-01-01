# Development journal

Newest entry first.

## 2027-01-01: capabilities of the machine

**Done**
- `Capabilities` model: one flag for the CPU temperature, and one for the temperature of each card.
- The example batch shows both kinds of `null`: a missing source and a failed read. Tests check that the flags match the snapshots.

**Decisions**
- `false` means that the agent has no source for the metric on this machine, not that the hardware has no sensor.
- A flag describes the source, not the current state, so a sleeping card keeps `true`.
- The user sees "not available on this computer" for a missing source, and a gap with "no measurement" for a failed read.

**Open**
- What does the agent report when it can't check whether a source exists, for example when NVML fails to start? It must not send `false` (stage 3).
- What does the backend do with a batch that has the flag `false` and a measured value? Only the example is checked for now.

**Next**
- `Batch` on a new branch: `schema_version`, `batch_id`, size limits, unknown fields, and how old batches without a new field are read.

## 2026-12-31: every GPU engine in the contract

**Done**
- GPU memory is split into dedicated and shared, because an integrated card uses RAM.
- The fixed engine fields are replaced by a list of engines, with their number, name and usage.
- Each rule of the model was broken on a copy to check that a test catches it.

**Decisions**
- The case that started this project must be supported: a dynamic camera background loaded the integrated card while the NVIDIA card was almost idle.
- The dashboard should show every engine, like Task Manager. This replaces the decision from 2026-12-30 about separate fields for 3D, copy, decode and encode.
- The host lists all engines, and an application lists only those it uses. A failed read is `null`, not an empty list.
- Pull requests should be much smaller, for example one per step instead of one per stage.

**Open**
- The camera case has not been measured yet: which engine and which process does Windows report?
- The engine list makes batches larger, by an estimate from 13 MiB to about 25 MiB of JSON for 2 hours.
- The database needs a table or a JSON column for engines (stage 4).

**Next**
- Merge the current state, then `Capabilities` on a new branch. Two flags seem enough: CPU temperature, and the temperature of each card.

## 2026-12-30: contract models

**Done**
- Finished the tests of the example batch and wrote a README that describes every field.
- Pydantic models for `Period`, `HostSample`, `AppSample` and `Snapshot`.
- Tests for the models. Each rule was broken on purpose to check that a test catches it, which exposed several tests that checked nothing.

**Decisions**
- Every field is required, and `null` means "not measured".
- Graphics cards have separate fields for 3D, copy, video decode and video encode. The host also reports its total RAM.
- Percentages must be below 101, because sums over processes can slightly exceed 100.
- Numeric fields are strict, so text such as `"1.4"` is rejected.

**Open**
- Requiring every field conflicts with adding metrics later: old batches in the buffer won't have the new field. To be solved together with the handling of unknown fields.
- `THM0` has not been compared with HWiNFO.
- The permanent ID of a card that is not from NVIDIA, and the source of `display_name`.
- ADRs for the metric sources, the shared package, the sample format and versioning.

**Next**
- `Capabilities`: decide what a user sees when a sensor is missing and when a read failed. The shape of the model follows from that.
- Then `Batch` with `schema_version`, more examples and the ADRs.

## 2026-12-29: first test of the example batch

**Done**
- Finished the test that compares the CPU usage of applications with the host, for every snapshot.
- Planned the tests for time periods as three separate rules: order, overlap and sending time.

**Decisions**
- `dict[str, Any]` stays in the tests until the Pydantic model of the batch replaces it.

## 2026-12-28: format of the batch

**Done**
- Designed the batch as an example JSON file, before writing any models.
- Estimated the cost of sampling: about 13 ms of CPU time per snapshot, without grouping processes and sending data.

**Decisions**
- A batch contains snapshots: one period with the host and its applications. This replaces a single list of mixed samples.
- The agent takes a snapshot every second and sends a batch about every 30 seconds.
- The agent records on its own, and the analysis runs on demand for a stored time range. A live view is optional.
- An application is identified by its executable name, not by a process ID. The remaining applications are summed under `<other>`.

## 2026-12-27: all sources in one sample

**Done**
- A script that combines all sources into one sample of the machine.
- [Findings about Windows sensors and counters](research/windows-sensors.md).

**Decisions**
- Total CPU usage is derived from the idle process, because the dedicated counter jumped between 0% and 7.5% on a quiet machine.

## 2026-12-26: Windows counters and sensors

**Done**
- Probe scripts for GPU usage per application, process counters, NVML and thermal zones.

**Decisions**
- The format must support any number of graphics cards.
- Process data comes from the `Process V2` counters: 6 ms per read instead of 240 ms with `psutil`. Application memory is the private working set.
- NVML is read only while the NVIDIA card is in use, because reading it wakes a sleeping card.

## 2026-12-23: plan for the data contract

**Done**
- Planned the data contract and wrote the first probe script, which uses `psutil`.

**Decisions**
- Check what the hardware exposes before designing the format.
- One Pydantic package shared by the agent and the backend, with one field per metric.
- A batch carries an integer `schema_version`, a UUIDv7 as `batch_id`, the `host_id` and the `capabilities` of the machine.

## 2026-12-22: project setup

**Done**
- uv workspace with three packages: `agent`, `backend`, `contracts`.
- ruff, mypy in strict mode, pytest, pre-commit hooks, and CI on GitHub Actions.
- Docker Compose file with TimescaleDB for development.

**Decisions**
- MIT license ([ADR 0002](adr/0002-repository-license.md)).
- Python 3.15, because psutil, pywin32 and asyncpg already ship Windows wheels for it.
- Tool versions live in one place: `uv.lock`, and `required-version` for uv itself.
- Windows 11 comes first. Linux will be a second system on the same laptop later, and the distribution is still open.

**Open**
- Baseline measurements from HWiNFO and Netdata on Windows.
- The Linux baseline waits until Linux is installed.

**Next**
- Compare existing monitoring tools, then check what the Windows sensors and counters really expose.
