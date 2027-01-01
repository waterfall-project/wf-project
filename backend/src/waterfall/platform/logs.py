# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Structured logs, in JSON, one record per line (WF-OBS-0020).

Every record carries its severity, its time, the author of the action and a correlation
identifier — the one bound to the context, the process's own outside any request or task —, and
the project it concerns when the context binds one. A field whose name suggests a secret is
removed from the record, whatever put it there: the logs are not a place a password or a token
ends up. The value of every secret the settings hold is replaced, wherever it shows up in the
text of a record — message, trace, ``repr``. A secret the settings do not know cannot be masked
by value.
"""

import json
import logging
import sys
from contextlib import contextmanager
from typing import IO, TYPE_CHECKING, Any, cast

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars, get_contextvars

from waterfall.platform.correlation import new_correlation_id

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable

    from structlog.typing import EventDict, Processor, WrappedLogger

PLATFORM = "platform"
# The field of the context that names the client of the contract the action comes through.
CLIENT = "client"
# That of the reference this client gave its call (``X-Client-Reference``, #6815).
CLIENT_REFERENCE = "client_reference"
ANONYMOUS = "anonymous"

# Names that suggest a secret: a field whose name contains one of them is dropped.
SECRET_NAMES = ("password", "token", "secret", "authorization", "cookie")


def names_a_secret(name: str) -> bool:
    """Say whether a field name evokes a secret: such a field is kept out of the logs and audit."""
    lowered = name.lower()
    return any(word in lowered for word in SECRET_NAMES)


def _without_secrets(value: object) -> object:
    if isinstance(value, dict):
        mapping = cast("dict[object, object]", value)
        return {
            key: _without_secrets(item)
            for key, item in mapping.items()
            if not names_a_secret(str(key))
        }
    if isinstance(value, list | tuple):
        return [_without_secrets(item) for item in cast("list[object]", value)]
    return value


def drop_secrets(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    """Remove from the record every field whose name evokes a secret, at any depth."""
    return cast("EventDict", _without_secrets(event))


# The correlation of what the process writes outside any request, command or task: its start-up,
# the access log of its server. Made once, so that one search finds all of it.
PROCESS_CORRELATION = new_correlation_id()


def add_correlation(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    """Give the record its correlation identifier: the process's own if the context binds none."""
    event.setdefault("correlation_id", PROCESS_CORRELATION)
    return event


def add_author(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    """Give the record its author: the platform itself unless the context names someone."""
    event.setdefault("actor", PLATFORM)
    return event


SHARED: list[Processor] = [
    structlog.contextvars.merge_contextvars,
    structlog.processors.add_log_level,
    structlog.processors.TimeStamper(fmt="iso", utc=True),
    add_correlation,
    add_author,
    drop_secrets,
]


MASK = "***"


def _spellings(secret: str) -> list[str]:
    return [secret, json.dumps(secret)[1:-1], json.dumps(repr(secret)[1:-1])[1:-1]]


def mask_values(secrets: Iterable[str]) -> Callable[[Any, str, Any], Any]:
    """Build the last step of the rendering: it hides each secret value in the text written.

    A value is hidden as it is, as JSON writes it and as JSON writes its ``repr`` — the text
    comes from ``JSONRenderer``, so a ``repr`` reaches the mask encoded again — the longest
    first so that a secret which contains another one is hidden whole. A backslash is doubled
    by ``repr`` and doubled again by JSON: neither spelling covers the other.
    """
    spellings = {text for secret in secrets if secret for text in _spellings(secret)}
    ordered = sorted(spellings, key=len, reverse=True)

    def mask(_logger: WrappedLogger, _method: str, rendered: Any) -> Any:
        text = str(rendered)
        for spelling in ordered:
            text = text.replace(spelling, MASK)
        return text

    return mask


def configure_logging(
    level: str = "INFO", stream: IO[str] | None = None, secrets: Iterable[str] = ()
) -> None:
    """Send every record — ours and those of the libraries — to ``stream`` as JSON lines.

    ``secrets`` are the values to hide from the text of every record.
    """
    structlog.configure(
        processors=[*SHARED, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[structlog.stdlib.add_logger_name, *SHARED],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.format_exc_info,
            drop_secrets,
            structlog.processors.JSONRenderer(default=repr),
            mask_values(secrets),
        ],
    )
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return the logger of a module."""
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name)
    return logger


def acting_client() -> str | None:
    """Give the client of the contract the request or the task acts through; ``None`` without one.

    The API binds that of the token it validates, the worker that of the request that asked for the
    task: whatever writes who acted reads it here, as it reads the correlation (US-5310).
    """
    client = get_contextvars().get(CLIENT)
    return client if isinstance(client, str) else None


def given_reference() -> str | None:
    """Give the reference the client gave its call; ``None`` without one (#6815).

    The API binds it as the request arrives, the worker that of the request that asked for the
    task. It is the client's word, inscribed beside the correlation and never read in its place.
    """
    reference = get_contextvars().get(CLIENT_REFERENCE)
    return reference if isinstance(reference, str) else None


def bind_logging(**context: Any) -> None:
    """Bind more fields — the project a request or a task turns out to concern — to the context.

    They last as long as the ``logging_context`` they are bound in, which restores what it found.
    """
    bind_contextvars(**context)


@contextmanager
def logging_context(**context: Any) -> Generator[None]:
    """Bind fields — the correlation identifier, the actor — to every record written inside.

    What the context held before is restored on leaving, whatever was bound inside it
    (``bind_logging``): a field never outlives the request or the task it was bound for.
    """
    previous = get_contextvars()
    bind_contextvars(**context)
    try:
        yield
    finally:
        clear_contextvars()
        bind_contextvars(**previous)
