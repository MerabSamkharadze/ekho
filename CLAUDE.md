# Ekho

A Georgian speech media monitor: it collects Georgian audio, transcribes it, finds mentions of watched
companies and institutions, and has a language model verify and assess each one with a quote checked
against the transcript. The product and the phase plan are in `docs/PROJECT_BRIEF.md`; the design is
in `docs/ARCHITECTURE.md`; the decisions are in `docs/adr/`.

## Commands

Python runs only through uv (`uv run …`); never `pip install` into a global interpreter.

| Command | Purpose |
|---|---|
| `uv sync` | Install Python 3.12 and the locked dependencies |
| `uv run poe check` | Format check, ruff, `mypy --strict`, pytest: must be green before any change is done |
| `uv run poe fmt` | Format |
| `uv run pytest -m db` | Only the database tests (need `EKHO_DATABASE__URL`) |
| `uv run alembic revision --autogenerate -m "…"` | New migration; read and correct the generated file |
| `uv run poe db-migrate` | Apply the migrations |
| `uv run ekho --help` | The CLI |

## Layout

- `src/ekho/`: the package. `config.py` (settings), `logging.py` (structlog), `cli.py` (Typer),
  `db/` (SQLAlchemy metadata), `ingest/` (feeds, downloads, audio storage). The domain, audio, asr,
  nlp, llm, pipeline, api and alerts packages arrive with their phases.
- `migrations/`: Alembic, configured in `pyproject.toml` under `[tool.alembic]`.
- `tests/`: pytest; `conftest.py` provides the throwaway database for `db` tests.
- `scripts/`: development tools outside the package (the commit-message check); pytest imports
  them through `pythonpath`.
- `docs/`: brief, architecture, sources, ADRs.

## Conventions

- **Cross-platform:** the project runs on Windows and macOS. Use `pathlib`, never shell-only scripts;
  tasks go through poethepoet in `pyproject.toml`.
- **Quality:** `mypy --strict` and ruff stay clean without blanket ignores; a needed `noqa` or
  `type: ignore` names its code and says why. Google-style docstrings on public code. No magic
  numbers, no dead code, no bare `except`; raise explicit error types.
- **Tests:** every new behavior gets tests, every bug fix a regression test. Tests make no calls to
  external services or language models: use fakes and recorded fixtures (`httpx.MockTransport` for
  HTTP). Coroutine tests need no marker (pytest-asyncio in auto mode). Database tests carry
  `@pytest.mark.db` and use the `postgres_url` fixture (a throwaway database on the configured server).
- **Settings:** every setting lives in `ekho.config` (`EKHO_` prefix, `__` between section and field;
  only the Anthropic key keeps the SDK's name, `ANTHROPIC_API_KEY`) and is listed in `.env.example`;
  a test enforces both. Secrets use `Secret`/`SecretStr`.
- **Logging:** use `structlog.get_logger(__name__)`; logs go to stderr, command output to stdout.
  Never log a secret; `ekho.logging.redact_secrets` is only a safety net.
- **Network:** entry points call `truststore.inject_into_ssl()` first; never disable TLS verification.
  Every network call has a timeout, every download a size limit, and only allowlisted domains
  are contacted, redirects included.
- **Database:** PostgreSQL 18 through SQLAlchemy 2 async + asyncpg. Schema changes only through Alembic
  migrations; `command.check` in the tests fails when the models and the migrations disagree.
- **Sources and data:** check a source's terms and robots.txt and record them in `docs/SOURCES.md`
  before adding it. Never commit third-party audio or transcript text; evaluation labels are stored as
  references (episode GUID, start/end ms, label). YouTube: official API metadata only, no media.
- **Decisions:** write an ADR (`docs/adr/NNNN-title.md`: context, decision, alternatives,
  consequences) for every choice with real trade-offs.
- **Numbers:** every metric in the README or docs comes from a saved report in `eval/reports/`.

## Commits

Claude commits and pushes at the author's direction, once the change is verified: it gives the
commit plan below, runs it and reports the result. A pushed commit is never amended or
force-pushed; a fix is a new commit.

1. **Commit plan.** At the end of each logical piece, once `uv run poe check` is green, Claude gives
   a commit plan:
   - the exact `git add <files>` command;
   - the full message, subject and body;
   - one sentence on why the change is a commit of its own.

   A change with several logical parts becomes several commits, in a stated order.
2. **Format:** Conventional Commits, `type(scope): subject`. The `commit-msg` hook
   (`scripts/check_commit_message.py`) enforces it.
   - **type:** `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`.
   - **scope:** the module or package the change belongs to, by its name (`config.py` → `config`):
     `cli`, `config`, `logging`, `ingest`, `audio`, `asr`, `nlp`, `llm`, `db`, `pipeline`, `api`,
     `web`, `eval`. The scope is optional: leave it out when none fits, as in repository-wide build,
     CI or docs work.
   - **subject:**
     - imperative and lowercase, with no final period;
     - specific: `feat(ingest): stream downloads with a size limit`, never `feat: …` or `update`;
     - the whole first line has at most 72 characters.
   - **body:** why, not what: the context, the trade-off, the ADR to read. Wrap it at 72 characters.
3. **Atomic commits.** Every commit builds and passes `poe check` on its own.
   - Tests go in the commit with the code they test.
   - Formatting and refactoring never share a commit with new behavior.
   - `uv.lock` goes in the commit whose `pyproject.toml` change altered it.
   - A migration goes in the commit that changes the model.
4. **Before every plan,** check `git status` and the diff of every file in it (`git diff`,
   `git diff --staged`). No secrets, audio, model files, `PROMPT.md`, `CLAUDE.local.md` or `notes/`
   may get in. The `private-files` pre-commit hook blocks them even under `git add -f`.
5. **`main` only.** All work happens on `main`; there are no phase branches or pull requests. Every
   commit is atomic and green before it is pushed, and CI checks every push to `main`.
6. **Identity.** Commits use the author's personal identity from the repository's local git config.
   The global config is never changed.
