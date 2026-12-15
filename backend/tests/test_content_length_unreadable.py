# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A ``Content-Length`` that is no number is no length: a deposit of a file reads on, never fails.

``'²'.isdigit()`` is true and ``int('²')`` raises: the routes of the deposits read the header as the
middleware does, ASCII digits alone (US-4480, #6491). h11 and httptools refuse such a header before
the application sees it, so the requests are built at the level of the application.
"""

from typing import TYPE_CHECKING, Annotated, Any, cast

import anyio
import pytest
import yaml
from avatar_images import PNG
from fastapi import Depends, FastAPI
from starlette.requests import Request
from starlette.responses import JSONResponse
from support import CONTRACT

from waterfall.api import imports
from waterfall.api.avatars import avatar_bound, received_avatar
from waterfall.api.imports import Sent, sent_file
from waterfall.api.middleware import DEPOSITS, BodyBoundMiddleware, CorrelationMiddleware
from waterfall.api.problems import install_problem_handlers
from waterfall.api.uploads import LARGEST_PART, received_part
from waterfall.platform.errors import BadRequestError

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Scope


AVATAR_BOUND = 1024
NOT_A_NUMBER = b"\xb2"


def _operation(operation_id: str) -> tuple[str, str]:
    """Read the method and the path of an operation of the contract, under its version prefix.

    The routes of the test are the contract's, never copied: a route that moves in the contract
    moves here, and the middleware's ``DEPOSITS`` no longer matches it, which turns a test red.
    """
    prefix = CONTRACT.parent / "paths"
    for file in sorted(prefix.glob("*.yaml")):
        paths: dict[str, dict[str, Any]] = yaml.safe_load(file.read_text(encoding="utf-8"))
        for path, item in paths.items():
            for method, operation in item.items():
                named = cast("dict[str, Any]", operation) if isinstance(operation, dict) else {}
                if named.get("operationId") == operation_id:
                    return method.upper(), f"/api/v1{path}"
    raise LookupError(operation_id)


AVATAR_OPERATION = _operation("putMyAvatar")
IMPORT_OPERATION = _operation("uploadFile")
PART_OPERATION = _operation("uploadChunk")
AVATAR = (*AVATAR_OPERATION, "image/png")
IMPORT_FILE = (*IMPORT_OPERATION, "multipart/form-data; boundary=x")
BACKUP_PART = (
    PART_OPERATION[0],
    PART_OPERATION[1]
    .replace("{chunked_upload_id}", "0b6f3c55-0000-4000-8000-000000000001")
    .replace("{part_number}", "1"),
    "",
)
WRITE = ("POST", "/api/v1/written", "application/json")


def _application() -> FastAPI:
    """Build the application of the service's stack, its deposits read by their own dependencies.

    The middleware, the handlers of errors and the reading of each deposit are the service's own;
    the routes only say what they read, as the authentication and the base are not the point.
    """
    app = FastAPI()
    app.add_middleware(BodyBoundMiddleware)
    app.add_middleware(CorrelationMiddleware)
    install_problem_handlers(app)
    app.dependency_overrides[avatar_bound] = lambda: AVATAR_BOUND

    @app.put(AVATAR_OPERATION[1], status_code=204)
    async def avatar(_: Annotated[object, Depends(received_avatar)]) -> None:
        return None

    @app.post(IMPORT_OPERATION[1])
    async def deposit(sent: Annotated[Sent, Depends(sent_file)]) -> JSONResponse:
        return JSONResponse({"length": len(sent.content)})

    @app.put(PART_OPERATION[1])
    async def part(received: Annotated[bytes, Depends(received_part)]) -> JSONResponse:
        return JSONResponse({"length": len(received)})

    @app.post("/api/v1/written")
    async def write(request: Request) -> JSONResponse:
        return JSONResponse({"length": len(await request.body())})

    return app


def _served(app: ASGIApp, route: tuple[str, str, str], body: bytes) -> int:
    """Serve a request at the level of the application, whose length is not a number: its status.

    h11 and httptools never let such a header through, so the scope is built here.
    """
    method, path, content_type = route
    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [
            (b"content-type", content_type.encode()),
            (b"content-length", NOT_A_NUMBER),
            (b"x-correlation-id", b"trace-4480b"),
        ],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }
    pending = [body]
    status = 0

    async def receive() -> Message:
        if not pending:
            return {"type": "http.disconnect"}
        return {"type": "http.request", "body": pending.pop(), "more_body": False}

    async def send(message: Message) -> None:
        nonlocal status
        if message["type"] == "http.response.start":
            status = message["status"]

    anyio.run(app, scope, receive, send)
    return status


def _form(content: bytes) -> bytes:
    """Write the form of a deposit: a file and its use."""
    return (
        b'--x\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nimport\r\n'
        b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.csv"\r\n'
        b"Content-Type: text/csv\r\n\r\n" + content + b"\r\n--x--\r\n"
    )


def _request(content_type: str, length: str) -> Request:
    """Build an empty request of a content type, whose ``Content-Length`` says what it says."""
    scope: Scope = {
        "type": "http",
        "method": "PUT",
        "path": "/",
        "headers": [
            (b"content-type", content_type.encode()),
            (b"content-length", length.encode("latin-1")),
        ],
    }

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    return Request(scope, receive)


@pytest.mark.story("US-4480")
def test_an_avatar_with_a_length_that_is_no_number_is_read_as_one_without_a_length() -> None:
    request = _request("image/png", "²")
    with pytest.raises(BadRequestError):
        anyio.run(received_avatar, request, 1024)


@pytest.mark.story("US-4480")
def test_the_file_of_an_import_with_a_length_that_is_no_number_is_read_as_one_without_length() -> (
    None
):
    request = _request("multipart/form-data; boundary=x", "²")
    assert anyio.run(sent_file, request).content == b""


@pytest.mark.story("US-4480")
def test_a_part_of_a_backup_with_a_length_that_is_no_number_is_read_as_one_without_a_length() -> (
    None
):
    request = _request("application/octet-stream", "²")
    assert anyio.run(received_part, request) == b""


@pytest.mark.story("US-4480")
@pytest.mark.parametrize(
    ("route", "body", "status"),
    [
        pytest.param(AVATAR, b"", 400, id="avatar-empty"),
        pytest.param(AVATAR, PNG, 204, id="avatar-valid"),
        pytest.param(AVATAR, b"\x00" * (AVATAR_BOUND + 1), 413, id="avatar-beyond-its-bound"),
        pytest.param(IMPORT_FILE, _form(b"a;b\n"), 200, id="import-valid"),
        pytest.param(BACKUP_PART, b"", 200, id="part-empty"),
        pytest.param(BACKUP_PART, b"x" * 100, 200, id="part-valid"),
        pytest.param(BACKUP_PART, b"x" * (LARGEST_PART + 1), 422, id="part-beyond-its-bound"),
        pytest.param(WRITE, b"{}", 200, id="write-valid"),
    ],
)
def test_a_deposit_with_a_length_that_is_no_number_is_served_by_the_application_never_by_a_500(
    route: tuple[str, str, str], body: bytes, status: int
) -> None:
    assert _served(_application(), route, body) == status


@pytest.mark.story("US-4480")
def test_the_file_of_an_import_with_a_length_that_is_no_number_keeps_its_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(imports, "LARGEST_FILE", 10)
    monkeypatch.setattr(imports, "ENVELOPE", 0)
    assert _served(_application(), IMPORT_FILE, _form(b"x" * 500)) == 413


@pytest.mark.requirement("WF-ARC-0110-A")
def test_the_routes_of_the_test_are_the_deposits_the_middleware_lets_through_unbounded() -> None:
    # [US-4520b] The deposits the test serves are the contract's; the middleware's DEPOSITS must
    # match every one of them (#6512), and no other route of the test.
    for method, path, _ in (AVATAR, IMPORT_FILE, BACKUP_PART):
        assert DEPOSITS.fullmatch(f"{method} {path}"), (method, path)
    assert not DEPOSITS.fullmatch(f"{WRITE[0]} {WRITE[1]}")
