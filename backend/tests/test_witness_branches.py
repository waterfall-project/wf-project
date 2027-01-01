# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The project of twenty risks beside the witness, ``waterfall-api load-branches`` (US-4870).

What the measure of the branches reads beside PRJ-001: a project of PRJ-001's thousand tasks and
its lines, each risk with its own estimate that adds, changes and abandons, written through the
interfaces of the modules. The description first, without a base; then the command on a copy of the
witness, with two risks rather than twenty, which cost the same each and would take minutes.
"""

import inspect
from annotationlib import Format
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select
from support import WITNESS

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, Task
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.platform.audit import Act
from waterfall.platform.settings import WitnessSettings
from waterfall.witness import branches, timeline
from waterfall.witness.description import Witness
from waterfall.witness.main import main
from waterfall.witness.portfolio_slice import NOT_STARTED

if TYPE_CHECKING:
    from decimal import Decimal

    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-4870")

_TASKS = 1000
_RISKS = 2


def _witness() -> Witness:
    return Witness(WITNESS, Act(None, datetime(2026, 12, 16, tzinfo=UTC)))


def test_the_project_takes_the_thousand_tasks_of_prj_001_under_identifiers_of_its_own() -> None:
    _, tasks, lines = branches.described(_witness())

    assert len(tasks) == _TASKS
    assert lines
    lineages = {each.lineage_id for each in tasks}
    assert all(each.task_lineage_id in lineages for each in lines)
    assert all(
        each.parent_lineage_id is None or each.parent_lineage_id in lineages for each in tasks
    )
    assert all(
        link.predecessor_lineage_id in lineages for each in tasks for link in each.predecessors
    )
    assert {each.progress for each in tasks} == {NOT_STARTED}
    assert all(each.work_package_id is None and not each.inscriptions for each in tasks)
    assert all(each.subproject_id is None for each in lines)


def test_the_leaves_are_the_tasks_no_task_is_under_below_the_first_level() -> None:
    _, tasks, _ = branches.described(_witness())
    parents = {each.parent_lineage_id for each in tasks}

    found = branches.leaves(tasks)

    assert found
    assert all(each.lineage_id not in parents for each in found)
    assert all(each.parent_lineage_id is not None for each in found)


def test_the_command_loads_twenty_risks_by_default() -> None:
    assert branches.RISKS == 20
    for loader in (branches.load_branches, branches.write_branches):
        parameters = inspect.signature(loader, annotation_format=Format.FORWARDREF).parameters
        assert parameters["risks"].default == branches.RISKS


def test_the_command_refuses_an_argument() -> None:
    assert main([branches.COMMAND, "--risks", "3"]) == 2


def _tasks(session: Session, structure: object) -> int:
    return int(
        session.scalar(select(func.count()).select_from(Task).where(Task.structure_id == structure))
        or 0
    )


def _quantity(session: Session, structure: object, lineage: object) -> Decimal:
    return session.scalars(
        select(EstimateLine.quantity)
        .join(
            Node, (Node.id == EstimateLine.node_id) & (Node.project_id == EstimateLine.project_id)
        )
        .where(Node.structure_id == structure, Node.lineage_id == lineage)
    ).one()


@pytest.mark.heavy
def test_the_project_is_written_beside_the_witness_each_risk_adding_changing_abandoning(
    witness: Database, service_database_url: str
) -> None:
    settings = WitnessSettings(
        database_url=SecretStr(service_database_url), witness_path=str(WITNESS)
    )

    assert branches.load_branches(settings, _RISKS) == 0

    with witness.transaction() as session:
        project = session.scalars(select(Project).where(Project.code == branches.CODE)).one()
        assert project.state == "in_progress"
        current = session.scalars(
            select(Revision).where(Revision.project_id == project.id, Revision.status == "draft")
        ).one()
        structures = session.scalars(
            select(CostStructure).where(CostStructure.revision_id == current.id)
        ).all()
        main_structure = next(each for each in structures if each.kind == "main")
        owns = sorted(
            (each for each in structures if each.kind == "risk"), key=lambda each: each.id
        )
        assert len(owns) == _RISKS
        # Priced at the year of the chronology, which has its rates, whatever the day of the run.
        last = timeline.read(_witness()).events[-1]
        assert current.reference_year == last.occurred_at.year
        assert _tasks(session, main_structure.id) == _TASKS
        _, tasks, lines = branches.described(_witness())
        for rank in range(1, _RISKS + 1):
            own = branches.identifier("own_estimate", rank)
            lineages = set(
                session.scalars(select(Node.lineage_id).where(Node.structure_id == own)).all()
            )
            changed, abandoned = branches.chosen(tasks, lines, rank)
            assert branches.identifier("added_task", rank) in lineages
            assert branches.identifier("added_line", rank) in lineages
            assert abandoned.lineage_id not in lineages
            # One task abandoned, one added: as many tasks as the main structure.
            assert _tasks(session, own) == _TASKS
            assert _quantity(session, own, changed.lineage_id) == (
                _quantity(session, main_structure.id, changed.lineage_id) + 1
            )

    assert branches.load_branches(settings, _RISKS) == 0
    with witness.transaction() as session:
        held = session.scalar(
            select(func.count()).select_from(Project).where(Project.code == branches.CODE)
        )
    assert held == 1
