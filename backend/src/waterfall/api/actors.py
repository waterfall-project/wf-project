# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The authors of the rows as the contract names them."""

from typing import TYPE_CHECKING

from waterfall.api.contract.models import ActorRef

if TYPE_CHECKING:
    from waterfall.core.users.interface import Author


def actor_ref(author: Author | None) -> ActorRef:
    """Name the author of a row: an account, its name and its avatar, or the platform."""
    if author is None:
        return ActorRef.model_validate({"kind": "platform"})
    return ActorRef.model_validate(
        {
            "kind": "user",
            "user_id": author.user_id,
            "display_name": author.display_name,
            "has_avatar": author.has_avatar,
            "avatar_version": author.avatar_version,
        }
    )
