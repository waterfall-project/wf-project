# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The roles of resources under two writes that cross (US-0850, WF-REF-0030, 0040, 0080).

Each crossing holds, in a transaction of its own, the lock both writes wait for — the tree's, or
the natures' —, starts them, checks that they wait, then releases it: whichever comes first, the
state left is coherent, and no error of the base escapes. The service is loaded with the witness.
"""

import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from sqlalchemy import func, select, text
from support import wait_for_a_lock

from waterfall.api.resource_role_admission import category_admission
from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    CostTypeDraft,
    create_cost_category,
    create_cost_type,
    set_cost_type_activation,
    update_cost_category,
    update_cost_type,
)
from waterfall.core.cost_settings.records import NATURES_LOCK
from waterfall.core.resource_settings.interface import (
    CalendarContent,
    RoleChange,
    RoleDraft,
    WeeklyHours,
    category_has_roles,
    create_calendar,
    create_role,
    read_calendar,
    read_node,
    read_role,
    set_activation,
    set_calendar_activation,
    set_role_activation,
    update_role,
)
from waterfall.core.resource_settings.interface.org_nodes import TREE_LOCK
from waterfall.core.resource_settings.tables import OrgNode, ResourceRole
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ConflictError, ServiceError

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session
    from support import ContractClient, ReferenceSessions

    from waterfall.core.resource_settings.interface import (
        CategoryAdmission,
        NodeActivation,
        RoleView,
    )
    from waterfall.platform.database import Database


def witness_id(suffix: str) -> str:
    """Give an identifier of the witness by its last digits."""
    return f"01926f3a-7c00-7000-8000-{suffix:0>12}"


# The objects of the witness the tests name.
DT, BE_ELEC, STANDARD = (witness_id(each) for each in ("470", "471", "481"))
AUTOM, ING_ELEC, TECH_MES = (witness_id(each) for each in ("453", "451", "452"))


# Two writes that cross, under a lock both wait for: the tree's, or the natures'.


# What waits for the lock of the natures, whatever else waits in the database (an advisory lock
# of a bigint key names its high half in ``classid``, its low half in ``objid``, ``objsubid`` 1).
WAITING_FOR_NATURES = text(
    "SELECT count(*) FROM pg_locks AS held JOIN pg_stat_activity AS backend USING (pid) "
    "WHERE NOT held.granted AND held.locktype = 'advisory' AND held.objsubid = 1 "
    "AND held.classid = :high AND held.objid = :low AND backend.datname = current_database()"
)

# The move of a role to another category reprices the structures of every current revision of the
# witness in its transaction (``recalculate``, WF-REF-0090). That work is not what the test
# measures: once the lock is granted, a generous guard only tells a move that is slow from one
# that is blocked, and its failure message gives the time taken.
RECALCULATION_GUARD_SECONDS = 60
# What a change that ends without waiting, or after the lock only, is given to answer.
ANSWER_SECONDS = 10


def _wait_on_the_natures_lock(
    database: Database, done: Callable[[int], bool], failure: str
) -> None:
    """Wait, in 10 seconds, until ``done`` accepts the count of those waiting for the lock."""
    key = {"high": (NATURES_LOCK >> 32) & 0xFFFFFFFF, "low": NATURES_LOCK & 0xFFFFFFFF}
    deadline = time.monotonic() + 10
    with database.engine.connect() as watching:
        while time.monotonic() < deadline:
            if done(watching.scalar(WAITING_FOR_NATURES, key) or 0):
                return
            watching.rollback()
            time.sleep(0.05)
    pytest.fail(failure)


def wait_for_the_natures_lock_asked(database: Database) -> None:
    """Wait, in 10 seconds, until a transaction waits for the lock of the natures."""
    _wait_on_the_natures_lock(
        database, lambda waiting: waiting >= 1, "no transaction waits for the lock of the natures"
    )


def wait_for_the_natures_lock_taken(database: Database) -> None:
    """Wait, in 10 seconds, until no transaction waits any more for the lock of the natures."""
    _wait_on_the_natures_lock(
        database,
        lambda waiting: waiting == 0,
        "a transaction still waits for the lock of the natures, 10 s after its release",
    )


def answer_within(future: Future[Any], seconds: int, what: str) -> Any:
    """Give the answer of ``future``; a failure says how long it waited: slow, or blocked."""
    started = time.monotonic()
    try:
        return future.result(timeout=seconds)
    except TimeoutError:
        pytest.fail(f"{what}: no answer in {time.monotonic() - started:.1f} s of the {seconds} s")


def hold_the_lock(database: Database, key: int = TREE_LOCK) -> tuple[Any, Any]:
    """Take an advisory lock in a transaction of its own; give the connection and the lock."""
    connection = database.engine.connect()
    transaction = connection.begin()
    connection.execute(select(func.pg_advisory_xact_lock(key)))
    return connection, transaction


def crossed(
    database: Database, *jobs: Any, key: int = TREE_LOCK, in_order: bool = False
) -> list[Any]:
    """Run the jobs at once while a lock is held, the tree's unless said, then release it.

    Each job waits for the lock, then runs in a transaction of its own; a refusal is its result.
    The results come in the order the jobs ended. ``in_order`` starts each job only once the one
    before waits for the lock, which queues them in the order given: the lock is granted in the
    order it was asked, and so the jobs run in it.
    """
    results: list[Any] = []

    def run(job: Any) -> None:
        try:
            with database.transaction() as session:
                results.append(job(session))
        except ServiceError as refused:
            results.append(refused)

    connection, transaction = hold_the_lock(database, key)
    threads = [threading.Thread(target=run, args=(job,)) for job in jobs]
    for waiting, thread in enumerate(threads, start=1):
        thread.start()
        if in_order:
            wait_for_a_lock(database, waiting)
    for thread in threads:
        thread.join(timeout=1)
    assert all(thread.is_alive() for thread in threads)
    transaction.commit()
    connection.close()
    for thread in threads:
        thread.join(timeout=10)
    assert len(results) == len(jobs)
    return results


def no_active_role_under_a_closed_node(database: Database) -> None:
    """Check that no active role hangs under a deactivated node."""
    with database.transaction() as session:
        left = session.scalars(
            select(ResourceRole.code)
            .join(OrgNode, OrgNode.id == ResourceRole.org_node_id)
            .where(ResourceRole.is_active, ~OrgNode.is_active)
        ).all()
    assert left == []


def node_off(node_id: str, lock_version: int) -> Any:
    """Give a job that deactivates a node at the version given."""
    act = Act(None, utc_now())

    def job(session: Session) -> NodeActivation:
        return set_activation(
            session, UUID(node_id), is_active=False, lock_version=lock_version, act=act
        )

    return job


@pytest.mark.requirement("WF-REF-0080-A")
def test_two_crossed_deactivations_of_a_node_and_of_its_parent_leave_no_role_active(
    witness: Database,
) -> None:
    with witness.transaction() as session:
        parent = read_node(session, UUID(DT), may_change=False).lock_version
        child = read_node(session, UUID(BE_ELEC), may_change=False).lock_version
        versions = {
            code: read_role(session, UUID(each), may_change=False).lock_version
            for code, each in (("ING-ELEC", ING_ELEC), ("TECH-MES", TECH_MES))
        }
    results = crossed(witness, node_off(DT, parent), node_off(BE_ELEC, child))
    # Whichever comes first, the other finds the tree it wrote: the child deactivated with the
    # parent is a version behind (412), or the parent deactivates what the child left.
    assert any(not isinstance(each, ServiceError) for each in results)
    no_active_role_under_a_closed_node(witness)
    with witness.transaction() as session:
        assert session.scalar(select(func.count()).where(ResourceRole.is_active)) == 0
        for code, each in (("ING-ELEC", ING_ELEC), ("TECH-MES", TECH_MES)):
            written = read_role(session, UUID(each), may_change=False).lock_version
            assert written == versions[code] + 1


@pytest.mark.requirement("WF-REF-0080-A")
def test_a_role_reactivated_while_its_node_is_deactivated_does_not_stay_active(
    witness: Database,
) -> None:
    act = Act(None, utc_now())
    with witness.transaction() as session:
        node = read_node(session, UUID(BE_ELEC), may_change=False).lock_version
        automation = read_role(session, UUID(AUTOM), may_change=False).lock_version

    def role_on(session: Session) -> RoleView:
        return set_role_activation(
            session, UUID(AUTOM), is_active=True, lock_version=automation, act=act
        )

    crossed(witness, role_on, node_off(BE_ELEC, node))
    no_active_role_under_a_closed_node(witness)
    with witness.transaction() as session:
        assert read_node(session, UUID(BE_ELEC), may_change=False).is_active is False
        assert read_role(session, UUID(AUTOM), may_change=False).is_active is False


# A role written while a nature or a category changes, under the lock of the natures (WF-REF-0030,
# WF-REF-0040): the role shares it, before the tree and its row, as every change of the cost
# settings takes it before their rows.


def labour_category(database: Database) -> tuple[UUID, UUID]:
    """Create a nature of labour and a category of it, bound by no role; give their identifiers."""
    act = Act(None, utc_now())
    with database.transaction() as session:
        nature = create_cost_type(session, CostTypeDraft("MO2", "Intérim", "labor"), act)
        draft = CostCategoryDraft("INT-1", "Intérim", "642", nature.cost_type_id)
        category = create_cost_category(session, draft, act)
    return nature.cost_type_id, category.cost_category_id


def interim(session: Session, category_id: UUID, admission: CategoryAdmission | None) -> RoleView:
    """Create a role on a category, as the cost settings told of it."""
    draft = RoleDraft(
        "INT",
        "Intérimaire",
        UUID(BE_ELEC),
        category_id,
        admission,
        UUID(STANDARD),
        Decimal(1),
    )
    return create_role(session, draft, Act(None, utc_now()))


def role_job(category_id: UUID) -> Any:
    """Give a job that creates a role on a category, as the API does: the category asked first."""

    def job(session: Session) -> RoleView:
        return interim(session, category_id, category_admission(session, category_id))

    return job


@pytest.mark.requirement("WF-REF-0030-A")
@pytest.mark.parametrize("role_first", [True, False], ids=["role-first", "nature-first"])
def test_a_nature_deactivated_while_a_role_is_created_on_its_category_leaves_a_coherent_state(
    api: ContractClient,
    reference_sessions: ReferenceSessions,
    witness: Database,
    *,
    role_first: bool,
) -> None:
    nature_id, category_id = labour_category(witness)
    act = Act(None, utc_now())

    def nature_off(session: Session) -> object:
        return set_cost_type_activation(
            session, nature_id, is_active=False, lock_version=1, act=act
        )

    # Both wait for the lock of the natures, the one the case says first: the role created first
    # keeps the nature active, its deactivation refused naming the role (US-4100); the nature
    # deactivated first refuses the role.
    jobs = (role_job(category_id), nature_off)
    results = crossed(
        witness, *(jobs if role_first else jobs[::-1]), key=NATURES_LOCK, in_order=True
    )
    refused = [each for each in results if isinstance(each, ServiceError)]
    with witness.transaction() as session:
        bound = category_has_roles(session, [category_id])
    if role_first:
        assert [(each.code, each.params["missing_condition"]) for each in refused] == [
            ("STATE_FORBIDS_OPERATION", "cost_type_without_active_role")
        ]
        assert [each["code"] for each in refused[0].params["resource_roles"]] == ["INT"]
        assert bound == {category_id}
    else:
        assert [(each.code, [(f.pointer, f.code) for f in each.fields]) for each in refused] == [
            ("VALIDATION_FAILED", [("/cost_category_id", "INACTIVE_REFERENCE_OBJECT")])
        ]
        assert bound == frozenset()
    costs = reference_sessions("cost_settings").changing
    natures = api.get("/api/v1/reference/cost-types?include_inactive=true", headers=costs)
    own = next(each for each in natures.json()["items"] if each["code"] == "MO2")
    assert own["is_active"] is role_first
    missing = own["available_commands"][1]["missing_conditions"]
    assert ("cost_type_without_role" in missing) is bool(bound)


def kind_changed(nature_id: UUID) -> Any:
    """Give a job that makes a nature of labour one of provision."""
    act = Act(None, utc_now())

    def job(session: Session) -> object:
        draft = CostTypeDraft("MO2", "Intérim", "provision")
        return update_cost_type(session, nature_id, draft, 1, act)

    return job


def category_moved(category_id: UUID, database: Database) -> Any:
    """Give a job that moves a category of labour under a new nature of provision."""
    act = Act(None, utc_now())
    with database.transaction() as session:
        draft = CostTypeDraft("PROV2", "Provisions", "provision")
        provision = create_cost_type(session, draft, act).cost_type_id

    def job(session: Session) -> object:
        draft = CostCategoryDraft("INT-1", "Intérim", "642", provision)
        return update_cost_category(session, category_id, draft, 1, act)

    return job


@pytest.mark.requirement("WF-REF-0030-A")
@pytest.mark.requirement("WF-REF-0040-A")
@pytest.mark.parametrize(
    ("change", "missing"),
    [("nature", "cost_type_without_role"), ("category", "cost_category_without_role")],
)
def test_a_change_of_kind_waits_for_the_role_being_attached_then_is_refused_for_it(
    witness: Database, change: str, missing: str
) -> None:
    nature_id, category_id = labour_category(witness)
    job = kind_changed(nature_id) if change == "nature" else category_moved(category_id, witness)
    results: list[Any] = []

    def run() -> None:
        try:
            with witness.transaction() as session:
                results.append(job(session))
        except ServiceError as refused:
            results.append(refused)

    other = threading.Thread(target=run)
    with witness.transaction() as session:
        # The role's transaction asks the category first, and holds what it was told: the change
        # waits for it, the role created, until it ends.
        admission = category_admission(session, category_id)
        other.start()
        other.join(timeout=1)
        assert other.is_alive()
        created = interim(session, category_id, admission)
        other.join(timeout=1)
        assert other.is_alive()
    other.join(timeout=10)
    assert len(results) == 1
    refused = results[0]
    assert isinstance(refused, ConflictError)
    assert (refused.code, refused.params["missing_condition"]) == (
        "STATE_FORBIDS_OPERATION",
        missing,
    )
    assert [each["code"] for each in refused.params["resource_roles"]] == [created.code]


@pytest.mark.requirement("WF-REF-0090-A")
def test_a_role_changed_without_its_category_does_not_wait_for_the_natures_but_a_move_does(
    api: ContractClient, reference_sessions: ReferenceSessions, witness: Database
) -> None:
    _, category_id = labour_category(witness)
    headers = reference_sessions("resource_settings").changing
    roles = "/api/v1/reference/resource-roles"
    found = api.get(f"{roles}?include_inactive=true&code=TECH-MES", headers=headers)
    read = found.json()["items"][0]
    kept = {
        **{key: read[key] for key in ("code", "label", "cost_category_id", "calendar_id")},
        # The headcount alone is written, the hours per month being calculated (WF-REF-0100).
        "capacity": {"headcount": read["capacity"]["headcount"]},
        "lock_version": read["lock_version"],
    }
    url = f"{roles}/{read['resource_role_id']}"
    connection, transaction = hold_the_lock(witness, NATURES_LOCK)
    try:
        with ThreadPoolExecutor(1) as other:
            # The lock of the natures is held exclusively: a change that keeps the category does
            # not ask for it, and ends at once.
            renamed = other.submit(
                api.patch, url, headers=headers, json={**kept, "label": "Renommé"}
            )
            assert answer_within(renamed, ANSWER_SECONDS, "rename").status_code == 200
            version = renamed.result().json()["lock_version"]
            # A move to another category asks for it, and waits until it is released.
            moving = {**kept, "cost_category_id": str(category_id), "lock_version": version}
            moved = other.submit(api.patch, url, headers=headers, json=moving)
            wait_for_the_natures_lock_asked(witness)
            assert not moved.done()
            transaction.commit()
            connection.close()
            # The wait is over: the move asked for the lock, was granted it, then reprices.
            wait_for_the_natures_lock_taken(witness)
            answer = answer_within(moved, RECALCULATION_GUARD_SECONDS, "move")
            assert answer.status_code == 200
    finally:
        # A failed assertion must not leave the lock held for the other tests.
        if not connection.closed:
            transaction.rollback()
            connection.close()
    # The role was moved since the version ``kept`` read: a change that keeps the category it now
    # has, on that stale version, is asked as for a move, so it waits for the natures' lock, then
    # is refused (412) and not applied.
    connection, transaction = hold_the_lock(witness, NATURES_LOCK)
    try:
        with ThreadPoolExecutor(1) as other:
            stale = other.submit(
                api.patch,
                url,
                headers=headers,
                json={**kept, "cost_category_id": str(category_id), "label": "Périmé"},
            )
            wait_for_the_natures_lock_asked(witness)
            assert not stale.done()
            transaction.commit()
            connection.close()
            # Refused (412) when the role is locked, before any recalculation: it is quick.
            wait_for_the_natures_lock_taken(witness)
            answer = answer_within(stale, ANSWER_SECONDS, "stale change")
        assert (answer.status_code, answer.json()["code"]) == (412, "STALE_LOCK_VERSION")
    finally:
        if not connection.closed:
            transaction.rollback()
            connection.close()


# A role attached to a calendar while the calendar is deactivated: the attachment shares the row of
# the calendar, which the deactivation locks (``_calendar_fault``). The deactivation takes neither
# the tree nor the reference, so that the two cannot wait for each other in a cycle.


def spare_calendar(database: Database) -> UUID:
    """Create a calendar no role works to and that is not the default; give its identifier."""
    week = WeeklyHours(
        Decimal(8), Decimal(8), Decimal(8), Decimal(8), Decimal(8), Decimal(0), Decimal(0)
    )
    content = CalendarContent("Équipe de nuit", week)
    with database.transaction() as session:
        return create_calendar(session, content, Act(None, utc_now())).calendar_id


def calendar_off(calendar_id: UUID) -> Any:
    """Give a job that deactivates a calendar at the version it is read at."""
    act = Act(None, utc_now())

    def job(session: Session) -> object:
        version = read_calendar(session, calendar_id).lock_version
        return set_calendar_activation(session, calendar_id, version, act, is_active=False)

    return job


def role_on_calendar(calendar_id: UUID) -> Any:
    """Give a job that creates a role working to a calendar, as the API does."""

    def job(session: Session) -> RoleView:
        category = read_role(session, UUID(ING_ELEC), may_change=False).cost_category_id
        draft = RoleDraft(
            "NUIT",
            "De nuit",
            UUID(BE_ELEC),
            category,
            category_admission(session, category),
            calendar_id,
            Decimal(1),
        )
        return create_role(session, draft, Act(None, utc_now()))

    return job


def role_moved_to(calendar_id: UUID) -> Any:
    """Give a job that gives the role ING-ELEC another calendar."""

    def job(session: Session) -> RoleView:
        role = read_role(session, UUID(ING_ELEC), may_change=True)
        change = RoleChange(
            role.code,
            role.label,
            None,
            role.cost_category_id,
            None,
            calendar_id,
            role.capacity.headcount,
        )
        act = Act(None, utc_now())
        return update_role(session, role.resource_role_id, change, role.lock_version, act)

    return job


def crossed_on_a_calendar(database: Database, first: Any, second: Any) -> list[Any]:
    """Run two jobs, the second started once the first has done its writes and not yet ended.

    The first runs in the transaction of the test, which holds what it took; the second, in a
    thread, must wait for it; both end, the first committing, and the results come in that order.
    """
    results: list[Any] = []

    def run() -> None:
        try:
            with database.transaction() as session:
                results.append(second(session))
        except ServiceError as refused:
            results.append(refused)

    other = threading.Thread(target=run)
    try:
        with database.transaction() as session:
            results.append(first(session))
            other.start()
            other.join(timeout=1)
            assert other.is_alive()
    finally:
        other.join(timeout=10)
    assert not other.is_alive()
    assert len(results) == 2
    return results


@pytest.mark.requirement("WF-REF-0010-A")
def test_a_role_created_on_a_calendar_makes_its_crossed_deactivation_refuse_naming_it(
    witness: Database,
) -> None:
    calendar_id = spare_calendar(witness)
    created, refused = crossed_on_a_calendar(
        witness, role_on_calendar(calendar_id), calendar_off(calendar_id)
    )
    assert isinstance(refused, ConflictError)
    assert refused.params["missing_condition"] == "calendar_without_active_role"
    assert [each["code"] for each in refused.params["resource_roles"]] == [created.code]
    with witness.transaction() as session:
        assert read_calendar(session, calendar_id).is_active is True


@pytest.mark.requirement("WF-REF-0010-A")
def test_a_calendar_deactivated_first_refuses_the_role_created_on_it_crossed(
    witness: Database,
) -> None:
    calendar_id = spare_calendar(witness)
    _, refused = crossed_on_a_calendar(
        witness, calendar_off(calendar_id), role_on_calendar(calendar_id)
    )
    assert isinstance(refused, ServiceError)
    assert [(f.pointer, f.code) for f in refused.fields] == [
        ("/calendar_id", "INACTIVE_REFERENCE_OBJECT")
    ]
    with witness.transaction() as session:
        assert read_calendar(session, calendar_id).is_active is False
        assert session.scalar(select(func.count()).where(ResourceRole.code == "NUIT")) == 0


@pytest.mark.requirement("WF-REF-0010-A")
def test_a_role_moved_to_a_calendar_makes_its_crossed_deactivation_refuse_naming_it(
    witness: Database,
) -> None:
    calendar_id = spare_calendar(witness)
    moved, refused = crossed_on_a_calendar(
        witness, role_moved_to(calendar_id), calendar_off(calendar_id)
    )
    assert isinstance(refused, ConflictError)
    assert refused.params["missing_condition"] == "calendar_without_active_role"
    assert [each["code"] for each in refused.params["resource_roles"]] == [moved.code]


@pytest.mark.requirement("WF-REF-0010-A")
def test_a_calendar_deactivated_first_refuses_the_role_moved_to_it_crossed(
    witness: Database,
) -> None:
    calendar_id = spare_calendar(witness)
    _, refused = crossed_on_a_calendar(
        witness, calendar_off(calendar_id), role_moved_to(calendar_id)
    )
    assert isinstance(refused, ServiceError)
    assert [(f.pointer, f.code) for f in refused.fields] == [
        ("/calendar_id", "INACTIVE_REFERENCE_OBJECT")
    ]
    with witness.transaction() as session:
        assert read_role(session, UUID(ING_ELEC), may_change=False).calendar_id == UUID(STANDARD)
