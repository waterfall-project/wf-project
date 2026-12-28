# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The settings of the project a revision keeps, under the permission that guards them (US-5450).

``Revision.inflation_rate`` and ``win_probability`` are absent, never null, for whoever does not
hold ``project_settings.read``, in every answer that carries a revision: ``listRevisions``,
``getRevision`` and ``updateRevision`` here, ``applyRateUpdate`` in ``test_rate_update.py``.
``compareRevisions`` carries no revision, and names neither to anyone. The permissions of the
readers of a grid are written once in ``api/``. Every answer is checked against the contract.
"""

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from nodes_support import Tree, mark
from opening_support import opened_revision
from projects_support import PROJECTS, Person, Scene, contribute, person
from projects_support import scene as make_scene

from waterfall.api import comparison, revisions
from waterfall.api.grid_readers import GRID_READERS

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5450")

SETTINGS = "project_settings.read"
GUARDED = {"inflation_rate", "win_probability"}
GRIDS = ("planning.read", "estimate.read", "remaining.read")
# The roles that read a revision without the settings of its project: one grid alone, the
# revisions alone, and all of them.
WITHOUT = [*((each,) for each in GRIDS), ("revisions.read",), ("revisions.read", *GRIDS)]
# What differs between two readers of a revision for another reason than its settings.
OF_THE_READER = {"available_commands", "snapshot"}
# The rates of the project at the marking of its first revision, then as they are today.
AT_MARKING = {"inflation_rate": "0.03", "win_probability": "0.6"}
TODAY = {"inflation_rate": "0.05", "win_probability": "0.7"}


@dataclass(frozen=True, slots=True)
class History:
    """A project whose marked revision keeps other rates than those its current one follows."""

    stage: Scene
    marked: str
    current: str

    @property
    def path(self) -> str:
        """Give the path of the revisions of the project."""
        return f"{PROJECTS}/{self.stage.project['project_id']}/revisions"

    def reader(self, realm: TestRealm, *permissions: str) -> Person:
        """Write a contributor of the project who holds ``permissions`` alone."""
        who = person(self.stage.database, realm, *permissions, name="Lou")
        contribute(self.stage.database, self.stage.project["project_id"], who, "contributor")
        return who


def set_rates(api: ContractClient, stage: Scene, rates: dict[str, str]) -> None:
    """Change the rates of the project of the stage, as its manager does."""
    path = f"{PROJECTS}/{stage.project['project_id']}"
    counter = api.get(path, headers=stage.manager.headers).json()["lock_version"]
    sent = {**rates, "lock_version": counter}
    answer = api.patch(path, headers=stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text


@pytest.fixture
def history(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> History:
    """Mark a revision of a task, open the next one, and change the rates of the project."""
    stage = make_scene(api, owner, database, realm)
    set_rates(api, stage, AT_MARKING)
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions"
    marked = opened_revision(api, path, stage.manager.headers)
    Tree(api, stage, marked).made("Câblage")
    mark(stage, marked)
    current = opened_revision(api, path, stage.manager.headers)
    set_rates(api, stage, TODAY)
    return History(stage, marked["revision_id"], current["revision_id"])


def read(api: ContractClient, path: str, who: Person) -> Any:
    """Read ``path`` as ``who`` does, who may."""
    answer = api.get(path, headers=who.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def by_revision(api: ContractClient, history: History, who: Person) -> dict[str, dict[str, Any]]:
    """Read the history of the project as ``who`` does, by revision."""
    return {each["revision_id"]: each for each in read(api, history.path, who)["items"]}


def shared(revision: dict[str, Any]) -> dict[str, Any]:
    """Give what every reader of a revision reads alike, its settings apart."""
    return {key: revision[key] for key in revision.keys() - GUARDED - OF_THE_READER}


@pytest.mark.parametrize("held", WITHOUT, ids="+".join)
def test_a_revision_is_read_without_the_settings_of_the_project_by_who_does_not_consult_them(
    api: ContractClient, history: History, realm: TestRealm, held: tuple[str, ...]
) -> None:
    # The keys are absent, not null, on the marked revision, which keeps its own, as on the current
    # one, whose columns are null and which follows its project; nothing else is missing.
    reader, manager = history.reader(realm, *held), history.stage.manager
    listed, whole = by_revision(api, history, reader), by_revision(api, history, manager)
    assert listed.keys() == {history.marked, history.current}
    for revision_id, each in listed.items():
        one = read(api, f"{history.path}/{revision_id}", reader)
        assert (each.keys() & GUARDED, one.keys() & GUARDED) == (set(), set())
        assert shared(each) == shared(one) == shared(whole[revision_id])


@pytest.mark.parametrize("held", WITHOUT, ids="+".join)
def test_a_revision_is_read_with_the_settings_of_the_project_by_who_consults_them(
    api: ContractClient, history: History, realm: TestRealm, held: tuple[str, ...]
) -> None:
    # The same roles, ``project_settings.read`` besides: the marked revision presents the rates of
    # its marking, the current one those of the project today.
    reader = history.reader(realm, *held, SETTINGS)
    listed = by_revision(api, history, reader)
    for revision_id, rates in ((history.marked, AT_MARKING), (history.current, TODAY)):
        one = read(api, f"{history.path}/{revision_id}", reader)
        assert {key: listed[revision_id][key] for key in GUARDED} == rates
        assert {key: one[key] for key in GUARDED} == rates


def test_the_settings_of_the_project_alone_do_not_open_its_revisions(
    api: ContractClient, history: History, realm: TestRealm
) -> None:
    # ``project_settings.read`` guards two fields; it is no permission to read a revision.
    reader = history.reader(realm, SETTINGS)
    for path in (history.path, f"{history.path}/{history.marked}"):
        answer = api.get(path, headers=reader.headers)
        assert (answer.status_code, answer.json()["code"]) == (404, "NOT_FOUND")


@pytest.mark.parametrize("held", [*((each,) for each in GRIDS), (*GRIDS, SETTINGS)], ids="+".join)
def test_a_comparison_names_the_settings_of_the_project_to_no_reader(
    api: ContractClient, history: History, realm: TestRealm, held: tuple[str, ...]
) -> None:
    # The comparison names its two revisions by their identifiers alone.
    asked = f"from_revision_id={history.marked}&to_revision_id={history.current}"
    path = f"{history.path}/comparison?{asked}"
    answer = api.get(path, headers=history.reader(realm, *held).headers)
    assert answer.status_code == 200, answer.text
    assert [each["task"]["label"] for each in answer.json()["items"]] == ["Câblage"]
    assert [each for each in GUARDED if each in answer.text] == []


def test_a_comparison_is_not_opened_by_the_permission_to_consult_the_revisions(
    api: ContractClient, history: History, realm: TestRealm
) -> None:
    # The readers of a grid compare; ``revisions.read``, which opens the history, does not.
    asked = f"from_revision_id={history.marked}&to_revision_id={history.current}"
    reader = history.reader(realm, "revisions.read", SETTINGS)
    answer = api.get(f"{history.path}/comparison?{asked}", headers=reader.headers)
    assert (answer.status_code, answer.json()["code"]) == (404, "NOT_FOUND")


@pytest.mark.parametrize("consults", [False, True])
def test_a_revision_written_is_answered_as_its_author_reads_it(
    api: ContractClient, history: History, realm: TestRealm, *, consults: bool
) -> None:
    # ``updateRevision`` answers the revision: writing it does not show the settings of the project.
    held = ("revisions.read", "revisions.write", *((SETTINGS,) if consults else ()))
    writer = history.reader(realm, *held)
    path = f"{history.path}/{history.current}"
    sent = {
        "description": "Relue",
        "lock_version": read(api, path, writer)["lock_version"],
    }
    answer = api.patch(path, headers=writer.headers, json=sent)
    assert answer.status_code == 200, answer.text
    written = answer.json()
    assert written["description"] == "Relue"
    expected = TODAY if consults else {}
    assert {key: written[key] for key in written.keys() & GUARDED} == expected


def test_the_permissions_of_the_readers_of_a_grid_are_written_once_in_the_api() -> None:
    # Any collection of ``api/`` that writes the three permissions, with that of the revisions or
    # not, is a second definition: only ``grid_readers.py`` has one, which the two modules read.
    assert GRIDS == GRID_READERS
    assert comparison.GRID_READERS is revisions.GRID_READERS is GRID_READERS
    assert ("revisions.read", *GRID_READERS) == revisions.READERS
    package = Path(revisions.__file__).parent
    writing = {
        path.name
        for path in package.glob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Tuple | ast.List | ast.Set)
        and {each.value for each in node.elts if isinstance(each, ast.Constant)}
        - {"revisions.read"}
        == set(GRIDS)
    }
    assert writing == {"grid_readers.py"}
