import os
import typing
from pathlib import Path

import platformdirs
import pytest
from pydantic import BaseModel, ValidationError

from ekho.config import ConfigurationError, Settings, get_settings

DATABASE_URL = "postgresql+asyncpg://ekho:s3cret-pw@localhost:5432/ekho"
ANTHROPIC_API_KEY = "sk-ant-test-not-a-real-key"
ENV_EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"


def nested_model(annotation: object) -> type[BaseModel] | None:
    """Return the section model in ``annotation`` (``DatabaseSettings | None``: the first)."""
    for candidate in typing.get_args(annotation) or (annotation,):
        if isinstance(candidate, type) and issubclass(candidate, BaseModel):
            return candidate
    return None


def variable_names(model: type[BaseModel], prefix: str = "EKHO_") -> set[str]:
    """Every environment variable that sets a leaf of ``model``.

    A field with a ``validation_alias`` is read under that name, without the prefix.
    """
    names: set[str] = set()
    for field_name, field in model.model_fields.items():
        if isinstance(field.validation_alias, str):
            names.add(field.validation_alias)
            continue
        name = f"{prefix}{field_name.upper()}"
        section = nested_model(field.annotation)
        names |= variable_names(section, f"{name}__") if section else {name}
    return names


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Run each test in an empty directory, without the developer's settings variables."""
    settings_variables = variable_names(Settings)
    for name in list(os.environ):
        if name.startswith("EKHO_") or name in settings_variables:
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)


def write_dotenv(*lines: str) -> None:
    Path(".env").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_defaults_apply_when_nothing_is_set() -> None:
    settings = Settings()

    assert settings.log.level == "INFO"
    assert settings.log.format == "auto"
    assert settings.database is None


def test_nested_environment_variables_fill_the_sections(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EKHO_LOG__LEVEL", "DEBUG")
    monkeypatch.setenv("EKHO_LOG__FORMAT", "json")
    monkeypatch.setenv("EKHO_DATABASE__URL", DATABASE_URL)

    settings = Settings()

    assert settings.log.level == "DEBUG"
    assert settings.log.format == "json"
    assert str(settings.require_database().url.get_secret_value()) == DATABASE_URL


def test_the_dotenv_file_is_read() -> None:
    write_dotenv(f"EKHO_DATABASE__URL={DATABASE_URL}", "EKHO_LOG__LEVEL=WARNING")

    settings = Settings()

    assert settings.log.level == "WARNING"
    assert str(settings.require_database().url.get_secret_value()) == DATABASE_URL


def test_environment_variables_override_the_dotenv_file(monkeypatch: pytest.MonkeyPatch) -> None:
    write_dotenv("EKHO_LOG__LEVEL=WARNING")
    monkeypatch.setenv("EKHO_LOG__LEVEL", "ERROR")

    assert Settings().log.level == "ERROR"


def test_the_anthropic_api_key_keeps_the_sdk_variable_name() -> None:
    write_dotenv(f"ANTHROPIC_API_KEY={ANTHROPIC_API_KEY}")

    key = Settings().anthropic_api_key

    assert key is not None
    assert key.get_secret_value() == ANTHROPIC_API_KEY


def test_the_anthropic_api_key_can_come_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)

    key = Settings().anthropic_api_key

    assert key is not None
    assert key.get_secret_value() == ANTHROPIC_API_KEY


def test_an_empty_value_counts_as_unset() -> None:
    write_dotenv("ANTHROPIC_API_KEY=", "EKHO_LOG__LEVEL=")

    settings = Settings()

    assert settings.anthropic_api_key is None
    assert settings.log.level == "INFO"


def test_credentials_never_show_in_representations() -> None:
    write_dotenv(f"EKHO_DATABASE__URL={DATABASE_URL}", f"ANTHROPIC_API_KEY={ANTHROPIC_API_KEY}")

    settings = Settings()

    assert "s3cret-pw" not in repr(settings)
    assert ANTHROPIC_API_KEY not in repr(settings)
    assert "s3cret-pw" not in str(settings.database)


@pytest.mark.parametrize(
    "rejected",
    [
        "EKHO_DATBASE__URL=postgresql+asyncpg://u:s3cret-pw@h/d",  # misspelled name
        "EKHO_DATABASE__URL=postgresql://u:s3cret-pw@h/d",  # no asyncpg driver
        "ANTHROPIC_APIKEY=s3cret-pw",  # misspelled name of the key
    ],
)
def test_a_rejected_setting_never_shows_its_value(rejected: str) -> None:
    write_dotenv(rejected)

    with pytest.raises(ValidationError) as error:
        Settings()

    assert "s3cret-pw" not in str(error.value)


@pytest.mark.parametrize(
    "misspelled", ["EKHO_LOG__LEVL=DEBUG", f"EKHO_DATBASE__URL={DATABASE_URL}"]
)
def test_a_misspelled_setting_is_an_error_not_a_silent_default(misspelled: str) -> None:
    write_dotenv(misspelled)

    with pytest.raises(ValidationError):
        Settings()


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://ekho:pw@localhost:5432/ekho",  # no driver: SQLAlchemy would pick psycopg2
        "postgresql+psycopg://ekho:pw@localhost:5432/ekho",
        "not a url",
    ],
)
def test_only_asyncpg_urls_are_accepted(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("EKHO_DATABASE__URL", url)

    with pytest.raises(ValidationError):
        Settings()


def test_an_unknown_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EKHO_LOG__LEVEL", "LOUD")

    with pytest.raises(ValidationError):
        Settings()


def test_require_database_says_which_variable_is_missing() -> None:
    with pytest.raises(ConfigurationError, match="EKHO_DATABASE__URL"):
        Settings().require_database()


def test_downloads_stay_on_podbean_and_audio_in_the_user_data_folder() -> None:
    settings = Settings()

    assert settings.ingest.allowed_domains == {"podbean.com"}
    data_dir = Path(platformdirs.user_data_dir("ekho", appauthor=False))
    assert settings.storage.audio_dir == data_dir / "audio"


def test_allowed_domains_are_a_json_list_compared_in_lower_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EKHO_INGEST__ALLOWED_DOMAINS", '["Podbean.com", " example.org "]')

    assert Settings().ingest.allowed_domains == {"podbean.com", "example.org"}


def test_env_example_lists_every_setting_and_loads_cleanly() -> None:
    example = ENV_EXAMPLE.read_text(encoding="utf-8")
    listed = {
        line.split("=", 1)[0] for line in example.splitlines() if line and not line.startswith("#")
    }

    assert listed == variable_names(Settings)
    write_dotenv(example)
    Settings()


def test_get_settings_loads_once_per_process() -> None:
    get_settings.cache_clear()
    try:
        assert get_settings() is get_settings()
    finally:
        get_settings.cache_clear()
