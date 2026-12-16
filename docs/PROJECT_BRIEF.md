# Ekho: project brief

The product and engineering brief this project is built against. The author wrote it as the working brief for development with Claude Code: "I" is the author, "you" is the assistant.

## Product

**Ekho** (ექო) is a working name. It finds who and what is mentioned in Georgian-language audio, with the context, the tone and a link to the exact second.

v1 user stories:
1. I add a watched entity, for example "TBC Bank", with aliases in Georgian and Latin script (თიბისი, TBC, თიბისი ბანკი). An LLM may suggest more aliases; I approve them.
2. New episodes from configured sources are collected, transcribed and scanned automatically.
3. Every mention carries:
   - the source and episode;
   - start and end time;
   - transcript context (±30 s) with the span highlighted;
   - a link to the audio at that second;
   - an assessment:
     - whether it really is this entity;
     - the tone toward it (positive, neutral or negative);
     - the type (news, ad, sponsorship, interview, opinion or other);
     - a one-sentence summary in Georgian;
     - a verbatim evidence quote.
4. Full-text search over all transcripts.
5. Telegram alerts for new mentions of watched entities, plus a daily digest.
6. A dashboard: mentions over time, share of voice between entities, tone breakdown, top sources, and a mention detail view with an audio player.
7. A quality report, produced by scripts:
   - ASR accuracy;
   - mention-detection precision and recall;
   - LLM agreement with human labels;
   - cost and processing speed per audio hour.

Not in v1: live TV or radio recording, video or logo recognition, multi-tenant accounts. Speaker identification is a stretch goal.

## The hard problems (this is where the value is)

- **Georgian ASR with usable timestamps, on CPU only.**
  - NVIDIA FastConformer (Georgian) is the default engine.
  - Word-level timing may need forced alignment, for example with a Georgian wav2vec2 CTC model.
  - Long audio is split on speech boundaries (VAD), and timestamps map back to the original exactly.
- **Georgian morphology.** Names inflect and take postpositions: თიბისიმ, თიბისის, თიბისიში, თიბისისთვის. Consonant-final stems change: ბანკი → ბანკმა, ბანკში. Matching must accept these forms and reject lookalikes: საქართველოს ბანკი is not საქართველოს ბანკები.
- **Script and transliteration.**
  - Latin brands are spoken, and transcribed, in Georgian script: TBC → თიბისი, Liberty → ლიბერთი.
  - Unicode normalization also folds Mtavruli (U+1C90–U+1CBF) into Mkhedruli and strips zero-width characters.
- **ASR errors on proper nouns.** Fuzzy matching must tolerate typical confusions, such as the ejective/aspirated pairs კ/ქ/ყ, ტ/თ, პ/ფ, წ/ც, ჭ/ჩ. Validate any such phonetic key on real data before trusting it.
- **Precision vs recall vs cost.**
  - Cheap, deterministic candidate generation gives high recall. LLM verification of candidates only gives precision.
  - The LLM must return a verbatim evidence quote, and code checks it against the transcript window.
  - Output that can't be verified is rejected, never stored as fact.
- **A pipeline that never loses or duplicates work.** Every stage is idempotent and resumable, and a killed worker resumes cleanly.
- **Measured quality.** Every claim in the README comes from an evaluation script.

## Architecture

Ports and adapters:
- The domain and the pipeline depend on small `typing.Protocol` interfaces: source adapter, HTTP client, storage, ASR engine, aligner, matcher, model gateway, notifier. Adapters implement them.
- Pure logic (normalization, matching, scoring, evidence checks) has no side effects and is unit-tested. I/O lives at the edges.

The pipeline runs discover → fetch → normalize audio → transcribe and align → detect candidates → assess with the LLM → index → alert. Each stage reads and writes state in PostgreSQL, is idempotent (unique keys, explicit status transitions) and can be retried.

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

Default stack. Confirm each real choice in an ADR, and deviate only with a reason:

