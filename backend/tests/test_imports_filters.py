# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The imports of a project filtered and sorted on each column (US-4620/L1, #4468).

``listImports`` retains the imports on their nature, the state they are read in, the name of their
file and the date of their opening, sorts them on each column — the latest opened first without a
sort — and counts what it retains (``meta.total``). The state is the one the import is read in:
an ``analysed`` import whose report expired reads ``expired``, one that runs and whose task failed
reads ``failed``, as ``getImport`` reads them. Every answer is checked against the contract.
"""

from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from costs_support import report_row
from nodes_support import faults
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from sqlalchemy import insert

from waterfall.core.exchanges.states import status_read
from waterfall.core.exchanges.tables import IMPORT_STATUSES, ImportReport
from waterfall.platform.database import utc_now
from waterfall.platform.tasks import BackgroundTask

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

# The states whose import keeps no instant of expiry, and those that do (``EXPIRING``).
NO_EXPIRY = ("analysing", "failed", "refused")


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def path(stage: Scene) -> str:
    """Give the path of the imports of the project of the stage."""
    return f"{PROJECTS}/{stage.project['project_id']}/imports"


def opened(day: int) -> datetime:
    """Give an instant of the first days of January 2026, the opening of an import."""
    return datetime(2026, 1, day, 9, 0, tzinfo=UTC)


def write(stage: Scene, filename: str, day: int, **overrides: object) -> str:
    """Write an import of the actual costs opened on ``day`` of January; give its identifier."""
    identifier = uuid4()
    status = str(overrides.get("status", "applied"))
    expiry = None if status in NO_EXPIRY else utc_now() + timedelta(days=1)
    row = report_row(
        UUID(stage.project["project_id"]),
        id=identifier,
        filename=filename,
        created_at=opened(day),
        **{"expires_at": expiry, **overrides},
    )
    with stage.owner.begin() as connection:
        connection.execute(insert(ImportReport).values(**row))
    return str(identifier)


def task(stage: Scene, status: str) -> UUID:
    """Write a task of an import that ended in ``status``; give it."""
    identifier = uuid4()
    failed = status == "failed"
    with stage.owner.begin() as connection:
        connection.execute(
            insert(BackgroundTask).values(
                id=identifier,
                kind="import_analysis",
                status=status,
                progress=100,
                payload={},
                problem={"code": "INTERNAL_ERROR", "status": 500} if failed else None,
                correlation_id="trial",
                attempts=1,
                submitted_at=opened(1),
                finished_at=opened(1),
            )
        )
    return identifier


def read(api: ContractClient, stage: Scene, **query: str | int) -> dict[str, Any]:
    """Read the imports as the manager does, with a query that must be accepted."""
    answer = api.get(path(stage), headers=stage.manager.headers, params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def names(page: dict[str, Any]) -> list[str]:
    """Give the file names of a page of imports, in their order."""
    return [item["filename"] for item in page["items"]]


def four(stage: Scene) -> None:
    """Write four imports of the actual costs, opened on four days, of four states."""
    write(stage, "Extraction Étude.xlsx", 1, status="applied", period_from=date(2026, 1, 1))
    write(stage, "extraction-mai.xlsx", 2, status="abandoned", period_from=None, period_to=None)
    write(stage, "Zéro.xlsx", 3, status="refused", period_from=date(2026, 2, 1))
    # A period of March, ordered as the database wants it (US-4570): after the others by its start,
    # before them by its end.
    march = {"period_from": date(2026, 3, 1), "period_to": date(2026, 3, 31)}
    write(stage, "avril.xlsx", 4, status="applied", **march)


@pytest.mark.story("US-4620")
def test_without_a_sort_the_latest_opened_comes_first_as_before(
    api: ContractClient, stage: Scene
) -> None:
    four(stage)
    page = read(api, stage)
    assert names(page) == [
        "avril.xlsx",
        "Zéro.xlsx",
        "extraction-mai.xlsx",
        "Extraction Étude.xlsx",
    ]
    assert page["meta"]["total"] == 4


@pytest.mark.story("US-4620")
def test_the_name_of_the_file_is_a_text_the_import_contains_ignoring_case_and_accents(
    api: ContractClient, stage: Scene
) -> None:
    four(stage)
    assert sorted(names(read(api, stage, filename="ETUDE"))) == ["Extraction Étude.xlsx"]
    assert sorted(names(read(api, stage, filename="extraction"))) == [
        "Extraction Étude.xlsx",
        "extraction-mai.xlsx",
    ]
    assert read(api, stage, filename="zero")["meta"]["total"] == 1
    assert read(api, stage, filename="nothing")["items"] == []


@pytest.mark.story("US-4620")
def test_the_state_and_the_period_of_the_opening_retain_what_they_say_and_the_total_follows(
    api: ContractClient, stage: Scene
) -> None:
    four(stage)
    applied = read(api, stage, status="applied")
    assert (names(applied), applied["meta"]["total"]) == (
        ["avril.xlsx", "Extraction Étude.xlsx"],
        2,
    )
    window = read(api, stage, **{"from": "2026-01-02T09:00:00Z", "to": "2026-01-04T09:00:00Z"})
    assert names(window) == ["Zéro.xlsx", "extraction-mai.xlsx"]
    both = read(api, stage, status="applied", **{"from": "2026-01-02T09:00:00Z"})
    assert names(both) == ["avril.xlsx"]
    page = read(api, stage, status="applied", limit=1, offset=1)
    assert (names(page), page["meta"]) == (
        ["Extraction Étude.xlsx"],
        {"limit": 1, "offset": 1, "total": 2},
    )
    assert read(api, stage, status="failed")["items"] == []
    alone = read(api, stage, kind="actual_costs", status="refused")
    assert names(alone) == ["Zéro.xlsx"]
    assert read(api, stage, kind="estimate")["items"] == []


@pytest.mark.story("US-4620")
def test_the_state_filtered_and_sorted_is_the_one_the_import_is_read_in(
    api: ContractClient, stage: Scene
) -> None:
    # The same judgment as ``status_read``: one import per state of its row and of its task, each
    # retained by the state it reads, and by no other.
    now = utc_now()
    past, future = now - timedelta(hours=1), now + timedelta(days=1)
    lost, done = task(stage, "failed"), task(stage, "succeeded")
    cases: list[tuple[str, dict[str, object], bool, datetime | None]] = []
    for status in IMPORT_STATUSES:
        for expires_at in (past, future):
            for task_id, failed in ((None, False), (lost, True), (done, False)):
                expiry = None if status in NO_EXPIRY else expires_at
                cases.append((status, {"task_id": task_id}, failed, expiry))
    written: dict[str, str] = {}
    for number, (status, extra, failed, expiry) in enumerate(cases):
        name = f"case-{number:03}.xlsx"
        write(stage, name, 1 + number % 28, status=status, expires_at=expiry, **extra)
        written[name] = status_read(status, expiry, now, task_failed=failed)
    for state in IMPORT_STATUSES:
        asked = read(api, stage, status=state, limit=500)
        expected = sorted(name for name, read_as in written.items() if read_as == state)
        assert sorted(names(asked)) == expected, state
        assert asked["meta"]["total"] == len(expected), state
    # The sort by state follows the enumeration, on the state read.
    ordered = read(api, stage, sort_by="status", limit=500)["items"]
    ranks = [IMPORT_STATUSES.index(item["status"]) for item in ordered]
    assert ranks == sorted(ranks)
    assert {"expired", "failed"} <= {item["status"] for item in ordered}


@pytest.mark.story("US-4620")
def test_each_column_sorts_the_absent_values_after_the_others_in_ascending_order(
    api: ContractClient, stage: Scene
) -> None:
    four(stage)

    def order(column: str, way: str = "asc") -> list[str]:
        return names(read(api, stage, sort_by=column, sort_order=way))

    assert order("created_at") == [
        "Extraction Étude.xlsx",
        "extraction-mai.xlsx",
        "Zéro.xlsx",
        "avril.xlsx",
    ]
    assert order("created_at", "desc") == order("created_at")[::-1]
    # In code point order: the capitals before the lower case letters.
    assert order("filename") == [
        "Extraction Étude.xlsx",
        "Zéro.xlsx",
        "avril.xlsx",
        "extraction-mai.xlsx",
    ]
    assert order("filename", "desc") == order("filename")[::-1]
    # In the order of the enumeration — applied, abandoned, refused —, equals the latest first.
    assert order("status") == [
        "avril.xlsx",
        "Extraction Étude.xlsx",
        "extraction-mai.xlsx",
        "Zéro.xlsx",
    ]
    assert order("status", "desc") == [
        "Zéro.xlsx",
        "extraction-mai.xlsx",
        "avril.xlsx",
        "Extraction Étude.xlsx",
    ]
    # The period by its start or its end; an import that declared none after the others in
    # ascending order and before them in descending order.
    assert order("period_from") == [
        "Extraction Étude.xlsx",
        "Zéro.xlsx",
        "avril.xlsx",
        "extraction-mai.xlsx",
    ]
    assert order("period_from", "desc")[0] == "extraction-mai.xlsx"
    assert order("period_to") == [
        "avril.xlsx",
        "Zéro.xlsx",
        "Extraction Étude.xlsx",
        "extraction-mai.xlsx",
    ]
    assert order("period_to", "desc")[0] == "extraction-mai.xlsx"


@pytest.mark.story("US-4620")
def test_a_period_inverted_or_a_filter_that_cannot_apply_is_refused_on_its_parameter(
    api: ContractClient, stage: Scene
) -> None:
    four(stage)

    def refused(**query: str | int) -> list[tuple[str, str, dict[str, Any]]]:
        return faults(api.get(path(stage), headers=stage.manager.headers, params=query))

    assert refused(**{"from": "2026-06-01T00:00:00Z", "to": "2026-05-01T00:00:00Z"}) == [
        ("/query/to", "VALUE_OUT_OF_RANGE", {"minimum": "2026-06-01T00:00:00Z"})
    ]
    assert refused(**{"from": "2026-13-01T00:00:00Z"})[0][:2] == ("/query/from", "DATE_INVALID")
    assert refused(status="finished")[0][0] == "/query/status"
    assert refused(sort_by="colour")[0][0] == "/query/sort_by"
    assert refused(kind="remaining_cost")[0][0] == "/query/kind"
    long = refused(filename="x" * 256)
    assert long == [("/query/filename", "VALUE_TOO_LONG", {"max_length": 255})]
    assert refused(filename="")[0][:2] == ("/query/filename", "VALUE_REQUIRED")


@pytest.mark.story("US-4620")
def test_a_nul_character_in_the_name_of_the_file_is_refused_on_its_parameter(
    api: ContractClient, stage: Scene
) -> None:
    answer = api.get(path(stage), headers=stage.manager.headers, params={"filename": "a\x00b"})
    assert faults(answer) == [("/query/filename", "VALIDATION_FAILED", {})]
