# Development journal

Newest entry first.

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
