"""Typed settings, read from ``EKHO_*`` environment variables and the ``.env`` file.

Each section is a nested model: ``EKHO_LOG__LEVEL`` sets ``Settings.log.level``. The Anthropic API
key is the one setting without the prefix: it keeps the SDK's own name, ``ANTHROPIC_API_KEY``.
An empty value counts as unset.
"""

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PostgresDsn, Secret, SecretStr, UrlConstraints
from pydantic_settings import BaseSettings, SettingsConfigDict

type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
type LogFormat = Literal["auto", "json", "console"]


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
