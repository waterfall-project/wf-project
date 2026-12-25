# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The total of the hours of a grid counts the quantity of each line (US-5350, WF-DEV-0050).

A line presents its hours, those of one unit; each total of hours a grid presents — of the whole
structure or of a summary, in the estimate and in the remaining to commit, of a comparison, its base
and their difference — is the sum, over the lines retained, of the quantity times the hours, as the
workload and the workbook of the estimate count them. Each path that sums them is read: the rows of
a structure, their tallies when the tasks alone are read, the reading kept of a marked revision, the
answer of a write. Every answer is checked against the contract.
"""

from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from estimate_support import Lines, add_role, costing
from nodes_support import Tree, opened
from openpyxl import load_workbook
from projects_support import PROJECTS
from projects_support import scene as make_scene
from remaining_support import in_progress, line_named, review_marked, task_named
from sqlalchemy import update
from test_comparison import compared
from test_witness_lines import line_rows
from test_witness_projects import REVISION_101, REVISION_102
from test_witness_tasks import structure_of
from witness_support import PRJ_001, READ_AT, read
from workload_support import NOV_DEC, WORKED_DAYS, Clock, Site, day_setter, make_site

from waterfall.core.estimate.excel.writer import write_workbook
from waterfall.core.estimate.exporting import estimate_of
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.exchanges.interface import ExportOrder

if TYPE_CHECKING:
    from uuid import UUID

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = [pytest.mark.requirement("WF-DEV-0050-A"), pytest.mark.story("US-5350")]

DAY = date(2026, 10, 15)


@pytest.fixture
def site(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Site:
    """Give a platform, a project its manager made, its revision opened, and a role to load."""
    return make_site(api, owner, database, realm)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Give the means to set the day the service reads as today, and the worker marks on."""
    return day_setter(monkeypatch)


def under(tree: Tree, summary: str, label: str) -> dict[str, Any]:
    """Create a task under a new summary, placed by hand in November and December 2026."""
    start, finish = NOV_DEC
    parent = tree.made(summary)["node_id"]
    manual = {"scheduling_mode": "manual", "start": {"date": start}, "finish": {"date": finish}}
    return tree.made(label, parent_id=parent, task=manual)


def hours_of(tree: Tree, query: str = "") -> str:
    """Read the total of the hours of a structure, or of what a query retains of it."""
    answer = tree.read(query)
    assert answer.status_code == 200, answer.text
    return answer.json()["totals"]["hours"]


def loaded(plan: dict[str, Any]) -> Decimal:
    """Give the hours a workload spreads, all its months together."""
    return sum((Decimal(each["hours"]) for each in plan["monthly_totals"]), Decimal(0))


def presented(tree: Tree, label: str) -> tuple[str, str | None]:
    """Give the quantity and the hours a line presents."""
    line = line_named(tree, label)["estimate_line"]
    return line["quantity"], line["hours"]


def test_a_line_presents_its_unit_hours_and_the_totals_count_its_quantity_as_the_workload(
    site: Site, clock: Clock
) -> None:
    # « Une ligne de quantité 3 et de charge 10 heures présente une charge de 10 heures ; le total
    # des heures de la grille, comme celui d'une récapitulative qui la porte, en compte 30, comme
    # le plan de charge. » Beside it, five hours of one person under another task, and four units
    # of material, which bear no hour and count none.
    clock(DAY)
    wiring = under(site.tree, "Installation", "Câblage")
    written = site.lines.made(
        wiring, label="Pose", quantity="3", resource_role_id=str(site.worker), hours="10"
    )
    assert written["totals"]["hours"] == "30"
    trials = site.task("Essais")
    site.labour(trials, "5")
    site.material(trials, "350.00", quantity="4")
    assert presented(site.tree, "Pose") == ("3", "10")
    summary = task_named(site.tree, "Installation")["node_id"]

    def grids(tree: Tree, above: str) -> list[str]:
        """Read the totals of the grid, then of the summary, the lines read then the tasks alone."""
        window = f"subtree_of={above}"
        queries = ("", "?kinds=task", f"?{window}", f"?{window}&kinds=task")
        return [hours_of(tree, query) for query in queries]

    assert grids(site.tree, summary) == ["35", "35", "30", "30"]
    # A filter that retains the line alone counts it alone.
    assert hours_of(site.tree, "?quantity_min=3&quantity_max=3") == "30"
    current = site.referenced()
    # Marked, the structure is read from its rows then from what the first reading kept.
    assert [hours_of(site.tree), hours_of(site.tree)] == ["35", "35"]
    kept = task_named(current, "Installation")["node_id"]
    assert grids(current, kept) == ["35", "35", "30", "30"]
    for basis in ("reference_budget", "current_remaining"):
        assert loaded(site.plan(basis)) == 35
    changed = Lines(current).changed(line_named(current, "Pose"), quantity="2.5")
    assert changed["totals"]["hours"] == hours_of(current) == "30"
    assert loaded(site.plan("current_remaining")) == 30


