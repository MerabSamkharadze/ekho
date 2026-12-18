"""Typed settings, read from ``EKHO_*`` environment variables and the ``.env`` file.

Each section is a nested model: ``EKHO_LOG__LEVEL`` sets ``Settings.log.level``. The Anthropic API
key is the one setting without the prefix: it keeps the SDK's own name, ``ANTHROPIC_API_KEY``.
An empty value counts as unset.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import platformdirs
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    PostgresDsn,
    Secret,
    SecretStr,
    StringConstraints,
    UrlConstraints,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
type LogFormat = Literal["auto", "json", "console"]
# A domain name, which also stands for its subdomains. Host names compare in lower case.
type Domain = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1)]

MEBIBYTE = 1024 * 1024


class AsyncpgDsn(PostgresDsn):
    """A PostgreSQL URL for asyncpg, the only database driver the application uses."""

    _constraints = UrlConstraints(host_required=True, allowed_schemes=["postgresql+asyncpg"])


class ConfigurationError(RuntimeError):
    """A setting that the requested operation needs is missing."""


class LogSettings(BaseModel):
    """How log records are filtered and rendered."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    level: LogLevel = "INFO"
    # "auto" renders for people on a terminal and as JSON lines everywhere else.
    format: LogFormat = "auto"


class DatabaseSettings(BaseModel):
    """Where the PostgreSQL database is. The URL carries the password, so it stays secret."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    url: Secret[AsyncpgDsn]


class IngestSettings(BaseModel):
    """How episodes are fetched: from which domains, how long to wait and how much to accept."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Podbean serves the NEXT.On.ge feed and redirects its audio from mcdn.podbean.com to numbered
    # storage hosts such as s411.podbean.com, so the whole domain is allowed (docs/SOURCES.md).
    allowed_domains: frozenset[Domain] = frozenset({"podbean.com"})
    # For each network step (connecting, each read), not for a whole download.
    timeout_seconds: PositiveFloat = 30.0
    # The NEXT.On.ge feed lists 100 episodes in 0.7 MB; its newest episode is 122 MiB of MP3.
    max_feed_bytes: PositiveInt = 10 * MEBIBYTE
    max_audio_bytes: PositiveInt = 512 * MEBIBYTE


class StorageSettings(BaseModel):
    """Where local data lives: downloaded audio, outside the repository."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Unset: the platform's folder for user data, such as %LOCALAPPDATA%\ekho on Windows.
    data_dir: Path = Field(
        default_factory=lambda: Path(platformdirs.user_data_dir("ekho", appauthor=False))
    )

    @property
    def audio_dir(self) -> Path:
        """The folder of downloaded audio files."""
        return self.data_dir / "audio"


class Settings(BaseSettings):
    """Every setting of the application."""

    model_config = SettingsConfigDict(
        env_prefix="EKHO_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        # "KEY=" with nothing after it, as in .env.example, leaves the setting unset.
        env_ignore_empty=True,
        extra="forbid",
        frozen=True,
        # A rejected value may be a password or a key: errors name the setting, never its value.
        hide_input_in_errors=True,
    )

    log: LogSettings = LogSettings()
    database: DatabaseSettings | None = None
    ingest: IngestSettings = IngestSettings()
    storage: StorageSettings = StorageSettings()
    anthropic_api_key: SecretStr | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")

    def require_database(self) -> DatabaseSettings:
        """Return the database settings, or explain how to provide them."""
        if self.database is None:
            msg = "EKHO_DATABASE__URL is not set: copy .env.example to .env and fill it in"
            raise ConfigurationError(msg)
        return self.database


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the settings of this process, loaded on first use."""
    return Settings()
