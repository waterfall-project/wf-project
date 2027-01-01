# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``waterfall-api load-branches``: the project of twenty risks, beside the witness (US-4870).

The measure of the branches (``make measure-core ONLY=branches``, EP-45) reads what the own
estimates cost to carry — at the opening of a revision, at their recomposition, their update, the
marking — on the witness, whose PRJ-001 carries three, and on this project, which carries twenty.
The command loads the witness first, as ``load-witness`` does — nothing on a platform that holds
it —, then writes the project beside it, in one transaction, through the interfaces of the modules
and never by an ``INSERT``, as the platform writes, by the project manager of the witness:

- the project created, with its code, its manager its only contributor;
- its first revision opened, and filled with the thousand tasks and the lines of the revision in
  progress of PRJ-001 (``witness_tasks.json``, ``witness_lines.json``), under identifiers of its own
  derived from theirs, without what names an object of PRJ-001 — lot, post, inscription,
  subproject — and none of them begun;
- that revision marked, designated the reference, and a second revision opened, a copy of it;
- twenty risks declared in it, each with its own estimate, born whole, which adds a task and its
  line, changes the quantity of a line, and abandons a task, each risk others than the one before.

All of it is dated at the last event of the chronology of the witness, whatever the day of the
loading: its revisions are priced at a year the witness has hourly rates for.

Its identifiers are derived from a namespace of its own, those a module draws drawn in order
(``drawn_in_order``), so that two loadings give the same ones. Run again on a platform that holds
it, it writes nothing and succeeds. It is no part of the reference set of WF-QUA-0040
(``load-reference``), and no example of the contract reads it.
"""

import sys
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from waterfall import schema
from waterfall.core.estimate.interface import LineEntry, update_line
from waterfall.core.planning.interface import (
    Place,
    Writer,
    delete_node,
    load_rebase,
    nodes_of_lineages,
)
from waterfall.core.projects.interface import (
    ContributorEntry,
    ContributorsLoad,
    ProjectDraft,
    ProjectLoad,
    load_contributors,
    load_project,
    projects_present,
    stored_lock_version,
)
from waterfall.core.revisions.interface import (
    OWN_ESTIMATE_UP_TO_DATE,
    ReferenceToDesignate,
    aimed_structure,
    create_project_partitions,
    designate_reference,
    load_marking,
    load_revision,
    own_estimate_lacks,
)
from waterfall.core.risks.interface import RiskEntry, RiskLoad, load_risk
from waterfall.platform.audit import Act
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database, create_database_engine, utc_now
from waterfall.platform.errors import ServiceError
from waterfall.platform.identifiers import drawn_in_order
from waterfall.platform.installation import TIME_ZONE, stored_in
from waterfall.platform.keycloak_admin import FRONT_CLIENT
from waterfall.platform.logs import PLATFORM, get_logger, logging_context
from waterfall.platform.settings import load_witness_settings
from waterfall.witness import timeline
from waterfall.witness.description import Witness
from waterfall.witness.estimate_lines import LINES_FILE, write_lines
from waterfall.witness.filling import Duration, LineRow, Moment, TaskRow
from waterfall.witness.portfolio import MANAGER, project_manager
from waterfall.witness.portfolio_slice import NOT_STARTED
from waterfall.witness.risks import Risks
from waterfall.witness.tasks import TASKS_FILE, add_tasks, write_tasks

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from sqlalchemy.orm import Session

    from waterfall.platform.settings import WitnessSettings

COMMAND = "load-branches"
RISKS = 20
"""The risks the project declares, each with its own estimate (US-4870)."""
CODE = "BRANCHES-20"
LABEL = "Mesure des branches — vingt risques"
# The key of the advisory lock of the transaction that loads the project.
BRANCHES_LOCK = 4_204_870
# The instant the identifiers the modules draw bear: after the witness's and the reference set's.
DRAWN_AT = datetime(2025, 9, 3, 9, 0, tzinfo=UTC)
_NAMESPACE = uuid5(NAMESPACE_URL, "https://waterfall.example/witness/branches")
PROJECT_ID = uuid5(_NAMESPACE, "project")
FIRST_REVISION = uuid5(_NAMESPACE, "revision/1")
SECOND_REVISION = uuid5(_NAMESPACE, "revision/2")
_OFFER = "Offre"
_PROBABILITY = Decimal("0.3")
# The leaves of the project between two risks: each changes and abandons others than the last.
_STRIDE = 7

logger = get_logger(__name__)


def identifier(kind: str, *parts: object) -> UUID:
    """Give the identifier of an object of the project: derived from its kind and its parts."""
    return uuid5(_NAMESPACE, "/".join((kind, *(str(each) for each in parts))))


class _Revision(BaseModel):
    """A revision of the file of the tasks: its number, and the day its planning starts on."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    revision: int
    planning_start_on: date


class _Tasks(BaseModel):
    """The file of the tasks of the witness, its revisions and its tasks."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    revisions: list[_Revision]
    tasks: list[TaskRow]


class _Lines(BaseModel):
    """The file of the lines of the witness, its lines alone."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    lines: list[LineRow]


def described(witness: Witness) -> tuple[date, list[TaskRow], list[LineRow]]:
    """Give the planning start, the tasks and the lines of the project, from PRJ-001's.

    Those of the revision in progress of PRJ-001, the last the files describe, under identifiers
    derived from theirs; what names an object of PRJ-001 left out, every task not begun.
    """
    tasks_file = witness.read(TASKS_FILE, _Tasks)
    current = max(each.revision for each in tasks_file.revisions)
    start = next(each for each in tasks_file.revisions if each.revision == current)
    lines_file = witness.read(LINES_FILE, _Lines)
    tasks = [
        each.model_copy(
            update={
                "revision": 1,
                "node_id": identifier("node", each.node_id),
                "lineage_id": identifier("lineage", each.lineage_id),
                "parent_lineage_id": None
                if each.parent_lineage_id is None
                else identifier("lineage", each.parent_lineage_id),
                "predecessors": [
                    link.model_copy(
                        update={
                            "predecessor_lineage_id": identifier(
                                "lineage", link.predecessor_lineage_id
                            )
                        }
                    )
                    for link in each.predecessors
                ],
                "order_item_id": None,
                "work_package_id": None,
                "progress": NOT_STARTED,
                "started_on": None,
                "completed_on": None,
                "inscriptions": [],
            }
        )
        for each in tasks_file.tasks
        if each.revision == current
    ]
    lines = [
        each.model_copy(
            update={
                "revision": 1,
                "node_id": identifier("node", each.node_id),
                "lineage_id": identifier("lineage", each.lineage_id),
                "task_lineage_id": identifier("lineage", each.task_lineage_id),
                "subproject_id": None,
            }
        )
        for each in lines_file.lines
        if each.revision == current
    ]
    return start.planning_start_on, tasks, lines


def leaves(tasks: Sequence[TaskRow]) -> list[TaskRow]:
    """Give the tasks no task is under, below the first level, in the order of the file."""
    parents = {each.parent_lineage_id for each in tasks}
    return [
        each
        for each in tasks
        if each.lineage_id not in parents and each.parent_lineage_id is not None
    ]


def main(arguments: Sequence[str], load_witness: Callable[[], int]) -> int:
    """Run ``load-branches``: the witness by ``load_witness``, its command, then the project."""
    if arguments:
        sys.stderr.write(f"waterfall-api {COMMAND}: takes no argument\n")
        return 2
    status = load_witness()
    if status != 0:
        return status
    return load_branches(load_witness_settings())