def test_the_total_of_the_grid_keeps_the_exact_product_that_the_workload_rounds_by_line(
    site: Site, clock: Clock
) -> None:
    # Two lines of two units and a half of ten hours and a quarter: the grid sums the exact
    # products, the plan of workload rounds that of each line to the hundredth, a half to the
    # nearest even, before it sums them.
    clock(DAY)
    wiring = under(site.tree, "Installation", "Câblage")
    written = site.lines.made(
        wiring, label="Pose", quantity="2.5", resource_role_id=str(site.worker), hours="10.25"
    )
    assert written["totals"]["hours"] == "25.625"
    written = site.lines.made(
        wiring, label="Repose", quantity="2.5", resource_role_id=str(site.worker), hours="10.25"
    )
    assert written["totals"]["hours"] == hours_of(site.tree) == "51.25"
    site.referenced()
    assert loaded(site.plan("reference_budget")) == Decimal("51.24")


def test_the_total_of_the_remaining_counts_the_quantity_and_the_previous_figures_stay_unit(
    api: ContractClient, owner: Engine, database: Database, realm: TestRealm, clock: Clock
) -> None:
    # « La règle vaut [...] pour celle du reste à engager » : two persons for twelve hours, reviewed
    # to three for ten. The line presents the hours of one unit, those of the review before too, and
    # the total counts 30, as the workload; the contract gives no total of the previous figures,
    # which add nothing to it.
    clock(DAY)
    stage = make_scene(api, owner, database, realm)
    costs, worker = costing(database), add_role(database, "WRK", WORKED_DAYS)
    role = str(worker)

    def build(tree: Tree, lines: Lines) -> None:
        task = under(tree, "Installation", "Câblage")
        lines.made(task, label="Pose", quantity="2", resource_role_id=role, hours="12")

    review = in_progress(api, stage, build)
    assert hours_of(review.tree) == "24"
    # Marked In progress, the review gives the next revision the figures its lines had before.
    review_marked(stage, review.tree.revision, "v2.0")
    tree = Tree(api, stage, opened(api, stage))
    site = Site(api, stage, tree, Lines(tree), costs, worker)
    line = line_named(tree, "Pose")
    answer = api.put(
        f"{tree.path}/nodes/{line['node_id']}/remaining",
        headers=stage.manager.headers,
        json={
            "lock_version": line["lock_version"],
            "reestimated_amount_basis": {"quantity": "3", "hours": "10"},
        },
    )
    assert answer.status_code == 200, answer.text
    assert answer.json()["totals"]["hours"] == "30"
    presented_now = line_named(tree, "Pose")["estimate_line"]
    figures = ("quantity", "hours", "previous_quantity", "previous_hours")
    assert [presented_now[each] for each in figures] == ["3", "10", "2", "12"]
    summary = task_named(tree, "Installation")["node_id"]
    for query in ("", "?kinds=task", f"?subtree_of={summary}", f"?subtree_of={summary}&kinds=task"):
        assert hours_of(tree, query) == "30"
    assert loaded(site.plan("current_remaining")) == 30


@pytest.mark.parametrize("filtered", [False, True], ids=["kept", "from the rows"])
def test_a_comparison_counts_the_quantity_in_both_totals_and_in_their_difference(
    site: Site, clock: Clock, *, filtered: bool
) -> None:
    # The decision of the author of 2026-12-21: a comparison counts the same product, in the total
    # of the revision read, in that of its base and in their difference. Three persons for ten
    # hours in the base, five in the revision read; a line of material counts none. Without a
    # filter, the base is read from the reading kept of it; a window, from the rows.
    clock(DAY)
    wiring = under(site.tree, "Installation", "Câblage")
    role = str(site.worker)
    site.lines.made(wiring, label="Pose", quantity="3", resource_role_id=role, hours="10")
    site.material(wiring, "350.00", quantity="4")
    current = site.referenced()
    Lines(current).changed(line_named(current, "Pose"), quantity="5")
    summary = task_named(current, "Installation")["node_id"]
    query = f"&subtree_of={summary}" if filtered else ""
    found = compared(site.api, site.stage, (site.tree.revision, current.revision), query)
    named = ("totals", "base_totals", "totals_delta")
    assert [found[each]["hours"] for each in named] == ["50", "30", "20"]
    [line] = [
        each["estimate_line"]
        for each in found["items"]
        if each["kind"] == "estimate_line" and each["estimate_line"]["label"] == "Pose"
    ]
    assert (line["quantity"], line["hours"]) == ("5", "10")


