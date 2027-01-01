# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4560] Every resource is born at ``lock_version`` 1, as the contract says (EP-38, #6239).

The creations are the contract's own: each operation that answers 201 with a body that carries
``lock_version`` somewhere is found by reading the contract, not from a list; one is made through
the service, and every counter its answer carries reads 1. An operation of the contract that no
recipe makes fails the test that compares the two, as a recipe of an operation the contract no
longer holds does. A correction of the conformity to the contract: no requirement is cited.
"""

import re
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

import pytest
from amendments_support import open_amendment
from contract_support import Contract
from estimate_support import costing
from fastapi.testclient import TestClient
from opening_support import opened_revision
from projects_support import PROJECTS, Person, person
from projects_support import scene as make_scene
from risks_support import Risks, costed, material
from sqlalchemy import select
from sqlalchemy.orm import Session
from support import CONTRACT, ContractClient, nowhere

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import Permission
from waterfall.core.cost_settings.interface.actual_cost_mapping import create_actual_cost_mapping
from waterfall.core.cost_settings.interface.reference_settings import install_reference_settings
from waterfall.core.cost_settings.tables import ActualCostMapping, ReferenceSetting
from waterfall.core.resource_settings.interface.duration_units import install_duration_units
from waterfall.core.resource_settings.tables import DurationUnit
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.keycloak_admin import (
    InvitationFailure,
    KeycloakAdmin,
    LocalIdentity,
    ServiceAccount,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

# The creations that do not bear the birth of a counter: a review is written against the risk that
# exists, whose counter it advances (the review itself has none).
ADVANCING = frozenset({"reviewRisk"})
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
REFERENCE = "/api/v1/reference"


def carries_a_counter(contract: Contract, schema: Any, base: Path, depth: int = 0) -> bool:
    """Tell a schema that has ``lock_version`` among its properties, or among those below."""
    found, base = contract.follow(schema, base)
    if not isinstance(found, dict) or depth > 6:
        return False
    named = cast("dict[str, Any]", found)
    if "lock_version" in contract.properties(named, base):
        return True
    below = [*cast("dict[str, Any]", named.get("properties") or {}).values()]
    below += cast("list[Any]", named.get("allOf") or [])
    if named.get("items") is not None:
        below.append(named["items"])
    return any(carries_a_counter(contract, each, base, depth + 1) for each in below)


def creations() -> set[str]:
    """Name the operations of the contract that create what bears a counter: 201 and one in it."""
    contract = Contract(CONTRACT)
    found: set[str] = set()
    for identifier, operation, _, base in contract.operations():
        answer = cast("dict[Any, Any]", operation["responses"]).get("201")
        if answer is None:
            continue
        body, held = contract.follow(answer, base)
        content = cast("dict[str, Any]", cast("dict[str, Any]", body).get("content") or {})
        media = cast("dict[str, Any] | None", content.get("application/json"))
        if media is not None and carries_a_counter(contract, media["schema"], held):
            found.add(identifier)
    return found


def operation_of(method: str) -> str:
    """Give the operation a recipe is named after: ``create_user``, ``createUser``."""
    first, *rest = method.split("_")
    return first + "".join(part.capitalize() for part in rest)


def method_of(operation: str) -> str:
    """Give the recipe that makes an operation of the contract: ``createUser``, ``create_user``."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", operation).lower()


def counters(body: object) -> list[object]:
    """Give each ``lock_version`` an answer holds, at any depth: not ``structure_lock_version``."""
    if isinstance(body, dict):
        held = cast("dict[str, Any]", body)
        return [
            *([held["lock_version"]] if "lock_version" in held else []),
            *(each for value in held.values() for each in counters(value)),
        ]
    if isinstance(body, list):
        return [each for value in cast("list[Any]", body) for each in counters(value)]
    return []


