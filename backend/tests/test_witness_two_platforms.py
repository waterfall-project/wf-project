# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Two platforms loaded with the witness hold the same data: the one loading that proves it.

« Deux engendrements successifs donnent des données identifiantes identiques » (WF-QUA-0040-A): a
platform neuve loaded with the witness holds, to the identifier, the same objects as the copy of
the template every other test reads. Every slice of the witness reads its own part of it (the
objects, the projects, the lines, the costs, the documents of the 101, the tasks, the risks); the
loading itself, which costs minutes, is done once for all of them, here.

The loading is done first, on the database of the process, and the copy of the template is taken
afterwards: the template loads in the background of the run (``witness_template``), and the
loading of this test does not wait for it. The test lasts as long as the longer of the two, not
as long as the sum.
"""

import json
from typing import TYPE_CHECKING, Any

import pytest
from installed_reference import install
from test_witness import identifying as identifying_data
from test_witness import load
from test_witness_costs import identifying as identifying_costs
from test_witness_indicators import CURVES, PORTFOLIO, kept, kinds_of
from test_witness_lines import identifying as identifying_lines
from test_witness_portfolio import identifying as identifying_slice
from test_witness_projects import REVISION_101
from test_witness_projects import identifying as identifying_projects
from test_witness_risks import identifying as identifying_risks
from test_witness_tasks import identifying as identifying_tasks
from test_witness_tasks import links
from witness_template import TEMPLATE, built, cloned, start

from waterfall.platform.database import Database, create_database_engine

if TYPE_CHECKING:
    from sqlalchemy import Engine

# The deadline of the test. Its loading and the loading of the template run together, so the test
# lasts about the longer, not the sum. Measured on the workstation: the test alone 142 s, the
# template alone 134 s; 160 s and 149 s with the marking of the own estimates (US-3090/L3) and the
# second estimate (US-3100/L2) on top. Measured in the queue (#5629): a loading takes 300 to 635 s.
# Computed from those: 635 * 160 / 134 = 758 s with both PR, about the 780 s (``LOADING_TIMEOUT``)
# the template is given, which would fail the test first. The readings of both platforms and the
# copy take about 10 s here (not timed apart), so 10 * 635 / 134 = 47 s in the queue: about 805 s
# at worst. 1000 s keep a quarter over it, and stay 800 s under the 30 minutes of the job. This
# assumes that two loadings at once do not slow each other down, which no run of the queue has
# shown yet: to confirm with two runs of the queue. The first commit of the lot asked 1450 s
# (the sum, the loadings one after the other); that is no longer the arrangement.
LOADING_AGAIN_TIMEOUT = 1000


def _lines(database: Database) -> dict[int, dict[Any, dict[str, object]]]:
    with database.transaction() as session:
        return identifying_lines(session)


def held(database: Database) -> dict[str, Any]:
    """Read of a platform what every slice of the witness holds the same on two of them."""
    return {
        "objects": identifying_data(database),
        "projects": identifying_projects(database),
        "lines": _lines(database),
        "costs": identifying_costs(database),
        "documents": kept(database, REVISION_101),
        "kinds": kinds_of(database, REVISION_101),
        "tasks": identifying_tasks(database),
        "links": links(database),
        "risks": identifying_risks(database),
        "slice": identifying_slice(database),
    }


@pytest.mark.heavy
@pytest.mark.timeout(LOADING_AGAIN_TIMEOUT)
@pytest.mark.requirement("WF-QUA-0040-A")
def test_two_platforms_loaded_with_the_witness_hold_the_same_data(
    request: pytest.FixtureRequest,
    database: Database,
    owner: Engine,
    service_database_url: str,
    database_url: str,
) -> None:
    # The platform neuve first, on the database of the process (the rows emptied, the bootstrap
    # done again): the template, which loads in the background, is waited for only to be copied.
    # Started here if no test of the witness has started it: a part of the run that holds this test
    # alone would otherwise load the two one after the other.
    template = request.config.stash[TEMPLATE]
    start(template)
    install(owner)
    assert load(service_database_url) == 0
    second = held(database)
    # A failed template is said only here, 140 to 700 s in: the price of the parallel loading.
    built(template)
    with cloned(template, database_url) as address:
        copy = Database(create_database_engine(template.as_service(address)))
        try:
            first = held(copy)
        finally:
            copy.dispose()
    for name, rows in first.items():
        assert second[name] == rows, name
        assert rows, name
    # What each slice counted of the platform it read: the same on the copy and the platform neuve.
    assert len(second["objects"]["cost_category"]) == 200
    assert len(second["projects"]["revision"]) == 3
    assert len(second["projects"]["project"]) == 2
    assert [len(each) for each in second["lines"].values()] == [4997, 4997, 4999]
    costs = second["costs"]
    assert [len(costs[name]) for name in ("cost_import", "import", "cost_line")] == [5, 5, 28]
    # The thousand of the 102 with the three the occurrence of 752 merged (``file_tasks``).
    assert [len(each) for each in second["tasks"].values()] == [997, 997, 1000]
    # The workload, the costs, the risks, the milestones (US-2680): the documents of the 101.
    assert len(second["documents"]) == 21 + 4
    stored = [json.loads(row[4]) for row in second["documents"] if row[0] not in PORTFOLIO]
    assert {each["context"]["is_stored"] for each in stored} == {True}
    assert second["kinds"] == {"estimate", "remaining", "project", *CURVES}
    # The three risks of PRJ-001, and the four of the slice of the portfolio.
    risks = second["risks"]
    assert len(risks["risk"]) == 3 + 4
    assert len({row[1] for row in risks["node"]}) == len(risks["structure"])
    sliced = second["slice"]
    assert len(sliced["project"]) == 10
    assert sliced["node"]
    assert sliced["cost_line"]
