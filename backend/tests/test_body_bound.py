# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A body beyond 12 MiB is refused by 413, unread, the deposits of a file apart (US-4480).

The bound is the middleware's (``BodyBoundMiddleware``), judged before the routing: a length
announced beyond it is refused before a byte is read, a body sent in chunks as its bytes pass it.
The deposits of a file — the avatar, an import, a part of a backup — keep their own bounds.
"""

import json
import re
from typing import TYPE_CHECKING, Any

import anyio
import paste_support
import pytest
from fastapi import FastAPI
from history_support import plans
from paste_support import block
from pydantic import BaseModel
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.routing import Route
from support import HTTP_METHODS

from waterfall.api.contract.models import Problem
from waterfall.api.middleware import (
    LARGEST_BODY,
    BodyBoundMiddleware,
    CorrelationMiddleware,
    is_deposit,
)
from waterfall.api.problems import install_problem_handlers
from waterfall.platform.errors import PayloadTooLargeError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from nodes_support import Tree
    from openapi_core import OpenAPI
    from projects_support import Scene
    from starlette.requests import Request
    from starlette.types import Message, Scope
    from support import ContractClient

stage, tree = paste_support.stage, paste_support.tree

MEBIBYTE = 1024 * 1024
PASTE = "/nodes/paste-preview"
JSON_TYPES = {"application/json"}
PARAMETER = re.compile(r"\{[^}]+\}")
# A path of each deposit of a file, and of a write that carries a JSON body.
AVATAR = ("PUT", "/api/v1/me/avatar")
IMPORT_FILE = ("POST", "/api/v1/file-uploads")
BACKUP_PART = ("PUT", "/api/v1/chunked-uploads/0b6f3c55-0000-4000-8000-000000000001/parts/1")
WRITE = ("POST", "/api/v1/written")


class _Written(BaseModel):
    text: str


def _application(written: list[str]) -> FastAPI:
    """Build an application whose write keeps what it is sent, wrapped as the service's is."""
    app = FastAPI()
    app.add_middleware(BodyBoundMiddleware)
    app.add_middleware(CorrelationMiddleware)
    install_problem_handlers(app)

    @app.post("/api/v1/written")
    def write(body: _Written) -> dict[str, int]:
        written.append(body.text)
        return {"length": len(body.text)}

    async def deposit(request: Request) -> JSONResponse:
        return JSONResponse({"length": len(await request.body())})

    for method, path in (AVATAR, IMPORT_FILE, BACKUP_PART):
        app.router.routes.append(Route(path, deposit, methods=[method]))
    return app


def _json_of(size: int) -> bytes:
    """Give a JSON body of the write, ``size`` bytes long."""
    envelope = len(json.dumps({"text": ""}).encode())
    return json.dumps({"text": "a" * (size - envelope)}).encode()


class _Sent:
    """What a request sent to an application gave: its status, its body, the chunks it read."""

    def __init__(self) -> None:
        self.status = 0
        self.body = b""
        self.pulled = 0
        self.correlation = ""


def _sent(
    app: Any,
    method_path: tuple[str, str],
    chunks: list[bytes],
    *,
    announced: bool,
    into: _Sent | None = None,
) -> _Sent:
    """Send a body in chunks, its length announced or not; count the chunks the server read."""
    method, path = method_path
    sent = into or _Sent()
    headers = [(b"content-type", b"application/json")]
    if announced:
        headers.append((b"content-length", str(sum(map(len, chunks))).encode()))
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
        "headers": headers,
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }

    async def receive() -> Message:
        if sent.pulled == len(chunks):
            return {"type": "http.disconnect"}
        sent.pulled += 1
        more = sent.pulled < len(chunks)
        return {"type": "http.request", "body": chunks[sent.pulled - 1], "more_body": more}

    async def send(message: Message) -> None:
        if message["type"] == "http.response.start":
            sent.status = message["status"]
            sent.correlation = Headers(raw=message["headers"]).get("x-correlation-id", "")
        elif message["type"] == "http.response.body":
            sent.body += message.get("body", b"")

    async def serve() -> None:
        await app(scope, receive, send)

    anyio.run(serve)
    return sent


