# ADR-0001: Technology stack

- **Status:** accepted
- **Date:** 2026-12-16

## Context

Ekho is a Python service with a CPU-bound speech-recognition stage, I/O-bound collection and
language-model stages, a PostgreSQL store and, later, an HTTP API and a web dashboard. It is
developed on Windows and macOS and runs in CI on Linux. It is also a showcase, so every tool must be
current, explainable and checked by CI, and the setup must stay small enough for one developer.

This ADR covers the foundation laid in Phase 0. Later choices (ASR engine, matcher, model per stage,
job queue, API) get their own ADRs when they are made, from measurements.

## Decision

| Concern | Choice | Why |
|---|---|---|
| Runtime | Python 3.12 (`>=3.12,<3.13`) | The widest prebuilt-wheel coverage for the CPU ML stack on all three OSes; security fixes until October 2028. One tested interpreter; widen on purpose. |
| Packaging | uv, `uv.lock`, src layout, `uv_build` backend | One fast tool for Python versions, environments and a cross-platform lockfile. The src layout makes the tests run against the installed package, not the working tree. |
| Tasks | poethepoet, in `pyproject.toml` | Cross-platform without bash or make; `poe check` is exactly what CI runs. |
| Lint and format | ruff, with a curated rule set | One tool replaces flake8, isort, black and most of pylint; the rules are listed by family, so each can be explained. |
| Types | mypy `--strict` with the pydantic plugin | The established checker; the plugin types pydantic models precisely. |
| Tests | pytest, pytest-cov (90 % floor, branch coverage) | Fixtures, parametrization and markers (`db`). pytest-asyncio, hypothesis, respx and syrupy join when the first test needs them. |
| CLI | Typer | Commands and options come from type hints. |
| Settings | pydantic-settings | Typed and validated at start-up; secrets masked; misspelled variables rejected. |
| Logging | structlog, JSON or console | Key-value records; context through `contextvars`; the standard library's records go through the same chain. |
| TLS | truststore | Verification against the OS certificate store, so TLS-inspecting networks work without turning verification off. |
| Database access | SQLAlchemy 2 async + asyncpg, Alembic | asyncpg is the fastest PostgreSQL driver for asyncio; SQLAlchemy 2 gives typed models and queries; Alembic is the standard migration tool. Alembic reads its configuration from `pyproject.toml`. |
| Database | PostgreSQL 18 | See [ADR-0002](0002-postgresql-18-and-local-database.md). |
| Hooks | pre-commit: ruff, mypy and the lock check through `uv run`; a guard against private files; a `commit-msg` check of the Conventional Commits format | One version of each tool, the one in `uv.lock`; mistakes stop before they become commits. |
| CI | GitHub Actions: `poe check` on Linux, Windows and macOS; database tests against `compose.yaml` | Both development OSes are tested; the documented local setup is exercised. Actions are pinned to commit SHAs. |

## Alternatives

- **Python 3.13 or 3.14.** Newer language features, but a higher risk of missing wheels in the ML
  stack on Windows. 3.12 keeps that risk lowest; the move up is one line once the stack supports it.
- **Poetry or pip-tools** instead of uv. Both work, but they are slower, and neither manages Python
  versions; uv covers environments, versions and locking in one tool.
- **hatchling or setuptools** instead of `uv_build`. More widespread, but they need configuration for
  a src layout that `uv_build` infers.
- **Make, just or nox** for tasks. Make and just need extra tools on Windows; nox is heavier than this
  project needs.
- **flake8, black, isort and pylint.** The same checks from four tools and four configurations.
- **pyright** instead of mypy. Faster, but the pydantic plugin and the established `--strict`
  conventions favor mypy.
- **Click or argparse.** Typer is built on the same ideas with less boilerplate.
- **loguru or plain `logging`.** loguru is pleasant but does not route the standard library's records
  as cleanly; plain logging has no structured context.
- **psycopg 3** (async) instead of asyncpg. A good choice with type hints; asyncpg is faster, and it is
  used only through SQLAlchemy, so its missing type hints do not leak.
- **certifi plus a custom CA bundle.** That breaks on every machine whose inspecting CA differs;
  truststore uses whatever the OS trusts.

## Consequences

- One command, `uv run poe check`, decides whether a change is done, locally and in CI.
- A misconfigured variable fails at start-up instead of silently using a default.
- The project does not run on Python 3.13+ until the bound is raised on purpose and CI is green there.
- asyncpg has no type hints; code reaches it only through SQLAlchemy.
- ruff and mypy upgrades go through `uv lock --upgrade-package …` and a green `poe check`; the
  pre-commit hooks follow automatically.
