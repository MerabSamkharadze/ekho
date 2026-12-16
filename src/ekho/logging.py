"""Structured logging: structlog and standard-library records share one processor chain.

Records go to stderr (stdout is for command output), as JSON lines or as console text.
Context bound with ``structlog.contextvars`` (run and episode ids) lands on every record.
"""

import logging
import re
import sys
from typing import TextIO

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

from ekho.config import LogFormat, LogSettings

REDACTED = "[REDACTED]"
# Keys that name a credential: "password", "bot_token", "api_key" match; "input_tokens" does not.
_SENSITIVE_KEY = re.compile(
    r"(?:^|_)(?:password|passwd|secret|token|api_?key|authorization|cookie)$", re.IGNORECASE
)


def redact_secrets(_logger: WrappedLogger, _method_name: str, event_dict: EventDict) -> EventDict:
    """Mask the value of every credential-named key, so a secret logged by mistake stays hidden."""
    return {
        key: REDACTED if _SENSITIVE_KEY.search(key) else value for key, value in event_dict.items()
    }


def _renderers(log_format: LogFormat, stream: TextIO) -> list[Processor]:
    use_console = log_format == "console" or (log_format == "auto" and stream.isatty())
    if use_console:
        return [structlog.dev.ConsoleRenderer()]
    return [
        structlog.processors.dict_tracebacks,
        structlog.processors.JSONRenderer(ensure_ascii=False),
    ]


def configure_logging(settings: LogSettings, stream: TextIO | None = None) -> None:
    """Send structlog and standard-library records through one chain to ``stream``.

    ``stream`` defaults to the ``sys.stderr`` of the moment of the call, so a stderr
    that was replaced after import (as test runners do) is honored.
    """
    output = sys.stderr if stream is None else stream
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_secrets,
    ]
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    handler = logging.StreamHandler(output)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                *_renderers(settings.format, output),
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.level)
