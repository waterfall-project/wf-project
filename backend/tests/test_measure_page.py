# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reads of the planning and estimate pages, and the project measured (US-5720).

``make measure-core ONLY=page`` counts the statements of each read the two pages make;
``PROJECT`` and ``MEASURE_SET`` say which project is measured, of which set. The tool is no
requirement's: its tests cite the story whose criteria it carries.
"""

import json
from typing import TYPE_CHECKING

import pytest

import measure.__main__
import measure.page
import measure.target
from measure.__main__ import main
from measure.page import SOURCES, fields_of, measure_page, planning_kinds
from measure.target import MeasureError, locate
from waterfall.core.access_roles.interface import (
    RoleWrite,
    create_role,
    effective_permissions,
    predefined_roles,
)
from waterfall.platform.audit import Act
from waterfall.platform.cache import IndicatorsCache
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import utc_now
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from measure.report import Measure
    from waterfall.platform.database import Database
    from waterfall.platform.queue import TaskQueue

pytestmark = pytest.mark.story("US-5720")

_COMMON = [
    "getProject",
    "getRevision",
    "listRevisions",
    "listCostStructures",
    "listNodes",
    "getWorkBreakdown",
    "listRisks",
]


@pytest.fixture
def cache(queue: TaskQueue) -> Iterator[IndicatorsCache]:
    opened = IndicatorsCache.of(queue, 60)
    yield opened
    opened.close()


@pytest.fixture
def platform(witness: Database) -> Database:
    """Give the witness with the predefined roles a bootstrap makes, which the template lacks."""
    with (
        logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM),
        witness.transaction() as session,
    ):
        for role in predefined_roles("fr"):
            write = RoleWrite(role.label, role.permissions, is_predefined=True)
            create_role(session, write, Act(None, utc_now()))
    return witness


def _measured(database: Database, cache: IndicatorsCache, runs: int) -> Measure:
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        return measure_page(database, locate(database), cache, runs)


def _reads(measured: Measure, page: str) -> list[str]:
    return [str(row["read"]) for row in measured.rows if row["page"] == page]


def test_each_read_of_the_planning_and_of_the_estimate_says_its_statements(
    platform: Database, cache: IndicatorsCache, capsys: pytest.CaptureFixture[str]
) -> None:
    witness = platform
    manager = locate(witness).manager_id
    with witness.transaction() as session:
        held = effective_permissions(session, manager)

    measured = _measured(witness, cache, 2)

    # The manager of the witness holds no role: given for the passage, withdrawn after it.
    assert held == ()
    with witness.transaction() as session:
        assert effective_permissions(session, manager) == ()
    assert any("held no role" in note for note in measured.notes)
    assert _reads(measured, "shell") == [
        "getMe",
        "getReferenceSettings",
        "getInstallation",
        "listTasks",
    ]
    assert _reads(measured, "planning") == [*_COMMON, "listTimelines", "getDurationUnits"]
    estimate = _reads(measured, "estimate")
    assert estimate[: len(_COMMON)] == _COMMON
    assert estimate[len(_COMMON) : len(_COMMON) + 5] == [
        "getEstimateIndicators",
        "getMissingRates",
        "listCostCategories",
        "listResourceRoles",
        "listSubprojects",
    ]
    for row in measured.rows:
        assert row["status"] == 200, row
        assert int(row["first_statements"]) > 0, row
        assert int(row["statements"]) > 0, row
    for page in ("shell", "planning", "estimate"):
        rows = [row for row in measured.rows if row["page"] == page]
        assert measured.facts[f"{page}_reads"] == len(rows)
        assert measured.facts[f"{page}_statements"] == sum(int(row["statements"]) for row in rows)
    # The records of the requests do not go to the standard output, where the report goes.
    assert "request.completed" not in capsys.readouterr().out


def test_the_pages_of_a_list_after_the_first_are_read_as_the_front_reads_them(
    platform: Database, cache: IndicatorsCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(measure.page, "PAGE_LIMIT", 2)

    measured = _measured(platform, cache, 1)

    offsets = [
        row.get("offset", 0)
        for row in measured.rows
        if row["page"] == "estimate" and row["read"] == "listCostCategories"
    ]
    assert len(offsets) > 1
    assert offsets == list(range(0, 2 * len(offsets), 2))


def test_a_manager_without_a_role_on_a_database_without_the_roles_is_said(
    witness: Database, cache: IndicatorsCache
) -> None:
    with pytest.raises(MeasureError, match="make service-install"):
        _measured(witness, cache, 1)


def test_the_fields_asked_are_those_the_front_declares() -> None:
    planning = fields_of(SOURCES, "planning").split(",")
    estimate = fields_of(SOURCES, "estimate").split(",")

    assert planning_kinds(SOURCES) == "task"
    assert planning[0] == "node_id"
    assert "predecessors" in planning
    assert "task.total_float" in planning
    assert "estimate_line.unit_disbursement" in estimate
    assert "estimate_line.unit_disbursement" not in planning
    assert len(planning) == len(set(planning))


def test_a_front_whose_fields_cannot_be_read_is_said_and_nothing_is_guessed(
    tmp_path: Path,
) -> None:
    with pytest.raises(MeasureError, match=r"nodes\.tsx"):
        fields_of(tmp_path, "planning")
    (tmp_path / "planning.tsx").write_text("export const OTHER = 1;\n", encoding="utf-8")
    with pytest.raises(MeasureError, match="PLANNING_KINDS"):
        planning_kinds(tmp_path)


def test_a_code_no_project_bears_is_refused_by_its_name(witness: Database) -> None:
    with pytest.raises(MeasureError, match=r"no project .* bears the code PRJ-00:"):
        locate(witness, "PRJ-00")


def test_a_project_named_is_found_beyond_the_first_page_of_its_search(
    witness: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(measure.target, "_PAGE_LIMIT", 1)

    assert locate(witness, "PRJ-001").code == "PRJ-001"


def _without_platform(monkeypatch: pytest.MonkeyPatch, asked: list[tuple[str, bool]]) -> None:
    def nowhere(*_: object) -> str:
        return "nowhere"

    def located(_: object, code: str) -> str:
        return code

    def passage(*arguments: object, witness: bool) -> tuple[Measure, ...]:
        asked.append((str(arguments[1]), witness))
        return ()

    monkeypatch.setattr(measure.__main__, "address_from_environment", nowhere)
    monkeypatch.setattr(measure.__main__, "database_of", nowhere)
    monkeypatch.setattr(measure.__main__, "locate", located)
    monkeypatch.setattr(measure.__main__, "_passage", passage)


@pytest.mark.parametrize(
    ("arguments", "measured", "project"),
    [
        ([], "witness", "PRJ-001"),
        (["--set", "standard"], "standard", "DA.2511-c01"),
        (["--set", "standard", "--project", "DA.2417"], "standard", "DA.2417"),
        (["--project", "PRJ-002"], "witness", "PRJ-002"),
    ],
)
def test_the_report_says_the_set_and_the_project_measured(
    arguments: list[str],
    measured: str,
    project: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[tuple[str, bool]] = []
    _without_platform(monkeypatch, asked)
    report = tmp_path / "report.json"

    assert main([*arguments, "--json", str(report)]) == 0

    subject = json.loads(report.read_text(encoding="utf-8"))["subject"]
    assert (subject["set"], subject["project"]) == (measured, project)
    assert asked == [(project, measured == "witness")]


@pytest.mark.parametrize("arguments", [["--set", "standard"], ["--project", "PRJ-002"]])
def test_the_branches_asked_off_the_project_of_the_witness_are_refused_before_any_read(
    arguments: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asked: list[tuple[str, bool]] = []
    _without_platform(monkeypatch, asked)

    assert main([*arguments, "--only", "branches"]) == 1

    assert asked == []
    assert "branches reads PRJ-001 of the witness alone" in capsys.readouterr().err


def test_the_passage_by_default_off_the_witness_says_the_branches_are_not_measured(
    witness: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def address() -> str:
        return ""

    def opened(_: str) -> Database:
        return witness

    monkeypatch.setattr(measure.__main__, "address_from_environment", address)
    monkeypatch.setattr(measure.__main__, "database_of", opened)
    monkeypatch.setattr(measure.__main__, "DEFAULT_PARTS", ("branches",))
    report = tmp_path / "report.json"

    assert main(["--set", "standard", "--project", "PRJ-001", "--json", str(report)]) == 0

    (measured,) = json.loads(report.read_text(encoding="utf-8"))["measures"]
    assert measured["name"] == "branches"
    assert "summary" not in measured
    assert measured["notes"][0].startswith("not measured")


def test_the_page_is_played_when_asked_alone() -> None:
    assert "page" in measure.__main__.PARTS
    assert "page" not in measure.__main__.DEFAULT_PARTS
