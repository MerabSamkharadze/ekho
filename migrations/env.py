"""Alembic environment: runs the migrations through the application's asyncpg driver."""

import asyncio

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from ekho.config import get_settings
from ekho.db.base import Base
from ekho.logging import configure_logging

# Programmatic callers (the tests) set these on the Alembic Config's attributes:
# the URL of the database to migrate, and whether to leave logging alone.
DATABASE_URL = "database_url"
CONFIGURE_LOGGING = "configure_logging"

config = context.config
target_metadata = Base.metadata


def _database_url() -> str:
    url = config.attributes.get(DATABASE_URL)
    if isinstance(url, str):
        return url
    return str(get_settings().require_database().url.get_secret_value())


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    # One connection per run: a pool would only keep idle connections open.
    engine = create_async_engine(_database_url(), poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()


def _run_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if config.attributes.get(CONFIGURE_LOGGING, True):
    configure_logging(get_settings().log)

if context.is_offline_mode():
    _run_offline()
else:
    asyncio.run(_run_online())
