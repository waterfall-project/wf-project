# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the holder of an account sets alone: its preferences of display and its avatar.

Personal settings, cantoned to the presentation (WF-ADM-0040, WF-ADM-0080): each account changes
its own, and nobody those of another. They are no change of the account an administrator manages:
neither its version nor its audit columns move, and a form opened on the account stays valid, as
when its sessions are closed.

A technical account designates nobody: it has neither language nor avatar (WF-ADM-0210).
"""

import struct
import threading
from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageOps
from PIL.PngImagePlugin import PngImageFile
from sqlalchemy import select, update

from waterfall.core.users.accounts import lock_account
from waterfall.core.users.identity import FIELD_READ_ONLY
from waterfall.core.users.tables import TECHNICAL, UserAccount
from waterfall.platform.errors import (
    VALIDATION_FAILED,
    FieldError,
    UnprocessableError,
    json_pointer,
)
from waterfall.platform.installation import FOLLOWED

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

# The settings of each grid, by the name of the grid (WF-IHM-0060), the layout of each timeline,
# by its identifier (WF-PLA-0140), and the state of each chart, folded or not, by the name of the
# chart (EP-15/US-0550), and the colours of the task tree of each project, by its identifier
# (US-4630): tables whose entries a change replaces one by one.
TASK_TREES = "task_trees"
TABLES = ("grids", "timelines", "charts", TASK_TREES)
# The entries a table holds at most, once a change applies as when it is sent (#874, #1235).
MOST_ENTRIES = 100
# The colours the task tree of a project keeps at most, the reserved key ``project`` counted: judged
# here, the contract saying the bound without its schema bearing it (#7348).
MOST_TREE_COLORS = 200
VALUE_TOO_LONG = "VALUE_TOO_LONG"
PNG = "image/png"
JPEG = "image/jpeg"
# The side an avatar kept has at most, in pixels: a larger image is reduced to it (US-3620).
MOST_SIDE = 512
# The pixels a PNG has at most, read from its header before it is decoded: a PNG has no draft
# mode, so it is decoded whole, 4 bytes a pixel at worst in RGBA, about 100 MB at this bound. A
# JPEG keeps Pillow's limit: ``thumbnail`` decodes it reduced, and a photo of 12 to 50 Mpx passes.
MOST_PNG_PIXELS = 25_000_000
# The avatars decoded at once, by the process: the next ones wait their turn, none is refused.
MOST_DECODINGS = 4
_decodings = threading.BoundedSemaphore(MOST_DECODINGS)
# What Pillow raises on a content it cannot decode, by the plugin that reads it: an unknown or
# broken content, a truncated one, or one whose pixels pass its limit — refused past twice the
# limit, and only warned of past the limit, a warning an error where warnings are (the tests).
UNDECODABLE = (
    OSError,
    ValueError,
    SyntaxError,
    EOFError,
    struct.error,
    Image.DecompressionBombError,
    Image.DecompressionBombWarning,
)


def _tree_color_faults(trees: Mapping[str, Any]) -> list[FieldError]:
    """Refuse each tree sent with more colours than one keeps, on its colours (#7348)."""
    return [
        FieldError(
            json_pointer(TASK_TREES, project, "colors"),
            VALUE_TOO_LONG,
            {"max_length": MOST_TREE_COLORS},
        )
        for project, tree in trees.items()
        if tree is not None and len(tree["colors"]) > MOST_TREE_COLORS
    ]


def merged(current: Mapping[str, Any], sent: Mapping[str, Any]) -> dict[str, Any]:
    """Give the preferences once a change applies: only what it carries changes.

    In ``grids``, only the grids it names, each replaced whole; a grid sent ``None`` is forgotten,
    and finds its settings by default again. So in ``timelines``, by timeline (EP-15/US-0530),
    in ``charts``, by chart (EP-15/US-0550), and in ``task_trees``, by project: the tree of a
    project is replaced whole, and sent ``None`` it is forgotten (US-4630).

    The preferences are read with the account at each request: a table grows by successive
    changes no further than one change may carry, a hundred entries, and a change that would take
    it past them is refused on the table, ``VALUE_TOO_LONG`` (#874, #1235). One that does not
    grow it — that forgets or replaces entries — is never refused for its size. A tree sent with
    more than two hundred colours is refused likewise, on its colours (#7348): those sent here are
    those to keep, the caller having withdrawn the colours of the tasks gone (US-5500, #6712).
    """
    preferences = {**current, **{name: value for name, value in sent.items() if name not in TABLES}}
    faults = _tree_color_faults(sent.get(TASK_TREES, {}))
    for table in TABLES:
        if table in sent:
            before: dict[str, Any] = dict(current.get(table) or {})
            entries = dict(before)
            for name, entry in sent[table].items():
                if entry is None:
                    entries.pop(name, None)
                else:
                    entries[name] = entry
            # The bound that, kept, lets the write through: a table already past the most
            # entries (older than the bound, #874) may not grow, and may stay as long.
            most = max(MOST_ENTRIES, len(before))
            if len(entries) > most:
                faults.append(FieldError(f"/{table}", VALUE_TOO_LONG, {"max_length": most}))
            preferences[table] = entries
    if faults:
        raise UnprocessableError(VALIDATION_FAILED, fields=tuple(faults))
    return preferences


def language_faults(origin: str, language: str | None) -> list[FieldError]:
    """Refuse a language chosen by a technical account, which has none (WF-ADM-0210).

    ``default``, which is what it reads, chooses none: it is no fault, nor is the absence of the
    preference.
    """
    if origin != TECHNICAL or language is None or language == FOLLOWED:
        return []
    return [FieldError(json_pointer("language"), FIELD_READ_ONLY)]


def shown_preferences(preferences: Mapping[str, Any]) -> dict[str, Any]:
    """Give the preferences as the contract lets them be read: a hundred entries a table at most.

    A table older than the bound (#874), or written outside of the API, may hold more, and
    ``merged`` keeps it so; the contract bounds it in what it gives (``maxProperties`` 100), so
    that reading or changing the account of its holder is never an internal error (#2236). The
    first hundred entries are given, in the order the table keeps, which is stable but is not that
    of the insertion (JSONB orders the keys by length, then by bytes): its other entries are neither
    changed nor lost, they are only not shown until the table is shortened by changes that forget
    some.
    """
    return {
        name: dict(list(value.items())[:MOST_ENTRIES]) if name in TABLES and value else value
        for name, value in preferences.items()
    }


def change_preferences(session: Session, user_id: UUID, sent: Mapping[str, Any]) -> dict[str, Any]:
    """Apply a change to the preferences of an account, and give them as they now are.

    The account is locked, then its preferences read under the lock: two changes at once, of two
    grids, each keep the other's, and their sum is bounded as each is (#1235).
    """
    account = lock_account(session, user_id)
    preferences = merged(account.display_preferences, sent)
    session.execute(
        update(UserAccount).where(UserAccount.id == user_id).values(display_preferences=preferences)
    )
    return preferences


@dataclass(frozen=True, slots=True)
class Avatar:
    """The image of an account, and its type, read from its content when it was put."""

    image: bytes
    media_type: str


def beyond_pixel_limit(image: Image.Image) -> bool:
    """Say whether an image opened, not yet decoded, has more pixels than it may.

    A PNG may have ``MOST_PNG_PIXELS`` pixels at most. A JPEG may have ``Image.MAX_IMAGE_PIXELS``
    at most: Pillow only warns past it, and refuses past twice it, so this refuses it as soon as
    it is past, before its pixels are decoded.
    """
    most = MOST_PNG_PIXELS if isinstance(image, PngImageFile) else Image.MAX_IMAGE_PIXELS
    return most is not None and image.width * image.height > most


def kept_avatar(image: bytes) -> Avatar | None:
    """Give the avatar an image is kept as; ``None`` for a content that is no PNG or JPEG.

    The image is decoded, not judged by its first bytes (#4491, BAC-05): a content that carries
    the signature of a JPEG and is no image, or a truncated one, is none. Its pixels are counted
    before they are decoded, so that a small file that unfolds into an immense image is refused
    unread (``beyond_pixel_limit``). Kept, it is reduced to ``MOST_SIDE`` pixels a side at most,
    turned as its EXIF orientation says, and written again in its own format with none of its
    metadata — EXIF, its position among them, comments, color profile —, a PNG keeping only the
    transparency that is part of its pixels (US-3620). Its first frame alone is kept, of an
    animated PNG or of a JPEG of several pictures.
    """
    try:
        # At most ``MOST_DECODINGS`` at once, from the opening to the writing again.
        with _decodings, Image.open(BytesIO(image), formats=("PNG", "JPEG")) as opened:
            if beyond_pixel_limit(opened):
                return None
            kind = PNG if isinstance(opened, PngImageFile) else JPEG
            # Decoded here, a JPEG at the smallest scale that still gives the side kept.
            opened.thumbnail((MOST_SIDE, MOST_SIDE))
            turned = ImageOps.exif_transpose(opened)
            transparency = turned.info.get("transparency")
            turned.info = {} if transparency is None else {"transparency": transparency}
            written = BytesIO()
            turned.save(written, format="PNG" if kind == PNG else "JPEG")
    except UNDECODABLE:
        return None
    return Avatar(written.getvalue(), kind)


def put_avatar(session: Session, user_id: UUID, avatar: Avatar) -> None:
    """Give an account its avatar, or replace the one it had, and advance its version (US-4600).

    The version moves in the statement that writes the image, by the database: two writers never
    leave the same version for two images, and the counter of the account (``lock_version``) is
    untouched, the avatar being its holder's alone (WF-ADM-0080).
    """
    session.execute(
        update(UserAccount)
        .where(UserAccount.id == user_id)
        .values(
            avatar=avatar.image,
            avatar_media_type=avatar.media_type,
            avatar_version=UserAccount.avatar_version + 1,
        )
    )


def withdraw_avatar(session: Session, user_id: UUID) -> None:
    """Withdraw the avatar of an account, which shows its image by default again.

    Its version advances too, even when it had none: a validator held for the image withdrawn is
    never that of a later one (US-4600). The anonymisations withdraw it too, and advance it the same
    way (``states.AVATAR_WITHDRAWN``).
    """
    session.execute(
        update(UserAccount)
        .where(UserAccount.id == user_id)
        .values(avatar=None, avatar_media_type=None, avatar_version=UserAccount.avatar_version + 1)
    )


@dataclass(frozen=True, slots=True)
class ServedAvatar:
    """The avatar of an account as it is served: its image, its type and its version (US-4600)."""

    image: bytes
    media_type: str
    version: int


def read_avatar(session: Session, user_id: UUID) -> ServedAvatar | None:
    """Read the avatar of an account; ``None`` for an account without one, or no account."""
    row = session.execute(
        select(UserAccount.avatar, UserAccount.avatar_media_type, UserAccount.avatar_version).where(
            UserAccount.id == user_id
        )
    ).first()
    if row is None or row.avatar is None or row.avatar_media_type is None:
        return None
    return ServedAvatar(row.avatar, row.avatar_media_type, row.avatar_version)


def read_avatar_version(session: Session, user_id: UUID) -> int | None:
    """Read the version of the avatar of an account, without its image (US-4600).

    ``None`` for an account without an avatar, or no account: the type says whether there is one.
    """
    row = session.execute(
        select(UserAccount.avatar_media_type, UserAccount.avatar_version).where(
            UserAccount.id == user_id
        )
    ).first()
    return None if row is None or row.avatar_media_type is None else row.avatar_version