| Concern | Default |
|---|---|
| Runtime, packaging | Python 3.12 · uv (lockfile) · src layout · poethepoet tasks (cross-platform) |
| Code quality | ruff (lint + format) · mypy --strict with the Pydantic plugin · pre-commit |
| Tests | pytest · pytest-asyncio · hypothesis (property tests for normalization and matching) · respx (HTTP fakes) · syrupy (snapshots) · coverage |
| CLI, config, logs | Typer · pydantic-settings (.env) · structlog (JSON) |
| HTTP, feeds | httpx (async) with per-host rate limits, retries with backoff and jitter, Retry-After, ETag/Last-Modified, robots.txt and a host allowlist · feedparser |
| Audio | ffmpeg/ffprobe (subprocess with argument lists, never a shell) · Silero VAD |
| ASR | onnx-asr with NVIDIA FastConformer Georgian (default) · faster-whisper only as a comparison baseline |
| Matching | our own Georgian normalization and inflection module · rapidfuzz |
| LLM | the official `anthropic` SDK · Pydantic structured outputs · prompt caching · a model per stage, chosen by evals · a cost budget per run |
| Storage | PostgreSQL 16 · SQLAlchemy 2.0 async + asyncpg · Alembic · pg_trgm and `simple` FTS on a normalized column (Postgres has no Georgian dictionary) · content-addressed audio files on disk |
| Jobs | a PostgreSQL-backed queue (Procrastinate or `FOR UPDATE SKIP LOCKED`); no Redis unless a measured need appears |
| API, alerts | FastAPI · prometheus-client metrics · a Telegram bot |
| Front end | Angular 21 (standalone components, signals, OnPush), with a client generated from the OpenAPI schema |
| Delivery | Docker + docker compose (postgres, api, worker) · GitHub Actions CI |

Data model sketch (refine it in Phase 2):

| Table | Holds |
|---|---|
| `sources` | |
| `episodes` | unique per source + guid |
| `media_assets` | sha256, paths |
| `transcripts` | engine, model, version, real-time factor |
| `segments` | start/end ms, text, normalized text, tsvector, word timings |
| `entities` | |
| `entity_aliases` | script, origin (manual or suggested), approved |
| `mention_candidates` | span, method, score |
| `assessments` | model, prompt version, verdict, tone, type, evidence quote, evidence_verified, summary, tokens, cost |
| `alerts` | |
| `eval_runs` | dataset version, git SHA, params, metrics |

Layout:

```
ekho/
  src/ekho/{config,logging,cli}.py
  src/ekho/{domain,ingest,audio,asr,nlp,llm,pipeline,db,api,alerts}/
  migrations/  tests/  eval/{datasets,reports,scripts}/  web/  docker/
  docs/{ARCHITECTURE.md,PROJECT_BRIEF.md,SOURCES.md,MODELS.md,adr/}
  notes/ (gitignored)  CLAUDE.md  README.md  pyproject.toml  uv.lock  .env.example
```

Cross-cutting rules:
- typed config;
- one logger that carries run and episode IDs;
- metrics per stage: items, errors, latency, ASR real-time factor, LLM tokens and cost;
- explicit error types and no bare `except`;
- timeouts on every network call, and size limits on downloads;
- network access only to allowlisted hosts;
- secrets never logged.

## Definition of Done (every phase)

- `uv run poe check` is green: ruff format check, ruff lint, mypy --strict, pytest.
- New behaviour has tests, and every bug fix gets a regression test.
- Tests make no live network or LLM calls: they use fakes and recorded fixtures. Slow, model-dependent tests are marked and run on demand.
- The phase ends with a real run on real data, and the numbers come from its output.
- Docs are updated:
  - the README if anything user-visible changed;
  - an ADR for each real decision;
  - a `notes/LEARNING.md` entry;
  - `CLAUDE.md` if commands or conventions changed.
- No secrets in git, `.env.example` is complete, and audio and model files are gitignored.

## Evaluation harness

`ekho eval asr|mentions|assess` writes JSON reports to `eval/reports/`: dataset version, models, git SHA, parameters, metrics. A script renders the README's metrics table from the latest reports, so no number is typed by hand.

- **ASR:** the FLEURS Georgian test split (CC BY 4.0, with attribution) and/or Common Voice Georgian (CC0). Report WER, CER and the real-time factor on this CPU, per engine.
- **Mention detection:** a hand-labeled set of at least 200 snippets: true mentions in many inflections, hard negatives and lookalikes. Report precision, recall and F1, for the candidates alone and after LLM verification.
  - Build a small `ekho label` CLI so I can label quickly.
  - You may pre-label with an LLM, but I confirm every label.
