# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A block pasted is read in the language its grid shows, as the same text typed is (US-3960).

``previewPaste`` carries the language of the user (``PastePreview.language``); the cells of a task
and of a line of the estimate are read in it — a number, a duration, a date, the mode —, and the
confirmation reads them in the language the plan kept. A text that is no number of the language is
refused with its motive, and its row is not written (WF-INTF-0180, WF-IHM-0050). The digits that
are not 0 to 9 are refused on every path (#4363).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import paste_support
import pytest
from estimate_support import Lines, costing
from history_support import counter
from nodes_support import Tree, instant
from paste_support import block
from planning_support import DAY

if TYPE_CHECKING:
    from projects_support import Person, Scene

stage, tree, who = paste_support.stage, paste_support.tree, paste_support.who
ARABIC_DAY = "".join(chr(0x0660 + int(each)) if each != "-" else each for each in "2026-12-31")
ARABIC_TWELVE = "\N{ARABIC-INDIC DIGIT ONE}\N{ARABIC-INDIC DIGIT TWO}"
HELD = {"quantity": "1", "unit_disbursement": "350.00"}
# The columns of a line, from its quantity: the quantity, the hours, the disbursement, the
# subproject, the payment delay.
FIGURES = ["quantity", "hours", "unit_disbursement", "subproject", "payment_delay_days"]


class Paster:
    """Paste a block in a language, as the grid of a user who reads in it does."""

    def __init__(self, tree: Tree, who: Person) -> None:
        self.tree = tree
        self.who = who

    def __call__(
        self, target: dict[str, Any], column: str, rows: list[list[str]], language: str
    ) -> dict[str, Any]:
        """Preview a block, then confirm it if a row is accepted; give the plan and what it wrote.

        The plan alone when no row is accepted: the confirmation then writes nothing.
        """
        tree = self.tree
        sent = block(tree, target["node_id"], column, rows, language=language)
        previewed = tree.api.post(
            f"{tree.path}/nodes/paste-preview", headers=self.who.headers, json=sent
        )
        assert previewed.status_code == 200, previewed.text
        plan: dict[str, Any] = previewed.json()
        if plan["accepted"] == 0:
            return plan
        body = {"paste_id": plan["paste_id"], "confirmed": True, "lock_version": counter(tree)}
        confirmed = tree.api.post(f"{tree.path}/nodes/paste", headers=self.who.headers, json=body)
        assert confirmed.status_code == 200, confirmed.text
        return {**plan, **confirmed.json()}


@pytest.fixture
def paste(tree: Tree, who: Person) -> Paster:
    """Give the paste of a user who signed in on the structure."""
    return Paster(tree, who)


@pytest.fixture
def line(tree: Tree, who: Person, stage: Scene) -> dict[str, Any]:
    """Give a line of material, one at 350.00, under a task."""
    task = tree.made("Étude", who=who)
    held = {**HELD, "cost_category_id": str(costing(stage.database).material)}
    return Lines(tree).made(task, who, **held)["nodes"][0]


@pytest.fixture
def task(tree: Tree, who: Person) -> dict[str, Any]:
    """Give a task of the structure, created by its contributor."""
    return tree.made("Étude", who=who)


@pytest.fixture
def manual(tree: Tree, who: Person) -> dict[str, Any]:
    """Give a task of manual mode, whose dates a paste writes."""
    held = {"start": instant(DAY, "0"), "finish": instant(DAY, "8")}
    return tree.made("Montage", who=who, task={"scheduling_mode": "manual", **held})


def refusals(plan: dict[str, Any]) -> list[tuple[int, str | None, str]]:
    """Give the refusals of a plan: the row, the column, the code."""
    return [(each["row"], each.get("column"), each["code"]) for each in plan["rejected"]]


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(
    "case",
    [
        ("en", "1,234", "1,234.50", ("1234", "1234.50")),
        ("en", "1.5", "2.25", ("1.5", "2.25")),
        ("fr", "1\N{NARROW NO-BREAK SPACE}234", "1\N{NO-BREAK SPACE}234,50", ("1234", "1234.50")),
        ("fr", "1,5", "1\N{THIN SPACE}234,5", ("1.5", "1234.50")),
    ],
)
def test_a_number_pasted_on_a_line_is_written_as_the_same_text_typed_in_the_language(
    paste: Paster, line: dict[str, Any], case: tuple[str, str, str, tuple[str, str]]
) -> None:
    # #4435 (FGR-07, BCH-09): « 1,234 » is 1234 in English, « 1 234,50 » 1234,50 in French,
    # whichever of the three spaces parts the thousands.
    language, quantity, unit_disbursement, written = case
    plan = paste(line, "quantity", [[quantity, "", unit_disbursement]], language)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    saved = plan["nodes"][0]["estimate_line"]
    assert (Decimal(saved["quantity"]), Decimal(saved["unit_disbursement"])) == tuple(
        Decimal(each) for each in written
    )


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(
    ("language", "text", "column"),
    [
        ("en", "1,5", "quantity"),
        ("fr", "1.5", "quantity"),
        ("fr", "12a", "quantity"),
        ("en", "1,234.567", "unit_disbursement"),
        ("fr", "1,5", "payment_delay_days"),
        ("fr", "-3", "payment_delay_days"),
        ("fr", ARABIC_TWELVE, "quantity"),
        ("en", ARABIC_TWELVE, "payment_delay_days"),
    ],
)
def test_a_text_that_is_no_number_of_the_language_is_refused_and_its_line_is_not_written(
    paste: Paster, line: dict[str, Any], language: str, text: str, column: str
) -> None:
    cells = [text if each == column else "" for each in FIGURES]
    plan = paste(line, "quantity", [cells], language)
    assert (plan["accepted"], refusals(plan)) == (0, [(0, column, "NUMBER_INVALID")])


@pytest.mark.requirement("WF-PLA-0160-A")
@pytest.mark.parametrize(
    "case",
    [
        ("fr", "5 j", "Manuel", ("5", "d", "manual")),
        ("fr", "2 sem", "Automatique", ("2", "w", "automatic")),
        ("en", "5 d", "Manual", ("5", "d", "manual")),
        ("en", "2 wk", "Automatic", ("2", "w", "automatic")),
    ],
)
def test_a_duration_and_a_mode_are_read_in_the_language_of_the_grid(
    paste: Paster, task: dict[str, Any], case: tuple[str, str, str, tuple[str, str, str]]
) -> None:
    # Vérif : « une durée avec son unité (« 5 j », « 2 sem »), le libellé d'un choix tel que la
    # grille l'affiche » est lu comme la saisie.
    language, duration, mode, written = case
    plan = paste(task, "label", [["", "", mode, duration]], language)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    saved = plan["nodes"][0]["task"]
    assert (saved["duration"], saved["scheduling_mode"]) == (
        {"value": written[0], "unit": written[1]},
        written[2],
    )


@pytest.mark.requirement("WF-PLA-0160-A")
@pytest.mark.parametrize(
    "case",
    [
        ("en", "1,5 d", "NUMBER_INVALID"),
        ("en", "5 j 3", "NUMBER_INVALID"),
        ("fr", "5 d", "VALIDATION_FAILED"),
        ("fr", "2.5 j", "NUMBER_INVALID"),
        ("fr", "3 parsecs", "VALIDATION_FAILED"),
    ],
)
def test_a_duration_of_another_language_is_refused_and_its_row_is_not_written(
    paste: Paster, task: dict[str, Any], case: tuple[str, str, str]
) -> None:
    language, duration, code = case
    plan = paste(task, "label", [["", "", "", duration]], language)
    assert (plan["accepted"], refusals(plan)) == (0, [(0, "duration", code)])


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(
    ("language", "start"),
    [("fr", "04/11/2026"), ("en", "04/11/2026"), ("fr", "2026-11-04"), ("en", "4.11.2026")],
)
def test_a_date_of_the_short_form_of_the_language_or_in_iso_is_read_as_typed(
    paste: Paster, manual: dict[str, Any], language: str, start: str
) -> None:
    plan = paste(manual, "label", [["", "", "", "", start, "2026-11-05"]], language)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    assert plan["nodes"][0]["task"]["start"]["date"] == "2026-11-04"


@pytest.mark.story("US-3960")
@pytest.mark.parametrize("column", ["start", "finish"])
def test_a_date_pasted_in_digits_that_are_not_0_to_9_is_refused_and_its_row_is_not_written(
    paste: Paster, manual: dict[str, Any], column: str
) -> None:
    # #4363: an ISO date in Arabic-Indic digits is no date, in a planning pasted.
    cells = [ARABIC_DAY if each == column else "" for each in ("", "", "", "", "start", "finish")]
    plan = paste(manual, "label", [cells], "fr")
    assert (plan["accepted"], refusals(plan)) == (0, [(0, column, "DATE_INVALID")])


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(
    "case",
    [
        ("en", "1.234", "unit_disbursement", "twoDecimals"),
        ("en", "abc", "unit_disbursement", "notANumber"),
        ("fr", "1.5", "quantity", "notANumber"),
    ],
)
def test_a_figure_refused_names_its_motive_in_the_params_of_its_refusal(
    paste: Paster, line: dict[str, Any], case: tuple[str, str, str, str]
) -> None:
    language, text, column, motive = case
    # [US-3960] « refusé avec son motif » : « 1.234 » in a disbursement is more than two decimals,
    # « abc » no number; the motive is told by the service, not guessed by the grid.
    cells = [text if each == column else "" for each in FIGURES]
    plan = paste(line, "quantity", [cells], language)
    assert [each["params"] for each in plan["rejected"]] == [{"motive": motive}]


@pytest.mark.requirement("WF-PLA-0160-A")
@pytest.mark.parametrize("text", ["abc", "3 parsecs"])
def test_a_duration_refused_names_its_motive(
    paste: Paster, task: dict[str, Any], text: str
) -> None:
    # [US-3960] a text that is no number and a word that is no unit are both a duration unread.
    plan = paste(task, "label", [["", "", "", text]], "fr")
    assert [each["params"] for each in plan["rejected"]] == [{"motive": "notADuration"}]


@pytest.mark.requirement("WF-INTF-0180-A")
def test_a_date_refused_names_its_motive(paste: Paster, manual: dict[str, Any]) -> None:
    # [US-3960] 30 February is no date.
    plan = paste(manual, "label", [["", "", "", "", "30/02/2026", ""]], "fr")
    assert [each["params"] for each in plan["rejected"]] == [{"motive": "notADate"}]