class Recipes:
    """What it takes to make a resource by each creation of the contract, through the service."""

    def __init__(self, stage: Any, api: Any, admin: Person, costing_of: Any) -> None:
        self.api = api
        self.stage = stage
        self.admin = admin.headers
        self.manager = stage.manager.headers
        self.costs = costing_of
        self.made: dict[str, Any] = {}

    def post(self, path: str, headers: dict[str, str], **body: Any) -> Any:
        """Create what the path creates; give what is answered."""
        answer = self.api.post(path, headers=headers, json=body)
        assert answer.status_code == 201, answer.text
        return answer.json()

    def create_user(self) -> Any:
        """Create an account."""
        return self.post(
            "/api/v1/users",
            self.admin,
            last_name="Montgolfier",
            first_name="Jeanne",
            email="jeanne@mairie.local",
        )

    def attach_technical_account(self) -> Any:
        """Attach the technical account the provider declares."""
        return self.post(
            "/api/v1/technical-accounts", self.admin, client_id="import-compta", label="Import"
        )

    def create_access_role(self) -> Any:
        """Create a role of access."""
        return self.post(
            "/api/v1/access-roles", self.admin, label="Chiffreur", permissions=["users.read"]
        )

    def create_org_node(self) -> Any:
        """Create a node of the organisation."""
        return self.post(f"{REFERENCE}/org-nodes", self.admin, code="ACH", label="Achats")

    def create_calendar(self) -> Any:
        """Create a calendar."""
        hours = dict(zip(DAYS, ("8", "8", "8", "8", "8", "0", "0"), strict=True))
        return self.post(f"{REFERENCE}/calendars", self.admin, label="Semaine", weekly_hours=hours)

    def create_resource_role(self) -> Any:
        """Create a role of labour, under the node and on the calendar made before."""
        return self.post(
            f"{REFERENCE}/resource-roles",
            self.admin,
            code="DESS",
            label="Dessinateur",
            org_node_id=self.made["createOrgNode"]["org_node_id"],
            cost_category_id=str(self.costs.labour),
            calendar_id=self.made["createCalendar"]["calendar_id"],
            capacity={"headcount": "3"},
        )

    def create_cost_type(self) -> Any:
        """Create a cost type."""
        return self.post(
            f"{REFERENCE}/cost-types", self.admin, code="DIV", label="Divers", kind="non_labor"
        )

    def create_cost_category(self) -> Any:
        """Create a cost category of the cost type made before."""
        return self.post(
            f"{REFERENCE}/cost-categories",
            self.admin,
            code="DIV-1",
            label="Divers 1",
            accounting_code="7DIV1",
            cost_type_id=self.made["createCostType"]["cost_type_id"],
        )

    def create_activity(self) -> Any:
        """Create an activity."""
        return self.post(f"{REFERENCE}/activities", self.admin, code="ACT", label="Activité")

    def create_project(self) -> Any:
        """Create a project, which is the second of the test: the first is costed."""
        return self.post(PROJECTS, self.manager, label="Second projet")

    def create_subproject(self) -> Any:
        """Create a subproject of the project of the stage."""
        path = f"{PROJECTS}/{self.stage.project['project_id']}/subprojects"
        return self.post(path, self.manager, code="SP-1", label="Poste de commande")

    def generate_planning_skeleton(self) -> Any:
        """Generate the skeleton in the main structure, empty, of the revision of the second.

        The revision is opened first, by its task (``createRevision`` answers 202, US-4910/L2): it
        is no creation of a counter the contract answers, but it is born at 1 all the same.
        """
        project = self.made["createProject"]["project_id"]
        opened = opened_revision(self.api, f"{PROJECTS}/{project}/revisions", self.manager)
        assert opened["lock_version"] == 1
        revision = opened["revision_id"]
        return self.post(f"{PROJECTS}/{project}/revisions/{revision}/skeleton", self.manager)

    def create_cost_structure(self) -> Any:
        """Open a differential in the current revision of the project costed."""
        answer = open_amendment(self.api, self.made["costed"], "Avenant 1")
        assert answer.status_code == 201, answer.text
        return answer.json()

    def create_node(self) -> Any:
        """Create a task, then a line of estimate under it, in the main structure of the project."""
        costed_project = self.made["costed"]
        path = (
            f"{PROJECTS}/{costed_project.project_id}/revisions/{costed_project.revision_id}"
            f"/structures/{costed_project.structure_id}/nodes"
        )
        task = self.post(path, self.manager, kind="task", parent_id=None, task={"label": "Neuve"})
        line = self.post(
            path,
            self.manager,
            kind="estimate_line",
            parent_id=task["nodes"][0]["node_id"],
            estimate_line=material(self.costs, "Ligne neuve", "10"),
        )
        # Both answers are read: the task, and the line with its own counter.
        return [task, line]

    def create_risk(self) -> Any:
        """Declare a risk in the current revision of the project costed."""
        return Risks(self.api, self.made["costed"]).declared()


