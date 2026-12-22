# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the registries of the own estimates act (EP-30, US-3070/L1).

Details of the realization which reprise no Vérif: the parts of a recomposition and of a pruning run
stage by stage whatever the order of their registration, after the planning's and the estimate's
(US-3070/L4, L5); what is done before a marking — by the
task ``revision_mark`` the worker runs, and by the loader of the witness —, and before the merge of
an amendment by the worker, sees the revision the task marks still current — for a merge without a
current revision, the one it opens — and stops the task, nothing written, when it refuses; the mode
of a merge is the amendment's unless one is asked; the state of an own estimate read from its row.
"""

from contextlib import ExitStack
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from amendments_support import opened_amendment
from merges_support import (
    AT_ONCE,
    client,
    copy_of,
    costed_project,
    merged,
    project_of,
    revision_of,
    structure_row,
    task_of,
)
from nodes_support import mark
from own_estimates_support import pruned_risk, risk_differential
from projects_support import PROJECTS
from risks_support import MAKING, Risks
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from waterfall.core.planning.tables import Node
from waterfall.core.revisions.interface import (
    AMENDMENT_MERGE,
    MERGE_MODES,
    OCCURRENCE_MERGE,
    Abandonment,
    BeforeMarking,
    OwnEstimateComposing,
    OwnEstimatePruning,
    StructureMerging,
    abandonments_of,
    compose_parts,
    load_marking,
    open_recomposition,
    own_estimate_state_of,
    prune_parts,
    record_abandonments,
    register_before_marking,
    register_compose,
    register_prune,
)
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError
from waterfall.platform.logs import logging_context
from waterfall.worker.marking import mark as mark_task
from waterfall.worker.merge import merge
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from collections.abc import Callable

    from openapi_core import OpenAPI
    from realm import TestRealm
    from risks_support import Costed
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings


@pytest.fixture
def api(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
) -> ContractClient:
    """Give a client of the application that deposits its tasks in the queue of the test."""
    return client(contract, database, keycloak, realm_settings, queue)


@pytest.fixture
def worker(database: Database, queue: TaskQueue) -> Worker:
    """Give a worker on the queue of the test that runs the markings and the merges."""
    queue.prepare()
    tasks = {"structure_merge": merge, "revision_mark": mark_task}
    return Worker(database, queue, tasks, "worker", AT_ONCE)


@pytest.fixture
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed_project(api, owner, database, realm)


# A frame whose parts read nothing of it: the registries hand it on as it is.
FRAME: Any = object()


def test_the_parts_of_a_recomposition_run_stage_by_stage_after_those_of_the_modules(
    api: ContractClient, project: Costed
) -> None:
    # The parts a test registers run after those of the planning and of the estimate (US-3070/L5),
    # stage by stage whatever the order of their registration: a part of the end registered before
    # a part of the nodes runs after it, and the parts of a stage in the order of their
    # registration, the base already copied by the planning's. Withdrawn, a part runs no more.
    risk = pruned_risk(project)
    opened = UUID(Risks(api, project).revision()["revision_id"])
    ran: list[tuple[str, int]] = []

    def composing(name: str) -> Callable[[OwnEstimateComposing], None]:
        def part(given: OwnEstimateComposing) -> None:
            copied = given.session.scalar(
                select(func.count()).select_from(Node).where(Node.structure_id == given.base_id)
            )
            ran.append((name, copied or 0))

        return part

    with ExitStack() as registered, Session(project.stage.owner) as session:
        copy = session.scalar(
            select(CostStructure.id).where(
                CostStructure.revision_id == opened, CostStructure.risk_id == risk.risk_id
            )
        )
        assert copy is not None
        frame = open_recomposition(
            session, (project.project_id, opened, copy), Act(None, utc_now())
        )
        registered.callback(register_compose("end", composing("end")))
        registered.callback(register_compose("nodes", composing("tasks")))
        registered.callback(register_compose("nodes", composing("lines")))
        compose_parts(frame)
        assert [name for name, _ in ran] == ["tasks", "lines", "end"]
        assert all(copied > 0 for _, copied in ran)
        session.rollback()
    ran.clear()
    with Session(project.stage.owner) as session:
        frame = open_recomposition(
            session, (project.project_id, opened, copy), Act(None, utc_now())
        )
        compose_parts(frame)
        session.rollback()
    assert ran == []


def test_the_parts_of_a_pruning_run_stage_by_stage_after_those_of_the_modules(
    project: Costed,
) -> None:
    # The parts a test registers run after those of the planning and of the estimate (US-3070/L4),
    # stage by stage whatever the order of their registration; the pruning gives what every part
    # abandons, each once, in the order told: the task the own estimate abandons first.
    risk = risk_differential(project)
    assert risk.base_id is not None
    ran: list[str] = []
    lineage, link = uuid4(), (uuid4(), uuid4())

    def pruning(name: str, *abandoned: Abandonment) -> Callable[[OwnEstimatePruning], None]:
        def part(given: OwnEstimatePruning) -> None:
            ran.append(name)
            given.abandoned.extend(abandoned)

        return part

    with ExitStack() as registered, Session(project.stage.owner) as session:
        frame = OwnEstimatePruning(
            session,
            project.project_id,
            project.revision_id,
            risk.structure_id,
            risk.base_id,
            Act(None, utc_now()),
        )
        registered.callback(register_prune("pruned", pruning("deleted")))
        registered.callback(register_prune("kept", pruning("tasks", Abandonment(lineage))))
        registered.callback(
            register_prune("kept", pruning("links", Abandonment(link=link), Abandonment(lineage)))
        )
        found = prune_parts(frame)
        abandoned = session.scalar(select(Node.lineage_id).where(Node.id == project.tasks[MAKING]))
    assert ran == ["tasks", "links", "deleted"]
    assert found == (Abandonment(abandoned), Abandonment(lineage), Abandonment(link=link))


@pytest.mark.parametrize(
    "named", [{}, {"lineage_id": uuid4(), "link": (uuid4(), uuid4())}], ids=["none", "both"]
)
def test_an_abandonment_names_a_node_or_a_link(named: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="a node or a link"):
        Abandonment(**named)


def test_the_state_of_an_own_estimate_is_read_from_its_row() -> None:
    # Whole and up to date while the main structure bears the counter it retained; pruned as its
    # row says, naming a revision or its base (US-4890); consumed once merged. A structure of
    # another kind has none.
    risk, revision = uuid4(), uuid4()
    row = CostStructure(
        id=uuid4(), kind="risk", risk_id=risk, main_lock_version=4, is_merged=False, pruned=False
    )
    found = own_estimate_state_of(row, 4)
    assert (found.whole, found.up_to_date, found.consumed) == (True, True, False)
    row.pruned, row.pruned_revision_id, row.is_merged = True, revision, True
    found = own_estimate_state_of(row, 5)
    assert (found.pruned, found.pruned_revision_id, found.up_to_date, found.consumed) == (
        True,
        revision,
        False,
        True,
    )
    with pytest.raises(ValueError, match="no own estimate"):
        own_estimate_state_of(CostStructure(id=uuid4(), kind="amendment"), 4)


def test_a_merge_is_the_merge_of_an_amendment_unless_its_mode_says_an_occurrence() -> None:
    merging = StructureMerging(FRAME, uuid4(), uuid4(), uuid4(), uuid4(), FRAME, applying=False)
    assert merging.mode == AMENDMENT_MERGE
    assert MERGE_MODES == (AMENDMENT_MERGE, OCCURRENCE_MERGE) == ("amendment", "occurrence")


def _status(session: Session, revision_id: UUID) -> str | None:
    return session.scalar(select(Revision.status).where(Revision.id == revision_id))


# What a module is told before a marking: the project, the revision, the amendment merged, and the
# status of the revision as the transaction of the task reads it.
type Told = tuple[UUID, UUID, UUID | None, str | None]


def _noting(told: list[Told]) -> Callable[[BeforeMarking], None]:
    """Give a module that notes what it is told before a marking."""

    def update(before: BeforeMarking) -> None:
        status = _status(before.session, before.revision_id)
        told.append((before.project_id, before.revision_id, before.merged, status))

    return update


def _refuse(_: BeforeMarking) -> None:
    # A condition of the contract (``CommandCondition``), which ``ProblemParams`` types (#4465).
    raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": "risk_not_occurred"})


def _mark_asked(api: ContractClient, project: Costed) -> Any:
    """Ask the marking of the current revision, as its manager does; give the answer."""
    revision = revision_of(api, project, project.revision_id)
    path = f"{PROJECTS}/{project.project_id}/revisions/{project.revision_id}/mark"
    sent = {"version_name": "v1.0", "lock_version": revision["lock_version"]}
    return api.post(path, headers=project.stage.manager.headers, json=sent)


def _revisions_counted(project: Costed) -> int | None:
    with project.stage.database.transaction() as session:
        return session.scalar(
            select(func.count())
            .select_from(Revision)
            .where(Revision.project_id == project.project_id)
        )


def test_the_task_of_a_marking_tells_what_is_done_before_it_the_revision_still_current(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # The worker, running the task ``revision_mark``, tells the modules registered before the
    # marking writes, the revision still current, no amendment named; then it marks.
    told: list[Told] = []
    with ExitStack() as registered:
        registered.callback(register_before_marking(_noting(told)))
        answer = _mark_asked(api, project)
        assert worker.step()
    assert task_of(api, project, answer)["status"] == "succeeded"
    assert told == [(project.project_id, project.revision_id, None, "draft")]
    assert revision_of(api, project, project.revision_id)["status"] == "marked"


def test_a_refusal_before_the_task_of_a_marking_fails_it_with_its_code_the_revision_current(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # A module that refuses fails the task with its code: the revision stays current.
    with ExitStack() as registered:
        registered.callback(register_before_marking(_refuse))
        answer = _mark_asked(api, project)
        assert worker.step()
    task = task_of(api, project, answer)
    assert (task["status"], task["problem"]["code"]) == ("failed", STATE_FORBIDS_OPERATION)
    assert revision_of(api, project, project.revision_id)["status"] == "draft"


def test_what_is_done_before_a_marking_of_the_witness_sees_the_revision_current_and_stops_it(
    project: Costed,
) -> None:
    # The loader of the witness marks as the worker does: the modules registered are told before
    # the marking writes, the revision still current; one that refuses fails the marking, the
    # revision left current. Without it, the marking marks.
    told: list[Told] = []
    revision_id, database = project.revision_id, project.stage.database
    with ExitStack() as registered:
        registered.callback(register_before_marking(_noting(told)))
        withdraw = register_before_marking(_refuse)
        registered.callback(withdraw)
        with pytest.raises(ConflictError), database.transaction() as session:
            load_marking(session, revision_id, "v1.0", None, Act(None, utc_now()))
        withdraw()
        with logging_context(correlation_id="marking"), database.transaction() as session:
            assert _status(session, revision_id) == "draft"
            load_marking(session, revision_id, "v1.0", None, Act(None, utc_now()))
    assert told == [(project.project_id, revision_id, None, "draft")] * 2
    with database.transaction() as session:
        assert _status(session, revision_id) == "marked"


def test_what_is_done_before_a_marking_is_done_before_the_merge_of_an_amendment(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # The worker tells the modules registered before the merge writes anything, the revision still
    # current, the amendment named; the merge then marks the revision.
    amendment = UUID(opened_amendment(api, project))
    told: list[Told] = []
    with ExitStack() as registered:
        registered.callback(register_before_marking(_noting(told)))
        task = merged(api, project, worker, amendment)
    assert task["status"] == "succeeded", task
    assert told == [(project.project_id, project.revision_id, amendment, "draft")]


def test_a_refusal_before_the_merge_of_an_amendment_fails_it_and_writes_nothing(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # Refused before the merge writes: the task fails with its code, the revision stays current,
    # the differential unmerged at its counter.
    amendment = UUID(opened_amendment(api, project))
    counter = structure_row(project, amendment).lock_version
    with ExitStack() as registered:
        registered.callback(register_before_marking(_refuse))
        task = merged(api, project, worker, amendment)
    assert (task["status"], task["problem"]["code"]) == ("failed", STATE_FORBIDS_OPERATION)
    assert revision_of(api, project, project.revision_id)["status"] == "draft"
    row = structure_row(project, amendment)
    assert (row.is_merged, row.lock_version) == (False, counter)


def test_without_a_current_revision_what_is_done_before_the_merge_sees_the_revision_it_opens(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Lorsque le projet ne comporte pas de révision en cours, elle en crée une au préalable »
    # (WF-REV-0100): the own estimates to update are those of the revision the merge creates, told
    # once it is opened — current, the copy of the differential named —, not the revision marked.
    amendment = opened_amendment(api, project)
    mark(project.stage, {"revision_id": str(project.revision_id)})
    told: list[Told] = []
    with ExitStack() as registered:
        registered.callback(register_before_marking(_noting(told)))
        task = merged(api, project, worker, amendment, name="Avenant 1")
    assert task["status"] == "succeeded", task
    created = UUID(project_of(api, project)["reference_revision_id"])
    assert created != project.revision_id
    assert told == [(project.project_id, created, copy_of(project, amendment, created), "draft")]


def test_without_a_current_revision_a_refusal_before_the_merge_leaves_no_revision_created(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # Refused once the revision is opened, before the merge writes: the transaction leaves nothing,
    # neither the revision opened nor a merge.
    amendment = opened_amendment(api, project)
    mark(project.stage, {"revision_id": str(project.revision_id)})
    counted = _revisions_counted(project)
    reference = project_of(api, project)["reference_revision_id"]
    with ExitStack() as registered:
        registered.callback(register_before_marking(_refuse))
        task = merged(api, project, worker, amendment)
    assert (task["status"], task["problem"]["code"]) == ("failed", STATE_FORBIDS_OPERATION)
    assert _revisions_counted(project) == counted
    read = project_of(api, project)
    assert (read["current_revision_id"], read["reference_revision_id"]) == (None, reference)
    assert structure_row(project, amendment).is_merged is False


def test_the_abandonments_written_are_read_back_nodes_then_links(project: Costed) -> None:
    # What the pruning writes of an own estimate is what the recomposition reads: the nodes, then
    # the links. Written on the main structure here, which names no risk: the table names a
    # structure of its revision alone.
    node, link = uuid4(), (uuid4(), uuid4())
    structure = (project.project_id, project.revision_id, project.structure_id)
    with project.stage.database.transaction() as session:
        record_abandonments(session, structure, (), Act(None, utc_now()))
        record_abandonments(
            session, structure, (Abandonment(link=link), Abandonment(node)), Act(None, utc_now())
        )
        found = abandonments_of(session, project.project_id, project.structure_id)
    assert found == (Abandonment(node), Abandonment(link=link))
