"""Shared fixtures. Tests marked ``db`` get a throwaway database on the configured server."""

import asyncio
import uuid
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import NullPool, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from ekho.config import ConfigurationError, get_settings

# Every PostgreSQL server has this database; CREATE and DROP DATABASE run from it.
MAINTENANCE_DATABASE = "postgres"


async def _execute(url: str, statement: str) -> list[object]:
    # Autocommit, because CREATE DATABASE and DROP DATABASE refuse to run inside a transaction.
    engine = create_async_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text(statement))
            return list(result.scalars()) if result.returns_rows else []
    finally:
        await engine.dispose()


def execute_sql(url: str, statement: str) -> list[object]:
    """Run one statement on the database at ``url``; return the first column of its rows."""
    return asyncio.run(_execute(url, statement))


@pytest.fixture(scope="session")
def sql() -> Callable[[str, str], list[object]]:
    """Run one SQL statement against a database URL."""
    return execute_sql


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """Yield the URL of a fresh database on the configured server; drop it afterwards."""
    try:
        configured = get_settings().require_database().url.get_secret_value()
    except ConfigurationError as exc:
        pytest.skip(str(exc))
    server = make_url(str(configured))
    maintenance = server.set(database=MAINTENANCE_DATABASE).render_as_string(hide_password=False)
    name = f"ekho_test_{uuid.uuid4().hex}"
    execute_sql(maintenance, f'CREATE DATABASE "{name}"')
    try:
        yield server.set(database=name).render_as_string(hide_password=False)
    finally:
        execute_sql(maintenance, f'DROP DATABASE "{name}" WITH (FORCE)')