# --- The witness ----------------------------------------------------------------------------------


def workbook_hours(witness: Database, revision: UUID) -> Decimal:
    """Sum the column « Heures totales » of the workbook of the estimate of a revision."""
    with witness.transaction() as session:
        structure = structure_of(session, revision)
        order = ExportOrder(PRJ_001, revision, structure, uuid4(), None, None)
        estimate, _ = estimate_of(session, order, now=READ_AT)
    book = load_workbook(BytesIO(write_workbook(estimate)), read_only=True, data_only=True)
    total = Decimal(0)
    for sheet in book.worksheets:
        rows = sheet.iter_rows(values_only=True)
        headers = list(next(rows, ()))
        if "ID ligne" not in headers or "Heures totales" not in headers:
            continue
        lineage, hours = headers.index("ID ligne"), headers.index("Heures totales")
        # The rows of the lines alone, which carry a lineage: neither the blank ones nor the total.
        total += sum(Decimal(str(row[hours])) for row in rows if row[lineage])
    return total


@pytest.mark.heavy
def test_at_the_witness_the_total_of_the_estimate_is_that_of_the_workload_and_of_the_workbook(
    api: ContractClient, witness: Database, realm: TestRealm, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « au témoin, le total des heures du pied de la grille de devis égale celui du plan de charge
    # de la même structure, et la somme de la colonne « Heures totales » du fichier Excel du
    # devis » : the reference, the 101, whose workload counts every line. The labour lines of the
    # witness are all of one unit, which the unit hours would satisfy too: in the 102, the revision
    # in progress, one of a task not started is then brought to three units, around the service. The
    # workload of the remaining leaves the lines of the completed tasks out.
    monkeypatch.setattr("waterfall.api.workload.utc_now", lambda: READ_AT)

    def footer(revision: UUID, query: str = "") -> Decimal:
        """Read the total of the hours of the main structure of a revision."""
        with witness.transaction() as session:
            structure = structure_of(session, revision)
        path = f"{PROJECTS}/{PRJ_001}/revisions/{revision}/structures/{structure}/nodes"
        return Decimal(read(api, witness, realm, f"{path}{query}")["totals"]["hours"])

    def workload(basis: str) -> Decimal:
        """Read the hours of the workload of the witness on a basis."""
        return loaded(read(api, witness, realm, f"{PROJECTS}/{PRJ_001}/workload?basis={basis}"))

    marked = footer(REVISION_101)
    assert marked > 0
    assert marked == workload("reference_budget") == workbook_hours(witness, REVISION_101)

    before, planned = footer(REVISION_102), workload("current_remaining")
    assert before - footer(REVISION_102, "?progress=completed") == planned
    with witness.transaction() as session:
        structure = structure_of(session, REVISION_102)
    path = f"{PROJECTS}/{PRJ_001}/revisions/{REVISION_102}/structures/{structure}/nodes"
    ahead = read(api, witness, realm, f"{path}?progress=not_started")["items"]
    unstarted = {each["node_id"] for each in ahead if each["kind"] == "estimate_line"}
    with witness.transaction() as session:
        held = [
            line
            for _, line in line_rows(session, REVISION_102).values()
            if line.hours and str(line.node_id) in unstarted
        ]
        chosen, unit = held[0].node_id, held[0].hours
        assert held[0].quantity == 1
        session.execute(
            update(EstimateLine)
            .where(EstimateLine.project_id == PRJ_001, EstimateLine.node_id == chosen)
            .values(quantity=3)
        )
    assert unit is not None
    after = footer(REVISION_102)
    assert after == before + 2 * unit == footer(REVISION_102, "?kinds=task")
    assert workload("current_remaining") == planned + 2 * unit
    assert workbook_hours(witness, REVISION_102) == after
