# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The measure of the writes of the reference: what it writes, and what it leaves (US-3090/L4).

``make measure-core`` writes the units of duration, a rate of the year of the current revision, the
default calendar designated again after another and the hours of the default, each rolled back. The
tool is no requirement's, and its tests cite none: they hold its promise to leave nothing written,
on the database of the tests, by reading what the writes touch.
"""

from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import add_role, costing
from projects_support import scene as make_scene
from risks_support import Costed, costed
from sqlalchemy import Engine, select

from measure.__main__ import PARTS
from measure.reference import calendars_measured, measure_reference, priced_category
from measure.target import MeasureError, Target
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import Place
from waterfall.core.planning.tables import Task
from waterfall.core.resource_settings.tables import Calendar, DurationUnit
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def project(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Costed:
    """Give the project its manager made, costed at 1 000 of material in its current revision."""
    stage = make_scene(api, owner, database, realm)
    return costed(api, stage, costing(stage.database))


def _target(project: Costed) -> Target:
    place = Place(project.project_id, project.revision_id, project.structure_id)
    return Target(place, 0, project.stage.manager.user_id)


def _state(database: Database) -> dict[str, Any]:
    with database.transaction() as session:
        return {
            "rates": sorted(session.execute(select(HourlyRate.id, HourlyRate.amount)).all()),
            "calendars": sorted(
                session.execute(
                    select(Calendar.id, Calendar.is_default, Calendar.monday, Calendar.lock_version)
                ).all()
            ),
            "units": session.execute(
                select(DurationUnit.hours_per_day, DurationUnit.lock_version)
            ).all(),
            "structures": sorted(
                session.execute(select(CostStructure.id, CostStructure.lock_version)).all()
            ),
            "lines": sorted(
                session.execute(select(EstimateLine.node_id, EstimateLine.base_amount)).all()
            ),
            "tasks": sorted(
                session.execute(select(Task.node_id, Task.finish_date, Task.finish_hours)).all()
            ),
        }


def test_the_writes_of_the_reference_are_a_part_of_the_measure() -> None:
    assert "reference" in PARTS


def test_the_writes_of_the_reference_measured_leave_nothing_written(project: Costed) -> None:
    labour = project.lines.made(
        str(project.tasks["Étude"]),
        label="Ingénierie",
        quantity="1",
        hours="10",
        resource_role_id=str(project.costs.role),
    )
    assert labour["nodes"][0]["estimate_line"]["base_amount"] == "650.00"
    database = project.stage.database
    # Another active calendar, which the measure designates before it puts the default back.
    add_role(database, "SOUD", (8, 8, 8, 8, 8, 0, 0))
    before = _state(database)

    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        measures = measure_reference(database, _target(project), 2)

    assert _state(database) == before
    assert [each.name for each in measures] == [
        "write the units of duration",
        "write a rate of the year",
        "designate the default calendar again",
        "write the hours of the default calendar",
    ]
    assert all(each.summary is not None and each.summary.runs == 2 for each in measures)


def test_a_revision_without_labour_has_no_rate_to_measure(
    project: Costed,
) -> None:
    with (
        project.stage.database.transaction() as session,
        pytest.raises(MeasureError, match="no category of labour"),
    ):
        priced_category(session, _target(project))


def test_a_reference_without_another_calendar_has_no_designation_to_measure(
    project: Costed,
) -> None:
    with (
        project.stage.database.transaction() as session,
        pytest.raises(MeasureError, match="no default calendar and another"),
    ):
        calendars_measured(session)