def test_each_creation_of_the_contract_is_made_by_a_recipe_and_by_no_other() -> None:
    # [US-4560] the creations are read from the contract; a new one, or one gone, shows here.
    made = {
        operation_of(name)
        for name in vars(Recipes)
        if name.startswith(("attach_", "create_", "generate_"))
    }
    assert creations() - ADVANCING == made


class Providing(KeycloakAdmin):
    """The administration client of the API, as a provider that creates the account it is asked."""

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Hold the account under a subject of its own."""
        del identity
        return f"kc-{uuid4()}"

    def send_invitation(self, subject: str) -> InvitationFailure | None:
        """Say the invitation sent."""
        del subject

    def list_service_accounts(self) -> list[ServiceAccount]:
        """Declare one technical account."""
        return [ServiceAccount("kc-import", "import-compta", "service-account-import-compta")]


@pytest.fixture
def creating(
    contract: OpenAPI, database: Database, keycloak: Keycloak, realm_settings: ServiceSettings
) -> ContractClient:
    """Give a client of the API whose provider creates the accounts asked."""
    provider = Providing(keycloak, realm_settings)
    app = create_app(Services(database, keycloak, provider, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


def test_a_resource_is_born_at_lock_version_1_by_each_creation_of_the_contract(
    creating: ContractClient, owner: Engine, database: Database, realm: TestRealm
) -> None:
    # [US-4560] the contract says 1; the default of the column and the code that inserts agree.
    api = creating
    stage = make_scene(api, owner, database, realm)
    with database.transaction() as session:
        codes = session.scalars(select(Permission.code)).all()
    admin = person(database, realm, *codes, name="Administrateur")
    recipes = Recipes(stage, api, admin, costing(database))
    recipes.made["costed"] = costed(api, stage, recipes.costs)
    names = sorted(creations() - ADVANCING)
    # The ones that others rely on are made first, in the order the dependencies give.
    first = ["createOrgNode", "createCalendar", "createCostType", "createProject"]
    order = [*first, *(name for name in names if name not in first)]
    born: dict[str, list[object]] = {}
    for name in order:
        step = cast("Callable[[], Any]", getattr(recipes, method_of(name)))
        recipes.made[name] = step()
        born[name] = counters(recipes.made[name])
    assert born
    assert {name: set(held) for name, held in born.items()} == {name: {1} for name in names}


def test_a_rate_set_for_a_year_that_bears_none_is_born_at_lock_version_1(
    creating: ContractClient, owner: Engine, database: Database, realm: TestRealm
) -> None:
    # [US-4560] ``setHourlyRate`` answers 200, not 201, and creates the rate when no counter is
    # sent: the year must bear none. It is a creation, which the discovery by 201 does not find.
    stage = make_scene(creating, owner, database, realm)
    with database.transaction() as session:
        codes = session.scalars(select(Permission.code)).all()
    admin = person(database, realm, *codes, name="Administrateur")
    category = costing(database).labour
    path = f"{REFERENCE}/cost-categories/{category}/hourly-rates/2031"
    answer = creating.put(path, headers=admin.headers, json={"amount": "12.50"})
    assert answer.status_code == 200, answer.text
    assert counters(answer.json()) == [1]
    del stage


@pytest.mark.usefixtures("database")
def test_the_singletons_installed_by_the_bootstrap_are_born_at_lock_version_1(
    owner: Engine,
) -> None:
    # [US-4560] the settings, the units of duration and the mapping of the actual costs are written
    # once by the bootstrap, not created by an operation of the contract (their writes, ``PUT``,
    # change a row that exists): the installation is what is read. Each answers 200 or 202 where it
    # is written, and none is a creation of the contract. The ``database`` fixture is asked for what
    # it does after the test, not for itself: it empties the database of the process of what
    # ``owner`` wrote, which the tests that follow on that process would find installed.
    act = Act(None, utc_now())
    with Session(owner) as session, session.begin():
        install_reference_settings(session, "EUR", "Mairie", act)
        install_duration_units(session, act)
        create_actual_cost_mapping(session, act)
    with Session(owner) as session:
        held = [
            session.scalars(select(table.lock_version)).one()
            for table in (ReferenceSetting, DurationUnit, ActualCostMapping)
        ]
    assert held == [1, 1, 1]
