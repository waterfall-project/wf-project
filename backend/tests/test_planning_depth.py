# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A tree of tasks 2 000 levels deep is scheduled like any other (US-4490, #4464).

The recursions of the planning that followed the depth of the tree — the total float, the tasks
under a summary, the state of a summary — are unrolled: no ``RecursionError`` whatever the depth,
and no rule of depth to replace it. Without a database.
"""

from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest

from waterfall.core.planning.msproject import UnreadableProjectError, read_project
from waterfall.core.planning.scheduling import (
    Calendar,
    Duration,
    Structure,
    Task,
    UnitConstants,
    schedule,
)
from waterfall.core.planning.scheduling.links import plan_of
from waterfall.core.planning.tables import Node
from waterfall.core.planning.tables import Task as TaskRow
from waterfall.core.planning.tree import Tree
from waterfall.core.planning.views import state_of

pytestmark = pytest.mark.story("US-4490")

DEPTH = 2000
EIGHT, NONE = Decimal(8), Decimal(0)
CALENDAR = Calendar((EIGHT, EIGHT, EIGHT, EIGHT, EIGHT, NONE, NONE))
CONSTANTS = UnitConstants(Decimal(8), Decimal(40), Decimal(20))


def ident(number: int) -> UUID:
    """Return the identifier of the task of a number."""
    return UUID(int=number)


def nested_tasks() -> list[Task]:
    """Return a chain of summaries, each under the previous, ending in two leaves."""
    tasks = [
        Task(
            ident(level),
            ident(level - 1) if level > 1 else None,
            "automatic",
            Duration(Decimal(1), "d"),
            CALENDAR,
        )
        for level in range(1, DEPTH + 1)
    ]
    tasks.append(
        Task(ident(DEPTH + 1), ident(DEPTH), "automatic", Duration(Decimal(2), "d"), CALENDAR)
    )
    tasks.append(
        Task(ident(DEPTH + 2), ident(DEPTH), "automatic", Duration(Decimal(3), "d"), CALENDAR)
    )
    return tasks


def test_a_tree_of_two_thousand_levels_is_scheduled() -> None:
    # « un arbre de 2 000 niveaux se planifie sans RecursionError »
    tasks = nested_tasks()
    dated = schedule(Structure(tuple(tasks), (), date(2026, 3, 2), CONSTANTS))
    assert len(dated.tasks) == DEPTH + 2
    # The float of every summary is the smallest of its leaves': the longer leaf is critical.
    assert dated.tasks[ident(1)].total_float == Decimal(0)
    assert dated.tasks[ident(DEPTH + 1)].total_float == Decimal(1)


def planning_file(levels: int) -> bytes:
    """Write a file of MS Project of tasks going down one level each, ``levels`` levels deep."""
    tasks = "".join(
        f"<Task><UID>{level}</UID><OutlineLevel>{level}</OutlineLevel></Task>"
        for level in range(1, levels + 1)
    )
    return f'<Project xmlns="http://schemas.microsoft.com/project"><Tasks>{tasks}</Tasks></Project>'.encode()


def test_a_file_of_two_thousand_outline_levels_is_refused_typed() -> None:
    # « un fichier MS Project de 2 000 niveaux s'analyse, ou est refusé par un refus du contrat,
    # jamais par une exception non typée » : the reader refuses it, as it does past its 50 levels.
    with pytest.raises(UnreadableProjectError) as refusal:
        read_project(planning_file(DEPTH))
    assert refusal.value.element == "OutlineLevel"


def test_a_file_of_two_thousand_nested_elements_is_refused_typed() -> None:
    # The same for the depth of the XML itself: the parser of the format refuses it, typed.
    nested = "<Task>" * DEPTH + "</Task>" * DEPTH
    content = f'<Project xmlns="http://schemas.microsoft.com/project">{nested}</Project>'.encode()
    with pytest.raises(UnreadableProjectError):
        read_project(content)


def test_the_tasks_under_a_summary_and_its_state_are_found_through_two_thousand_levels() -> None:
    # « les tâches sous une récapitulative (below), l'état d'une récapitulative (state_of) sont
    # itératifs » : the leaf at the bottom started, so is every summary above it.
    plan = plan_of(Structure(tuple(nested_tasks()), (), date(2026, 3, 2), CONSTANTS))
    assert plan.below(ident(1)) == [ident(level) for level in range(1, DEPTH + 1)] + [
        ident(DEPTH + 1),
        ident(DEPTH + 2),
    ]
    assert plan.leaves(ident(1)) == (ident(DEPTH + 1), ident(DEPTH + 2))
    started = date(2026, 3, 3)
    nodes = {
        ident(level): Node(
            id=ident(level), kind="task", rank=1, parent_id=ident(level - 1) if level > 1 else None
        )
        for level in range(1, DEPTH + 2)
    }
    tasks = {
        each: TaskRow(node_id=each, progress="not_started", started_on=None, completed_on=None)
        for each in nodes
    }
    tasks[ident(DEPTH + 1)] = TaskRow(
        node_id=ident(DEPTH + 1), progress="started", started_on=started, completed_on=None
    )
    found = state_of(Tree(nodes, tasks), ident(1))
    assert (found.progress, found.started_on) == ("started", started)
