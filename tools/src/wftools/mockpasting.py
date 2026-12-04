# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The refusals of a paste that follows what its grid shows (US-3950/L1, #5587).

A block pasted in replacing writes the rows its grid shows from the active row; under a sort, a
search or a filter, a row past them is refused alone (`PASTE_ROW_NOT_SHOWN`): the end of the
structure is not on the screen. A block copied from a tab of lines of the export of the estimate,
with its headers, pasted in inserting, matches its columns by them: the amount, computed, and the
lineage, which no paste carries, are named and set aside (US-3970/L1, #5578). Lines of the estimate
copied alone and pasted in the planning, which does not show them, are refused each
(`PASTE_KIND_NOT_SHOWN`); a copy whose revision or structure the project does not hold is refused
whole (422 `PASTE_SOURCE_UNKNOWN`).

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
HEADED_PASTE = universe(1005)
REORDERED_PASTE = universe(1006)
MOTIVE_PASTE = universe(1007)
REORDERED_HEADERS = ("Quantité", "Couleur", "Désignation", "Rôle ou catégorie")
"""The headers of a block in another order than the grid's, one of its columns unknown."""
EXPORT_HEADERS = ("Rôle ou catégorie", "Désignation", "Quantité", "Montant", "ID ligne")
"""The headers of the block copied from a tab of lines of the export, in the order it copies."""
MOTIVE_COLUMNS = (*mocktext.LINE_BLOCK, "unit_disbursement")
"""The columns of the block whose cells of figures are not read: a line's, then its amount."""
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


def paste_plan_inserting_headers() -> JsonObject:
    """Return what previewPaste answers to a block with the headers of the export, inserted.

    Two rows under their headers create two lines of the estimate; « Rôle ou catégorie » fills the
    role's column, « Désignation » the label, « Quantité » the quantity; « Montant » is computed
    and « ID ligne » no paste carries: both are named and set aside, refusing no row (US-3970).
    """
    columns: list[JsonValue] = [
        {"column": "resource_role", "header": EXPORT_HEADERS[0]},
        {"column": "label", "header": EXPORT_HEADERS[1]},
        {"column": "quantity", "header": EXPORT_HEADERS[2]},
        {"column": "base_amount", "header": EXPORT_HEADERS[3], "ignored": "computed"},
        {"header": EXPORT_HEADERS[4], "ignored": "not_carried"},
    ]
    plan = mocktext.paste_plan_of(HEADED_PASTE, 2, [], 2, columns=())
    return {**plan, "headers": True, "columns": columns}


def paste_plan_inserting_reordered() -> JsonObject:
    """Return what previewPaste answers to a block with its headers in another order, inserted.

    Two rows under their headers create two lines of the estimate; each header fills the column it
    names whatever its place in the block; « Couleur », which the grid does not show, is unknown:
    it is named and set aside, refusing no row (US-3970, WF-IHM-0050-A).
    """
    columns: list[JsonValue] = [
        {"column": "quantity", "header": REORDERED_HEADERS[0]},
        {"header": REORDERED_HEADERS[1], "ignored": "unknown"},
        {"column": "label", "header": REORDERED_HEADERS[2]},
        {"column": "resource_role", "header": REORDERED_HEADERS[3]},
    ]
    plan = mocktext.paste_plan_of(REORDERED_PASTE, 2, [], 2, columns=())
    return {**plan, "headers": True, "columns": columns}


def paste_plan_refused_motive() -> JsonObject:
    """Return what previewPaste answers to a block whose cells of figures are not read.

    The block has five columns, the amount a unit disburses last. The first row has a quantity that
    is not a number, the second an amount of three decimals: each is refused with the motive of the
    entry of a cell (`params.motive`, #5658), and the third row is written.
    """
    rejected: list[JsonValue] = [
        {
            "row": 0,
            "column": "quantity",
            "code": "NUMBER_INVALID",
            "params": {"motive": "notANumber"},
        },
        {
            "row": 1,
            "column": "unit_disbursement",
            "code": "NUMBER_INVALID",
            "params": {"motive": "twoDecimals"},
        },
    ]
    accepted = len(mockwrites.BLOCK) - len(rejected)
    return mocktext.paste_plan_of(MOTIVE_PASTE, accepted, rejected, columns=MOTIVE_COLUMNS)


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
        "paste_plan_inserting_headers.json": mocktext.example(
            f"Deux lignes d'un onglet de lignes de l'export du devis, « {block[0][0]} » et "
            f"« {block[1][0]} », copiées avec leur ligne d'en-têtes ({', '.join(EXPORT_HEADERS)}) "
            f"et collées en insérant dans la grille du devis : « Rôle ou catégorie » remplit le "
            f"rôle, « Désignation » le libellé, « Quantité » la quantité ; « Montant », calculé, "
            f"et « ID ligne », qu'aucun collage ne porte, sont nommés et ignorés. Les deux lignes "
            f"sont créées après la ligne active ; rien n'est encore écrit (WF-IHM-0050, US-3970).",
            paste_plan_inserting_headers(),
        ),
        "paste_plan_inserting_reordered.json": mocktext.example(
            f"Deux lignes d'un tableur, « {block[0][0]} » et « {block[1][0]} », copiées avec leur "
            f"ligne d'en-têtes ({', '.join(REORDERED_HEADERS)}), dans un autre ordre que la "
            f"grille, et collées en insérant dans la grille du devis : chaque en-tête remplit la "
            f"colonne qu'il nomme, « Couleur », que la grille ne montre pas, est inconnue, nommée "
            f"et ignorée. Les deux lignes sont créées après la ligne active ; rien n'est encore "
            f"écrit (WF-IHM-0050-A, US-3970).",
            paste_plan_inserting_reordered(),
        ),
        "paste_plan_refused_motive.json": mocktext.example(
            "Un bloc de trois lignes et cinq colonnes (libellé, catégorie, rôle, quantité, montant "
            "par unité), collé en remplaçant sur le libellé d'une ligne : la première ligne porte "
            "une quantité qui n'est pas un nombre et la deuxième un montant de trois décimales ; "
            "chaque cellule est refusée avec son motif (params.motive), la troisième ligne serait "
            "écrite ; rien n'est encore écrit (WF-IHM-0050, #5658).",
            paste_plan_refused_motive(),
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
