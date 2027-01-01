# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The measure of ``compareRevisions`` as each grid asks it, and of the indicators read together.

``make measure-core ONLY=current`` splits the comparison each grid of the journey asks between
PostgreSQL, Python and the response rendered, beside the same one read from the rows; ``ONLY=
indicators`` reads the indicators and the evolution of their indices cold, in turn and together.
The tool is no requirement's: its tests cite the story whose ventilation it carries.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import func, select
from test_measure_indicators import keys_of

import measure.together
from measure.compared import FORMS, Compared, measure_compared
from measure.target import locate
from measure.together import measure_together
from waterfall.core.planning.tables import StructureReading
from waterfall.platform.cache import IndicatorsCache
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5430")


def test_what_neither_postgresql_nor_the_rendering_takes_is_pythons() -> None:
    assert Compared(1.0, 0.25, 0.125, 1, 1, 1).python == pytest.approx(0.625)


def test_each_form_of_a_grid_is_measured_in_its_parts_and_leaves_nothing_written(
    witness: Database,
) -> None:
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        measures = measure_compared(witness, locate(witness), 1)
    assert len(measures) == len(FORMS) == 4
    for each in measures:
        assert each.summary is not None
        parts = [float(each.facts[name]) for name in ("sql_ms", "python_ms", "render_ms")]
        assert min(parts) > 0
        assert sum(parts) == pytest.approx(each.summary.median * 1000, abs=0.5)
        assert float(each.facts["rows_ms"]) > 0
    planning, *others = (int(each.facts["nodes"]) for each in measures)
    assert planning < min(others)
    with witness.transaction() as session:
        assert session.scalar(select(func.count()).select_from(StructureReading)) == 0


def test_the_indicators_and_their_evolution_are_read_cold_in_turn_then_together(
    witness: Database, queue: TaskQueue, monkeypatch: pytest.MonkeyPatch
) -> None:
    # By threads, in place of the processes of the measure, which do not see the cache of a test.
    # Read in turn, the second leaves after the first ended; together, before it.
    def pool(workers: int, *_: object) -> ThreadPoolExecutor:
        return ThreadPoolExecutor(workers)

    monkeypatch.setattr(measure.together, "ProcessPoolExecutor", pool)
    monkeypatch.setattr(
        measure.together, "cache_from_environment", lambda: IndicatorsCache.of(queue, 60)
    )
    cache = IndicatorsCache.of(queue, 60)
    before = keys_of(cache)
    address = witness.engine.url.render_as_string(hide_password=False)
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        found = measure_together(address, locate(witness).place.project_id, cache, 1)
    assert keys_of(cache) == before
    cache.close()
    assert [each["way"] for each in found.rows] == [
        "in turn, one process",
        "together, one process",
        "in turn, two processes",
        "together, two processes",
    ]
    for each in found.rows:
        both = float(each["indicators_ms"]) + float(each["index_history_ms"])
        assert (float(each["done_ms"]) >= both - 0.5) is str(each["way"]).startswith("in turn")
