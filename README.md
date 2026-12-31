# culprit

[![CI](https://github.com/jk-slezak/culprit/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/jk-slezak/culprit/actions/workflows/ci.yml)

Finds out which application caused a CPU, GPU or memory spike.

> **Status: early development.** The project setup, the development database and a study of the [Windows data sources](docs/research/windows-sensors.md) are in place. The [data contract](contracts/README.md) is in progress. The agent, the API and the dashboard are not implemented yet.

## Why

Task Manager shows what is using the machine right now. It can't tell you why the fans were loud twenty minutes ago.

culprit is meant to record load per application, detect spikes and explain them, for example:

> CPU spike 14:32–14:36: 71% Chrome, 18% Teams

Windows 11 is the first supported platform. Linux is planned for later.

## Planned architecture

```mermaid
flowchart LR
    subgraph Windows
        helper["Sensor helper (C)<br/>CPU temperature"] -->|named pipe| agent["Agent (Python)<br/>samples and groups processes"]
    end
    subgraph WSL2["WSL2 / Docker"]
        api["Backend (FastAPI)<br/>ingest, queries, spike detection"] <--> db[("TimescaleDB")]
    end
    agent -->|batches| api
    api --> dashboard["Dashboard (React)"]
```

The agent runs natively on Windows, because a WSL2 virtual machine can't see Windows processes or sensors. It is meant to record on its own, so the backend can be started later, when you want to analyze a recording.

## Repository layout

| Path | Contents |
|---|---|
| `contracts/` | Data contract shared by the agent and the backend |
| `agent/` | Agent that samples system load |
| `backend/` | API, storage and spike detection |
| `deploy/` | Docker Compose file for the development database |
| `spikes/` | Throwaway scripts that check what Windows exposes |
| `docs/adr/` | Architecture decision records |
| `docs/research/` | Existing tools, and measurements of Windows sensors and counters |
| `docs/journal.md` | Development journal |

## Development setup

You need Windows 11 with WSL2, Docker inside WSL2, and [uv](https://docs.astral.sh/uv/) in the version set by `required-version` in `pyproject.toml`. uv installs the right Python version by itself.

Install the dependencies and git hooks on Windows:

```powershell
uv sync
uv run pre-commit install
```

Run the checks:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy agent backend contracts
uv run pytest
```

Start the database in WSL2, from the repository directory:

```bash
cp deploy/.env.example deploy/.env   # then set your own password
docker compose -f deploy/docker-compose.yml up -d --wait
```

`docker compose -f deploy/docker-compose.yml down` stops it and keeps the data.

## License

[MIT](LICENSE)
