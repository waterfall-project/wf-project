# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the columns of a pasted block match those of its grid, and what the plan keeps of them.

Private to the planning: the paste reads what its grid shows (``PasteShown``) and tells which
column each column of the block fills (``PasteMatching``, WF-IHM-0050). US-3950/L1 accepts the
request without changing what the paste does: the block still fills the columns of its node's
facet from the targeted one, no first row is read as headers, nothing is copied, and a paste in
inserting or of copied rows is refused (422 ``VALIDATION_FAILED``, ``FIELD_NOT_ACCEPTED`` on
``/mode`` or ``/source``) until US-3970 and US-3990 serve them. The matching by headers comes with
US-3970 (EP-31, "Modules touchés").
"""

from typing import TYPE_CHECKING

from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.interface.paste_shown import MatchedColumn, PasteMatching
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from waterfall.core.history.interface import JsonValue, NodeColumn
    from waterfall.core.planning.interface.paste_shown import PasteShown


def refuse_unserved(shown: PasteShown) -> None:
    """Refuse a paste in inserting, or of rows copied, until their lots serve them (422)."""
    pointers: list[str] = []
    if shown.mode == "insert":
        pointers.append("/mode")
    if shown.source is not None:
        pointers.append("/source")
    if pointers:
        faults = tuple(FieldError(pointer, FIELD_NOT_ACCEPTED) for pointer in pointers)
        raise UnprocessableError(VALIDATION_FAILED, fields=faults)


def matched(columns: Sequence[NodeColumn], rows: Sequence[Sequence[str]]) -> PasteMatching:
    """Give what the plan tells of a block that fills ``columns`` in their order, without headers.

    One column of the grid for each column of the block, as wide as its widest row.
    """
    width = max(map(len, rows))
    filled = tuple(MatchedColumn(column) for column in columns[:width])
    return PasteMatching(headers=False, columns=filled)


def told(shown: PasteShown, matching: PasteMatching) -> dict[str, JsonValue]:
    """Give what the plan keeps, in its JSON, of what its grid showed and what it decided."""
    source = shown.source
    copied: JsonValue = None
    if source is not None:
        copied = {
            "revision_id": str(source.revision_id),
            "structure_id": str(source.structure_id),
            "node_ids": [str(each) for each in source.node_ids],
        }
    return {
        "mode": shown.mode,
        "grid": shown.grid,
        "language": shown.language,
        "headers": matching.headers,
        "columns": [
            {"column": each.column, "header": each.header, "ignored": each.ignored}
            for each in matching.columns
        ],
        "source": copied,
    }
