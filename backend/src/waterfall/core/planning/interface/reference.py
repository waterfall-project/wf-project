# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the planning answers to the reference: the idle tasks, and the recalculation.

Registered at the import of the interface in the registries of the resource settings
(``register_idle_task_guard``, ``register_recalculation``): a change of the hours of a calendar or
of the default is refused when it would leave a task of a current revision without an hour in its
week (``tasks_left_idle``, WF-PLA-0010), and a change of the units of duration, of a calendar or
of the calendar of a role redates and prices again the structures of the current revisions in its
transaction (``reschedule_current_structures``, WF-PLA-0160, WF-PLA-0010), each locked ``FOR
UPDATE`` in the order of (``project_id``, ``id``) after the reference (EP-06, "Ce que le cadrage
décide").

The guard judges the default calendar, which every task without a labour line is on — every task
of EP-06 —: a default left without an hour in the week names each project one of whose current
revisions holds such a task, by its label and its code, nothing else (WF-ADM-0110). The calendars
of the roles of the lines are EP-07's, which registers its own guard.

The recalculation reads the structures of the current revisions with their revisions ``FOR
SHARE`` — a marking or an abandonment waits for it, and a revision marked before it is left with
the dates it computed (WF-REF-0130) —, then replays the engine on each, in the order of
(``project_id``, ``id``), its ``scheduled_at`` moved on to the instant of the change. A write of the
planning never locks the reference, and locks its one structure: no lock is awaited both ways. It
keeps no entry of the history: no one wrote the tasks it redates. Beyond fifteen years, the change
is refused naming the projects, by their label and their code, as the guard does.

A revision opened from a marked one is redated likewise at its opening, once every table is copied
(``redate_copy``, registered by ``register_copy_end``): the marked revision kept the dates of the
reference of its time. The same replay prices every task again, at the rates the opening keeps,
which the facets wrote with the copy of their nodes (US-3070/L6). The opening shares the lock of
the reference (``share_reference``), which the change takes: the change sees the revision opened,
or the opening the reference changed. The recalculation never locks a project: the opening, which
may hold the lock of its project when it waits for the reference, is never awaited by it.

The own estimates of the risks and their bases are not replayed: the main structure, replayed,
puts them out of date, and their update redates and prices them (#5083, US-3090/L4). Nor are they
judged by the guard: their update refuses a task left without an hour, naming it. A base an
amendment shares with an own estimate is split when the recalculation reaches it, under its lock:
the own estimates keep it, and the amendments name a copy, which is replayed in its place (#6737).

Filled by US-1390/L2; US-3320 prices again every task of the structures it replays (BCH-07).
"""

from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.planning.dating import PROJECT_HORIZON_EXCEEDED
from waterfall.core.planning.interface.facets import (
    RepricedBeyondYearError,
    named_calendars,
    refused_at,
)
from waterfall.core.planning.interface.structures import reschedule, split_shared_bases
from waterfall.core.planning.rescheduling import Holding
from waterfall.core.planning.tables import Node
from waterfall.core.planning.tree import TASK, read_tree
from waterfall.core.projects.interface import projects_named
from waterfall.core.resource_settings.interface import IdleProject
from waterfall.core.revisions.interface import base_namers, current_structures, structure_facts
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.resource_settings.interface import CalendarChange
    from waterfall.core.revisions.interface import RevisionCopy

# What the opening of a revision hands each replay of its copy: every task priced again.
OPENED = Holding(repriced_whole=True)


def _on_the_default(session: Session, project_id: UUID, task_ids: list[UUID]) -> bool:
    """Tell whether one of these tasks is on the default calendar: its facets name no calendar."""
    named = named_calendars(session, project_id, task_ids)
    return any(not named[task_id] for task_id in task_ids)


def tasks_left_idle(session: Session, change: CalendarChange) -> tuple[IdleProject, ...]:
    """Name the projects whose task of a current revision the change would leave without an hour.

    Only a default calendar without an hour in its week leaves one so, here: the projects are
    named by their label and their code, null without one, in the order of their label. The tasks
    judged are those of the structures the change replays: an own estimate not consumed and its
    base are left out, as the recalculation leaves them, and their update refuses, the task named
    (#5083).

    The tasks are read in the partition of every project, by an equality on parameters, and the
    reading is not held to its index (``planned_with``; sql.md, « Une égalité paramétrée sur toutes
    les partitions »): it brings back nearly the whole partition of a young project, which the index
    does not always serve better, and it is rare, sent only when the default calendar loses all its
    worked hours (#7395, decided on 2026-12-25). Measured on a trial database of sixty projects, one
    of a million nodes, not on the reference data set, under the generic plan then the plan on the
    values: 142 and 71 ms as it is, 11 and 12 ms with ``jit`` and ``enable_seqscan`` off, 165 and
    170 ms under ``BY_THE_INDEX``, which forbids the bitmap too.
    """
    if not change.default or sum(change.weekly_hours.values()) > 0:
        return ()
    replayed = current_structures(session, lock=False, own_estimates=False)
    structures = {each.structure_id for each in replayed}
    if not structures:
        return ()
    tasks: dict[UUID, list[UUID]] = {}
    for project_id, node_id in session.execute(
        select(Node.project_id, Node.id).where(Node.structure_id.in_(structures), Node.kind == TASK)
    ):
        tasks.setdefault(project_id, []).append(node_id)
    idle = [
        project_id
        for project_id, task_ids in tasks.items()
        if _on_the_default(session, project_id, task_ids)
    ]
    named = projects_named(session, idle)
    return tuple(IdleProject(label, code) for code, label in sorted(named.values(), key=_by_label))


def reschedule_current_structures(
    session: Session, at: datetime, entered: tuple[str, ...] = ()
) -> None:
    """Redate the structures of the current revisions, after a change of the reference.

    Their revisions read ``FOR SHARE``, then each structure locked and replayed in the order of
    (``project_id``, ``id``), its dates' instant moved on to ``at``, the lines of every task of it
    priced again, moved or not (``_repriced_whole``): the calendar of a role, the default one and
    the constants of the units of duration all pass here (US-3320). The own estimates of the risks
    and their bases are left as they are (``own_estimates``): the main structure replayed, its
    counter advanced, puts each out of date, as a re-estimate does, its severity and its provision
    unchanged, and its update redates and prices it (WF-PRJ-0040, WF-RIS-0070, #5083). Beyond
    fifteen years, the change is refused naming each project carried so, by its label and its
    code, nothing else (422 ``PROJECT_HORIZON_EXCEEDED``, ``params.projects``, WF-ADM-0110): the
    author of the change may consult none of them. A line priced again past its column refuses the
    change at ``entered``, the fields of the request that carry it, or without a field
    (``refused_at``, #3401). That refusal is raised at once, whereas the horizon's is gathered and
    raised at the end: the first wins, whatever the order of the structures. A line dated outside
    the years its column keeps (``ConsumptionYearError``, US-4050) is gathered as the horizon's is,
    by project, and refused at the end naming each project by its label and its code, in the order
    of its label (``params.projects``), at the fields ``refused_at`` gave the first: the author may
    consult no task (WF-ADM-0110, #2505). Both refused at the end, the horizon's refusal wins.
    """
    beyond: set[UUID] = set()
    outside: set[UUID] = set()
    first: RepricedBeyondYearError | None = None
    for each in current_structures(session, lock=True, own_estimates=False):
        try:
            with refused_at(entered):
                _repriced_whole(session, each.project_id, each.structure_id, at)
        except RepricedBeyondYearError as refused:
            first = first or refused
            outside.add(each.project_id)
        except UnprocessableError as refused:
            if refused.code != PROJECT_HORIZON_EXCEEDED:
                raise
            beyond.add(each.project_id)
    if beyond:
        raise UnprocessableError(PROJECT_HORIZON_EXCEEDED, {"projects": _named(session, beyond)})
    if first is not None:
        raise type(first)(first.code, {"projects": _named(session, outside)}, first.fields)


def _named(session: Session, project_ids: set[UUID]) -> list[dict[str, str | None]]:
    """Name projects by their label and their code, in the order of their label."""
    named = sorted(projects_named(session, project_ids).values(), key=_by_label)
    return [{"project_label": label, "project_code": code} for code, label in named]


def _repriced_whole(session: Session, project_id: UUID, structure_id: UUID, at: datetime) -> None:
    """Replay a structure with every task of it priced again, whether it moves or not (BCH-07).

    The structure locked, then its tree read under the lock and handed to the replay
    (``Holding``): the share of a line among the years follows the calendar of its role, which
    the change may have changed without moving its task — a task set by hand, or a role that does
    not bound its task's calendar (WF-PLA-0010, US-3320). A base is judged again under its lock,
    listed before it: left to the update of its own estimates alone, split when an amendment names
    it too, its copy replayed for the amendments (#6737).
    """
    facts = structure_facts(session, project_id, structure_id, lock=True, base=True)
    if facts.is_base:
        namers = base_namers(session, project_id, structure_id)
        if namers.left:
            return
        if namers.to_split:
            revision = (project_id, facts.revision_id)
            (structure_id,) = split_shared_bases(session, revision, at, (structure_id,))
            facts = structure_facts(session, project_id, structure_id, lock=True, base=True)
    tree = read_tree(session, project_id, structure_id)
    held = Holding(facts=facts, repriced=tuple(tree.tasks), tree=tree)
    reschedule(session, project_id, structure_id, at, held)


def _by_label(named: tuple[str | None, str]) -> tuple[str, str]:
    """Order a project named by its code and its label: by its label, then its code."""
    code, label = named
    return (label, code or "")


def redate_copy(copy: RevisionCopy) -> None:
    """Redate the structures a revision copied from a marked one, at the instant of its opening.

    Registered as the end of the copy (``register_copy_end``), after the copy of every table — the
    nodes, the lines, the evaluations of the risks —: the marked revision kept the dates
    the units of duration and the calendars of its time computed; the copy is dated with those of
    its opening, as the change of the reference dates the current revisions (WF-PLA-0160). Each
    structure that holds a node is replayed in the order of its identifier, its dates' instant
    moved on to the opening, every task of it priced again, moved or not (``repriced_whole``), at
    the rates and the year of the revision opened: the rates it keeps are written with the copy of
    the lines (``RevisionCopy.opening``). One replay: a second, that priced the lines again after
    the dates, cost the opening of the witness a third of its time (US-3070/L6, #4693). An own
    estimate replayed, or its base, tells its risk, whose evaluation is taken up already: its
    severity follows the gap the replay priced, and its provision line its severity
    (``follow_own_estimate``), as a pricing of the revision does — the disbursements projected to
    another year move it (US-4060).
    """
    structures = copy.session.scalars(
        select(Node.structure_id)
        .where(Node.project_id == copy.project_id, Node.revision_id == copy.target)
        .distinct()
        .order_by(Node.structure_id)
    ).all()
    for structure_id in structures:
        reschedule(copy.session, copy.project_id, structure_id, copy.at, OPENED)
