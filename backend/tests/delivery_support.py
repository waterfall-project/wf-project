# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the download of an export share: the scope of a client of an ASGI server."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlette.types import Scope


def stream_scope(path: str, headers: dict[str, str], spec_version: str) -> Scope:
    """Give the scope of a download read by a client of the given ASGI ``spec_version``."""
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": spec_version},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(name.lower().encode(), value.encode()) for name, value in headers.items()],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }
