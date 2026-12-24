# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A creation of a project takes a set of partitions the worker made in advance (US-2830/L4).

The creation of a project made its partitions itself, which locks the tables their keys bind: a
marking held it until it committed, or refused it (#4735). WF-ARC-0090-A — « Le marquage d'une
révision de dix mille objets n'immobilise aucune requête au-delà de la création de la tâche » —
is held of every request, the creation of a project included (decision of 2026-11-23): the
creation takes a set of the reserve with no DDL while a worker holds a marking, or an application
of an import, open; the worker fills the reserve once the marking is committed; with the reserve
empty, the creation makes its partitions as before, and waits; two creations take two sets.

The worker holds its task open by a handler that does the work of the platform's, then waits
before it returns, its transaction not committed.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any, Final, cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from imports_trial import TrialFormat, analysed, apply, import_worker, stand_in, stored
from merges_support import AT_ONCE
from opening_support import opened_revision
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from psycopg.errors import LockNotAvailable
from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import OperationalError
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.projects.interface import (
    count_projects,
    fill_partition_reserve,
    partition_reserve_short,
    take_partitions,
)
from waterfall.core.projects.tables import PartitionReserve
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.settings import ReserveSettings
from waterfall.platform.tasks import BackgroundTask, RetriedError, Task, TaskHandler
from waterfall.worker import partition_reserve
from waterfall.worker.exchanges import ImportTasks
from waterfall.worker.inventory import counted
from waterfall.worker.marking import mark
from waterfall.worker.partition_reserve import ReserveTask
from waterfall.worker.runner import Worker
from waterfall.worker.schedule import Planned, deposit_due, reserve_short

if TYPE_CHECKING:
    from collections.abc import Mapping

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

SIZE = 3
# What the filling asks of the database, as a refusal names it.
STATEMENT = "SELECT reserve_project_partitions()"
FILLING: Final = "partition_reserve"
# The tables partitioned by the identifier of a project, as the functions of the partitions read
# them (migrations 0026 and 0055).
PARENTS = text(
    "SELECT count(*) FROM pg_partitioned_table AS partitioned "
    "JOIN pg_class AS parent ON parent.oid = partitioned.partrelid "
    "JOIN pg_attribute AS key "
    "ON key.attrelid = partitioned.partrelid AND key.attnum = partitioned.partattrs[0] "
    "WHERE parent.relnamespace = 'public'::regnamespace AND NOT parent.relispartition "
    "AND key.attname = 'project_id'"
)
# The partitions of a project, attached, by the suffix of their names.
PARTITIONS = text(
    "SELECT count(*) FROM pg_inherits JOIN pg_class AS child ON child.oid = inhrelid "
    "WHERE child.relname LIKE '%\\_p\\_' || :suffix"
)


@pytest.fixture
def services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give the services of the API on the database, the queue and the bucket of the test."""
    return Services(
        database, keycloak, KeycloakAdmin(keycloak, realm_settings), queue, backups_bucket
    )


@pytest.fixture
def api(contract: OpenAPI, services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    return ContractClient(TestClient(create_app(services), raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def trial(monkeypatch: pytest.MonkeyPatch) -> TrialFormat:
    """Make the format of the remaining to commit act as the format of the tests, for the test."""
    return stand_in(monkeypatch, "remaining", TrialFormat())


class Held:
    """A handler that does the work of another, then waits, its transaction open, until released."""

    def __init__(self, handler: TaskHandler) -> None:
        self.handler = handler
        self.done = threading.Event()
        self.released = threading.Event()

    def __call__(self, session: Session, task: Task) -> Mapping[str, Any] | None:
        """Do the work, written but not committed, and wait to be released."""
        result = self.handler(session, task)
        session.flush()
        self.done.set()
        assert self.released.wait(timeout=30)
        return result


def filled(database: Database, size: int = SIZE) -> list[UUID]:
    """Fill the reserve as the task of the worker does; give its sets in the order of the taking."""
    with database.transaction() as session:
        fill_partition_reserve(session, size)
    return reserved(database)


def reserved(database: Database) -> list[UUID]:
    """Give the sets of the reserve, in the order they are taken."""
    with database.transaction() as session:
        ordered = select(PartitionReserve.id).order_by(
            PartitionReserve.reserved_at, PartitionReserve.id
        )
        return list(session.scalars(ordered))


def whole(owner: Engine, project_id: UUID) -> bool:
    """Tell whether a project has its partition in every table partitioned by its identifier."""
    with owner.connect() as connection:
        parents = connection.scalar(PARENTS)
        held = connection.scalar(PARTITIONS, {"suffix": project_id.hex})
    return bool(parents) and held == parents


def fillings(database: Database) -> list[tuple[str, UUID | None]]:
    """Give the tasks of the filling: their state and their requester."""
    with database.transaction() as session:
        rows = session.execute(
            select(BackgroundTask.status, BackgroundTask.requested_by).where(
                BackgroundTask.kind == FILLING
            )
        )
        return [(status, requester) for status, requester in rows]


def created(api: ContractClient, stage: Scene, label: str = "Extension") -> Any:
    """Ask for the creation of a project, as the manager of the stage does; give the answer."""
    return api.post(PROJECTS, headers=stage.manager.headers, json={"label": label})


def marking_held(api: ContractClient, stage: Scene) -> None:
    """Open the current revision of the project of the stage and ask for its marking."""
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions"
    revision = opened_revision(api, path, stage.manager.headers)
    sent = {"version_name": "v1.0", "lock_version": revision["lock_version"]}
    marking = f"{path}/{revision['revision_id']}/mark"
    asked = api.post(marking, headers=stage.manager.headers, json=sent)
    assert asked.status_code == 202, asked.text


def a_task() -> Task:
    """Give a task of the filling as the worker hands it to its handler."""
    return Task(uuid4(), FILLING, {}, None, "reserve", 1)


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_project_is_created_while_the_worker_holds_a_marking_open(
    api: ContractClient, stage: Scene, database: Database, queue: TaskQueue
) -> None:
    # « Le marquage d'une révision de dix mille objets n'immobilise aucune requête au-delà de la
    # création de la tâche », the creation of a project included (#4735): the worker has marked,
    # its transaction is open, and a project is created at once — the first set of the reserve,
    # under its identifier — with a filling asked of the worker, for the platform.
    sets = filled(database)
    marking_held(api, stage)
    held = Held(mark)
    queue.prepare()
    worker = Worker(database, queue, {"revision_mark": held}, "worker", AT_ONCE)
    with ThreadPoolExecutor(1) as others:
        marking = others.submit(worker.step)
        assert held.done.wait(timeout=30)
        try:
            answer = created(api, stage)
            assert answer.status_code == 201, answer.text
            assert not marking.done()
        finally:
            held.released.set()
        assert marking.result(timeout=30)
    assert UUID(answer.json()["project_id"]) == sets[0]
    assert reserved(database) == sets[1:]
    assert whole(stage.owner, sets[0])
    assert fillings(database) == [("queued", None)]


@pytest.mark.requirement("WF-ARC-0090-A")
@pytest.mark.usefixtures("trial")
def test_a_project_is_created_while_the_worker_holds_the_application_of_an_import_open(
    api: ContractClient,
    stage: Scene,
    database: Database,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> None:
    # The same while an import is applied: the worker has written the tasks of the file in the
    # project, nodes and tasks the keys of a partition bind, and its transaction is open.
    found = analysed(api, stage, import_worker(database, queue, backups_bucket))
    assert apply(api, stage, found["import_id"]).status_code == 202
    sets = filled(database)
    held = Held(ImportTasks(backups_bucket).apply)
    worker = Worker(database, queue, {"import_apply": held}, "worker", AT_ONCE)
    with ThreadPoolExecutor(1) as others:
        applying = others.submit(worker.step)
        assert held.done.wait(timeout=30)
        try:
            answer = created(api, stage)
            assert answer.status_code == 201, answer.text
            assert not applying.done()
        finally:
            held.released.set()
        assert applying.result(timeout=30)
    assert UUID(answer.json()["project_id"]) == sets[0]
    assert stored(database, found["import_id"]).status == "applied"


@pytest.mark.requirement("WF-ARC-0090-A")
def test_the_reserve_is_filled_once_the_marking_is_committed(
    api: ContractClient, stage: Scene, database: Database, queue: TaskQueue
) -> None:
    # It is the worker that waits for the marking, never a request: the filling makes no set while
    # the marking is open, and makes them all once it is committed.
    marking_held(api, stage)
    held = Held(mark)
    queue.prepare()
    worker = Worker(database, queue, {"revision_mark": held}, "worker", AT_ONCE)

    def filling() -> Mapping[str, Any]:
        with database.transaction() as session:
            return ReserveTask(SIZE)(session, a_task())

    with ThreadPoolExecutor(2) as others:
        marking = others.submit(worker.step)
        assert held.done.wait(timeout=30)
        try:
            made = others.submit(filling)
            time.sleep(1)
            assert not made.done()
            assert reserved(database) == []
        finally:
            held.released.set()
        assert marking.result(timeout=30)
        assert made.result(timeout=30) == {"made": SIZE}
    sets = reserved(database)
    assert len(sets) == SIZE
    assert all(whole(stage.owner, each) for each in sets)


@pytest.mark.requirement("WF-ARC-0090-A")
def test_with_the_reserve_empty_the_creation_makes_its_partitions_and_waits_for_the_marking(
    api: ContractClient, stage: Scene, database: Database, queue: TaskQueue
) -> None:
    # The limit the documentation of operation states: the reserve empty, the creation makes its
    # partitions itself, as before — it waits for a marking that runs, and is created once it is
    # committed —, and asks no filling of the worker, the schedule doing it.
    marking_held(api, stage)
    held = Held(mark)
    queue.prepare()
    worker = Worker(database, queue, {"revision_mark": held}, "worker", AT_ONCE)
    with ThreadPoolExecutor(2) as others:
        marking = others.submit(worker.step)
        assert held.done.wait(timeout=30)
        try:
            creation = others.submit(created, api, stage)
            time.sleep(1)
            assert not creation.done()
        finally:
            held.released.set()
        assert marking.result(timeout=30)
        answer = creation.result(timeout=30)
    assert answer.status_code == 201, answer.text
    assert whole(stage.owner, UUID(answer.json()["project_id"]))
    assert reserved(database) == []
    assert fillings(database) == []


@pytest.mark.requirement("WF-ARC-0090-A")
def test_two_creations_together_take_two_sets_each_whole(
    api: ContractClient, stage: Scene, database: Database
) -> None:
    # Two creations at once: the first holds its set until it commits, and the second takes
    # another, without waiting for it. Each project has all its partitions. Before, a set in
    # reserve is no project: the count of a backup's manifest does not see it.
    first, second = filled(database, 2)
    with database.transaction() as session:
        assert count_projects(session) == 1
    with database.transaction() as holding:
        assert take_partitions(holding) == first
        answer = created(api, stage)
        assert answer.status_code == 201, answer.text
        assert UUID(answer.json()["project_id"]) == second
    assert reserved(database) == []
    assert whole(stage.owner, first)
    assert whole(stage.owner, second)


@pytest.mark.story("US-2830")
def test_a_set_that_lacks_a_partition_is_never_taken(database: Database, owner: Engine) -> None:
    # Propre à l'US (notes de réalisation) : a set is taken whole or not at all — a table a later
    # migration partitions without making the partition of the sets in reserve makes no project
    # that lacks it: the creation makes its own partitions.
    (lacking,) = filled(database, 1)
    with owner.begin() as connection:
        connection.execute(text(f'DROP TABLE "revision_rate_p_{lacking.hex}"'))
    with database.transaction() as session:
        assert take_partitions(session) is None
    assert reserved(database) == [lacking]


@pytest.mark.story("US-2830")
def test_the_filling_makes_whole_again_the_sets_that_lack_a_partition(
    database: Database, owner: Engine
) -> None:
    # Propre à l'US : a set that lacks a partition does not count as a set of the reserve — the
    # reserve is short, the filling makes the partition it lacks, and it is whole again — and the
    # creation takes a whole set, never falls back for lack of one.
    sets, lacking = made_whole_again(database, owner)
    assert all(whole(owner, each) for each in sets)
    with database.transaction() as session:
        assert not partition_reserve_short(session, SIZE)
        taken = take_partitions(session)
    assert taken == lacking


def made_whole_again(database: Database, owner: Engine) -> tuple[list[UUID], UUID]:
    """Fill the reserve, drop a partition of its first set, fill again; give the sets and it."""
    sets = filled(database)
    lacking = sets[0]
    with owner.begin() as connection:
        connection.execute(text(f'DROP TABLE "revision_rate_p_{lacking.hex}"'))
    with database.transaction() as session:
        assert partition_reserve_short(session, SIZE)
    assert filled(database) == sets
    return sets, lacking


@pytest.mark.story("US-4780")
def test_the_partition_made_again_bears_the_triggers_and_constraints_of_a_set_made_whole_at_once(
    database: Database, owner: Engine
) -> None:
    # #5052: the partition the filling makes again is shaped as that of a set made whole at once.
    sets, lacking = made_whole_again(database, owner)
    assert shape(owner, lacking) == shape(owner, sets[1])


# What a partition bears, the identifier of its set and the numbers PostgreSQL draws taken out: its
# constraints, its own and those of the keys that name it, each by the constraint of the parent it
# is the clone of; and its triggers, of which those of the keys.
# ``_p_<hex>`` and numeric suffixes are normalised, PostgreSQL numbering the names: the comparison
# does not see them.
UNNUMBERED = r"regexp_replace(regexp_replace({}, '_p_[0-9a-f]+', '_p_*', 'g'), '_[0-9]+$', '')"
SHAPE = text(
    "SELECT 'constraint', c.contype::text, "
    + UNNUMBERED.format("coalesce(cloned.conname, c.conname)")
    + ", "
    + UNNUMBERED.format("CASE WHEN c.conrelid = 0 THEN '' ELSE c.conrelid::regclass::text END")
    + ", "
    + UNNUMBERED.format("CASE WHEN c.confrelid = 0 THEN '' ELSE c.confrelid::regclass::text END")
    + ", "
    + UNNUMBERED.format("pg_get_constraintdef(c.oid)")
    + ", c.convalidated::text "
    "FROM pg_constraint AS c LEFT JOIN pg_constraint AS cloned ON cloned.oid = c.conparentid "
    "WHERE c.conrelid = to_regclass(:partition) OR c.confrelid = to_regclass(:partition) "
    "UNION ALL "
    "SELECT 'trigger', "
    + UNNUMBERED.format("t.tgname")
    + ", t.tgfoid::regprocedure::text, t.tgtype::text, t.tgenabled::text, "
    + UNNUMBERED.format("coalesce(cloned.conname, c.conname, '')")
    + ", t.tgisinternal::text "
    "FROM pg_trigger AS t LEFT JOIN pg_constraint AS c ON c.oid = t.tgconstraint "
    "LEFT JOIN pg_constraint AS cloned ON cloned.oid = c.conparentid "
    "WHERE t.tgrelid = to_regclass(:partition)"
)
# The tables partitioned by the identifier of a project, by their names.
PARENT_NAMES = text(
    "SELECT parent.relname FROM pg_partitioned_table AS partitioned "
    "JOIN pg_class AS parent ON parent.oid = partitioned.partrelid "
    "JOIN pg_attribute AS key "
    "ON key.attrelid = partitioned.partrelid AND key.attnum = partitioned.partattrs[0] "
    "WHERE parent.relnamespace = 'public'::regnamespace AND NOT parent.relispartition "
    "AND key.attname = 'project_id' ORDER BY parent.relname"
)
# The keys between two of them, the referencing table and the referenced one.
KEYS_BETWEEN_PARENTS = text(
    "SELECT key.conrelid::regclass::text, key.confrelid::regclass::text FROM pg_constraint AS key "
    "WHERE key.contype = 'f' AND key.conparentid = 0 "
    "AND key.conrelid IN (SELECT partrelid FROM pg_partitioned_table) "
    "AND key.confrelid IN (SELECT partrelid FROM pg_partitioned_table)"
)


def shape(owner: Engine, set_id: UUID) -> dict[str, list[tuple[str, ...]]]:
    """Give what each partition of a set bears, by its parent: constraints and triggers."""
    with owner.connect() as connection:
        parents = list(connection.scalars(PARENT_NAMES))
        return {
            parent: sorted(
                tuple(row)
                for row in connection.execute(SHAPE, {"partition": f"{parent}_p_{set_id.hex}"})
            )
            for parent in parents
        }


def lose(owner: Engine, set_id: UUID, *parents: str) -> None:
    """Take out of a set its partitions of the parents named, each detached first, then dropped.

    A partition a key names is dropped only once detached, as the descent of 0055 does.
    """
    with owner.begin() as connection:
        for parent in parents:
            partition = f"{parent}_p_{set_id.hex}"
            connection.execute(text(f'ALTER TABLE "{parent}" DETACH PARTITION "{partition}"'))
            connection.execute(text(f'DROP TABLE "{partition}"'))


def bounded(session: Session) -> None:
    """Let the transaction of ``session`` wait two seconds at most for a lock."""
    session.execute(text("SET LOCAL lock_timeout = '2s'"))


@pytest.mark.story("US-4780")
def test_a_set_the_filling_makes_whole_is_taken_only_once_the_filling_has_committed(
    database: Database, owner: Engine
) -> None:
    # #5052: a set lacks a partition, and a filling makes it whole, its transaction open. A creation
    # that takes a set meanwhile does not wait for the filling, and does not take that set, whose
    # partition it does not see yet: it takes the next whole one, and another creation none. Once
    # the filling has committed, the set is whole, and taken.
    first, second = filled(database, 2)
    lose(owner, first, "revision_rate")
    with database.transaction() as filling:
        assert fill_partition_reserve(filling, 2) == 0
        assert filling.scalar(select(func.project_partition_set_whole(first)))
        with database.transaction() as taking:
            bounded(taking)
            assert taking.scalar(select(func.project_partition_set_whole(first))) is False
            assert take_partitions(taking) == second
            with database.transaction() as other:
                bounded(other)
                assert take_partitions(other) is None
    assert reserved(database) == [first]
    assert whole(owner, first)
    with database.transaction() as taking:
        assert take_partitions(taking) == first
    assert reserved(database) == []


@pytest.mark.story("US-4780")
def test_the_filling_makes_whole_sets_that_lack_partitions_of_several_parents_a_key_between_them(
    database: Database, owner: Engine
) -> None:
    # #5052: two sets lack partitions of several parents, among them two partitioned tables a key
    # binds — ``task_link_conflict`` names a link of ``task_link`` —: the first lacks the referenced
    # partition alone, whose referencing one stays, the second both, and a third parent. The
    # filling makes them whole, makes no other set, and each partition made again bears the
    # constraints and the triggers of that of the set left whole, the key's on both sides included.
    with owner.connect() as connection:
        keys = {tuple(row) for row in connection.execute(KEYS_BETWEEN_PARENTS)}
    assert ("task_link_conflict", "task_link") in keys
    first, second, untouched = filled(database)
    lose(owner, first, "task_link", "revision_rate")
    lose(owner, second, "task_link_conflict", "task_link", "risk_review")
    assert not whole(owner, first)
    assert not whole(owner, second)
    with database.transaction() as session:
        assert partition_reserve_short(session, SIZE)
    assert filled(database) == [first, second, untouched]
    expected = shape(owner, untouched)
    referenced = [row for row in expected["task_link"] if row[:2] == ("constraint", "f")]
    assert any(row[3] == "task_link_conflict" for row in referenced)
    assert ("trigger", "task_link_refuse_truncate") in {row[:2] for row in expected["task_link"]}
    assert shape(owner, first) == expected
    assert shape(owner, second) == expected
    with database.transaction() as session:
        assert not partition_reserve_short(session, SIZE)


@pytest.mark.requirement("WF-ARC-0090-A")
def test_making_a_set_whole_holds_no_reading_and_no_writer_while_a_writer_holds_a_parent(
    database: Database, owner: Engine
) -> None:
    # « Le marquage d'une révision de dix mille objets n'immobilise aucune requête au-delà de la
    # création de la tâche » : a writer holds ``node`` (a marking, an import), and a set lacks a
    # partition. The filling asks no lock it would wait for: a reading of ``node`` passes at once,
    # the writer locks another parent without waiting nor being the victim of a deadlock, and the
    # filling makes the set whole once the writer has committed.
    sets = filled(database)
    lacking = sets[0]
    with owner.begin() as connection:
        connection.execute(text(f'DROP TABLE "revision_rate_p_{lacking.hex}"'))

    def filling() -> Mapping[str, Any]:
        with database.transaction() as session:
            return ReserveTask(SIZE)(session, a_task())

    with ThreadPoolExecutor(1) as others, owner.connect() as writer:
        with writer.begin():
            writer.execute(text("SET LOCAL lock_timeout = '2s'"))
            writer.execute(text("LOCK TABLE node IN ROW EXCLUSIVE MODE"))
            made = others.submit(filling)
            time.sleep(0.5)
            with owner.begin() as reader:
                reader.execute(text("SET LOCAL lock_timeout = '1s'"))
                assert reader.scalar(text("SELECT count(*) FROM node")) is not None
            writer.execute(text("LOCK TABLE cost_structure IN ROW EXCLUSIVE MODE"))
            assert not made.done()
        assert made.result(timeout=30) == {"made": 0}
    assert reserved(database) == sets
    assert whole(owner, lacking)


@pytest.mark.story("US-2830")
def test_a_reserve_of_size_nought_is_inhibited(database: Database) -> None:
    # Propre à l'US : the operator may set the size to nought: the filling does nothing, the taking
    # finds none, every creation makes its own partitions; a negative size is refused.
    assert ReserveSettings(database_url=SecretStr("postgresql://x"), partition_reserve_size=0)
    with pytest.raises(ValidationError):
        ReserveSettings(database_url=SecretStr("postgresql://x"), partition_reserve_size=-1)
    assert filled(database, 0) == []
    with database.transaction() as session:
        assert take_partitions(session) is None
        assert not partition_reserve_short(session, 0)


@pytest.mark.requirement("WF-ARC-0090-A")
def test_a_set_in_reserve_is_counted_by_no_list_and_no_inventory(
    api: ContractClient, stage: Scene, database: Database
) -> None:
    # « Un jeu en réserve n'est pas un projet » : neither the list of the projects nor the inventory
    # a backup writes in its manifest, and its test counts again, sees the sets in reserve.
    listed = api.get(PROJECTS, headers=stage.manager.headers)
    assert listed.status_code == 200, listed.text
    filled(database)
    assert api.get(PROJECTS, headers=stage.manager.headers).json() == listed.json()
    with database.transaction() as session:
        assert counted(session, 0, []).projects == count_projects(session) == 1


@pytest.mark.story("US-2830")
def test_the_filling_makes_what_the_reserve_lacks_and_is_due_while_it_is_short(
    database: Database, queue: TaskQueue
) -> None:
    # Propre à l'US : the size of the reserve is an operating parameter, three sets; the filling
    # makes what the reserve lacks, nothing once it is full, and the schedule deposits it, for the
    # platform, only while the reserve holds fewer.
    plan = (Planned(FILLING, reserve_short(SIZE)),)
    with logging_context(correlation_id="schedule"):
        assert deposit_due(database, queue, plan) == [FILLING]
    with database.transaction() as session:
        assert ReserveTask(SIZE)(session, a_task()) == {"made": SIZE}
        assert ReserveTask(SIZE)(session, a_task()) == {"made": 0}
        assert not partition_reserve_short(session, SIZE)
        assert partition_reserve_short(session, SIZE + 1)
    with database.transaction() as session:
        session.execute(
            update(BackgroundTask)
            .where(BackgroundTask.kind == FILLING)
            .values(status="succeeded", progress=100, finished_at=BackgroundTask.submitted_at)
        )
    with logging_context(correlation_id="schedule"):
        assert deposit_due(database, queue, plan) == []
    assert fillings(database) == [("succeeded", None)]


@pytest.mark.story("US-2830")
def test_a_filling_that_finds_the_locks_held_is_taken_again_and_no_other_error_is(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Propre à l'US : the creation of partitions gives up after ten seconds of locks held by a
    # marking (lock_not_available): the filling is then left to run again (RetriedError), the
    # sets it made undone; any other error of the database stays the error it is.
    def refused(cause: Exception) -> None:
        def fill(_session: Session, _size: int) -> int:
            raise OperationalError(STATEMENT, {}, cause)

        monkeypatch.setattr(partition_reserve.projects_interface, "fill_partition_reserve", fill)

    unused = cast("Session", None)
    refused(LockNotAvailable("could not obtain lock"))
    with pytest.raises(RetriedError) as stalled:
        ReserveTask(SIZE)(unused, a_task())
    assert isinstance(stalled.value.cause, OperationalError)
    refused(RuntimeError("other"))
    with pytest.raises(OperationalError):
        ReserveTask(SIZE)(unused, a_task())
