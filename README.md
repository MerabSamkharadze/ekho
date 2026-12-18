# Ekho

Ekho (ექო, "echo") finds who and what is mentioned in Georgian-language audio: which company or
public institution, where in the episode, in what context and tone, with a link to the exact second.

> **Status: Phase 0, foundations.** The tooling, settings, logging and database baseline are in
> place. The pipeline below is built phase by phase toward v0.1; see
> [the project brief](docs/PROJECT_BRIEF.md) for the plan.

## Why it is hard

- **Georgian speech recognition on a CPU**, with timestamps that map back to the original audio exactly.
- **Morphology.** Names inflect and take postpositions (თიბისიმ, თიბისის, თიბისიში), while lookalikes
  must not match: საქართველოს ბანკი (Bank of Georgia) is not საქართველოს ეროვნული ბანკი (the National Bank).
- **Script.** Latin brands are spoken, and transcribed, in Georgian script: TBC becomes თიბისი.
- **Recognition errors on proper nouns**, such as the ejective and aspirated pairs კ/ქ and ტ/თ.
- **Evidence over claims.** A language model only verifies cheap, high-recall candidates, and its quote
  must appear verbatim in the transcript; output that cannot be verified is rejected.

## Pipeline (planned)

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

Every stage records its state in PostgreSQL, is idempotent and can be retried. See
[ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quality

There are no metrics yet. Every number this README will show is rendered from a saved evaluation
report in `eval/reports/`, which records the dataset version, the models, the git commit and the
parameters. No number is typed by hand.

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/), and PostgreSQL 18 (Docker, or any local server).

```bash
uv sync                      # Python 3.12 and every dependency, from uv.lock
cp .env.example .env         # then edit it
uv run poe db-up             # PostgreSQL 18 in Docker; or point EKHO_DATABASE__URL at your own server
uv run poe db-migrate        # apply the migrations
uv run ekho --help
```

## Development

| Command | What it does |
|---|---|
| `uv run poe check` | Everything CI runs: format check, lint, `mypy --strict`, tests |
| `uv run poe fmt` | Format the code |
| `uv run poe test` | Run the tests |
| `uv run poe db-up` / `db-down` | Start or stop PostgreSQL in Docker |
| `uv run poe db-migrate` | Apply the database migrations |
| `uv run pre-commit install` | Run the checks before every commit and check every commit message |

Tests never call an external service or a language model. Tests marked `db` create and drop a
throwaway database on the server in `EKHO_DATABASE__URL`; without one they are skipped. CI runs every test on
Linux, Windows and macOS, and the database tests against `compose.yaml`.

## Documentation

- [Project brief](docs/PROJECT_BRIEF.md): product, hard problems, phases.
- [Architecture](docs/ARCHITECTURE.md): ports and adapters, the pipeline, cross-cutting rules.
- [Sources](docs/SOURCES.md): every audio source, with its terms and robots.txt checked.
- [Decisions](docs/adr/): one ADR for each choice with real trade-offs.

## Sources and ethics

- Audio comes only from sources that are meant to be downloaded, such as podcast RSS feeds. Each
  source's terms and robots.txt are checked and recorded before it is added.
- Third-party audio and transcript text are never committed. Evaluation labels are stored as
  references (episode GUID, start and end in milliseconds, label), and the text is rebuilt locally.
- The demo watchlist covers companies and public institutions only. There is no tone scoring of
  private individuals and no political tone scoring.

## How this project is built

Claude Code writes the code and the tests, and runs the commits and pushes at the author's
direction. The author, Merab Samkharadze:

- chooses what to build;
- approves the design decisions, recorded as ADRs in [docs/adr/](docs/adr/);
- reviews every change.

Code the author writes is named in this section. So far there is none.

## License

MIT, see [LICENSE](LICENSE). Third-party models and datasets keep their own licenses, which are
recorded in `docs/MODELS.md` as each one comes into use.
