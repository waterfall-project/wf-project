# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A ``Content-Length`` that is no number is no length: a deposit of a file reads on, never fails.

``'²'.isdigit()`` is true and ``int('²')`` raises: the routes of the deposits read the header as the
middleware does, ASCII digits alone (US-4480, #6491). h11 and httptools refuse such a header before
the application sees it, so the requests are built at the level of the application.
"""

from typing import TYPE_CHECKING

import anyio
import pytest
from starlette.requests import Request

from waterfall.api.avatars import received_avatar
from waterfall.api.imports import sent_file
from waterfall.api.uploads import received_part
from waterfall.platform.errors import BadRequestError

if TYPE_CHECKING:
    from starlette.types import Message, Scope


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
def test_the_file_of_an_import_with_a_length_that_is_no_number_is_read_as_one_without_a_length() -> (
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