def _announcing(app: Any, length: bytes, chunks: list[bytes]) -> _Sent:
    """Send a body whose ``Content-Length`` is the given bytes, whatever they say."""
    sent = _Sent()
    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": WRITE[0],
        "scheme": "http",
        "path": WRITE[1],
        "raw_path": WRITE[1].encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json"), (b"content-length", length)],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }
    queue = list(chunks)

    async def receive() -> Message:
        sent.pulled += 1
        if not queue:
            return {"type": "http.disconnect"}
        return {"type": "http.request", "body": queue.pop(0), "more_body": bool(queue)}

    async def send(message: Message) -> None:
        if message["type"] == "http.response.start":
            sent.status = message["status"]
            sent.correlation = Headers(raw=message["headers"]).get("x-correlation-id", "")
        elif message["type"] == "http.response.body":
            sent.body += message.get("body", b"")

    async def serve() -> None:
        await app(scope, receive, send)

    anyio.run(serve)
    return sent


def _cut(body: bytes, size: int = MEBIBYTE) -> list[bytes]:
    """Cut a body in chunks of ``size`` bytes."""
    return [body[at : at + size] for at in range(0, len(body), size)]


def _refusal(sent: _Sent) -> tuple[int, str]:
    """Give the status and the code of a refusal, which carries the correlation of its request."""
    problem = Problem.model_validate_json(sent.body)
    assert problem.correlation_id == sent.correlation
    return sent.status, problem.code.value


@pytest.mark.story("US-4480")
def test_a_body_that_announces_a_length_beyond_the_bound_is_refused_unread() -> None:
    written: list[str] = []
    chunks = _cut(_json_of(LARGEST_BODY + 1))
    sent = _sent(_application(written), WRITE, chunks, announced=True)
    assert _refusal(sent) == (413, "FILE_TOO_LARGE")
    assert sent.pulled == 0
    assert written == []


@pytest.mark.story("US-4480")
def test_a_body_without_a_length_is_counted_and_not_read_beyond_the_bound() -> None:
    written: list[str] = []
    chunks = _cut(_json_of(LARGEST_BODY + 4 * MEBIBYTE))
    sent = _sent(_application(written), WRITE, chunks, announced=False)
    assert _refusal(sent) == (413, "FILE_TOO_LARGE")
    # Twelve chunks of a mebibyte make the bound; the thirteenth passes it and is the last read.
    assert sent.pulled == LARGEST_BODY // MEBIBYTE + 1
    assert sent.pulled < len(chunks)
    assert written == []


@pytest.mark.story("US-4480")
@pytest.mark.parametrize("announced", [True, False])
def test_a_body_of_the_bound_exactly_is_written(*, announced: bool) -> None:
    written: list[str] = []
    chunks = _cut(_json_of(LARGEST_BODY))
    sent = _sent(_application(written), WRITE, chunks, announced=announced)
    assert sent.status == 200
    assert sent.pulled == len(chunks)
    assert len(written) == 1


@pytest.mark.story("US-4480")
@pytest.mark.parametrize("deposit", [AVATAR, IMPORT_FILE, BACKUP_PART])
@pytest.mark.parametrize("announced", [True, False])
def test_a_deposit_of_a_file_is_not_bounded_by_the_common_bound(
    deposit: tuple[str, str], *, announced: bool
) -> None:
    chunks = _cut(b"\0" * (LARGEST_BODY + MEBIBYTE))
    sent = _sent(_application([]), deposit, chunks, announced=announced)
    assert sent.status == 200
    assert json.loads(sent.body) == {"length": LARGEST_BODY + MEBIBYTE}


def _media_types(contract: OpenAPI) -> Iterator[tuple[str, str, set[str]]]:
    """List each operation that receives a body: its method, a path of it, its media types."""
    prefix = (contract.spec / "servers" / 0 / "url").read_value()
    for path, item in (contract.spec / "paths").items():
        for method, operation in item.items():
            if method in HTTP_METHODS and "requestBody" in operation:
                content = operation / "requestBody" / "content"
                filled = PARAMETER.sub("x", f"{prefix}{path}")
                yield str(method).upper(), filled, set(content.str_keys())