def load_branches(settings: WitnessSettings, risks: int = RISKS) -> int:
    """Load the project on a platform that holds the witness; give the status of the command.

    Under a correlation of its own, as the platform: 0 once written or already held, 1 when a rule
    of a module refuses it or anything fails, nothing written then.
    """
    schema.declared()
    witness = Witness(Path(settings.witness_path), Act(None, utc_now()))
    database = Database(create_database_engine(settings.database_url.get_secret_value()))
    try:
        with (
            TIME_ZONE.reading_from(stored_in(database)),
            logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM),
        ):
            return _load(database, witness, risks)
    finally:
        database.dispose()


def _load(database: Database, witness: Witness, risks: int) -> int:
    try:
        with database.transaction() as session:
            session.execute(select(func.pg_advisory_xact_lock(BRANCHES_LOCK)))
            with drawn_in_order(DRAWN_AT):
                written = write_branches(session, witness, risks)
    except ServiceError as refused:
        # A rule of a module refused an object of the project: a state to correct, not a trace.
        refusal = (refused.code, dict(refused.params))
    except Exception:
        logger.exception("branches.failed")
        return 1
    else:
        logger.info("branches.loaded" if written else "branches.already_loaded", code=CODE)
        return 0
    logger.error("branches.refused", code=refusal[0], params=refusal[1])
    return 1


@logging_context(client=FRONT_CLIENT)
def write_branches(session: Session, witness: Witness, risks: int = RISKS) -> bool:
    """Write the project and its ``risks`` risks unless the platform holds it; tell if it wrote.

    Its people act through the front, as those of the witness do (``load_slices``).
    """
    if projects_present(session, {PROJECT_ID}):
        return False
    create_project_partitions(session, PROJECT_ID)
    # At the instant of the last event of the chronology, not of the loading: the year a revision
    # is priced at is that of its opening, and the witness has its hourly rates up to that one.
    act = timeline.at(witness, timeline.read(witness).events[-1].occurred_at)
    manager = project_manager(witness)
    load_project(session, ProjectLoad(PROJECT_ID, ProjectDraft(LABEL, code=CODE)), act)
    entries = (ContributorEntry(manager.user_id, MANAGER),)
    load_contributors(session, ContributorsLoad(PROJECT_ID, entries, 1), act)
    load_revision(session, PROJECT_ID, FIRST_REVISION, act)
    start, tasks, lines = described(witness)
    place = _main(session, FIRST_REVISION)
    write_tasks(session, place, (start, tasks), lambda row: row.node_id, act)
    write_lines(session, place, (lines, lambda row: row.node_id), act)
    load_marking(session, FIRST_REVISION, _OFFER, None, act)
    designated = ReferenceToDesignate(
        FIRST_REVISION, stored_lock_version(session, PROJECT_ID), act.at
    )
    designate_reference(session, PROJECT_ID, designated, act, manager)
    load_revision(session, PROJECT_ID, SECOND_REVISION, act)
    writer = Writer(replace(act, author=manager.user_id), None)
    category = Risks.read(witness).risks[0].provision_cost_category_id
    for rank in range(1, risks + 1):
        changed, abandoned = chosen(tasks, lines, rank)
        _declare(session, writer, rank, category)
        _enter(session, writer, rank, (changed, abandoned, start))
    return True


def chosen(
    tasks: Sequence[TaskRow], lines: Sequence[LineRow], rank: int
) -> tuple[LineRow, TaskRow]:
    """Give the line the own estimate of the ``rank``-th risk changes, and the task it abandons.

    Among the leaves that bear a line, ``_STRIDE`` apart from one risk to the next: the first line
    of one leaf, and the leaf after it.
    """
    by_task: dict[UUID, list[LineRow]] = {}
    for line in lines:
        by_task.setdefault(line.task_lineage_id, []).append(line)
    lined = [each for each in leaves(tasks) if each.lineage_id in by_task]
    changed = lined[(rank * _STRIDE) % len(lined)]
    abandoned = lined[(rank * _STRIDE + 1) % len(lined)]
    return by_task[changed.lineage_id][0], abandoned


