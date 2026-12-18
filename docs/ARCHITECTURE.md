# Architecture

This document describes the design and marks what exists today. The product and the phase plan are
in [PROJECT_BRIEF.md](PROJECT_BRIEF.md); decisions and their trade-offs are in [adr/](adr/).

## Principles

- **Ports and adapters.** The domain and the pipeline depend on small `typing.Protocol` interfaces:
  source adapter, HTTP client, storage, ASR engine, aligner, matcher, model gateway, notifier.
  Adapters implement them at the edges; tests substitute fakes.
- **Pure core.** Normalization, matching, scoring and evidence checks have no side effects and are
  unit-tested, including property tests. I/O lives at the edges.
- **Durable, idempotent stages.** Each stage reads and writes its state in PostgreSQL, uses unique
  keys and explicit status transitions, and can be retried: a killed worker resumes without losing or
  duplicating work.
- **Measured, not claimed.** Quality numbers come from evaluation scripts and saved reports.

## Pipeline

```mermaid
flowchart LR
  S[Sources: podcast RSS, local files] --> D[Discover] --> F[Fetch]
  F --> N[Normalize + VAD] --> T[Transcribe + align]
  T --> C[Candidates: normalize, inflect, fuzzy]
  C --> A[LLM assess: verify, tone, type, evidence]
  A --> DB[(PostgreSQL)]
  DB --> API[FastAPI] --> W[Angular dashboard]
  DB --> AL[Telegram alerts]
```

1. **Discover** new episodes from configured sources (podcast RSS, local files).
2. **Fetch** the audio politely: per-host rate limits, retries with backoff, conditional GET, size
   limits, content-addressed storage.
3. **Normalize** to 16 kHz mono with ffmpeg; split long audio on speech boundaries (VAD) with an exact
   mapping back to the original timeline.
4. **Transcribe and align** with a Georgian ASR engine; word timings come from the engine or from
   forced alignment.
5. **Detect candidates** deterministically, for recall: Georgian normalization, inflection-aware alias
   matching, fuzzy tolerance for typical recognition errors.
6. **Assess** each candidate with a language model, for precision: is it really this entity, tone,
   type, a one-sentence Georgian summary and a verbatim evidence quote that code verifies against the
   transcript window.
7. **Index** for full-text search, then **alert** on new mentions.

## Modules

| Module | Responsibility | Status |
|---|---|---|
| `ekho.config` | Typed settings from `EKHO_*` variables and `.env` | Phase 0 ✓ |
| `ekho.logging` | One structlog chain for our records and the standard library's; JSON or console | Phase 0 ✓ |
| `ekho.cli` | The `ekho` command (Typer) | Phase 0 ✓ skeleton |
| `ekho.db` | SQLAlchemy metadata with a naming convention; Alembic migrations | Phase 0 ✓ baseline |
| `ekho.ingest` | Source adapters, polite HTTP client, feed parsing, content-addressed storage | Phase 1 ✓ feed and download; Phase 2 |
| `ekho.audio` | ffmpeg normalization, VAD chunking, time mapping | Phase 1–3 |
| `ekho.asr` | ASR engine protocol and adapters, alignment | Phase 1–3 |
| `ekho.nlp` | Georgian normalization, transliteration, inflection-aware matching | Phase 1–4 |
| `ekho.llm` | Model gateway protocol, Anthropic adapter, schemas, budget, evidence checks | Phase 1–5 |
| `ekho.domain`, `ekho.pipeline` | Entities, mentions, stage orchestration | Phase 1–6 |
| `ekho.api`, `ekho.alerts` | FastAPI, Telegram | Phase 6–7 |

## Cross-cutting rules

- **Configuration.** One `Settings` model (pydantic-settings). Sections nest with `__`
  (`EKHO_LOG__LEVEL`); the Anthropic API key alone keeps the SDK's name, `ANTHROPIC_API_KEY`. An
  empty value counts as unset. A misspelled variable in `.env` fails loudly, and `.env.example` must
  list every setting; tests enforce both. Credentials are `Secret` values and never print; the error
  for a rejected setting names it without showing its value.
- **Logging.** structlog renders our records and the standard library's (SQLAlchemy, Alembic, httpx)
  through one processor chain, to stderr. Context bound with `structlog.contextvars` (run and episode
  ids) lands on every record. Credential-named keys are redacted; key names like `input_tokens` are
  not.
- **Errors.** Explicit error types (for example `ConfigurationError`); no bare `except`.
- **Network.** `truststore` makes TLS verification use the operating system's certificate store, so
  networks that inspect TLS work without disabling verification. Every call has a timeout, every
  download a size limit, and only allowlisted domains are contacted, redirects included.
- **Metrics.** Per stage: items, errors, latency, the ASR real-time factor, and LLM tokens and cost.

## Storage

- **PostgreSQL 18** through SQLAlchemy 2 (async) and asyncpg, with the `builtin` C.UTF-8 collation, so
  sorting and case mapping are identical on every OS ([ADR-0002](adr/0002-postgresql-18-and-local-database.md)).
  Search uses `pg_trgm` and the `simple` full-text configuration over a normalized column, because
  PostgreSQL has no Georgian dictionary.
- **Migrations** with Alembic (async environment, configured in `pyproject.toml`). The tests apply
  every migration to a throwaway database, check that the models need no new migration, and
  downgrade again.
- **Audio** in content-addressed files on local disk, outside git, with a retention setting.

The data model (sources, episodes, media assets, transcripts, segments, entities, aliases, mention
candidates, assessments, alerts, evaluation runs) is sketched in the brief and settled in Phase 2.

## Decisions

- [ADR-0001: Technology stack](adr/0001-technology-stack.md)
- [ADR-0002: PostgreSQL 18 and the local database](adr/0002-postgresql-18-and-local-database.md)
