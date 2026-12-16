from collections.abc import Callable
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"
INSTALLED_EXTENSIONS = "SELECT extname FROM pg_extension"


def alembic_config(database_url: str | None = None) -> Config:
    """Alembic's own configuration, pointed at ``database_url`` and leaving logging alone."""
    attributes: dict[str, object] = {"configure_logging": False}
    if database_url is not None:
        attributes["database_url"] = database_url
    return Config(toml_file=PYPROJECT, attributes=attributes)


def test_the_history_has_a_single_head() -> None:
    assert len(ScriptDirectory.from_config(alembic_config()).get_heads()) == 1


@pytest.mark.db
def test_migrations_upgrade_match_the_models_and_downgrade(
    postgres_url: str, sql: Callable[[str, str], list[object]]
) -> None:
    config = alembic_config(postgres_url)

    command.upgrade(config, "head")
    assert "pg_trgm" in sql(postgres_url, INSTALLED_EXTENSIONS)
    command.check(config)  # raises if the models need a migration that does not exist yet

    command.downgrade(config, "base")
    assert "pg_trgm" not in sql(postgres_url, INSTALLED_EXTENSIONS)