@pytest.mark.story("US-4480")
def test_the_deposits_spared_are_the_operations_whose_body_is_no_json(contract: OpenAPI) -> None:
    received = list(_media_types(contract))
    deposits = [(method, path) for method, path, types in received if types - JSON_TYPES]
    assert len(deposits) == 3
    for method, path, types in received:
        spared = is_deposit({"method": method, "path": path})
        assert spared == bool(types - JSON_TYPES), (method, path)


@pytest.mark.story("US-4480")
@pytest.mark.parametrize("deposit", [AVATAR, IMPORT_FILE, BACKUP_PART])
def test_a_deposit_beyond_the_common_bound_is_judged_by_its_route(
    client: ContractClient, deposit: tuple[str, str]
) -> None:
    # Without a session, the route refuses the deposit by 401: it was not cut by the bound.
    method, path = deposit
    answer = client.request(method, path, content=b"\0" * (LARGEST_BODY + 1))
    assert answer.status_code == 401, answer.text


@pytest.mark.story("US-4480")
def test_a_write_beyond_the_bound_is_refused_before_its_caller_is_authenticated(
    client: ContractClient,
) -> None:
    # The 413 is said once in the README of the contract, not under each operation: the answer is
    # read without the check of the contract client, which knows only the statuses declared.
    path = "/api/v1/projects/0b6f3c55-0000-4000-8000-000000000001/revisions"
    answer = client.client.post(path, content=_json_of(LARGEST_BODY + 1))
    assert answer.status_code == 413, answer.text
    assert Problem.model_validate_json(answer.content).code.value == "FILE_TOO_LARGE"


def _oversized_block(tree: Tree) -> bytes:
    """Give a block pasted on a task, beyond the bound by its rows."""
    task = tree.made("Étude")
    rows = [["a" * 1000] for _ in range(LARGEST_BODY // 1000 + 1)]
    return json.dumps(block(tree, task["node_id"], "label", rows)).encode()


def _chunks(body: bytes) -> Iterator[bytes]:
    """Give a body as chunks, sent without a length."""
    yield from _cut(body)


@pytest.mark.story("US-4480")
@pytest.mark.parametrize("announced", [True, False])
def test_the_preview_of_a_block_beyond_the_bound_is_refused_and_writes_nothing(
    tree: Tree, stage: Scene, *, announced: bool
) -> None:
    sent = _oversized_block(tree)
    headers = {**tree.stage.manager.headers, "content-type": "application/json"}
    content = sent if announced else _chunks(sent)
    answer = tree.api.post(f"{tree.path}{PASTE}", headers=headers, content=content)
    assert answer.status_code == 413, answer.text
    problem = Problem.model_validate_json(answer.content)
    assert problem.code.value == "FILE_TOO_LARGE"
    assert problem.correlation_id == answer.headers["X-Correlation-ID"]
    assert plans(stage) == []


@pytest.mark.story("US-4480")
@pytest.mark.parametrize("length", [b"\xb2", b"abc", b"-1", b"1.5", b""])
def test_a_length_that_is_no_number_is_counted_as_a_body_without_a_length(length: bytes) -> None:
    # ``"\xb2"`` is the superscript two: ``str.isdigit`` accepts it, ``int`` does not.
    written: list[str] = []
    body = _json_of(100)
    sent = _announcing(_application(written), length, [body])
    assert sent.status == 200, sent.body
    assert len(written) == 1


@pytest.mark.story("US-4480")
def test_an_error_after_the_answer_began_is_raised_again_and_no_refusal_replaces_it() -> None:
    async def late(_scope: Scope, receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"begun"})
        while (await receive()).get("more_body"):
            pass

    chunks = _cut(b"\0" * (LARGEST_BODY + 2 * MEBIBYTE))
    sent = _Sent()
    with pytest.raises(PayloadTooLargeError):
        _sent(BodyBoundMiddleware(late), WRITE, chunks, announced=False, into=sent)
    # The answer that began stands: no 413 replaced it.
    assert (sent.status, sent.body) == (200, b"begun")
