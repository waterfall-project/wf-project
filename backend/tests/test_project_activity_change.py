# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The change of the activity of a project, its rates kept and proposed, and the marking (US-4180).

The set apart of ``test_project_activity.py``, written through the interfaces of the core: two
activities, ``NUC`` (A) and ``FER`` (B), a default rate of 100 for the engineering (``ING``) and an
own rate of 120 for A. ``updateProject`` changes or withdraws the activity without pricing anything
again: the current revision keeps the rate it is priced at for each category of labour its lines
employ (``previous_activity``), and ``getRateUpdateProposal`` presents it against the rate of the
activity of the project, naming the activity left and the new one (``activity_change``), which the
revision keeps beside the rates (#6028). A marked revision keeps the activity of its marking.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import YEAR, Lines, add_role, costing
from fastapi.testclient import TestClient
from nodes_support import Tree, faults, mark, opened, refusal
from project_activity_support import (
    SetApart,
    activity,
    deactivate,
    in_progress_of,
    own_rate,
    project_of,
    supervision,
)
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from remaining_support import line_named
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from statements_support import heard, tables_of
from support import ContractClient, nowhere, wait_for_a_lock

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.predefined import PROJECT_MANAGER
from waterfall.core.cost_settings.interface import (
    ActivityDraft,
    CostCategoryDraft,
    RateKey,
    create_cost_category,
    set_hourly_rate,
    update_activity,
)
from waterfall.core.cost_settings.records import NATURES_LOCK
from waterfall.core.cost_settings.tables import Activity, CostCategory, HourlyRate
from waterfall.core.costs.interface import PROJECT
from waterfall.core.estimate.interface import ActivityChange, rate_update_proposal
from waterfall.core.estimate.tables import RevisionRate
from waterfall.core.indicators.caching import day_key
from waterfall.core.indicators.interface import IndicatorsReading, day_reading
from waterfall.core.projects.interface import (
    ProjectChange,
    Viewer,
    project_facts,
    subproject_ids,
    update_project,
)
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.interface import KeptActivity, kept_activity, open_revision_by_task
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ForbiddenError, NotFoundError
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import PROJECT as TASK_PROJECT
from waterfall.platform.tasks import submit

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

# The year after the one of the scene, and an instant of it: the clock of a revision opened then.
NEXT = YEAR + 1
LATER = datetime(NEXT, 1, 12, 10, tzinfo=UTC)
NUC = {"code": "NUC", "label": "Nucléaire"}
FER = {"code": "FER", "label": "Ferroviaire"}


@pytest.fixture
def apart(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> SetApart:
    """Give the set apart: a default rate of 100, the activities A and B, A's own rate of 120."""
    stage = make_scene(api, owner, database, realm)
    costs = costing(database, "100.00")
    a = activity(database, "NUC", "Nucléaire")
    b = activity(database, "FER", "Ferroviaire")
    own_rate(database, costs.labour, a, "120.00")
    return SetApart(stage, costs, a, b)


@pytest.fixture
def restart(
    contract: OpenAPI, database: Database, keycloak: Keycloak, realm_settings: ServiceSettings
) -> Callable[[], ContractClient]:
    """Give what starts a new application of the service on the database of test, when asked."""

    def started() -> ContractClient:
        administration = KeycloakAdmin(keycloak, realm_settings)
        app = create_app(Services(database, keycloak, administration, *nowhere()))
        return ContractClient(TestClient(app, raise_server_exceptions=False), contract)

    return started


def project_path(stage: Scene) -> str:
    """Give the address of the project of the scene."""
    return f"{PROJECTS}/{stage.project['project_id']}"


def change(api: ContractClient, stage: Scene, activity_id: UUID | None, **body: Any) -> Any:
    """Send the activity, or none, to the project at the counter read, as its manager; answer."""
    path = project_path(stage)
    read = api.get(path, headers=stage.manager.headers).json()
    sent = {
        "activity_id": None if activity_id is None else str(activity_id),
        "lock_version": read["lock_version"],
        **body,
    }
    return api.patch(path, headers=stage.manager.headers, json=sent)


def changed(api: ContractClient, stage: Scene, activity_id: UUID | None) -> dict[str, Any]:
    """Change the activity of the project, which must be changed; give the project answered."""
    answer = change(api, stage, activity_id)
    assert answer.status_code == 200, answer.text
    return answer.json()


def priced(api: ContractClient, apart: SetApart, activity_id: UUID | None) -> Tree:
    """Create a project of an activity, or of none, open it, write ``ING`` 1 x 10 h; its tree."""
    stage = project_of(api, apart, activity_id)
    tree = Tree(api, stage, opened(api, stage))
    task = tree.made("Câblage")
    role = str(apart.costs.role)
    Lines(tree).made(task, label="ING", quantity="1", hours="10", resource_role_id=role)
    return tree


def written(tree: Tree, role: UUID, label: str) -> dict[str, Any]:
    """Write under a task of its own a line of 5 h of a role, labelled; give the line answered."""
    task = tree.made(f"Tâche {label}")
    role_id = str(role)
    made = Lines(tree).made(task, label=label, quantity="1", hours="5", resource_role_id=role_id)
    return made["nodes"][0]["estimate_line"]


def worth(tree: Tree, label: str) -> str:
    """Read the base amount of the line of a label, as the reading gives it."""
    return line_named(tree, label)["estimate_line"]["base_amount"]


def revision_path(tree: Tree) -> str:
    """Give the address of the revision of a tree."""
    return f"{project_path(tree.stage)}/revisions/{tree.revision['revision_id']}"


def proposal(api: ContractClient, tree: Tree) -> dict[str, Any]:
    """Read the proposal of the rates of the revision of a tree, as its manager does."""
    answer = api.get(f"{revision_path(tree)}/rate-update", headers=tree.stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def offered(api: ContractClient, tree: Tree) -> list[tuple[str, str, str, str]]:
    """Give the categories the proposal presents: label, previous and proposed rates, source."""
    return [
        (each["label"], each["previous_amount"], each["proposed_amount"], each["source"])
        for each in proposal(api, tree)["categories"]
    ]


def accept(api: ContractClient, tree: Tree, *categories: UUID) -> None:
    """Accept the update of the rates of the revision of a tree for the categories named."""
    headers = tree.stage.manager.headers
    counter = api.get(revision_path(tree), headers=headers).json()["lock_version"]
    sent = {"cost_category_ids": [str(each) for each in categories], "lock_version": counter}
    answer = api.post(f"{revision_path(tree)}/rate-update", headers=headers, json=sent)
    assert answer.status_code == 200, answer.text


def kept_by(stage: Scene, revision: dict[str, Any]) -> list[tuple[Decimal, str]]:
    """Read the rates a revision keeps: their amount and their origin, by amount."""
    with stage.database.transaction() as session:
        rows = session.execute(
            select(RevisionRate.amount, RevisionRate.origin).where(
                RevisionRate.revision_id == UUID(revision["revision_id"])
            )
        ).all()
    return sorted((row[0], row[1]) for row in rows)


def left_by(tree: Tree) -> str | None:
    """Read the code of the activity the revision of a tree keeps beside its rates, if any."""
    with tree.stage.database.transaction() as session:
        project_id = UUID(tree.stage.project["project_id"])
        kept = kept_activity(session, project_id, UUID(tree.revision["revision_id"]))
    return None if kept is None else kept.code


def corrected(database: Database, category: UUID, activity_id: UUID, amount: str) -> None:
    """Correct the own rate of an activity for a category and the year of the scene."""
    with database.transaction() as session:
        counter = session.scalars(
            select(HourlyRate.lock_version).where(
                HourlyRate.cost_category_id == category,
                HourlyRate.year == YEAR,
                HourlyRate.activity_id == activity_id,
            )
        ).one()
        key = RateKey(category, YEAR, activity_id)
        set_hourly_rate(session, key, Decimal(amount), counter, Act(None, utc_now()))


def category_of(database: Database, role: UUID) -> UUID:
    """Give the category of labour of a role."""
    with database.transaction() as session:
        return session.scalars(
            select(ResourceRole.cost_category_id).where(ResourceRole.id == role)
        ).one()


def unrated(database: Database, apart: SetApart, code: str, label: str) -> UUID:
    """Add a category of labour without a default rate, rated 90 for A; give the role of it."""
    act = Act(None, utc_now())
    with database.transaction() as session:
        nature = session.scalars(
            select(CostCategory.cost_type_id).where(CostCategory.id == apart.costs.labour)
        ).one()
        draft = CostCategoryDraft(code, label, "641002", nature)
        category = create_cost_category(session, draft, act).cost_category_id
    own_rate(database, category, apart.a, "90.00")
    return add_role(database, code, (8, 8, 8, 8, 8, 0, 0), category)


# --- The change: nothing is priced again --------------------------------------------------------


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.parametrize("to_b", [True, False], ids=["changed", "withdrawn"])
def test_the_change_or_the_withdrawal_of_the_activity_leaves_the_amounts_of_the_current_revision(
    api: ContractClient, apart: SetApart, *, to_b: bool
) -> None:
    # « Le changement de l'activité d'un projet laisse inchangés les montants de sa révision en
    # cours tant qu'aucune mise à jour n'est acceptée » : the first revision of a project of A
    # follows the reference, keeping no rate; the change and the withdrawal keep the 120 of A it
    # is priced at. A line written after, of a category the revision did not employ, is priced at
    # the new activity: 5 h of the supervision, 500, where A would give 600.
    role = supervision(apart.stage.database, apart)
    tree = priced(api, apart, apart.a)
    assert kept_by(tree.stage, tree.revision) == []
    taken = apart.b if to_b else None
    project = changed(api, tree.stage, taken)
    assert project.get("activity") == (
        {"activity_id": str(apart.b), **FER, "is_active": True} if to_b else None
    )
    assert worth(tree, "ING") == "1200.00"
    assert kept_by(tree.stage, tree.revision) == [(Decimal("120.00"), "previous_activity")]
    assert written(tree, role, "SUP")["base_amount"] == "500.00"
    # The current revision follows the activity of the project (``Revision.activity``).
    read = api.get(revision_path(tree), headers=tree.stage.manager.headers).json()
    assert read.get("activity") == (FER if to_b else None)


@pytest.mark.requirement("WF-PRJ-0100-A")
def test_an_account_that_cannot_change_the_settings_of_the_project_cannot_change_its_activity(
    api: ContractClient, apart: SetApart
) -> None:
    # « Un utilisateur qui ne peut pas modifier les paramètres du projet ne peut pas en changer
    # l'activité » : a reader of the settings, without ``project_settings.write``, is refused and
    # the project keeps A.
    tree = priced(api, apart, apart.a)
    path = project_path(tree.stage)
    sent = {"activity_id": str(apart.b), "lock_version": tree.stage.project["lock_version"]}
    answer = api.patch(path, headers=tree.stage.reader.headers, json=sent)
    assert refusal(answer) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "project_settings.write"},
    )
    read = api.get(path, headers=tree.stage.manager.headers).json()
    assert read["activity"]["code"] == "NUC"
    assert kept_by(tree.stage, tree.revision) == []


@pytest.mark.story("US-4180")
def test_an_unknown_or_a_deactivated_activity_is_refused_and_the_one_carried_is_sent_back(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « une activité inconnue ou désactivée est refusée au champ ; la valeur déjà portée, même
    # désactivée depuis, se renvoie sans refus » (conception, « Modules du noyau »).
    tree = priced(api, apart, apart.a)
    unknown = change(api, tree.stage, UUID("7d1e5b0a-3c94-4f2e-9a68-5b20c4e1f9d3"))
    assert faults(unknown) == [("/activity_id", "UNKNOWN_ACTIVITY", {})]
    deactivate(database, apart.b)
    inactive = change(api, tree.stage, apart.b)
    assert faults(inactive) == [("/activity_id", "INACTIVE_REFERENCE_OBJECT", {})]
    deactivate(database, apart.a)
    before = api.get(project_path(tree.stage), headers=tree.stage.manager.headers).json()
    same = changed(api, tree.stage, apart.a)
    assert (same["activity"]["is_active"], same["lock_version"]) == (False, before["lock_version"])
    assert kept_by(tree.stage, tree.revision) == []


# --- The proposal ---------------------------------------------------------------------------------


@pytest.mark.requirement("WF-REV-0060-A")
def test_on_a_project_passed_from_a_to_b_an_accepted_category_takes_the_rate_of_b_a_refused_keeps(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « Sur un projet passé de l'activité A à l'activité B, la révision en cours garde ses taux
    # tant que la mise à jour n'est pas acceptée ; l'accepter pour une catégorie la rechiffre au
    # taux de l'activité B pour l'année de référence, et la refuser lui laisse son taux » : the
    # engineering against the default 100, B bearing no own rate of it; the supervision against
    # 90, the own rate of B.
    role = supervision(database, apart)
    supervising = category_of(database, role)
    own_rate(database, supervising, apart.b, "90.00")
    tree = priced(api, apart, apart.a)
    written(tree, role, "SUP")
    changed(api, tree.stage, apart.b)
    read = proposal(api, tree)
    assert (read["target_year"], read["activity_change"]) == (
        YEAR,
        {"previous": NUC, "current": FER},
    )
    assert offered(api, tree) == [
        ("Ingénierie", "120.00", "100.00", "reference_rate"),
        ("Supervision", "120.00", "90.00", "reference_rate"),
    ]
    accept(api, tree, apart.costs.labour)
    assert (worth(tree, "ING"), worth(tree, "SUP")) == ("1000.00", "600.00")
    # The supervision refused keeps its rate, and stays proposed, the change with it.
    assert offered(api, tree) == [("Supervision", "120.00", "90.00", "reference_rate")]
    assert proposal(api, tree)["activity_change"] == {"previous": NUC, "current": FER}
    assert left_by(tree) == "NUC"
    accept(api, tree, supervising)
    assert worth(tree, "SUP") == "450.00"
    # No rate kept from A any more: nothing is proposed, and the revision keeps A no longer.
    assert proposal(api, tree) == {"target_year": YEAR, "categories": []}
    assert left_by(tree) is None


@pytest.mark.requirement("WF-REV-0060-A")
def test_the_withdrawal_presents_the_default_rates_and_a_category_with_neither_keeps_its_rate(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « le retrait de l'activité présente de même les taux par défaut » ; « une catégorie sans
    # l'un ni l'autre garde son taux » : the tests, rated 90 for A alone, keep their 900, unlisted.
    role = unrated(database, apart, "ESS", "Essais")
    tree = priced(api, apart, apart.a)
    task = tree.made("Essais de recette")
    Lines(tree).made(task, label="ESS", quantity="1", hours="10", resource_role_id=str(role))
    changed(api, tree.stage, None)
    read = proposal(api, tree)
    assert read["activity_change"] == {"previous": NUC}
    assert offered(api, tree) == [("Ingénierie", "120.00", "100.00", "reference_rate")]
    assert (worth(tree, "ING"), worth(tree, "ESS")) == ("1200.00", "900.00")


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_the_proposal_after_a_change_of_activity_is_read_the_same_after_a_restart(
    api: ContractClient, apart: SetApart, database: Database, restart: Callable[[], ContractClient]
) -> None:
    # The activity left is kept by the revision, not in a memory (#6028): a new application on
    # connections opened anew, and a session of the core, read it after the change.
    tree = priced(api, apart, apart.a)
    changed(api, tree.stage, apart.b)
    database.engine.dispose()
    restarted = restart()
    read = proposal(restarted, tree)
    assert read["activity_change"] == {"previous": NUC, "current": FER}
    assert offered(restarted, tree) == [("Ingénierie", "120.00", "100.00", "reference_rate")]
    with Session(database.engine) as session:
        project_id = UUID(tree.stage.project["project_id"])
        core = rate_update_proposal(session, project_id, UUID(tree.revision["revision_id"]))
    assert core.activity_change == ActivityChange(
        KeptActivity(apart.a, "NUC", "Nucléaire"), KeptActivity(apart.b, "FER", "Ferroviaire")
    )


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_to_b_then_c_without_acceptance_names_a_the_activity_of_the_rates_kept(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « A → B → C sans acceptation : previous est A, l'activité des taux gardés » (#6028).
    c = activity(database, "AER", "Aéronautique")
    tree = priced(api, apart, apart.a)
    changed(api, tree.stage, apart.b)
    changed(api, tree.stage, c)
    read = proposal(api, tree)
    assert read["activity_change"] == {
        "previous": NUC,
        "current": {"code": "AER", "label": "Aéronautique"},
    }
    assert offered(api, tree) == [("Ingénierie", "120.00", "100.00", "reference_rate")]


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_to_b_and_back_to_a_proposes_the_rates_kept_against_a_and_names_no_change(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « A → B → A : les taux figés restent proposés contre ceux de A, mais activity_change est
    # omis » (#6028): A's rate corrected to 130 while the project is of B, which does not price
    # the revision, kept at 120, proposed against it back under A.
    tree = priced(api, apart, apart.a)
    changed(api, tree.stage, apart.b)
    corrected(database, apart.costs.labour, apart.a, "130.00")
    changed(api, tree.stage, apart.a)
    read = proposal(api, tree)
    assert "activity_change" not in read
    assert offered(api, tree) == [("Ingénierie", "120.00", "130.00", "reference_rate")]
    assert worth(tree, "ING") == "1200.00"


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_to_b_back_to_a_then_c_names_a_the_activity_of_the_rates_kept(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « A → B → A → C » : the rates kept stay those of A through the return, so ``previous`` is A.
    c = activity(database, "AER", "Aéronautique")
    tree = priced(api, apart, apart.a)
    changed(api, tree.stage, apart.b)
    changed(api, tree.stage, apart.a)
    changed(api, tree.stage, c)
    read = proposal(api, tree)
    assert read["activity_change"] == {
        "previous": NUC,
        "current": {"code": "AER", "label": "Aéronautique"},
    }
    assert kept_by(tree.stage, tree.revision) == [(Decimal("120.00"), "previous_activity")]


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_to_b_and_back_to_a_keeps_a_in_the_columns_of_the_revision_choice_put_to_the_author_6028(
    api: ContractClient, apart: SetApart
) -> None:
    # The choice made, put to the author (#6028): the design reads the columns null again when the
    # activity returns to the one of the rates kept; the code keeps them non null until no rate
    # kept from the activity left remains. This test fixes what the code does, so that a change
    # of the choice is a small one: the revision still reads A, though the project is of A.
    tree = priced(api, apart, apart.a)
    changed(api, tree.stage, apart.b)
    changed(api, tree.stage, apart.a)
    assert left_by(tree) == "NUC"
    assert kept_by(tree.stage, tree.revision) == [(Decimal("120.00"), "previous_activity")]


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_rate_accepted_at_b_is_kept_as_the_rate_of_a_when_the_project_passes_on_to_c(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # A → B, the update accepted at the rate of B (100), then B → C: the rate of B becomes the one
    # kept ``previous_activity``, while the columns of the revision read A, the activity of the
    # first change (the rule follows « previous = A », put to the author with #6028): the amount
    # kept under the name of A is the rate of B.
    c = activity(database, "AER", "Aéronautique")
    tree = priced(api, apart, apart.a)
    # A second category, rated for A alone, stays kept from A, so the columns still read A.
    written(tree, unrated(database, apart, "ELE", "Électricité"), "ELE")
    changed(api, tree.stage, apart.b)
    accept(api, tree, apart.costs.labour)
    assert kept_by(tree.stage, tree.revision) == [
        (Decimal("90.00"), "previous_activity"),
        (Decimal("100.00"), "reference"),
    ]
    changed(api, tree.stage, c)
    assert kept_by(tree.stage, tree.revision) == [
        (Decimal("90.00"), "previous_activity"),
        (Decimal("100.00"), "previous_activity"),
    ]
    assert left_by(tree) == "NUC"


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_project_without_activity_that_takes_one_names_no_activity_left(
    api: ContractClient, apart: SetApart
) -> None:
    # « un projet sans activité qui en prend une : colonnes nulles, previous absent » (#6028): the
    # default rates kept, against the 120 of A.
    tree = priced(api, apart, None)
    changed(api, tree.stage, apart.a)
    read = proposal(api, tree)
    assert read["activity_change"] == {"current": NUC}
    assert offered(api, tree) == [("Ingénierie", "100.00", "120.00", "reference_rate")]
    assert (left_by(tree), worth(tree, "ING")) == (None, "1000.00")


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_change_of_activity_while_an_update_of_the_year_is_proposed_gives_one_presentation(
    api: ContractClient, apart: SetApart, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « lorsque l'activité change alors qu'une mise à jour d'année est déjà proposée, la
    # présentation est unique : pour chaque catégorie, le taux que la révision tient en regard du
    # taux de la nouvelle activité pour la nouvelle année de référence » : the engineering rated
    # 110 by default and 130 for A the next year; the revision of that year, opened from a mark
    # of the year of the scene, keeps the 120 of A projected, proposed against 130, then against
    # 110 once the project passes to B, in one list.
    database = apart.stage.database
    own_rate(database, apart.costs.labour, apart.a, "130.00", NEXT)
    with database.transaction() as session:
        key = RateKey(apart.costs.labour, NEXT)
        set_hourly_rate(session, key, Decimal("110.00"), None, Act(None, utc_now()))
    marked = priced(api, apart, apart.a)
    mark(marked.stage, marked.revision)
    monkeypatch.setattr("waterfall.api.revisions.utc_now", lambda: LATER)
    path = f"{project_path(marked.stage)}/revisions"
    opening = api.post(path, headers=marked.stage.manager.headers, json={})
    assert opening.status_code == 201, opening.text
    tree = Tree(api, marked.stage, opening.json())
    [(label, projected, proposed, source)] = offered(api, tree)
    assert (label, proposed, source) == ("Ingénierie", "130.00", "reference_rate")
    changed(api, tree.stage, apart.b)
    read = proposal(api, tree)
    assert read["target_year"] == NEXT
    assert offered(api, tree) == [("Ingénierie", projected, "110.00", "reference_rate")]
    # The rate is kept projected, not from an activity left: no change of activity is named
    # (#6028, the activity kept beside the rates frozen from an activity left alone).
    assert "activity_change" not in read


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
@pytest.mark.parametrize("accepted", [False, True], ids=["proposed", "accepted"])
def test_without_a_current_revision_the_next_one_presents_the_change_at_its_creation(
    api: ContractClient, apart: SetApart, *, accepted: bool
) -> None:
    # « sur un projet sans révision en cours, le changement d'activité ne présente rien : la
    # révision suivante le présente à sa création lorsque l'utilisateur la demande lui-même » :
    # its source keeps A, the project is of B; at an equal year, its rates are kept from A and
    # proposed against B's, or the update accepted at the opening.
    marked = priced(api, apart, apart.a)
    mark(marked.stage, marked.revision)
    changed(api, marked.stage, apart.b)
    path = f"{project_path(marked.stage)}/revisions"
    sent = {"apply_rate_update": accepted}
    opening = api.post(path, headers=marked.stage.manager.headers, json=sent)
    assert opening.status_code == 201, opening.text
    tree = Tree(api, marked.stage, opening.json())
    if accepted:
        assert kept_by(tree.stage, tree.revision) == [(Decimal("100.00"), "reference")]
        assert proposal(api, tree) == {"target_year": YEAR, "categories": []}
        assert (worth(tree, "ING"), left_by(tree)) == ("1000.00", None)
        return
    assert kept_by(tree.stage, tree.revision) == [(Decimal("120.00"), "previous_activity")]
    assert proposal(api, tree)["activity_change"] == {"previous": NUC, "current": FER}
    assert offered(api, tree) == [("Ingénierie", "120.00", "100.00", "reference_rate")]
    assert worth(tree, "ING") == "1200.00"


@pytest.mark.requirement("WF-REV-0060-A")
@pytest.mark.story("US-4180")
def test_a_revision_a_task_opens_after_the_change_keeps_the_rates_and_the_proposal_stays(
    api: ContractClient, apart: SetApart
) -> None:
    # « créée par un import, une saisie de risque, une survenance ou la fusion d'un différentiel,
    # elle porte les taux conservés et la présentation y reste proposée jusqu'à son marquage » :
    # the opening of an import (``open_revision_by_task``), which accepts no update.
    marked = priced(api, apart, apart.a)
    mark(marked.stage, marked.revision)
    changed(api, marked.stage, apart.b)
    project_id = UUID(marked.stage.project["project_id"])
    with marked.stage.database.transaction() as session:
        opened_id = open_revision_by_task(session, project_id, Act(None, utc_now()), None)
    tree = Tree(api, marked.stage, {"revision_id": str(opened_id)})
    assert kept_by(tree.stage, tree.revision) == [(Decimal("120.00"), "previous_activity")]
    assert proposal(api, tree)["activity_change"] == {"previous": NUC, "current": FER}
    assert worth(tree, "ING") == "1200.00"


# --- The marking ----------------------------------------------------------------------------------


@pytest.mark.requirement("WF-REV-0030-A")
def test_after_the_change_of_activity_a_marked_revision_still_shows_its_activity_and_its_amounts(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # « Après le changement de l'activité d'un projet, une révision marquée affiche toujours
    # l'activité et les montants d'origine » : its code and its label of the marking, though A is
    # renamed since; the current revision opened after follows B.
    marked = priced(api, apart, apart.a)
    mark(marked.stage, marked.revision, "Offre")
    with database.transaction() as session:
        counter = session.scalars(select(Activity.lock_version).where(Activity.id == apart.a)).one()
        act = Act(None, utc_now())
        update_activity(session, apart.a, ActivityDraft("NUC", "Nucléaire civil"), counter, act)
    changed(api, marked.stage, apart.b)
    opened(api, marked.stage)
    headers = marked.stage.manager.headers
    listed = api.get(f"{project_path(marked.stage)}/revisions", headers=headers).json()["items"]
    assert [(each["status"], each.get("activity")) for each in listed] == [
        ("draft", FER),
        ("marked", NUC),
    ]
    read = api.get(revision_path(marked), headers=headers).json()
    assert read["activity"] == NUC
    # Its line, read through the service, keeps the 120 of A.
    nodes = api.get(f"{marked.path}/nodes", headers=headers).json()["items"]
    [line] = [each["estimate_line"] for each in nodes if each["kind"] == "estimate_line"]
    assert line["base_amount"] == "1200.00"


@pytest.mark.requirement("WF-REV-0030-A")
def test_a_revision_marked_without_activity_shows_none_beside_one_that_keeps_one(
    api: ContractClient, apart: SetApart
) -> None:
    # « une révision marquée sans activité n'en affiche aucune » : marked before the project took
    # A, then the next one marked under A.
    first = priced(api, apart, None)
    mark(first.stage, first.revision, "v1")
    changed(api, first.stage, apart.a)
    second = opened(api, first.stage)
    mark(first.stage, second, "v2")
    headers = first.stage.manager.headers
    listed = api.get(f"{project_path(first.stage)}/revisions", headers=headers).json()["items"]
    assert [(each["version_name"], each.get("activity")) for each in listed] == [
        ("v2", NUC),
        ("v1", None),
    ]


# --- The task, the locks and the cache ------------------------------------------------------------


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.requirement("WF-ARC-0100-A")
@pytest.mark.story("US-4180")
def test_a_change_of_activity_waits_for_the_end_of_a_background_task_and_the_same_one_does_not(
    api: ContractClient, apart: SetApart, queue: TaskQueue
) -> None:
    # « le refus d'EP-35 pendant une tâche de fond » (409 ``no_background_task_running``): a
    # marking queued on the project; the activity it carries, sent unchanged, passes.
    tree = priced(api, apart, apart.a)
    queue.prepare()
    project_id = tree.stage.project["project_id"]
    payload = {
        TASK_PROJECT: project_id,
        "revision_id": tree.revision["revision_id"],
        "version_name": "v1.0",
    }
    with logging_context(correlation_id="marking"), tree.stage.database.transaction() as session:
        submit(session, queue, "revision_mark", None, payload)
    refused = change(api, tree.stage, apart.b)
    assert refusal(refused) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "no_background_task_running"},
    )
    assert changed(api, tree.stage, apart.a)["activity"]["code"] == "NUC"
    assert kept_by(tree.stage, tree.revision) == []


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.story("US-4180")
def test_a_rate_written_during_a_change_of_activity_waits_for_it_and_finds_the_rates_kept(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The change takes the locks of a rate written, in their order (#6095): the natures shared,
    # the current revision seized, then the project. The own rate of A corrected meanwhile waits
    # for its commit, then reaches neither the project, now of B, nor the revision, which keeps
    # the 120 it was priced at.
    tree = priced(api, apart, apart.a)
    project_id = UUID(tree.stage.project["project_id"])
    manager = Viewer(tree.stage.manager.user_id, PROJECT_MANAGER)
    path = project_path(tree.stage)
    lock_version = api.get(path, headers=tree.stage.manager.headers).json()["lock_version"]
    with ThreadPoolExecutor(1) as pool, Session(database.engine) as changing:
        update_project(
            changing,
            project_id,
            ProjectChange({"activity_id": apart.b}, lock_version),
            Act(tree.stage.manager.user_id, utc_now()),
            manager,
        )
        writing = pool.submit(corrected, database, apart.costs.labour, apart.a, "130.00")
        wait_for_a_lock(database)
        assert not writing.done()
        changing.commit()
        writing.result(timeout=10)
    assert worth(tree, "ING") == "1200.00"
    assert offered(api, tree) == [("Ingénierie", "120.00", "100.00", "reference_rate")]


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.story("US-4180")
def test_a_change_of_activity_locks_the_revision_before_the_project_and_a_line_written_waits(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The change seizes the current revision ``FOR UPDATE`` before the project (#6095): read in the
    # statements it sends. The write of a line, which shares the revision, waits for its commit
    # and then goes through.
    tree = priced(api, apart, apart.a)
    project_id = UUID(tree.stage.project["project_id"])
    manager = Viewer(tree.stage.manager.user_id, PROJECT_MANAGER)
    lock_version = api.get(project_path(tree.stage), headers=tree.stage.manager.headers).json()[
        "lock_version"
    ]
    task = tree.made("Tâche concurrente")
    role = str(apart.costs.role)
    with ThreadPoolExecutor(1) as pool, Session(database.engine) as changing:
        try:
            with heard(database.engine) as sent:
                update_project(
                    changing,
                    project_id,
                    ProjectChange({"activity_id": apart.b}, lock_version),
                    Act(tree.stage.manager.user_id, utc_now()),
                    manager,
                )
            locking = [tables_of(each) for each in sent if "FOR UPDATE" in each.upper()]
            first = {
                name: next(at for at, tables in enumerate(locking) if name in tables)
                for name in ("revision", "project")
            }
            assert first["revision"] < first["project"]
            writing = pool.submit(
                Lines(tree).create,
                task,
                label="NEW",
                quantity="1",
                hours="5",
                resource_role_id=role,
            )
            wait_for_a_lock(database)
            assert not writing.done()
            changing.commit()
            answer = writing.result(timeout=30)
        finally:
            changing.rollback()
    assert answer.status_code == 201, answer.text


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.story("US-4180")
def test_an_account_that_manages_nothing_waits_for_no_write_before_its_refusal(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The locks of a new activity are taken after the right is judged: while a change of a nature
    # holds its lock, an account that is no manager of the project, sending an activity that
    # differs, is refused at once and waits for nothing.
    tree = priced(api, apart, apart.a)
    project_id = UUID(tree.stage.project["project_id"])
    outsider = Viewer(tree.stage.outsider.user_id, PROJECT_MANAGER)
    lock_version = tree.stage.project["lock_version"]

    def attempt() -> None:
        with Session(database.engine) as session:
            update_project(
                session,
                project_id,
                ProjectChange({"activity_id": apart.b}, lock_version),
                Act(outsider.user_id, utc_now()),
                outsider,
            )

    with ThreadPoolExecutor(1) as pool, tree.stage.owner.begin() as connection:
        connection.execute(select(func.pg_advisory_xact_lock(NATURES_LOCK)))
        refused = pool.submit(attempt)
        with pytest.raises((ForbiddenError, NotFoundError)):
            refused.result(timeout=10)


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.story("US-4180")
def test_an_activity_sent_back_unchanged_takes_no_lock_of_the_revision_nor_of_the_natures(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The activity the project carries, sent again: no ``FOR UPDATE`` of the revision and no lock
    # of the natures; the project alone is locked.
    tree = priced(api, apart, apart.a)
    project_id = UUID(tree.stage.project["project_id"])
    manager = Viewer(tree.stage.manager.user_id, PROJECT_MANAGER)
    path = project_path(tree.stage)
    lock_version = api.get(path, headers=tree.stage.manager.headers).json()["lock_version"]
    with Session(database.engine) as session, heard(database.engine) as sent:
        update_project(
            session,
            project_id,
            ProjectChange({"activity_id": apart.a}, lock_version),
            Act(tree.stage.manager.user_id, utc_now()),
            manager,
        )
        session.commit()
    locking = [each for each in sent if "FOR UPDATE" in each.upper()]
    assert locking
    assert all("revision" not in tables_of(each) for each in locking)
    assert not any("pg_advisory_xact_lock_shared" in each for each in sent)


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.story("US-4180")
def test_an_account_that_manages_nothing_waits_for_no_write_before_the_refusal_of_a_rate_6130(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The lock of the revision a new rate of inflation shares is taken after the right is judged:
    # while a change of activity holds the revision ``FOR UPDATE``, an account that is no manager
    # of the project, sending a rate, is refused at once and waits for nothing.
    tree = priced(api, apart, apart.a)
    project_id = UUID(tree.stage.project["project_id"])
    manager = Viewer(tree.stage.manager.user_id, PROJECT_MANAGER)
    outsider = Viewer(tree.stage.outsider.user_id, PROJECT_MANAGER)
    lock_version = api.get(project_path(tree.stage), headers=tree.stage.manager.headers).json()[
        "lock_version"
    ]

    def attempt() -> None:
        with Session(database.engine) as session:
            update_project(
                session,
                project_id,
                ProjectChange({"inflation_rate": Decimal("0.05")}, lock_version),
                Act(outsider.user_id, utc_now()),
                outsider,
            )

    with ThreadPoolExecutor(1) as pool, Session(database.engine) as holding:
        try:
            update_project(
                holding,
                project_id,
                ProjectChange({"activity_id": apart.b}, lock_version),
                Act(manager.user_id, utc_now()),
                manager,
            )
            refused = pool.submit(attempt)
            with pytest.raises((ForbiddenError, NotFoundError)):
                refused.result(timeout=10)
        finally:
            holding.rollback()


@pytest.mark.requirement("WF-PRJ-0040-A")
@pytest.mark.story("US-4180")
def test_a_rate_of_inflation_sent_back_unchanged_takes_no_lock_of_the_revision_6130(
    api: ContractClient, apart: SetApart, database: Database
) -> None:
    # The rate the project carries, sent again, locks the project alone; a rate that differs
    # shares the lock of the current revision first (the control of the reading).
    tree = priced(api, apart, apart.a)
    project_id = UUID(tree.stage.project["project_id"])
    manager = Viewer(tree.stage.manager.user_id, PROJECT_MANAGER)
    path = project_path(tree.stage)
    read = api.get(path, headers=tree.stage.manager.headers).json()

    def locking_revision(rate: Decimal, lock_version: int) -> list[str]:
        with Session(database.engine) as session, heard(database.engine) as sent:
            update_project(
                session,
                project_id,
                ProjectChange({"inflation_rate": rate}, lock_version),
                Act(tree.stage.manager.user_id, utc_now()),
                manager,
            )
            session.commit()
        return [
            each for each in sent if (" FOR " in each.upper()) and "revision" in tables_of(each)
        ]

    rate = Decimal(read["inflation_rate"])
    other_scale = rate.quantize(Decimal("0.0000000001"))
    assert other_scale == rate
    assert other_scale.as_tuple().exponent != rate.as_tuple().exponent
    assert locking_revision(rate, read["lock_version"]) == []
    assert locking_revision(other_scale, read["lock_version"]) == []
    changed = Decimal("0.4321")
    assert changed != rate
    assert locking_revision(changed, read["lock_version"])


@pytest.mark.requirement("WF-PRJ-0100-A")
@pytest.mark.story("US-4180")
def test_the_key_of_the_day_of_the_indicators_follows_the_activity_of_the_project(
    api: ContractClient, apart: SetApart, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The indicators are computed at the rates of the activity of the project: the key of their
    # entry of the day reads it (#6095), so that no entry of an activity left is served. A project
    # In progress, whose indicators are read.
    tree = in_progress_of(api, apart, apart.a).tree
    project_id = UUID(tree.stage.project["project_id"])

    def keys() -> set[str]:
        with tree.stage.database.transaction() as session:
            reading = day_reading(session, project_id, IndicatorsReading(PROJECT, utc_now()))
            assert reading is not None
            subprojects = subproject_ids(session, project_id)
            facts = project_facts(session, project_id)
            return {
                day_key(
                    session,
                    reading.basis,
                    reading.context,
                    subprojects,
                    replace(facts, activity_id=each),
                )
                for each in (apart.a, apart.b, None)
            }

    def key() -> str:
        with tree.stage.database.transaction() as session:
            reading = day_reading(session, project_id, IndicatorsReading(PROJECT, utc_now()))
            assert reading is not None
            subprojects = subproject_ids(session, project_id)
            return day_key(session, reading.basis, reading.context, subprojects)

    assert len(keys()) == 3
    before = key()
    changed(api, tree.stage, apart.b)
    assert key() != before
    # Apart from the counter of the project, which a change moves too: held still, the key differs
    # by the activity alone, and the activity sent back brings the first key again.

    def still(*_arguments: object) -> int:
        return 0

    monkeypatch.setattr("waterfall.core.indicators.caching.stored_lock_version", still)
    at_b = key()
    changed(api, tree.stage, apart.a)
    at_a = key()
    assert at_a != at_b
    changed(api, tree.stage, apart.b)
    assert key() == at_b
