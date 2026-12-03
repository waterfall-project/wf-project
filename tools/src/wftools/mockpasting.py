# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals of a paste that follows what its grid shows (US-3950/L1, #5587).

A block pasted in replacing writes the rows its grid shows from the active row; under a sort, a
search or a filter, a row past them is refused alone (`PASTE_ROW_NOT_SHOWN`): the end of the
structure is not on the screen. Lines of the estimate copied alone and pasted in the planning,
which does not show them, are refused each (`PASTE_KIND_NOT_SHOWN`); a copy whose revision or
structure the project does not hold is refused whole (422 `PASTE_SOURCE_UNKNOWN`).

The block of the first is the one of ``paste_plan`` (``mockwrites.BLOCK``), the lines copied those
it writes (``mockwrites.pasted_lines``): they are read from the witness, never copied here.
"""

from typing import TYPE_CHECKING

from wftools import mockcorrelations, mocktext, mockwrites
from wftools.mockids import universe

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject, JsonValue

PARTIAL_PASTE = universe(990)
KIND_PASTE = universe(999)
SHOWN_ROWS = 2
"""The rows the filter shows from the active row: the first two lines of the block."""
COPIED = 2
"""The lines of the estimate copied alone: the first two the block writes."""


def paste_plan_partial_reading() -> JsonObject:
    """Return what previewPaste answers to the block of three rows under a filter that shows two.

    The first two rows write the two lines shown; the third falls past them, where the end of the
    structure is not on the screen, and is refused alone, without a column (#5587).
    """
    block = mockwrites.BLOCK
    rejected: list[JsonValue] = [
        {"row": row, "code": "PASTE_ROW_NOT_SHOWN"} for row in range(SHOWN_ROWS, len(block))
    ]
    return mocktext.line_plan_of(PARTIAL_PASTE, SHOWN_ROWS, rejected)


def paste_plan_kind_not_shown() -> JsonObject:
    """Return what previewPaste answers to lines of the estimate copied alone, in the planning.

    The planning does not show them: each row is refused, without a column, and nothing will be
    created; the copy carries the nodes, not their text, and matches no column (#5586, #5587).
    """
    rejected: list[JsonValue] = [
        {"row": row, "code": "PASTE_KIND_NOT_SHOWN"} for row in range(COPIED)
    ]
    return mocktext.paste_plan_of(KIND_PASTE, 0, rejected, columns=())


def paste_source_unknown() -> JsonObject:
    """Return what previewPaste answers to a copy whose structure the project does not hold."""
    return {
        "code": "PASTE_SOURCE_UNKNOWN",
        "status": 422,
        "correlation_id": mockcorrelations.correlation("paste_source_unknown"),
    }


def examples() -> dict[str, JsonObject]:
    """Return the examples of the refusals of a paste that follows its grid, by file name."""
    block = mockwrites.BLOCK
    lines = mockwrites.pasted_lines(block)
    copied = " » et « ".join(line.label for line in lines[:COPIED])
    return {
        "paste_plan_partial_reading.json": mocktext.example(
            f"Le bloc de paste_plan, trois lignes et quatre colonnes, collé en remplaçant sur le "
            f"libellé de la ligne {mockwrites.ROW} de la structure du témoin, sous un filtre qui "
            f"ne montre que deux lignes à partir d'elle (target_rows) : les deux "
            f"premières lignes du bloc écrivent ces deux lignes, la troisième, « {block[2][0]} », "
            f"tombe au-delà des lignes montrées, où la fin de la structure n'est pas à l'écran, et "
            f"est refusée seule ; rien n'est encore écrit (WF-IHM-0050, #5587).",
            paste_plan_partial_reading(),
        ),
        "paste_plan_kind_not_shown.json": mocktext.example(
            f"Deux lignes de devis du témoin, « {copied} », copiées seules depuis la grille du "
            f"devis et collées en insérant dans le planning, qui ne les montre pas : chacune est "
            f"refusée, rien ne sera créé ; la copie porte les nœuds, non leur texte, et ne "
            f"rapproche aucune colonne (WF-IHM-0180, #5587).",
            paste_plan_kind_not_shown(),
        ),
        "paste_source_unknown.json": mocktext.example(
            "Des lignes copiées depuis la grille d'un autre projet, collées en insérant : la "
            "révision et la structure de la copie ne sont pas du projet, et le collage est "
            "refusé ; rien n'est écrit (WF-IHM-0180, #5587).",
            paste_source_unknown(),
        ),
    }
