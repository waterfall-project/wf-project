# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Who lists and opens a project: one of the nine consultations of its functions (US-3520).

A project is listed and opened, through the service, by the holder of one at least of the nine
permissions to consult a function of a project (FBS-4.1 to FBS-4.9) who is its contributor, or holds
« consulter tous les projets » besides (WF-ADM-0110); the portfolio says it openable by that same
rule. Without ``project_settings.read``, a project is described by its identity alone, the
attributes of its settings absent, never null. Each function still asks for its own permission.
"""

from typing import TYPE_CHECKING, Any, NamedTuple
from uuid import UUID, uuid4

import pytest
from costs_support import cost, load_import
from projects_support import PROJECTS, Person, Scene, contribute, create, person, put_in_state
from projects_support import scene as make_scene

from waterfall.core.access_roles.predefined import CONSULTATION
from waterfall.core.projects.interface import Viewer, openable
from waterfall.platform.permissions import ALL_PROJECTS_READ, PROJECT_CONSULTATIONS

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

EVERY_STATE = "states=created,pricing,in_progress,completed,lost,abandoned"
# A role composed of the planning alone, which WF-ADM-0020 lets an administrator compose.
PLANNING_ONLY = ("planning.read", "planning.write")
# Every write of a project and the reading of them all, and none of the nine consultations.
BLIND = (
    "revisions.write",
    "project_settings.write",
    "planning.write",
    "estimate.write",
    "remaining.write",
    "risks.write",
    "actual_costs.write",
    "project_create",
    ALL_PROJECTS_READ,
)
# The attributes of the settings of a project, absent without ``project_settings.read``.
SETTINGS = {"description", "client", "inflation_rate", "win_probability", "order_received_on"}
# The identity of a project, which whoever opens it reads.
IDENTITY = {
    "project_id",
    "label",
    "code",
    "state",
    "reference_revision_id",
    "current_revision_id",
    "available_commands",
    "audit",
    "lock_version",
}


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def path(project: dict[str, Any], tail: str = "") -> str:
    """Give the address of a project, or of a function of it."""
    return f"{PROJECTS}/{project['project_id']}{tail}"


def listed(api: ContractClient, who: Person) -> dict[str, dict[str, Any]]:
    """List the projects of every state as ``who`` does; give them by label."""
    answer = api.get(f"{PROJECTS}?{EVERY_STATE}", headers=who.headers)
    assert answer.status_code == 200, answer.text
    return {item["label"]: item for item in answer.json()["items"]}


def refused(api: ContractClient, who: Person, address: str) -> tuple[int, str]:
    """Read an address as ``who`` does; give the status and the code of the refusal."""
    answer = api.get(address, headers=who.headers)
    return answer.status_code, answer.json()["code"]


@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.parametrize(
    ("held", "contributor", "opened"),
    [
        ((), True, False),
        ((ALL_PROJECTS_READ,), False, False),
        ((ALL_PROJECTS_READ, "planning.write"), True, False),
        (("planning.read",), False, False),
        (("planning.read",), True, True),
        (("lifecycle.read", ALL_PROJECTS_READ), False, True),
        *[((each,), True, True) for each in PROJECT_CONSULTATIONS],
    ],
)
def test_a_project_opens_to_one_of_the_nine_consultations_and_its_contributor_or_reader_of_all(
    held: tuple[str, ...], contributor: bool, opened: bool
) -> None:
    # « Un utilisateur sans la permission de consultation ne voit pas le projet, même
    # contributeur ; un contributeur sans « consulter tous les projets » ne voit que ses
    # projets. » : the permission of consultation is any of the nine of the functions of a project.
    assert Viewer(uuid4(), held).opens(contributor=contributor) is opened


@pytest.mark.story("US-3520")
def test_the_nine_consultations_are_those_of_the_functions_of_a_project_in_the_catalogue() -> None:
    # « les neuf permissions sont celles de consulter FBS-4.1 à FBS-4.9 », each a consultation in
    # the catalogue, in its order; « consulter tous les projets » is none of them.
    assert PROJECT_CONSULTATIONS == (
        "revisions.read",
        "project_settings.read",
        "planning.read",
        "estimate.read",
        "remaining.read",
        "risks.read",
        "actual_costs.read",
        "project_indicators.read",
        "lifecycle.read",
    )
    assert all(CONSULTATION[each] for each in PROJECT_CONSULTATIONS)
    in_catalogue = [each for each in CONSULTATION if each in PROJECT_CONSULTATIONS]
    assert tuple(in_catalogue) == PROJECT_CONSULTATIONS


@pytest.mark.requirement("WF-ADM-0110-A")
def test_a_role_of_the_planning_alone_lists_and_opens_its_projects_and_reads_their_planning(
    api: ContractClient, stage: Scene, realm: TestRealm
) -> None:
    # « Un utilisateur sans la permission de consultation ne voit pas le projet, même
    # contributeur ; un contributeur sans « consulter tous les projets » ne voit que ses
    # projets. » : a role of ``planning.read`` and ``planning.write`` alone lists the projects its
    # holder contributes to, opens them and reads their planning, and is refused their estimate.
    planner = person(stage.database, realm, *PLANNING_ONLY, name="Paul")
    contribute(stage.database, stage.project["project_id"], planner, "contributor")
    other = create(api, stage.manager, label="Extension du dépôt")
    mine = listed(api, planner)
    assert list(mine) == [stage.project["label"]]
    opened = api.get(path(stage.project), headers=planner.headers)
    assert opened.status_code == 200, opened.text
    assert opened.json()["project_id"] == stage.project["project_id"]
    assert refused(api, planner, path(other)) == (404, "NOT_FOUND")
    timelines = api.get(path(stage.project, "/timelines"), headers=planner.headers)
    assert timelines.status_code == 200, timelines.text
    # The estimate is read by its own permission: the manager, who holds it, reads that of the
    # revision it opens.
    opening = api.post(path(stage.project, "/revisions"), headers=stage.manager.headers, json={})
    assert opening.status_code == 201, opening.text
    estimate = path(stage.project, "/estimate-indicators")
    assert api.get(estimate, headers=stage.manager.headers).status_code == 200
    assert refused(api, planner, estimate) == (404, "NOT_FOUND")


@pytest.mark.requirement("WF-ADM-0020-A")
def test_a_role_composed_of_the_planning_alone_opens_a_project_without_its_settings(
    api: ContractClient, stage: Scene, realm: TestRealm
) -> None:
    # « Un rôle d'habilitation composé sur mesure permet à un utilisateur de cumuler des
    # permissions relevant de deux acteurs différents. » : the role « planning seul », composed
    # without ``project_settings.read``, opens a project, and reads of it its identity alone.
    planner = person(stage.database, realm, *PLANNING_ONLY, name="Paul")
    contribute(stage.database, stage.project["project_id"], planner, "contributor")
    opened = api.get(path(stage.project), headers=planner.headers)
    assert opened.status_code == 200, opened.text
    assert set(opened.json()) == IDENTITY
    assert opened.json()["label"] == stage.project["label"]
    [item] = listed(api, planner).values()
    assert set(item) == IDENTITY


@pytest.mark.requirement("WF-ADM-0110-A")
def test_an_account_without_any_of_the_nine_does_not_see_a_project_even_its_manager(
    api: ContractClient, stage: Scene, realm: TestRealm
) -> None:
    # « Un utilisateur sans la permission de consultation ne voit pas le projet, même
    # contributeur » : every write of a project and « consulter tous les projets », and none of
    # the nine consultations: 404 on the list and on the project it manages.
    blind = person(stage.database, realm, *BLIND, name="Léa")
    contribute(stage.database, stage.project["project_id"], blind, "project_manager")
    assert refused(api, blind, f"{PROJECTS}?{EVERY_STATE}") == (404, "NOT_FOUND")
    assert refused(api, blind, path(stage.project)) == (404, "NOT_FOUND")


@pytest.mark.story("US-3520")
def test_reading_all_the_projects_widens_the_list_and_the_portfolio_opens_what_the_list_holds(
    api: ContractClient, stage: Scene, realm: TestRealm
) -> None:
    # « avec « consulter tous les projets » en plus de l'une des neuf, la liste et l'ouverture
    # s'étendent aux projets dont le compte n'est pas contributeur ; les vues du portefeuille disent
    # ouvrable (``can_open``) ce que cette même règle ouvre. »
    other = create(api, stage.manager, label="Extension du dépôt")
    planner = person(stage.database, realm, *PLANNING_ONLY, name="Paul")
    contribute(stage.database, stage.project["project_id"], planner, "contributor")
    widened = person(stage.database, realm, *PLANNING_ONLY, ALL_PROJECTS_READ, name="Zoé")
    blind = person(stage.database, realm, *BLIND, name="Léa")
    contribute(stage.database, stage.project["project_id"], blind, "contributor")
    assert sorted(listed(api, widened)) == sorted([stage.project["label"], other["label"]])
    assert api.get(path(other), headers=widened.headers).status_code == 200
    projects = {UUID(each["project_id"]): each["label"] for each in (stage.project, other)}
    held = [(planner, PLANNING_ONLY), (widened, (*PLANNING_ONLY, ALL_PROJECTS_READ))]
    with stage.database.transaction() as session:
        for who, permissions in held:
            opens = openable(session, list(projects), Viewer(who.user_id, permissions))
            assert {projects[each] for each in opens} == set(listed(api, who))
        assert openable(session, list(projects), Viewer(blind.user_id, BLIND)) == frozenset()


@pytest.mark.story("US-3520")
@pytest.mark.parametrize("tail", ["/contributors", "/work-breakdown", "/subprojects"])
def test_nothing_but_the_list_and_the_opening_widens_to_a_role_of_the_planning_alone(
    api: ContractClient, stage: Scene, realm: TestRealm, tail: str
) -> None:
    # « chaque fonction du projet exige toujours sa propre permission de consulter : rien d'autre
    # que la liste et l'ouverture ne s'élargit. » : the contributors, the work breakdown and the
    # subprojects stay under ``project_settings.read``, which the manager holds.
    planner = person(stage.database, realm, *PLANNING_ONLY, name="Paul")
    contribute(stage.database, stage.project["project_id"], planner, "contributor")
    address = path(stage.project, tail)
    assert api.get(address, headers=stage.manager.headers).status_code == 200
    assert refused(api, planner, address) == (404, "NOT_FOUND")


@pytest.mark.story("US-3520")
def test_the_settings_of_a_project_are_absent_never_null_from_any_response_without_reading_them(
    api: ContractClient, stage: Scene, realm: TestRealm
) -> None:
    # « sans ``project_settings.read``, ``getProject`` ne rend que l'identité du projet » ; the
    # contract says it of every response that carries a project (``Project``, #5440): a creator
    # that does not read the settings is answered the identity of what it created, its keys
    # absent (#5435); the manager reads them, null saying « not entered ».
    creator = person(stage.database, realm, "project_create", "planning.read", name="Marc")
    created = create(api, creator, label="Rénovation du hall")
    assert set(created) == IDENTITY
    read = api.get(path(created), headers=creator.headers)
    assert read.status_code == 200, read.text
    assert set(read.json()) == IDENTITY
    full = api.get(path(stage.project), headers=stage.manager.headers).json()
    assert set(full) == IDENTITY | SETTINGS
    assert (full["description"], full["client"], full["order_received_on"]) == (None, None, None)


@pytest.mark.story("US-3520")
def test_a_creator_without_any_of_the_nine_is_answered_the_identity_it_created_then_refused_it(
    api: ContractClient, stage: Scene, realm: TestRealm
) -> None:
    # « sans ``project_settings.read``, ``getProject`` ne rend que l'identité du projet » and a
    # project opens to one of the nine: the holder of ``project_create`` alone is answered the
    # identity of the project it created, and is its contributor, yet opens it by none of the nine.
    creator = person(stage.database, realm, "project_create", name="Marc")
    created = create(api, creator, label="Rénovation du hall")
    assert set(created) == IDENTITY
    assert refused(api, creator, path(created)) == (404, "NOT_FOUND")


class Prepared:
    """What the routes guarded by the project alone are called on: a revision and a cost line."""

    def __init__(self, api: ContractClient, stage: Scene) -> None:
        self.address = path(stage.project)
        opened = api.post(f"{self.address}/revisions", headers=stage.manager.headers, json={})
        assert opened.status_code == 201, opened.text
        self.revision_id = opened.json()["revision_id"]
        put_in_state(stage.owner, stage.project["project_id"], "in_progress")
        load_import(stage, UUID(stage.project["project_id"]), [cost("FA-1", None, "100.00", "10")])
        lines = api.get(f"{self.address}/actual-costs", headers=stage.manager.headers)
        assert lines.status_code == 200, lines.text
        self.line_id = lines.json()["items"][0]["cost_line_id"]


def called(api: ContractClient, who: Person, route: str, on: Prepared) -> Any:
    """Call one of the routes that ask the quality on the project alone, as ``who`` does."""
    match route:
        case "listImports":
            return api.get(f"{on.address}/imports", headers=who.headers)
        case "requestExport":
            body = {"kind": "estimate", "revision_id": on.revision_id}
            return api.post(f"{on.address}/exports", headers=who.headers, json=body)
        case _:
            address = f"{on.address}/actual-costs/{on.line_id}/tracked-scope"
            return api.put(address, headers=who.headers, json={"is_in_tracked_scope": False})


class Route(NamedTuple):
    """A route guarded by the project alone, what it asks besides and answers when it passes."""

    name: str
    own: tuple[str, ...]
    kind: str
    passes: int


@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.parametrize(
    "route",
    [
        Route("listImports", (), "contributor", 200),
        Route("requestExport", (), "contributor", 202),
        Route("setActualCostTrackedScope", ("cost_line_exclude",), "project_manager", 200),
    ],
    ids=lambda route: route.name,
)
def test_a_route_guarded_by_the_project_alone_is_not_found_without_any_of_the_nine(
    api: ContractClient, stage: Scene, realm: TestRealm, route: Route
) -> None:
    # « Un utilisateur sans la permission de consultation ne voit pas le projet, même
    # contributeur » : the list of the imports, the request of an export and the exclusion of a
    # line ask the quality on the project alone (``RequiresProject()``), which follows the same
    # rule as the opening: a contributor holding none of the nine is answered 404, what the route
    # asks for besides held, with the quality it asks; with one of them, the guard of the project
    # passes and the route answers its own status, exactly.
    on = Prepared(api, stage)
    blind = person(stage.database, realm, *route.own, *BLIND, name="Léa")
    contribute(stage.database, stage.project["project_id"], blind, "contributor")
    answer = called(api, blind, route.name, on)
    assert (answer.status_code, answer.json()["code"]) == (404, "NOT_FOUND")
    for each in PROJECT_CONSULTATIONS:
        seeing = person(stage.database, realm, *route.own, each, name="Zoé")
        contribute(stage.database, stage.project["project_id"], seeing, route.kind)
        answer = called(api, seeing, route.name, on)
        # The export of an estimate asks, besides, the consultation of the estimate: the other
        # eight pass the guard of the project and are refused by that permission, 403.
        refused_by_route = route.name == "requestExport" and each != "estimate.read"
        expected = 403 if refused_by_route else route.passes
        assert answer.status_code == expected, (each, answer.text)
