# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The length a request announces, read once for every route and intergiciel that bounds a body."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


def announced_length(headers: Mapping[str, str]) -> int | None:
    """Read the ``Content-Length`` of a request: its ASCII digits alone, or none (US-4480, #6491).

    A header that is no number — absent, empty, signed, or digits that ``str.isdigit`` admits and
    ``int`` refuses, as ``'²'`` — is no length: the body is then bounded as it is read.
    """
    length = headers.get("content-length", "")
    if length.isascii() and length.isdigit():
        return int(length)
    return None
