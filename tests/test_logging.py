import io
import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
import structlog

from ekho.config import LogSettings
from ekho.logging import REDACTED, configure_logging, redact_secrets


class Terminal(io.StringIO):
    """An in-memory stream that says it is a terminal."""

    def isatty(self) -> bool:
        return True


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    """configure_logging changes process-wide state; put it back after each test."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers = handlers
    root.setLevel(level)
    structlog.reset_defaults()
    structlog.contextvars.clear_contextvars()


def json_records(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def test_json_records_carry_metadata_and_bound_context() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(format="json"), stream)
    structlog.contextvars.bind_contextvars(run_id="run-1")

    structlog.get_logger("ekho.test").info("episode fetched", entity="თიბისი ბანკი")

    [record] = json_records(stream)
    assert record["event"] == "episode fetched"
    assert record["level"] == "info"
    assert record["logger"] == "ekho.test"
    assert record["run_id"] == "run-1"
    assert record["entity"] == "თიბისი ბანკი"
    assert record["timestamp"].endswith("Z")
    assert "თიბისი" in stream.getvalue()  # Georgian stays readable, not \u-escaped


def test_standard_library_records_go_through_the_same_chain() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(format="json"), stream)
    structlog.contextvars.bind_contextvars(run_id="run-2")

    logging.getLogger("alembic.runtime").warning("Running upgrade %s", "8fea99485e29")

    [record] = json_records(stream)
    assert record["event"] == "Running upgrade 8fea99485e29"
    assert record["logger"] == "alembic.runtime"
    assert record["level"] == "warning"
    assert record["run_id"] == "run-2"


def test_records_below_the_configured_level_are_dropped() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(level="WARNING", format="json"), stream)
    log = structlog.get_logger("ekho.test")

    log.info("hidden")
    log.warning("shown")

    assert [record["event"] for record in json_records(stream)] == ["shown"]


def test_exceptions_become_structured_data_in_json() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(format="json"), stream)

    structlog.get_logger("ekho.test").error(
        "transcription failed", exc_info=ValueError("bad audio")
    )

    [record] = json_records(stream)
    [error] = record["exception"]
    assert error["exc_type"] == "ValueError"
    assert error["exc_value"] == "bad audio"


def test_credentials_are_redacted_on_the_way_out() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(format="json"), stream)

    structlog.get_logger("ekho.test").info("calling the API", api_key="sk-ant-123", input_tokens=7)

    [record] = json_records(stream)
    assert record["api_key"] == REDACTED
    assert record["input_tokens"] == 7
    assert "sk-ant-123" not in stream.getvalue()


@pytest.mark.parametrize(
    "key",
    ["password", "api_key", "apikey", "bot_token", "Authorization", "client_secret", "cookie"],
)
def test_credential_named_keys_are_masked(key: str) -> None:
    assert redact_secrets(None, "info", {"event": "x", key: "value"})[key] == REDACTED


@pytest.mark.parametrize("key", ["event", "input_tokens", "token_count", "secretary"])
def test_ordinary_keys_are_kept(key: str) -> None:
    assert redact_secrets(None, "info", {key: 42})[key] == 42


def test_console_format_renders_text_for_people() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(format="console"), stream)

    structlog.get_logger("ekho.test").info("hello")

    assert "hello" in stream.getvalue()
    with pytest.raises(json.JSONDecodeError):
        json.loads(stream.getvalue())


def test_auto_format_writes_json_when_the_stream_is_not_a_terminal() -> None:
    stream = io.StringIO()
    configure_logging(LogSettings(format="auto"), stream)

    structlog.get_logger("ekho.test").info("hello")

    assert json_records(stream)[0]["event"] == "hello"


def test_auto_format_writes_text_on_a_terminal() -> None:
    stream = Terminal()
    configure_logging(LogSettings(format="auto"), stream)

    structlog.get_logger("ekho.test").info("hello")

    with pytest.raises(json.JSONDecodeError):
        json.loads(stream.getvalue())
