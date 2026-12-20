# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The workbook of an estimate exported filtered, without a database (US-4950/L1).

What the filter keeps of a differential (``filtering.kept``), the mention of scope and the rows the
writer adds to « Présentation », and the mention the reader recognises before any analysis. The
export and the import through the service are ``test_estimate_filtered.py``.
"""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from estimate_workbook_support import make_estimate, make_line, open_workbook

from waterfall.core.estimate.excel.model import Line, Lot, Scope, Tab
from waterfall.core.estimate.excel.reader import check_workbook, read_workbook, scope_of
from waterfall.core.estimate.excel.writer import NO_LOT, write_workbook
from waterfall.core.estimate.filtering import kept

D = Decimal
AVENANT = Scope("Avenant 2", removed_tasks=1, removed_lines=3, amount=D("-1250.50"))


def presented(content: bytes) -> dict[str, object]:
    """Read the presentation of a workbook, its column B by the label of its column A."""
    sheet = open_workbook(content)["Présentation"]
    return {str(row[0].value): row[1].value for row in sheet.iter_rows(max_col=2) if row[0].value}


@pytest.mark.story("US-4950")
def test_a_filtered_estimate_names_its_differential_under_the_format_and_the_version() -> None:
    # « l'onglet « Présentation » porte, sous le format et sa version, une mention de périmètre qui
    # nomme l'avenant » ; a whole workbook leaves the row empty, and its rows do not move.
    filtered = open_workbook(write_workbook(make_estimate(scope=AVENANT)))["Présentation"]
    whole = open_workbook(write_workbook(make_estimate()))["Présentation"]
    assert [filtered["A1"].value, filtered["B1"].value, filtered["A2"].value] == [
        "Format",
        "Devis",
        "Version",
    ]
    assert filtered["B2"].value == 1
    assert filtered["A3"].value == "Périmètre"
    assert filtered["B3"].value == "Ce que change l’avenant « Avenant 2 »"
    assert (whole["A3"].value, whole["B3"].value) == (None, None)


@pytest.mark.story("US-4950")
def test_the_presentation_counts_what_the_differential_removes_and_gives_its_amount() -> None:
    # « La présentation du fichier dit combien de tâches et de lignes l'avenant retire, et son
    # montant net (US-4940) » : the amount a number, in the format of the currency.
    content = write_workbook(make_estimate(scope=AVENANT))
    said = presented(content)
    assert said["Tâches retirées"] == 1
    assert said["Lignes retirées"] == 3
    assert said["Montant de l’avenant, inflation comprise"] == -1250.5
    assert "État de l’avenant" not in said
    assert "Contenu" not in said
    sheet = open_workbook(content)["Présentation"]
    amount = next(
        row[1] for row in sheet.iter_rows(max_col=2) if str(row[0].value).startswith("Montant de")
    )
    assert "€" in amount.number_format
    whole = presented(write_workbook(make_estimate()))
    assert "Tâches retirées" not in whole


@pytest.mark.story("US-4950")
def test_a_differential_to_update_and_one_without_a_base_are_said_so() -> None:
    # « un avenant à actualiser s'exporte contre sa base, et la présentation le dit à actualiser » ;
    # an amount that cannot be computed is said so, never nought.
    late = Scope("Avenant 3", 0, 0, None, up_to_date=False)
    said = presented(write_workbook(make_estimate(scope=late)))
    assert said["État de l’avenant"] == "à actualiser : exporté contre sa base"
    assert said["Montant de l’avenant, inflation comprise"] == "non calculable"


@pytest.mark.story("US-4950")
def test_a_differential_that_changes_nothing_gives_a_file_without_a_line_that_says_so() -> None:
    # « un avenant qui ne change rien donne un fichier sans ligne, qui le dit à sa présentation ».
    nothing = Scope("Avenant 4", 0, 0, D(0))
    content = write_workbook(make_estimate(lots=(), outside_lot=None, scope=nothing))
    said = presented(content)
    assert said["Contenu"] == "l’avenant ne change rien : aucune tâche ni aucune ligne"
    assert read_workbook(content).lines == ()
    # A differential that only removes changes something: the file says what it removes.
    removing = Scope("Avenant 5", 1, 0, D(-100))
    assert "Contenu" not in presented(
        write_workbook(make_estimate(lots=(), outside_lot=None, scope=removing))
    )


@pytest.mark.story("US-4950")
def test_the_reader_recognises_the_mention_and_a_whole_workbook_carries_none() -> None:
    # « c'est à cette mention que l'import reconnaît un fichier filtré, avant toute analyse ».
    filtered = write_workbook(make_estimate(scope=AVENANT))
    assert check_workbook(filtered) == "Ce que change l’avenant « Avenant 2 »"
    assert read_workbook(filtered).scope == "Ce que change l’avenant « Avenant 2 »"
    assert check_workbook(write_workbook(make_estimate())) is None
    # Recognised by its label, A3: a mention whose text was erased still says the file filtered.
    assert scope_of([("Format", "Devis"), ("Version", 1), ("Périmètre", None)]) == ""
    assert scope_of([("Format", "Devis"), ("Version", 1)]) is None
    assert scope_of([("Format", "Devis"), ("Version", 1), ("Autre", "x")]) is None


def _borne(task: UUID, lineage: UUID, quantity: Decimal) -> tuple[UUID, Line]:
    """Give a line of a structure, by the task that bears it, as the workbook writes it."""
    return task, make_line(str(lineage), quantity=quantity)


@pytest.mark.story("US-4950")
def test_the_filter_keeps_what_is_added_or_modified_and_the_parents_that_place_it() -> None:
    # « une tâche parente que l'avenant ne change pas figure pour situer ce qu'elle porte, sans ses
    # propres lignes inchangées ; une ligne inchangée d'une tâche modifiée ne figure pas » ; a line
    # moved to another task is modified.
    root, child, other, renamed, alone = (uuid4() for _ in range(5))
    parents = {root: None, child: root, other: None, renamed: None, alone: None}
    same, changed, moved, added, under_renamed, gone = (uuid4() for _ in range(6))
    base = {
        same: _borne(root, same, quantity=D(1)),
        changed: _borne(child, changed, quantity=D(1)),
        moved: _borne(other, moved, quantity=D(2)),
        under_renamed: _borne(renamed, under_renamed, quantity=D(3)),
        gone: _borne(alone, gone, quantity=D(4)),
    }
    own = {
        same: base[same],
        changed: _borne(child, changed, quantity=D(5)),
        moved: _borne(alone, moved, quantity=D(2)),
        added: _borne(child, added, quantity=D(1)),
        under_renamed: base[under_renamed],
    }
    found = kept(parents, (base, own), designated=[renamed])
    assert found.lines == {changed, moved, added}
    assert found.tasks == {root, child, alone, renamed}
    assert found.removed_lines == 1


@pytest.mark.story("US-4950")
def test_a_filtered_estimate_keeps_its_tabs_and_the_whole_one_is_as_it_was() -> None:
    # The format keeps its tabs, its columns and its version: only the presentation differs.
    tab = Tab("", NO_LOT, NO_LOT, ())
    filtered = open_workbook(
        write_workbook(make_estimate(lots=(Lot("1", "Lot", ()),), outside_lot=tab, scope=AVENANT))
    )
    whole = open_workbook(
        write_workbook(make_estimate(lots=(Lot("1", "Lot", ()),), outside_lot=tab))
    )
    assert filtered.sheetnames == whole.sheetnames


@pytest.mark.story("US-4950")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_a_filtered_estimate_carries_the_activity_as_a_whole_one_does() -> None:
    # « Le devis exporté d'un projet de l'activité A porte, à sa présentation, le code et le libellé
    # de l'activité A » : l'export filtré d'un avenant porte l'activité de même, à la même place.
    sheet = open_workbook(write_workbook(make_estimate(activity="NUC Nucléaire", scope=AVENANT)))[
        "Présentation"
    ]
    assert (sheet["A5"].value, sheet["B5"].value) == ("Activité", "NUC Nucléaire")
    bare = open_workbook(write_workbook(make_estimate(scope=AVENANT)))["Présentation"]
    assert (bare["A5"].value, bare["B5"].value) == (None, None)