def _main(session: Session, revision_id: UUID) -> Place:
    structure_id = aimed_structure(session, PROJECT_ID, revision_id, None)
    if structure_id is None:
        message = f"the revision {revision_id} of {CODE} holds no main structure"
        raise ValueError(message)
    return Place(PROJECT_ID, revision_id, structure_id)


def _declare(session: Session, writer: Writer, rank: int, category: UUID) -> None:
    """Declare the ``rank``-th risk in the revision in progress: its own estimate born whole.

    Its provision in ``category``, the one the risks of the witness bear theirs in, borne by the
    first task of the first level, as a declaration that designates none does (WF-RIS-0010).
    """
    label = f"Risque {rank:02d} de la mesure des branches"
    entry = RiskEntry(label=label, probability=_PROBABILITY, provision_cost_category_id=category)
    load = RiskLoad(
        entry,
        identifier("risk", rank),
        identifier("own_estimate", rank),
        identifier("provision", rank),
    )
    load_risk(session, PROJECT_ID, load, writer)


def _enter(
    session: Session, writer: Writer, rank: int, chosen: tuple[LineRow, TaskRow, date]
) -> None:
    """Enter what the own estimate of the ``rank``-th risk changes: it adds, changes, abandons.

    Brought up to date first if it is out of date, as the loader of the witness does before it
    writes in an own estimate (``bring_up_to_date``).
    """
    changed, abandoned, start = chosen
    structure_id = identifier("own_estimate", rank)
    place = Place(PROJECT_ID, SECOND_REVISION, structure_id)
    act = writer.act
    if OWN_ESTIMATE_UP_TO_DATE in own_estimate_lacks(session, PROJECT_ID, structure_id):
        load_rebase(session, place, act)
    task = _added_task(rank, start)
    add_tasks(session, place, (start, [task]), lambda row: row.node_id, act)
    added = _added_line(rank, task, changed)
    write_lines(session, place, ([added], lambda row: row.node_id), act, additive=True)
    held = nodes_of_lineages(
        session, PROJECT_ID, structure_id, [changed.lineage_id, abandoned.lineage_id]
    )
    line_id, line_version = held[changed.lineage_id]
    entry = LineEntry(
        quantity=changed.quantity + 1, sent=frozenset({"quantity"}), lock_version=line_version
    )
    update_line(session, place, line_id, entry, writer)
    task_id, task_version = held[abandoned.lineage_id]
    delete_node(session, place, task_id, task_version, writer)


def _added_task(rank: int, start: date) -> TaskRow:
    """Give the task the own estimate of the ``rank``-th risk adds: automatic, of a day."""
    return TaskRow(
        revision=2,
        node_id=identifier("added_task", rank),
        lineage_id=identifier("added_task", rank),
        parent_lineage_id=None,
        position=1_000 + rank,
        label=f"Parade du risque {rank:02d}",
        description=None,
        is_summary=False,
        is_milestone=False,
        scheduling_mode="automatic",
        duration=Duration(value=Decimal(1), unit="d"),
        start=Moment(date=start, hours=Decimal(0)),
        finish=Moment(date=start, hours=Decimal(0)),
        order_item_id=None,
        work_package_id=None,
        predecessors=[],
        progress=NOT_STARTED,
        started_on=None,
        completed_on=None,
        inscriptions=[],
    )


def _added_line(rank: int, task: TaskRow, like: LineRow) -> LineRow:
    """Give the line of the task the own estimate of the ``rank``-th risk adds: like ``like``."""
    return like.model_copy(
        update={
            "revision": 2,
            "node_id": identifier("added_line", rank),
            "lineage_id": identifier("added_line", rank),
            "task_lineage_id": task.lineage_id,
            "position": 1,
            "label": f"Parade du risque {rank:02d}",
        }
    )
