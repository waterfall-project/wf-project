# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The administration of the accounts under load: a large directory, two administrators at once.

The reading of the accounts holds the lock of the rule of the last administrator for all its writes,
committed together (WF-ARC-0090): a write of the administration asked meanwhile waits for it. That
wait is measured here on five hundred persons of the directory, the effective of table 13, which the
test engenders in the directory the provider lists — the reading asks nothing of Keycloak once it
holds the lock, and what it holds it for is all in the database —, then bounded: a write that waits
longer than ``ADMINISTRATION_WAIT`` is refused (503), having written nothing (#924). Two
administrators who change each the account of the other queue on the same lock, and receive a
refusal of the rule, never a deadlock answered 500 (#930).
"""

import ast
import inspect
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import CodeType, FunctionType, ModuleType
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4

import pytest
import test_users_provider_reading
from access_rows import ADMINISTRATION, role
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from psycopg.errors import DiskFull
from realm import KEY, TestRealm
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from support import ContractClient, Watching, bearer, nowhere, wait_for_a_lock
from task_handlers import deposit
from test_users_provider_reading import ADMINISTRATORS_WAITED_FOR, held

import waterfall
from waterfall.api import authentication
from waterfall.api.app import create_app
from waterfall.api.authentication import Services, bounded_transaction
from waterfall.core.access_roles import administrators
from waterfall.core.access_roles.administrators import ADMINISTRATION_WAIT
from waterfall.core.access_roles.interface import Act, lock_administrators
from waterfall.core.resource_settings.interface import NodeWrite, create_node
from waterfall.core.users.interface import latest_report
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditEntry
from waterfall.platform.keycloak_admin import (
    InvitationFailure,
    LocalIdentity,
    ProviderAccount,
    RealmAccount,
    ServiceAccount,
    Synchronization,
)
from waterfall.platform.settings import ApiSettings
from waterfall.worker import identity_sync
from waterfall.worker.identity_sync import IdentitySync
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterator

    from httpx2 import Response
    from openapi_core import OpenAPI
    from sqlalchemy.orm import Session
    from starlette.routing import BaseRoute

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

correlation = test_users_provider_reading.correlation

# The effective of the accounts of table 13 (§4.6.2).
EFFECTIVE = 500
NOON = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
# The bound of the waits of the administration a test of the refusal sets, not to wait ten seconds.
SHORT_WAIT = timedelta(milliseconds=300)
# How long a test gives the requests it holds behind the lock to all wait for it.
ALL_WAITING = timedelta(seconds=20)


class Provider(Watching):
    """The administration client of the API and of the worker, as a provider that does as asked.

    The realm of test serves no administration API. This one lists the persons of its directory
    and reads them, creates the accounts asked, takes an identity, removes an account and closes
    its sessions, noting each call with the connections lent.
    """

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings, database: Database) -> None:
        """Watch the pool of ``database``; the directory is empty, nothing is removed yet."""
        super().__init__(keycloak, settings, database)
        self.directory: dict[str, RealmAccount] = {}
        self.removed: list[str] = []
        self.synchronized = Synchronization(failed=0)

    def synchronize_directories(self) -> Synchronization:
        """Say every directory read again, as the test sets it: none that gave nobody."""
        return self.synchronized

    def list_accounts(self) -> list[RealmAccount]:
        """List the accounts of the directory."""
        self._note("list_accounts")
        return list(self.directory.values())

    def read_account(self, subject: str) -> ProviderAccount | None:
        """Read an account of the directory, or ``None`` if it holds none of that subject."""
        self._note("read_account")
        found = self.directory.get(subject)
        if found is None:
            return None
        return ProviderAccount(
            found.subject,
            found.last_name,
            found.first_name,
            found.email,
            is_federated=found.is_federated,
            is_relayed=False,
            is_enabled=found.is_enabled,
        )

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Hold the account under a subject of its own."""
        self._note("create_account")
        del identity
        return f"kc-{uuid4()}"

    def send_invitation(self, subject: str) -> InvitationFailure | None:
        """Say the invitation sent."""
        del subject

    def list_service_accounts(self) -> list[ServiceAccount]:
        """Declare one technical account, that of the client ``import``."""
        self._note("list_service_accounts")
        return [ServiceAccount("kc-import", "import", "service-account-import")]

    def change_identity(self, subject: str, identity: LocalIdentity) -> bool:
        """Take the identity."""
        self._note("change_identity")
        del subject, identity
        return True

    def remove_account(self, subject: str) -> None:
        """Note the account removed."""
        self._note("remove_account")
        self.removed.append(subject)

    def close_sessions(self, subject: str) -> None:
        """Close nothing: the realm of test holds no session."""
        self._note("close_sessions")
        del subject


@dataclass(frozen=True, slots=True)
class Stage:
    """The platform of a test: its database, the API, the provider of both, the realm of tokens."""

    database: Database
    api: ContractClient
    provider: Provider
    realm: TestRealm

    def headers(self, row: dict[str, Any]) -> dict[str, str]:
        """Give the header of a token of the account."""
        return bearer(self.realm.token(str(row["idp_subject"]), KEY))


@pytest.fixture
def stage(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    realm: TestRealm,
) -> Stage:
    """Give the platform of a test, whose provider does as it is asked."""
    provider = Provider(keycloak, realm_settings, database)
    app = create_app(Services(database, keycloak, provider, *nowhere()))
    api = ContractClient(TestClient(app, raise_server_exceptions=False), contract)
    return Stage(database, api, provider, realm)


def listed(row: dict[str, Any], *, is_federated: bool) -> RealmAccount:
    """Describe an account as the provider lists it, as Waterfall holds it."""
    return RealmAccount(
        str(row["idp_subject"]),
        str(row["last_name"]),
        str(row["first_name"]),
        str(row["email"]),
        is_federated=is_federated,
        created_at=NOON,
    )


def engendered(count: int) -> dict[str, RealmAccount]:
    """Engender persons of the directory, each of her subject, her names and her address."""
    persons = (
        RealmAccount(
            f"kc-annuaire-{rank:04d}",
            f"Annuaire{rank:04d}",
            "Personne",
            f"personne.{rank:04d}@annuaire.test",
            is_federated=True,
            created_at=NOON,
        )
        for rank in range(count)
    )
    return {person.subject: person for person in persons}


def administrator(database: Database, *rows: dict[str, Any]) -> None:
    """Give the accounts the administration, as one role they hold together."""
    holders = tuple(row["id"] for row in rows)
    permissions = (*ADMINISTRATION, "users.read", "access_roles.read")
    role(database, f"Administration {uuid4().hex[:6]}", permissions=permissions, holders=holders)


def read_by_the_worker(
    database: Database, queue: TaskQueue, provider: Provider, meanwhile: Callable[[], None]
) -> float:
    """Have a worker read the accounts; run ``meanwhile`` once it holds the lock; give how long.

    How long from then until the reading is committed: the wait of whatever queued behind it.
    """
    started: list[float] = []
    locking = identity_sync.lock_administrators

    def lock_then(session: Session) -> None:
        locking(session)
        started.append(time.perf_counter())
        meanwhile()

    task_id = deposit(database, queue)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(identity_sync, "lock_administrators", lock_then)
        reading = IdentitySync(provider)
        assert Worker(database, queue, {"identity_sync": reading}, "worker").run_task(task_id)
    return time.perf_counter() - started[0]


@pytest.mark.story("US-3020")
def test_a_change_of_an_account_waits_for_a_reading_of_five_hundred_persons_within_the_bound(
    stage: Stage, queue: TaskQueue, record_property: Callable[[str, object], None]
) -> None:
    # #924, measured: the reading of five hundred persons of the directory holds the lock of the
    # rule while it creates their accounts, then while it deactivates them all, the directory
    # emptied. An administrator who attaches an account meanwhile waits for each — asked once the
    # reading holds the lock, and seen waiting for it —, and passes within the bound, the reading of
    # the effective of table 13 refusing no write. The waits, and the holds of the lock they answer,
    # are measured at each run: they are properties of the test in the report of JUnit. #4697: the
    # wait itself is affirmed within the bound, not only the hold it answers.
    database, provider = stage.database, stage.provider
    with database.transaction() as session:
        camille = held(session, last_name="Martin", first_name="Camille", origin="local")
        paul = held(session, last_name="Durand", first_name="Paul", email="paul@example.org")
        node = create_node(session, NodeWrite("DIR", "Direction", None), Act(None, NOON)).node_id
    administrator(database, camille)
    headers = stage.headers(camille)
    kept = {
        camille["idp_subject"]: listed(camille, is_federated=False),
        paul["idp_subject"]: listed(paul, is_federated=True),
    }
    path = f"/api/v1/users/{paul['id']}"
    bound = ADMINISTRATION_WAIT.total_seconds()

    def reading_while_attaching(attached: str | None, version: int) -> tuple[int, float, float]:
        answers: list[tuple[int, float]] = []

        def attach() -> None:
            sent = {"org_node_id": attached, "lock_version": version}
            asked = time.perf_counter()
            status = stage.api.patch(path, headers=headers, json=sent).status_code
            answers.append((status, time.perf_counter() - asked))

        concurrent = threading.Thread(target=attach)

        def meanwhile() -> None:
            concurrent.start()
            wait_for_a_lock(database)

        held_for = read_by_the_worker(database, queue, provider, meanwhile)
        concurrent.join(bound + 5)
        assert not concurrent.is_alive()
        ((status, waited),) = answers
        return status, waited, held_for

    provider.directory = {**kept, **engendered(EFFECTIVE)}
    status, waited, held_for = reading_while_attaching(str(node), 1)
    record_property("wait_of_the_change_while_creating_seconds", round(waited, 2))
    record_property("lock_held_while_creating_seconds", round(held_for, 2))
    assert status == 200
    assert max(waited, held_for) < bound
    with database.transaction() as session:
        report = latest_report(session)
        assert report is not None
        assert report.created == EFFECTIVE
        assert session.get_one(UserAccount, paul["id"]).org_node_id == node

    provider.directory = kept
    status, waited, held_for = reading_while_attaching(None, 2)
    record_property("wait_of_the_change_while_deactivating_seconds", round(waited, 2))
    record_property("lock_held_while_deactivating_seconds", round(held_for, 2))
    assert status == 200
    assert max(waited, held_for) < bound
    with database.transaction() as session:
        report = latest_report(session)
        assert report is not None
        assert report.deactivated == EFFECTIVE
        active = select(func.count()).where(UserAccount.state == "active")
        assert session.scalar(active) == 2
        assert session.get_one(UserAccount, paul["id"]).org_node_id is None


# Each write of the administration that waits for the lock of the rule: the method, the path and
# the body, ``{account}`` the account written, ``{role}`` a role it holds.
BOUNDED_ROUTES: dict[str, tuple[str, str, dict[str, Any] | None]] = {
    "updateUser": ("PATCH", "/users/{account}", {"org_node_id": None, "lock_version": 1}),
    "anonymizeUser": ("POST", "/users/{account}/anonymization", {"lock_version": 1}),
    "createPasswordSetupLink": ("POST", "/users/{account}/password-link", None),
    "resendInvitation": ("POST", "/users/{account}/invitation", None),
    "createUser": (
        "POST",
        "/users",
        {"last_name": "Nouveau", "first_name": "Louis", "email": "louis@example.org"},
    ),
    "attachTechnicalAccount": (
        "POST",
        "/technical-accounts",
        {"client_id": "import", "label": "Import"},
    ),
    "setUserActivation": (
        "PUT",
        "/users/{account}/activation",
        {"is_active": False, "lock_version": 1},
    ),
    "setUserAccessRoles": (
        "PUT",
        "/users/{account}/access-roles",
        {"access_role_ids": [], "lock_version": 1},
    ),
    "updateAccessRole": (
        "PATCH",
        "/access-roles/{role}",
        {"label": "Planification", "permissions": [], "lock_version": 1},
    ),
    "deleteAccessRole": ("DELETE", "/access-roles/{role}?lock_version=1", None),
}


def names_in(code: CodeType) -> Iterator[str]:
    """Give the globals and attributes the code of a function reads, inner functions included."""
    yield from code.co_names
    for constant in code.co_consts:
        if isinstance(constant, CodeType):
            yield from names_in(constant)


def called_by(function: FunctionType) -> Iterator[object]:
    """Give what a function may call by a name: a global, or a member of a module it reads."""
    read = set(names_in(function.__code__))
    for name in read:
        found = function.__globals__.get(name)
        if isinstance(found, ModuleType):
            yield from (getattr(found, member, None) for member in read)
        else:
            yield found


def reached(endpoint: object, sought: Collection[object]) -> set[str]:
    """Name those of ``sought`` a route reaches, through the functions of Waterfall it calls.

    By what each function's code names, not by running it: a function called through an object it
    is given — a method of a service — is not followed, nor needs to be, the lock of the rule being
    taken by a function of the core's interface.
    """
    found: set[str] = set()
    seen: set[int] = set()
    waiting = [endpoint]
    while waiting:
        function = waiting.pop()
        if not callable(function):
            continue
        function = inspect.unwrap(function)
        if id(function) in seen:
            continue
        seen.add(id(function))
        if function in sought:
            found.add(function.__name__)
        elif isinstance(function, FunctionType) and function.__module__.startswith("waterfall."):
            waiting.extend(called_by(function))
    return found


@pytest.mark.story("US-3020")
@pytest.mark.story("US-5080")
def test_every_route_of_the_api_that_takes_the_lock_of_the_rule_is_bounded_and_tried(
    services: Services,
) -> None:
    # #924: a route that takes the lock of the rule opens its transaction under the bound, by
    # ``bounded_transaction``. #4697: every router of the API is read, not those of the users and
    # the roles alone — a route of another module that called a guard of the rule
    # (``guard_last_administrator``, ``guard_deactivation``) or ``lock_administrators`` is found
    # here, and fails until it opens the bounded transaction and is tried below. Beyond, the
    # sessions of every request bound their waits for a lock (US-5080), at the same ten seconds.
    sought = {inspect.unwrap(lock_administrators), inspect.unwrap(bounded_transaction)}
    served: list[BaseRoute] = []
    for included in create_app(services).routes:
        router = getattr(included, "original_router", None)
        served.extend(cast("list[BaseRoute]", router.routes) if router else [included])
    routes = [route for route in served if isinstance(route, APIRoute)]
    assert {route.operation_id for route in routes} >= set(BOUNDED_ROUTES)
    locking = {
        route.operation_id: reached(route.endpoint, sought)
        for route in routes
        if reached(route.endpoint, sought)
    }
    every = {"lock_administrators", "bounded_transaction"}
    assert locking == dict.fromkeys(BOUNDED_ROUTES, every)
    assert ApiSettings.model_fields["database_lock_timeout"].default == (
        ADMINISTRATION_WAIT.total_seconds()
    )


# The modules of Waterfall that call ``lock_administrators`` directly, by a name they import: the
# inventory above follows a route through those, and no further.
LOCKING_MODULES = {
    "waterfall/api/users.py",
    "waterfall/core/access_roles/administrators.py",
    "waterfall/restore/anonymization.py",
    "waterfall/worker/identity_sync.py",
}


@pytest.mark.story("US-5080")
def test_the_lock_of_the_rule_is_called_only_where_the_inventory_of_the_routes_follows_it() -> None:
    # The inventory reads the names a function's code holds, not a call made through an object: a
    # route that took the lock by a method of a service would escape it. So the lock is called
    # by its name, in the modules known, and by no attribute.
    source = Path(waterfall.__file__).parent
    callers: set[str] = set()
    for path in source.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            called = node.func
            if isinstance(called, ast.Attribute) and called.attr == "lock_administrators":
                pytest.fail(f"{path}: lock_administrators called by an attribute")
            if isinstance(called, ast.Name) and called.id == "lock_administrators":
                callers.add(path.relative_to(source.parent).as_posix())
    assert callers == LOCKING_MODULES


@pytest.mark.story("US-3020")
@pytest.mark.parametrize("operation", list(BOUNDED_ROUTES))
def test_a_write_of_the_administration_that_waits_beyond_the_bound_is_refused_and_writes_nothing(
    stage: Stage, monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    # #924, bounded: a reading of a directory larger than the bound allows holds the lock of the
    # rule; a write of the administration asked meanwhile waits the bound, then is refused, the
    # database named (503) — nothing written, and an account the provider created withdrawn.
    monkeypatch.setattr(administrators, "ADMINISTRATION_WAIT", SHORT_WAIT)
    database, provider = stage.database, stage.provider
    with database.transaction() as session:
        camille = held(session, last_name="Martin", first_name="Camille")
        paul = held(session, last_name="Durand", first_name="Paul", email="paul@example.org")
    administrator(database, camille)
    planning = role(
        database, "Planification", permissions=("planning.read",), holders=(paul["id"],)
    )
    method, template, body = BOUNDED_ROUTES[operation]
    path = f"/api/v1{template.format(account=paul['id'], role=planning)}"
    answers: list[tuple[Response, float]] = []

    def ask() -> None:
        asked = time.perf_counter()
        answer = stage.api.request(method, path, headers=stage.headers(camille), json=body)
        answers.append((answer, time.perf_counter() - asked))

    concurrent = threading.Thread(target=ask)
    with database.transaction() as holding:
        lock_administrators(holding)
        concurrent.start()
        # Answered while the lock is held still: a wait without a bound would hold the request.
        concurrent.join(SHORT_WAIT.total_seconds() + 5)
        assert not concurrent.is_alive(), "the request still waits"
    ((answer, waited),) = answers
    assert (answer.status_code, answer.json()["code"], answer.json()["params"]) == (
        503,
        "COMPONENT_UNAVAILABLE",
        {"component": "database"},
    )
    assert SHORT_WAIT.total_seconds() <= waited < ADMINISTRATION_WAIT.total_seconds()
    with database.transaction() as session:
        accounts = session.scalars(select(UserAccount).order_by(UserAccount.last_name)).all()
        assert [(each.last_name, each.lock_version, each.state) for each in accounts] == [
            ("Durand", 1, "active"),
            ("Martin", 1, "active"),
        ]
        assert session.scalars(select(AuditEntry.id)).all() == []
    created = [call for call, _ in provider.held if call == "create_account"]
    assert len(provider.removed) == len(created) == (operation == "createUser")


@pytest.mark.story("US-3020")
@pytest.mark.story("US-5080")
def test_an_error_of_the_database_but_a_lock_or_a_statement_refused_stays_the_unexpected_one(
    stage: Stage, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #924: the lock not obtained within the bound alone is answered 503, and a statement cancelled
    # for its duration (57014, US-5080); the database that fails otherwise is the internal error it
    # was (500), which says nothing of it. A disk full (53100) is one the server judged: neither a
    # lock refused (55P03), nor a statement cancelled, nor a deadlock (40P01, ``WRITE_INTERRUPTED``,
    # US-4120), nor a database out of reach (a connection closed or lost, without SQLSTATE, is that:
    # 503, WF-EXP-0040-A).
    statement = "SELECT set_config('lock_timeout', '10000ms', true)"
    full = DiskFull("could not extend file")

    def failing(session: Session) -> None:
        del session
        raise OperationalError(statement, {}, full)

    monkeypatch.setattr(authentication, "bound_administration_waits", failing)
    with stage.database.transaction() as session:
        camille = held(session, last_name="Martin", first_name="Camille")
    administrator(stage.database, camille)
    sent = {"org_node_id": None, "lock_version": 1}
    path = f"/api/v1/users/{camille['id']}"
    answer = stage.api.patch(path, headers=stage.headers(camille), json=sent)
    assert (answer.status_code, answer.json()["code"]) == (500, "INTERNAL_ERROR")
    assert "extend" not in answer.text


def queued(
    database: Database, asked: list[Callable[[], tuple[int, dict[str, Any]]]]
) -> list[tuple[int, dict[str, Any]]]:
    """Ask the requests together while the lock of the rule is held, then release it; give answers.

    Each waits for the lock before any row of an account; released, they pass one after another.
    """
    answers: list[tuple[int, dict[str, Any]]] = []

    def run(ask: Callable[[], tuple[int, dict[str, Any]]]) -> None:
        answers.append(ask())

    threads = [threading.Thread(target=run, args=(ask,)) for ask in asked]
    # The bound of the waits is far beyond the time the requests are given to all wait: a loaded
    # machine slows the test, it does not refuse a request.
    with pytest.MonkeyPatch.context() as patch, database.transaction() as holding:
        patch.setattr(administrators, "ADMINISTRATION_WAIT", ALL_WAITING * 3)
        lock_administrators(holding)
        for thread in threads:
            thread.start()
        deadline = time.monotonic() + ALL_WAITING.total_seconds()
        with database.engine.connect() as watching:
            while watching.scalar(ADMINISTRATORS_WAITED_FOR) != len(threads):
                assert time.monotonic() < deadline, "the requests do not all wait for the lock"
                watching.rollback()
                time.sleep(0.05)
    for thread in threads:
        thread.join(15)
        assert not thread.is_alive()
    return answers


def answered(
    api: ContractClient, method: str, path: str, **kwargs: Any
) -> Callable[[], tuple[int, dict[str, Any]]]:
    """Give a request to ask later, which gives its status and its body."""

    def ask() -> tuple[int, dict[str, Any]]:
        response = api.request(method, path, **kwargs)
        return response.status_code, response.json()

    return ask


# Each change of an account by its administrator, the other administrator's: the method, the end
# of the path after the account, the body — of the node and of the role a test makes —, and the two
# answers, sorted.
CROSSED: dict[str, tuple[str, str, Callable[[UUID, UUID], dict[str, Any]], list[int]]] = {
    "updateUser": (
        "PATCH",
        "",
        lambda node, _: {"org_node_id": str(node), "lock_version": 1},
        [200, 200],
    ),
    "setUserActivation": (
        "PUT",
        "/activation",
        lambda _node, _role: {"is_active": False, "lock_version": 1},
        [200, 409],
    ),
    "setUserAccessRoles": (
        "PUT",
        "/access-roles",
        lambda _, planning: {"access_role_ids": [str(planning)], "lock_version": 1},
        [200, 409],
    ),
}


@pytest.mark.story("US-3020")
@pytest.mark.parametrize("operation", list(CROSSED))
def test_two_administrators_who_change_each_the_account_of_the_other_are_never_answered_500(
    stage: Stage, operation: str
) -> None:
    # #930: Camille changes the account of Dominique while Dominique changes hers. Each takes the
    # lock of the rule before the row of the account it changes, then reads its author's row: they
    # pass one after the other, and the second is judged on what the first left — a deactivation
    # or roles that would leave no administrator refused (409) —, never a deadlock (500).
    database = stage.database
    with database.transaction() as session:
        camille = held(session, last_name="Martin", first_name="Camille")
        dominique = held(session, last_name="Roux", first_name="Dominique", email="d@example.org")
        node = create_node(session, NodeWrite("DIR", "Direction", None), Act(None, NOON)).node_id
    administrator(database, camille, dominique)
    planning = role(database, "Planification", permissions=("planning.read",))
    method, ending, body, outcomes = CROSSED[operation]
    answers = queued(
        database,
        [
            answered(
                stage.api,
                method,
                f"/api/v1/users/{target['id']}{ending}",
                headers=stage.headers(author),
                json=body(node, planning),
            )
            for author, target in ((camille, dominique), (dominique, camille))
        ],
    )
    assert sorted(status for status, _ in answers) == outcomes
    with database.transaction() as session:
        authors = set(session.scalars(select(AuditEntry.actor_user_id)))
    assert len(authors) == outcomes.count(200)
    assert authors <= {camille["id"], dominique["id"]}


@pytest.mark.story("US-3020")
def test_an_account_created_at_the_address_another_administrator_gives_the_creator_is_refused_once(
    stage: Stage,
) -> None:
    # #930: Camille creates an account at an address while Dominique gives that address to the
    # local account of Camille. The creation holding no row before the lock of the rule, nor the
    # change before it, one of the two passes and the other is refused, the address taken (409),
    # never a deadlock (500); the account the provider created for a refused creation is withdrawn.
    address = "louise.neuve@example.org"
    database = stage.database
    with database.transaction() as session:
        camille = held(
            session, last_name="Martin", first_name="Camille", origin="local", email="c@example.org"
        )
        dominique = held(session, last_name="Roux", first_name="Dominique", email="d@example.org")
    administrator(database, camille, dominique)
    created = {"last_name": "Neuve", "first_name": "Louise", "email": address}
    changed = {"email": address, "lock_version": 1}
    answers = queued(
        database,
        [
            answered(
                stage.api, "POST", "/api/v1/users", headers=stage.headers(camille), json=created
            ),
            answered(
                stage.api,
                "PATCH",
                f"/api/v1/users/{camille['id']}",
                headers=stage.headers(dominique),
                json=changed,
            ),
        ],
    )
    statuses = sorted(status for status, _ in answers)
    assert statuses in ([200, 409], [201, 409])
    (refused,) = [problem for status, problem in answers if status == 409]
    assert refused["code"] == "ALREADY_EXISTS"
    with database.transaction() as session:
        holders = session.scalars(select(UserAccount.id).where(UserAccount.email == address)).all()
    assert len(holders) == 1
    assert len(stage.provider.removed) == (statuses == [200, 409])
