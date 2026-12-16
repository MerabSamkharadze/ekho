"""Typed settings, read from ``EKHO_*`` environment variables and the ``.env`` file.

Each section is a nested model: ``EKHO_LOG__LEVEL`` sets ``Settings.log.level``.
"""

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, ConfigDict, PostgresDsn, Secret, UrlConstraints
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
        extra="forbid",
        frozen=True,
    )

    log: LogSettings = LogSettings()
    database: DatabaseSettings | None = None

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
