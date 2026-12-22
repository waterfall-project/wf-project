# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The unit disbursement projected at the opening of a revision of another year (US-4060/L2).

A project In progress, inflating at 3 %, whose reference and first review are priced in ``YEAR``:
its purchases, consumed two years later, are 8 000 for one unit (``Câbles``) and 1.23 for ten
thousand (``Visserie``). The next revision is opened by ``createRevision``, the clock of the service
set to the next year, or to the same one. Every line but labour of each structure of the revision
opened has its unit disbursement projected by the inflation up to the new year of reference, rounded
to the cent, a half going away from zero, then is priced again: it keeps its re-estimated amount but
for that rounding (WF-REV-0060, WF-REV-0080; #3983). A provision line is not projected, nor are the
reference figures of a line, those of its remaining to commit before, and its budgeted amount. The
year of reference is that of the current day of the installation, in its time zone (BPR-03). The
other ways that open a revision are in ``test_projected_disbursement_ways``.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import node_labelled, on, opened_amendment
from estimate_support import YEAR, Costing, Lines, costing, task_in
from nodes_support import Tree, mark, opened
from opening_support import opened_revision, opening_failed
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from remaining_support import Review, in_progress, review_marked
from risks_support import Costed, costed, declared
from sqlalchemy import select, update

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.installation import TIME_ZONE

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

# An instant of the year after the one the first revisions are priced at, and one of the same year.
LATER = datetime(YEAR + 1, 1, 12, 10, tzinfo=UTC)
SAME_YEAR = datetime(YEAR, 6, 1, 10, tzinfo=UTC)
INFLATION = Decimal("0.03")
CABLES, SCREWS = "Câbles", "Visserie"
# The figures a test reads of a line: what it carries, what it is priced at, where it comes from.
FIGURES = (
    "unit_disbursement",
    "reestimated_amount",
    "budgeted_amount",
    "reference_unit_disbursement",
    "previous_unit_disbursement",
    "previous_reestimated_amount",
)
COLUMNS = EstimateLine.__table__.c


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made, inflating at 3 %."""
    made = make_scene(api, owner, database, realm)
    inflate(made)
    return made


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated for ``YEAR``."""
    return costing(stage.database)


@pytest.fixture
def review(api: ContractClient, stage: Scene, costs: Costing) -> Review:
    """Give the project In progress, its purchases in its reference and its first review, marked.

    The review is marked once the project is In progress: the revision opened after it takes its
    figures as its remaining to commit before (EP-09).
    """

    def build(tree: Tree, lines: Lines) -> None:
        task = tree.made("Achats", task=task_in(YEAR + 2))
        lines.made(task, label=CABLES, **disbursed(costs, "1", "8000"))
        lines.made(task, label=SCREWS, **disbursed(costs, "10000", "1.23"))

    made = in_progress(api, stage, build)
    review_marked(stage, made.tree.revision, "Revue 1")
    return made


def inflate(stage: Scene) -> None:
    """Give the project of a stage an inflation of 3 %, before any of its revisions is priced."""
    with stage.owner.begin() as connection:
        connection.execute(
            update(Project)
            .where(Project.id == UUID(stage.project["project_id"]))
            .values(inflation_rate=INFLATION)
        )


def disbursed(costs: Costing, quantity: str, amount: str) -> dict[str, Any]:
    """Give the figures of a line of material: its quantity and its unit disbursement."""
    return {
        "quantity": quantity,
        "cost_category_id": str(costs.material),
        "unit_disbursement": amount,
    }


def base(stage: Scene) -> str:
    """Give the path of the revisions of the project of the stage."""
    return f"{PROJECTS}/{stage.project['project_id']}/revisions"


def open_at(
    api: ContractClient, stage: Scene, monkeypatch: pytest.MonkeyPatch, at: datetime
) -> dict[str, Any]:
    """Open the next revision at an instant of the clock of the service, as the manager does."""
    monkeypatch.setattr("waterfall.worker.opening.utc_now", lambda: at)
    return opened_revision(api, base(stage), stage.manager.headers)


def figures(stage: Scene, revision_id: object) -> dict[tuple[str, str], dict[str, Decimal | None]]:
    """Read the figures of the lines of a revision, by the kind of their structure and label."""
    with stage.database.transaction() as session:
        rows = (
            session.execute(
                select(
                    CostStructure.kind.label("structure_kind"),
                    EstimateLine.label,
                    *(COLUMNS[name] for name in FIGURES),
                )
                .join(
                    Node,
                    (Node.project_id == EstimateLine.project_id)
                    & (Node.id == EstimateLine.node_id),
                )
                .join(CostStructure, CostStructure.id == Node.structure_id)
                .where(Node.revision_id == UUID(str(revision_id)))
            )
            .mappings()
            .all()
        )
    return {
        (row["structure_kind"], row["label"]): {name: row[name] for name in FIGURES} for row in rows
    }


def main_line(stage: Scene, revision_id: object, label: str) -> dict[str, Decimal | None]:
    """Read the figures of a line of the main structure of a revision."""
    return figures(stage, revision_id)[("main", label)]


# --- The opening asked by the user ----------------------------------------------------------------


@pytest.mark.requirement("WF-REV-0060-A")
def test_a_line_of_disbursement_keeps_its_amount_in_the_revision_created_the_next_year(
    api: ContractClient, stage: Scene, review: Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « Avec une inflation de 3 %, une ligne de débours 8 000 consommée en 2028 vaut 8 487,20 dans
    # la révision de 2026 comme dans celle créée en 2027, où son débours est de 8 240. » The
    # budgeted amount of the line, the reference's, and its reference figures do not move.
    before = main_line(stage, review.tree.revision["revision_id"], CABLES)
    assert (before["unit_disbursement"], before["reestimated_amount"]) == (
        Decimal("8000.00"),
        Decimal("8487.20"),
    )
    revision = open_at(api, stage, monkeypatch, LATER)
    assert revision["reference_year"] == YEAR + 1
    after = main_line(stage, revision["revision_id"], CABLES)
    assert (after["unit_disbursement"], after["reestimated_amount"]) == (
        Decimal("8240.00"),
        Decimal("8487.20"),
    )
    assert after["budgeted_amount"] == before["budgeted_amount"] == Decimal("8487.20")
    assert after["reference_unit_disbursement"] == before["reference_unit_disbursement"]


@pytest.mark.story("US-4060")
def test_the_remaining_to_commit_before_keeps_the_figures_of_the_previous_revision(
    api: ContractClient, stage: Scene, review: Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « dans la révision ouverte, les grandeurs du reste à engager précédent de la ligne restent
    # celles de la révision précédente — débours 8 000, montant 8 487,20 —, en regard du débours
    # courant de 8 240 et du même montant. »
    del review
    revision = open_at(api, stage, monkeypatch, LATER)
    line = main_line(stage, revision["revision_id"], CABLES)
    assert (line["previous_unit_disbursement"], line["previous_reestimated_amount"]) == (
        Decimal("8000.00"),
        Decimal("8487.20"),
    )
    assert (line["unit_disbursement"], line["reestimated_amount"]) == (
        Decimal("8240.00"),
        Decimal("8487.20"),
    )


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.requirement("WF-REV-0080-A")
def test_the_disbursement_projected_is_rounded_to_the_cent_and_differs_by_that_rounding_alone(
    api: ContractClient, stage: Scene, review: Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « une ligne de débours, dont le débours unitaire est projeté de même, n'y présente aucun écart
    # de montant réestimé », hors arrondi du débours au centime : the line of 8 000 presents none
    # between the review of the year and the revision of the next; ten thousand at 1.23 pass to
    # 1.27 (1.2669 rounded half away from zero), and present the gap of that rounding, 13 081.00
    # for 13 049.07.
    marked = review.tree.revision["revision_id"]
    assert main_line(stage, marked, SCREWS)["reestimated_amount"] == Decimal("13049.07")
    revision = open_at(api, stage, monkeypatch, LATER)
    screws = main_line(stage, revision["revision_id"], SCREWS)
    assert (screws["unit_disbursement"], screws["reestimated_amount"]) == (
        Decimal("1.27"),
        Decimal("13081.00"),
    )
    asked = f"from_revision_id={marked}&to_revision_id={revision['revision_id']}"
    path = f"{base(stage)}/comparison?{asked}"
    answer = api.get(path, headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    changes = {
        each["estimate_line"]["label"]: each["changes"]
        for each in answer.json()["items"]
        if each["estimate_line"] is not None
    }
    assert "reestimated_amount" not in changes.get(CABLES, [])
    assert "reestimated_amount" in changes[SCREWS]


@pytest.mark.requirement("WF-REV-0060-A")
def test_at_an_equal_year_of_reference_the_disbursement_is_taken_as_it_is(
    api: ContractClient, stage: Scene, review: Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    del review
    revision = open_at(api, stage, monkeypatch, SAME_YEAR)
    assert revision["reference_year"] == YEAR
    cables = main_line(stage, revision["revision_id"], CABLES)
    screws = main_line(stage, revision["revision_id"], SCREWS)
    assert (cables["unit_disbursement"], screws["unit_disbursement"]) == (
        Decimal("8000.00"),
        Decimal("1.23"),
    )


# --- The structures of the revision opened --------------------------------------------------------


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in ``YEAR``, its lines of material consumed that year."""
    return costed(api, stage, costs)


@pytest.mark.requirement("WF-REV-0060-A")
def test_the_bases_and_the_own_estimates_are_projected_and_a_provision_line_is_not(
    api: ContractClient, stage: Scene, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every line but labour of each structure of the revision opened: the main structure (600 and
    # 400), a differential and its base, copies of it, the own estimate of a risk (200); its
    # provision line of 60, in the main structure, is the risk's, and is not projected.
    declared(project)
    amendment = opened_amendment(api, project)
    tree = on(project.tree, amendment)
    Lines(tree).made(
        node_labelled(tree, "Étude"), label="Banc d'essai", **disbursed(project.costs, "1", "50")
    )
    mark(stage, {"revision_id": str(project.revision_id)})
    revision = open_at(api, stage, monkeypatch, LATER)
    found = {
        key: values["unit_disbursement"]
        for key, values in figures(stage, revision["revision_id"]).items()
    }
    assert found == {
        ("main", "Plans"): Decimal("618.00"),
        ("main", "Fabrication"): Decimal("412.00"),
        ("main", "Provision — Retard du fournisseur"): Decimal("60.00"),
        ("amendment", "Plans"): Decimal("618.00"),
        ("amendment", "Fabrication"): Decimal("412.00"),
        ("amendment", "Banc d'essai"): Decimal("51.50"),
        ("base", "Plans"): Decimal("618.00"),
        ("base", "Fabrication"): Decimal("412.00"),
        ("risk", "Ligne"): Decimal("206.00"),
    }


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_an_opening_whose_disbursement_projected_crosses_its_column_is_refused_and_not_opened(
    api: ContractClient, stage: Scene, costs: Costing, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A disbursement of 999 999 999 999.99 for a ten-thousandth of a unit is priced 100 000 000.00;
    # projected at 3 %, it crosses the twelve digits its column keeps, which its amount does not:
    # refused as an amount past its column is, without a field — the opening sends none the
    # projection follows from (#3094) —, and nothing is opened.
    revision = opened(api, stage)
    tree = Tree(api, stage, revision)
    Lines(tree).made(tree.made("Achats"), **disbursed(costs, "0.0001", "999999999999.99"))
    mark(stage, revision)
    monkeypatch.setattr("waterfall.worker.opening.utc_now", lambda: LATER)
    problem = opening_failed(api, base(stage), stage.manager.headers)
    assert (problem["status"], problem["code"], problem.get("params", {})) == (
        422,
        "VALIDATION_FAILED",
        {},
    )
    assert problem.get("fields", []) == []
    listed = api.get(base(stage), headers=stage.manager.headers).json()
    assert [each["status"] for each in listed["items"]] == ["marked"]


# --- The year of reference -----------------------------------------------------------------------


@pytest.mark.requirement("WF-REV-0060-A")
def test_the_year_of_reference_is_that_of_the_current_day_of_the_installation(
    api: ContractClient, stage: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « Une révision créée en 2027 porte l'année de référence 2027. » : the year of the current day
    # of the installation (BPR-03): on an installation in Paris, a revision created on the 31st of
    # December at 23:30 in universal time is created on the 1st of January, and bears the next year.
    TIME_ZONE.read_from(lambda: "Europe/Paris")
    revision = open_at(api, stage, monkeypatch, datetime(YEAR, 12, 31, 23, 30, tzinfo=UTC))
    assert revision["reference_year"] == YEAR + 1
