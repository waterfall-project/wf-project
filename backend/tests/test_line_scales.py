# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A figure sent with more decimals than its column is refused at its field (US-4040).

The hours (hundredths), the quantity (ten-thousandths) and the unit disbursement (hundredths) of a
line the service keeps as they are sent: sent with more decimals, they are refused, 422
``VALIDATION_FAILED`` on their field, at the creation, the modification, the re-estimate and the
paste, and nothing is written (#3338). The amount kept is the product of the figures kept, and it
does not move at a redating or a change of the inflation. The rounding of an import is
``test_line_scales_import``'s.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
import test_estimate_paste as pasting
import test_line_remaining as remaining
from estimate_support import Costing, Lines, costing
from nodes_support import Tree, faults, mark, opened, signed_in
from projects_support import Scene
from projects_support import scene as make_scene
from remaining_support import Review, in_progress, line_named
from test_decimal_precision import in_years, inflated
from test_rate_update import LATER, amounts, apply, open_next, rate_next_year

from waterfall.platform.decimals import rounded_to

if TYPE_CHECKING:
    from projects_support import Person
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

PRECISION = "VALIDATION_FAILED"
# Three decimals of hours, five of quantity, three of disbursement.
TOO_MANY = [
    ("hours", "7.333", "/hours"),
    ("quantity", "1.00005", "/quantity"),
    ("unit_disbursement", "350.005", "/unit_disbursement"),
]


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, the labour rated 100.00 for the year."""
    return costing(stage.database, rate="100.00")


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


@pytest.fixture
def who(stage: Scene, realm: TestRealm) -> Person:
    """Give a contributor of the project whose token carries a session of sign-in."""
    return signed_in(stage, realm)


@pytest.fixture
def review(api: ContractClient, stage: Scene, costs: Costing) -> Review:
    """Give the project In progress, a labour line and a line of material under a task."""

    def build(tree: Tree, lines: Lines) -> None:
        wiring = tree.made("Câblage")
        lines.made(wiring, **remaining.material(costs, "Fournitures", "100"))
        lines.made(wiring, **remaining.labour(costs, "Raccordement", "100"))

    return in_progress(api, stage, build)


def sent_line(costs: Costing, name: str, value: str) -> dict[str, Any]:
    """Give the body of a line of the kind the figure belongs to, the figure sent."""
    if name == "unit_disbursement":
        return {"quantity": "1", "cost_category_id": str(costs.material), name: value}
    held = {"quantity": "1", "resource_role_id": str(costs.role), "hours": "10"}
    return {**held, name: value}


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
@pytest.mark.parametrize("figure", TOO_MANY)
def test_a_figure_of_too_many_decimals_is_refused_at_the_creation_and_nothing_is_written(
    tree: Tree, lines: Lines, costs: Costing, figure: tuple[str, str, str]
) -> None:
    name, value, pointer = figure
    task = tree.made("Câblage")
    refused = lines.create(task, **sent_line(costs, name, value))
    assert faults(refused) == [(f"/estimate_line{pointer}", PRECISION, {})]
    assert tree.items("?kinds=estimate_line") == []


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
@pytest.mark.parametrize("figure", TOO_MANY)
def test_a_figure_of_too_many_decimals_is_refused_at_the_modification_and_kept_as_was(
    tree: Tree, lines: Lines, costs: Costing, figure: tuple[str, str, str]
) -> None:
    name, value, pointer = figure
    task = tree.made("Câblage")
    line = lines.made(task, **sent_line(costs, name, "5"))["nodes"][0]
    refused = lines.change(line, **{name: value})
    assert faults(refused) == [(pointer, PRECISION, {})]
    kept = tree.items("?kinds=estimate_line")[0]
    assert Decimal(kept["estimate_line"][name]) == 5
    assert kept["lock_version"] == line["lock_version"]


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
def test_a_figure_at_the_scale_of_its_column_and_a_figure_read_from_the_base_are_not_refused(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    task = tree.made("Câblage")
    line = lines.made(task, quantity="1.2345", resource_role_id=str(costs.role), hours="7.33")
    changed = lines.changed(line["nodes"][0], label="Raccordement")
    facet = changed["nodes"][0]["estimate_line"]
    assert (facet["quantity"], facet["hours"]) == ("1.2345", "7.33")


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
@pytest.mark.parametrize("figure", TOO_MANY)
def test_a_reestimate_of_too_many_decimals_is_refused_at_its_field_and_writes_nothing(
    review: Review, figure: tuple[str, str, str]
) -> None:
    name, value, pointer = figure
    tree = review.tree
    row = "Fournitures" if name == "unit_disbursement" else "Raccordement"
    line = line_named(tree, row)
    refused = remaining.reestimate(tree, line, **{remaining.BASIS: {name: value}})
    assert faults(refused) == [(f"/{remaining.BASIS}{pointer}", PRECISION, {})]
    assert line_named(tree, row)["estimate_line"] == line["estimate_line"]


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
@pytest.mark.parametrize(
    "pasted",
    [
        ("hours", "7,333", PRECISION),
        # An amount is read before it is judged (US-3960): « twoDecimals », told by NUMBER_INVALID.
        ("unit_disbursement", "350,005", "NUMBER_INVALID"),
    ],
)
def test_a_paste_of_too_many_decimals_is_rejected_at_its_cell_and_writes_nothing(
    tree: Tree, lines: Lines, costs: Costing, who: Person, pasted: tuple[str, str, str]
) -> None:
    column, text, code = pasted
    task = tree.made("Étude", who=who)
    line = lines.made(task, who, **sent_line(costs, column, "5"))["nodes"][0]
    plan = pasting.planned(tree, line, column, [[text]], who)
    assert (plan["accepted"], pasting.reasons(plan)) == (0, [(0, column, code)])
    kept = tree.items("?kinds=estimate_line")[0]["estimate_line"]
    assert Decimal(kept[column]) == 5


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
def test_a_pasted_quantity_of_five_decimals_is_rejected_at_its_cell(
    tree: Tree, lines: Lines, costs: Costing, who: Person
) -> None:
    task = tree.made("Étude", who=who)
    line = lines.made(task, who, **sent_line(costs, "hours", "5"))["nodes"][0]
    plan = pasting.planned(tree, line, "quantity", [["1,00005"]], who)
    assert (plan["accepted"], pasting.reasons(plan)) == (0, [(0, "quantity", PRECISION)])


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
def test_hours_of_7_33_on_a_unit_at_100_give_733_kept_through_a_redating_and_an_inflation_change(
    api: ContractClient, stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    task = in_years(tree, 0)
    line = lines.made(task, quantity="1", resource_role_id=str(costs.role), hours="7.33")["nodes"][
        0
    ]
    assert line["estimate_line"]["base_amount"] == "733.00"
    read = tree.node(task["node_id"])
    later = in_years(tree, 0, "Autre")["task"]
    moved = tree.change(read, start=later["start"], finish=later["finish"])
    assert moved.status_code == 200, moved.text
    assert inflated(api, stage, "0.03").status_code == 200
    kept = tree.items("?kinds=estimate_line")[0]["estimate_line"]
    assert (kept["hours"], kept["base_amount"], kept["reestimated_amount"]) == (
        "7.33",
        "733.00",
        "733.00",
    )


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
def test_hours_of_7_33_on_a_unit_at_100_give_733_kept_through_an_applied_rate_update(
    api: ContractClient,
    stage: Scene,
    lines: Lines,
    costs: Costing,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tree = lines.tree
    task = tree.made("Câblage")
    lines.made(task, quantity="1", resource_role_id=str(costs.role), hours="7.33")
    mark(stage, tree.revision)
    rate_next_year(stage.database, costs.labour, "100.00")
    monkeypatch.setattr("waterfall.worker.opening.utc_now", lambda: LATER)
    monkeypatch.setattr("waterfall.api.rate_update.utc_now", lambda: LATER)
    revision = open_next(api, stage)
    applied = apply(api, stage, revision, costs.labour)
    assert applied.status_code == 200, applied.text
    assert list(amounts(stage, revision).values()) == [(Decimal("733.00"), Decimal("733.00"))]


@pytest.mark.requirement("WF-DEV-0020-A")
@pytest.mark.story("US-4040")
def test_a_figure_worth_its_rounding_is_kept_whatever_its_final_zeros(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    task = tree.made("Câblage")
    line = lines.made(task, quantity="1.00000", resource_role_id=str(costs.role), hours="7.330")
    facet = line["nodes"][0]["estimate_line"]
    assert (Decimal(facet["quantity"]), Decimal(facet["hours"])) == (1, Decimal("7.33"))
    assert facet["base_amount"] == "733.00"


@pytest.mark.parametrize(
    ("value", "scale", "rounded"),
    [
        ("7.333", 2, "7.33"),
        ("7.325", 2, "7.33"),
        ("-7.325", 2, "-7.33"),
        ("7.455", 2, "7.46"),
        ("1.00005", 4, "1.0001"),
        ("350.005", 2, "350.01"),
        ("5", 2, "5.00"),
        ("0.004", 2, "0.00"),
    ],
)
def test_a_figure_is_rounded_to_a_scale_the_half_away_from_zero(
    value: str, scale: int, rounded: str
) -> None:
    assert str(rounded_to(Decimal(value), scale)) == rounded