- **Assessment:** about 100 labeled mentions.
  - Report accuracy and a confusion matrix for tone and type, plus cost and latency per mention and per audio hour.
  - Compare at least two Claude models and choose one per stage by quality and cost, recorded in an ADR.

## Sources, ethics, licensing

- Prefer sources that are meant to be downloaded: podcast RSS enclosures and broadcasters' downloadable programmes.
  - Check each source's terms and robots.txt before adding it, and record the result in `docs/SOURCES.md`.
  - Also support `ekho ingest file <path>` for local audio.
- YouTube: use the official Data API for metadata only. Never download YouTube media; its terms forbid it.
- Be a polite client: send a User-Agent that names the project and its repo URL (no personal data), rate-limit per host, and honour Retry-After.
- Store transcripts and derived data. Raw audio stays local and gitignored, with a retention setting. Show short snippets that link to the original.
- The demo watchlist covers companies and public institutions only. No tone scoring of private individuals, and no political tone scoring in the public demo.
- Record third-party model and dataset licenses in `docs/MODELS.md`. The repo license is MIT.

## Phases and milestones

Build a thin end-to-end slice first, then harden each stage. If time runs short, cut breadth (fewer sources, fewer entities), never rigor.

**0. Foundations**
- Scope:
  - repo setup: uv, pyproject, ruff, mypy, pytest, poe tasks, pre-commit, CI;
  - settings and logging;
  - docker compose with Postgres, plus an Alembic baseline;
  - `CLAUDE.md`, `.gitignore` (including the private files above), and ADR-0001 for the stack.
- Done when `uv run poe check` is green locally and in CI, and `ekho --help` works.

**1. Walking skeleton**
- Scope: `ekho run --feed URL --entity NAME` takes the newest episode through ffmpeg, FastConformer, a naive match and one LLM check, then prints a console report with timestamps.
- Done when it works end to end on a real Georgian episode.

**2. Ingestion**
- Scope:
  - sources config and an RSS adapter;
  - a polite async HTTP client with robots.txt and conditional GET;
  - content-addressed storage;
  - the DB schema with migrations;
  - idempotent episodes.
- Done when re-running sync is a no-op, and failure-injection tests pass for timeouts, 429, 5xx and truncated downloads.

**3. Audio and ASR**
- Scope:
  - normalization;
  - VAD chunking with exact time mapping;
  - the ASR engine protocol;
  - word timings;
  - transcript storage;
  - `ekho eval asr`.
- Done when WER, CER and RTF come from the script, and a 30-minute episode transcribes with stable timestamps.

**4. Mention detection**
- Scope:
  - Georgian normalization and transliteration;
  - inflection-aware alias matching with fuzzy tolerance;
  - LLM-suggested aliases with approval;
  - `ekho label` and `ekho eval mentions`.
- Done when precision and recall come from the labeled set, and property tests cover normalization and matching.

**5. LLM assessment**
- Scope:
  - the model gateway protocol and the Anthropic adapter;
  - Pydantic schemas;
  - prompt caching, batching and the budget;
  - evidence verification;
  - `ekho eval assess`.
- Done when every stored assessment has a verified quote, and the report shows accuracy, cost per audio hour and the model comparison.

**v0.1 milestone, target 2027-01-08**
- Scope: a CLI demo, a README with real metrics, and the architecture diagram.
- Done when the repo is public and pinned.

**6. Orchestration and alerts**
- Scope:
  - the Postgres job queue and periodic sync;
  - concurrency per stage: asyncio for I/O, processes for ASR;
  - retries and dead letters;
  - Telegram alerts and the digest;
  - `/metrics`.
- Done when killing a worker mid-job loses nothing and duplicates nothing, and an alert arrives after a new episode.

**7. API and dashboard**
- Scope:
  - FastAPI with pagination, filters, search and stats;
  - the OpenAPI client;
  - the Angular dashboard: timeline, share of voice, tone, and a mention detail view with the player.
- Done when the full demo runs on docker compose and has been checked in a real browser.

**8. Showcase**
- Scope:
  - a README with a demo GIF, the metrics table, limitations and ethics;
  - a 5-minute demo talk track in `notes/`.
- Done when the repo is ready to present.
