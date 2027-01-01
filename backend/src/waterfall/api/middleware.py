# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The correlation of a request: its identifier, bound to its logs, handed back in a header.

The identifier is always made here, whatever the caller sends: a caller names its own call by a
reference, bound beside it (``X-Client-Reference``, #6815).

The request is counted in the metrics of the process with its operation, its status and its
duration (WF-OBS-0010): the operation by its identifier in the contract, never by its path. Its
body is bounded before any route reads it (``BodyBoundMiddleware``).
"""

import re
import time
from typing import TYPE_CHECKING

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request

from waterfall.api.lengths import announced_length
from waterfall.api.problems import internal_error_response, problem_response
from waterfall.platform.correlation import (
    HEADER,
    REFERENCE_HEADER,
    SCOPE_KEY,
    client_reference_from,
    new_correlation_id,
)
from waterfall.platform.database import is_unreachable
from waterfall.platform.errors import PayloadTooLargeError
from waterfall.platform.logs import ANONYMOUS, CLIENT_REFERENCE, get_logger, logging_context

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

    from waterfall.platform.metrics import ApiMetrics

logger = get_logger(__name__)

COMPONENT_UNAVAILABLE = "COMPONENT_UNAVAILABLE"
FILE_TOO_LARGE = "FILE_TOO_LARGE"
# The largest body a request may carry, but the deposit of a file: the bound the server of the
# front already applies (``bodySizeLimit: "12mb"`` of ``next.config.ts``, 12 MiB), which the README
# of the contract says once for every write (US-4480).
LARGEST_BODY = 12 * 1024 * 1024
# The deposits of a file, which bound their bodies themselves and say so as the contract does: the
# avatar (``putMyAvatar``), the file of an import (``uploadFile``), a part of a backup
# (``uploadChunk``). Said by the method and the path: the bound is judged before the routing.
DEPOSITS = re.compile(
    r"(?:PUT /api/v\d+/me/avatar"
    r"|POST /api/v\d+/file-uploads"
    r"|PUT /api/v\d+/chunked-uploads/[^/]+/parts/[^/]+)"
)

# The project a path names: the contract puts every route of a project under ``/projects/{id}``.
PROJECT_PATH = re.compile(
    r"/api/v\d+/projects/([0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12})(?:/|$)"
)


def operation_of(scope: Scope) -> str | None:
    """Name the operation of the contract a request reached, by its identifier; none if none."""
    operation: object = getattr(scope.get("route"), "operation_id", None)
    return operation if isinstance(operation, str) else None


class CorrelationMiddleware:
    """Make the identifier of the request; bind it; give it back; log and count the request.

    An identifier the caller sends is not read. The reference it gives its call, if it has the
    form, is bound beside, before any refusal: the logs and the inscriptions of the request bear it.
    The identifier is also kept in the scope, where the envelope of an error reads it. An
    exception nobody expected is caught here, inside the context of the request: it is logged
    once, with its correlation and its actor, and answered with a 500 from here, so that the
    framework never re-raises it into a second trace that carries neither.
    """

    def __init__(self, app: ASGIApp, metrics: ApiMetrics | None = None) -> None:
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Serve a request of the application inside its correlation."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        correlation_id = new_correlation_id()
        scope[SCOPE_KEY] = correlation_id
        status = 500
        answered = False
        started = time.perf_counter()

        async def send_with_header(message: Message) -> None:
            nonlocal status, answered
            if message["type"] == "http.response.start":
                answered = True
                status = message["status"]
                MutableHeaders(scope=message)[HEADER] = correlation_id
            await send(message)

        context = {"correlation_id": correlation_id, "actor": ANONYMOUS}
        reference = client_reference_from(Headers(scope=scope).getlist(REFERENCE_HEADER))
        if reference is not None:
            context[CLIENT_REFERENCE] = reference
        named = PROJECT_PATH.match(scope["path"])
        if named is not None:
            context["project_id"] = named[1].lower()
        with logging_context(**context):
            try:
                await self.app(scope, receive, send_with_header)
            except Exception as error:
                unreachable = is_unreachable(error)
                if unreachable:
                    # The component is out of reach: said by its name, with the cause in a line.
                    logger.warning(
                        "request.database_unreachable",
                        error=type(error).__name__,
                        reason=(str(error).splitlines() or [""])[0],
                    )
                else:
                    logger.exception("request.failed")
                if not answered:
                    response = (
                        problem_response(
                            Request(scope), 503, COMPONENT_UNAVAILABLE, {"component": "database"}
                        )
                        if unreachable
                        else internal_error_response(Request(scope))
                    )
                    await response(scope, receive, send_with_header)
            finally:
                seconds = time.perf_counter() - started
                logger.info(
                    "request.completed",
                    method=scope["method"],
                    path=scope["path"],
                    status=status,
                    duration_ms=round(seconds * 1000, 1),
                )
                if self.metrics is not None:
                    self.metrics.request_ended(operation_of(scope), status, seconds)


def is_deposit(scope: Scope) -> bool:
    """Tell whether a request is the deposit of a file, whose route bounds its body itself."""
    return DEPOSITS.fullmatch(f"{scope['method']} {scope['path']}") is not None


class BodyBoundMiddleware:
    """Refuse a body beyond ``LARGEST_BODY`` (413), without reading it further, the deposits apart.

    A body that announces a larger length is refused before a byte of it is read, and before the
    request is routed, authenticated or served. One sent without a length, in chunks, is counted as
    it is received: the chunk that passes the bound is the last one read, and whatever the route
    answers to a body cut short — a body it could not parse, the refusal it raises — gives way to
    the 413. A route reads its body whole before it writes, so nothing is written. The deposits of a
    file keep their own bounds, lower and said by their own refusals (``DEPOSITS``).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Serve a request whose body is within the bound, or refuse it (413)."""
        if scope["type"] != "http" or is_deposit(scope):
            await self.app(scope, receive, send)
            return
        length = announced_length(Headers(scope=scope))
        if length is not None and length > LARGEST_BODY:
            await self._refuse(scope, receive, send)
            return
        received = 0
        overrun = False
        started = False

        async def bounded_receive() -> Message:
            nonlocal received, overrun
            if overrun:
                raise PayloadTooLargeError(FILE_TOO_LARGE)
            message = await receive()
            received += len(message.get("body", b""))
            if received > LARGEST_BODY:
                overrun = True
                raise PayloadTooLargeError(FILE_TOO_LARGE)
            return message

        async def send_unless_overrun(message: Message) -> None:
            nonlocal started
            if overrun and not started:
                # The answer of the route to a body cut short: the 413 below replaces it.
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, bounded_receive, send_unless_overrun)
        except Exception:
            if not overrun or started:
                raise
        if overrun and not started:
            await self._refuse(scope, receive, send)

    @staticmethod
    async def _refuse(scope: Scope, receive: Receive, send: Send) -> None:
        """Answer 413 ``FILE_TOO_LARGE`` in the envelope, with the correlation of the request."""
        logger.info("request.refused", code=FILE_TOO_LARGE, status=413)
        response = problem_response(Request(scope), 413, FILE_TOO_LARGE)
        await response(scope, receive, send)
