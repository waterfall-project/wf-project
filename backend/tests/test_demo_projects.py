# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The projects of the demonstration set, loaded on a platform that holds its reference.

Two small projects of ``tests/demo_projects/`` exercise the whole format: an offer in two rounds,
the order, monthly reviews, a risk that occurs and one dismissed, an amendment, a draft left open,
and a project closed. The anchor is a month of the past, so that the runs are alike whenever.
"""

import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from demo_support import DEMO, Provider, installed, loaded, refusals, rows
from project_rows import empty_database
from realm import KEY
from support import bearer

from waterfall.demo import main as demo
from waterfall.demo import projects
from waterfall.demo.description import read_description
from waterfall.demo.project_format import Anchor
from waterfall.demo.project_model import identifier
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.identifiers import drawn_in_order
from waterfall.witness.description import Witness

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient, Logs

    from waterfall.platform.database import Database

FILES = Path(__file__).parent / "demo_projects"
ANCHOR = Anchor(year=2026, month=11)
# The instant the identifiers of the installation are drawn under, when two are compared.
INSTALLED_AT = datetime(2019, 1, 1, tzinfo=UTC)
# The visitor of the set, who reads every project.
VISITOR = "visiteur@acme.example"


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Provider:
    """Play the identity provider in place of the clients of the realm."""
    played = Provider()
    monkeypatch.setattr(demo, "KeycloakAdmin", played)
    return played


@pytest.fixture
def platform(owner: Engine, database: Database) -> Database:
    """Give an installed platform."""
    installed(owner)
    return database


@dataclass(frozen=True)
class Loading:
    """A platform to load the set on: its database, its provider, its logs, the set described."""

    url: str
    provider: Provider
    logs: Logs
    directory: Path


@pytest.fixture
def loading(
    platform: Database,
    service_database_url: str,
    provider: Provider,
    logs: Logs,
    described: Path,
) -> Loading:
    """Give an installed platform and the set with the two projects of the tests."""
    assert platform
    return Loading(service_database_url, provider, logs, described)


@pytest.fixture
def described(tmp_path: Path) -> Path:
    """Copy the set and add the two projects of the tests to it."""
    directory = tmp_path / "demo"
    shutil.copytree(DEMO, directory, ignore=shutil.ignore_patterns("projects"))
    shutil.copytree(FILES, directory / "projects")
    return directory


def test_the_projects_of_the_set_are_read_and_judged() -> None:
    act = Act(None, utc_now())
    source = Witness(DEMO, act)
    judged = projects.judge(source, read_description(source), ANCHOR, utc_now())
    assert [each.key for each in judged.projects] == ["drone"]


def test_the_projects_are_loaded_and_read_back_by_the_api(
    loading: Loading, api: ContractClient, realm: TestRealm
) -> None:
    provider, logs = loading.provider, loading.logs
    status, _ = loaded(loading.url, loading.directory, ANCHOR)
    assert status == 0, [each for each in logs.records if each.get("level") == "error"]
    subject = next(held.subject for held in provider.accounts.values() if held.email == VISITOR)
    headers = bearer(realm.token(subject, KEY))

    def read(path: str) -> Any:
        answer = api.get(f"/api/v1{path}", headers=headers)
        assert answer.status_code == 200, f"{path}: {answer.text}"
        return answer.json()

    states = "states=created,pricing,in_progress,completed"
    listed = {each["code"]: each for each in read(f"/projects?{states}")["items"]}
    assert set(listed) == {"DA.9001", "EN.9002"}
    assert listed["DA.9001"]["state"] == "in_progress"
    assert listed["EN.9002"]["state"] == "completed"
    essai = identifier("essai", "project")
    revisions = read(f"/projects/{essai}/revisions?limit=100")["items"]
    names = [each["version_name"] for each in revisions]
    assert {"Offre v1", "Offre v2", "Revue de juin 2026", "Avenant n°1"} <= set(names), names
    assert {"Revue d'août 2026", "Revue d'octobre 2026"} <= set(names), names
    assert [each["status"] for each in revisions].count("draft") == 1
    assert [each["is_reference"] for each in revisions].count(True) == 1
    coverage = read(f"/projects/{essai}/risks/coverage")
    assert (coverage["reserve"], coverage["occurred_cost"]) == ("5292.00", "7840.00")
    last = next(each for each in revisions if each["version_name"] == "Revue de novembre 2026")
    indicators = read(f"/projects/{essai}/indicators?revision_id={last['revision_id']}")
    assert (indicators["reference_budget"], indicators["actual_cost"]) == ("130548.00", "137162.15")
    closed = read(f"/projects/{identifier('essai-clos', 'project')}/indicators")
    assert (closed["remaining"], closed["earned_value"]) == ("0.00", "5900.00")
    risks = {each["label"]: each["state"] for each in read(f"/projects/{essai}/risks")["items"]}
    assert sorted(risks.values()) == ["dismissed", "dismissed", "occurred"]
    for path in (f"/projects/{essai}", f"/projects/{essai}/subprojects"):
        read(path)


@pytest.mark.usefixtures("platform")
def test_a_second_run_writes_nothing(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs, described: Path
) -> None:
    assert loaded(service_database_url, described, ANCHOR)[0] == 0
    provider.passwords.update(provider.accounts)
    before = rows(owner)
    assert loaded(service_database_url, described, ANCHOR) == (0, [])
    assert rows(owner) == before
    assert len(logs.named("demo.already_loaded")) == 1


@pytest.mark.heavy
@pytest.mark.usefixtures("database")
def test_two_platforms_loaded_hold_the_same_projects(
    owner: Engine, service_database_url: str, provider: Provider, described: Path
) -> None:
    held: list[dict[str, list[tuple[Any, ...]]]] = []
    for _ in range(2):
        with owner.begin() as connection:
            empty_database(connection)
        provider.accounts.clear()
        with drawn_in_order(INSTALLED_AT):
            installed(owner)
        assert loaded(service_database_url, described, ANCHOR)[0] == 0
        held.append(rows(owner, comparable=True))
    first, second = held
    for name in first:
        assert first[name] == second[name], name
    assert first["project"]
    assert first["estimate_line"]


@pytest.mark.usefixtures("platform")
def test_a_loading_stopped_after_a_project_is_taken_up(
    service_database_url: str,
    provider: Provider,
    logs: Logs,
    described: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    written = projects.ProjectWriting.run

    def stopped(writing: projects.ProjectWriting) -> None:
        if writing.file.key == "essai-clos":
            written(writing)
            return
        message = "stopped"
        raise RuntimeError(message)

    monkeypatch.setattr(projects.ProjectWriting, "run", stopped)
    assert loaded(service_database_url, described, ANCHOR)[0] == 1
    assert [each["project"] for each in logs.named("demo.project_loaded")] == ["essai-clos"]
    monkeypatch.setattr(projects.ProjectWriting, "run", written)
    assert loaded(service_database_url, described, ANCHOR)[0] == 0
    assert [each["project"] for each in logs.named("demo.project_loaded")] == [
        "essai-clos",
        "essai",
    ]
    assert provider.accounts


@pytest.mark.usefixtures("platform")
@pytest.mark.parametrize(
    "case",
    [
        (Anchor(year=2099, month=1), "demo_anchor_out_of_rates"),
        (Anchor(year=2023, month=2), "demo_anchor_out_of_rates"),
        (Anchor(year=2028, month=6), "demo_anchor_in_the_future"),
    ],
)
def test_an_anchor_that_does_not_fit_is_refused_and_nothing_is_written(
    owner: Engine, loading: Loading, case: tuple[Anchor, str]
) -> None:
    anchor, reason = case
    before = rows(owner)
    assert loaded(loading.url, loading.directory, anchor) == (1, [])
    assert refusals(loading.logs) == [reason]
    assert rows(owner) == before
    assert loading.provider.accounts == {}


@pytest.mark.usefixtures("platform")
def test_a_project_that_names_an_unknown_task_is_refused_and_nothing_is_written(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs, described: Path
) -> None:
    file = described / "projects" / "essai.json"
    file.write_text(file.read_text("utf-8").replace('"after": "arch"', '"after": "none"'), "utf-8")
    before = rows(owner)
    assert loaded(service_database_url, described, ANCHOR) == (1, [])
    assert refusals(logs) == ["demo_project_names_unknown"]
    assert rows(owner) == before
    assert provider.accounts == {}


@pytest.mark.parametrize("text", ["2026", "2026-13", "june"])
def test_an_anchor_that_is_no_month_stops_the_command(
    text: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert demo.main(["load-demo", "--anchor", text]) == 2
    assert "load-demo" in capsys.readouterr().err
