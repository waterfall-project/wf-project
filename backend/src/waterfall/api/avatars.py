# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The avatars: the caller puts, replaces and withdraws its own; any caller reads any one.

An avatar is the holder's alone (WF-ADM-0080): the family ``me`` changes the caller's, and no
operation changes the avatar of another. A technical account, which designates nobody, has none
(WF-ADM-0210). It is kept in the base with the account (§4.4.1), within
the bound of the installation (``avatar_max_bytes``). An image is a PNG or a JPEG by its content,
not by the type its request says: it is decoded, kept reduced and without its metadata, with the
type its content shows, and served with it, to be kept by the caller's browser alone (US-3620).
"""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from starlette.concurrency import run_in_threadpool

from waterfall.api.authentication import (
    OwnAccountWriter,
    ServicesOf,
    Transaction,
    caller,
)
from waterfall.api.lengths import announced_length
from waterfall.core.access_roles.interface import PERMISSION_MISSING
from waterfall.core.users.interface import (
    TECHNICAL,
    Avatar,
    kept_avatar,
    put_avatar,
    read_avatar,
    read_avatar_version,
    withdraw_avatar,
)
from waterfall.platform.errors import (
    NOT_FOUND,
    VALIDATION_FAILED,
    WHOLE_BODY,
    BadRequestError,
    FieldError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    UnprocessableError,
)
from waterfall.platform.installation import read_settings

router = APIRouter()

MALFORMED_REQUEST = "MALFORMED_REQUEST"
FILE_TOO_LARGE = "FILE_TOO_LARGE"
# The types of image the contract lets a request say it sends.
SENT_TYPES = frozenset({"image/png", "image/jpeg"})
# An avatar is kept by the browser of whoever reads it, never by a shared cache; for how long, and
# against which validator, comes with the version of the avatar (#4322).
SERVED_CACHE = "private"
# A validator of ``If-None-Match``: weak or strong, between double quotes (RFC 9110, §13.1.2).
VALIDATOR = re.compile(r'(?:W/)?"[^"]*"')


def entity_tag(version: int) -> str:
    """Give the ``ETag`` of an avatar: its version between double quotes, a strong validator."""
    return f'"{version}"'


def holds_current(if_none_match: str | None, tag: str) -> bool:
    """Say whether the reader holds the image: ``*``, or one of its validators is the current one.

    The comparison is the weak one, which ``If-None-Match`` uses whatever the validator (RFC 9110,
    §13.1.2): a ``W/`` prefix is set aside. Any other value, which names no validator, holds none.
    """
    if if_none_match is None:
        return False
    if if_none_match.strip() == "*":
        return True
    return any(found.removeprefix("W/") == tag for found in VALIDATOR.findall(if_none_match))


def avatar_bound(services: ServicesOf) -> int:
    """Read the size an avatar may have, in bytes: a setting of the installation."""
    with services.database.transaction() as session:
        return read_settings(session).avatar_max_bytes


def holding_an_avatar(account: OwnAccountWriter) -> None:
    """Admit a caller who may have an avatar: not a technical account (403, WF-ADM-0210).

    No permission gives it one: the refusal names none.
    """
    if account.origin == TECHNICAL:
        raise ForbiddenError(PERMISSION_MISSING)


async def received_avatar(request: Request, bound: Annotated[int, Depends(avatar_bound)]) -> Avatar:
    """Read the image a request carries, within the bound of the installation.

    A request that says no type of image the contract declares, or that carries nothing, cannot
    be read (400). One beyond the bound is refused as soon as it says so or as its bytes pass it,
    without being read further (413). An image whose content does not decode as a PNG or a JPEG
    is refused (422), whatever type its request says (``kept_avatar``). It is decoded out of the
    loop of events, which serves the other requests meanwhile.
    """
    sent_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if sent_type not in SENT_TYPES:
        raise BadRequestError(MALFORMED_REQUEST)
    length = announced_length(request.headers)
    if length is not None and length > bound:
        raise PayloadTooLargeError(FILE_TOO_LARGE)
    image = bytearray()
    async for chunk in request.stream():
        image += chunk
        if len(image) > bound:
            raise PayloadTooLargeError(FILE_TOO_LARGE)
    if not image:
        raise BadRequestError(MALFORMED_REQUEST)
    avatar = await run_in_threadpool(kept_avatar, bytes(image))
    if avatar is None:
        whole = FieldError(WHOLE_BODY, VALIDATION_FAILED)
        raise UnprocessableError(VALIDATION_FAILED, fields=(whole,))
    return avatar


@router.put(
    "/me/avatar",
    operation_id="putMyAvatar",
    status_code=204,
    tags=["me"],
    dependencies=[Depends(holding_an_avatar)],
)
def put_my_avatar(
    account: OwnAccountWriter,
    avatar: Annotated[Avatar, Depends(received_avatar)],
    session: Transaction,
) -> Response:
    """Put an avatar on the caller's account, or replace the one it had (WF-ADM-0080).

    The caller is known before its image is read: a request without a session reads nothing, nor
    does one of a technical account.
    """
    put_avatar(session, account.user_id, avatar)
    return Response(status_code=204)


@router.delete("/me/avatar", operation_id="deleteMyAvatar", status_code=204, tags=["me"])
def delete_my_avatar(account: OwnAccountWriter, session: Transaction) -> Response:
    """Withdraw the caller's avatar: its account shows its image by default (WF-ADM-0080)."""
    withdraw_avatar(session, account.user_id)
    return Response(status_code=204)


@router.get(
    "/users/{user_id}/avatar",
    operation_id="getUserAvatar",
    tags=["users"],
    dependencies=[Depends(caller)],
)
def get_user_avatar(
    user_id: UUID,
    session: Transaction,
    if_none_match: Annotated[str | None, Header(max_length=1000)] = None,
) -> Response:
    """Give the avatar of an account, as it was kept when put, to any caller (WF-ADM-0080).

    It is shown wherever the account is cited, to whoever reads the citation: no permission is
    asked for. An account without one, like an account that does not exist, has none (404,
    whatever ``If-None-Match`` says). It is served for the caller's browser alone to keep
    (``SERVED_CACHE``), with its version as its ``ETag``: a reader that holds that version is told
    so (304) without the image being read (US-4600); an avatar put before US-3620 is served as it
    was put.
    """
    headers = {"Cache-Control": SERVED_CACHE}
    version = read_avatar_version(session, user_id)
    if version is None:
        raise NotFoundError(NOT_FOUND)
    tag = entity_tag(version)
    if holds_current(if_none_match, tag):
        return Response(status_code=304, headers={**headers, "ETag": tag})
    avatar = read_avatar(session, user_id)
    if avatar is None:
        raise NotFoundError(NOT_FOUND)
    return Response(
        content=avatar.image,
        media_type=avatar.media_type,
        headers={**headers, "ETag": entity_tag(avatar.version)},
    )
