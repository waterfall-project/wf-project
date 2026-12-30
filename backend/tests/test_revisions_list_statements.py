# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The history of a project is read in a number of statements its length does not change (US-5400).

``listRevisions`` judges the commands of each revision on what it bears: tasks and lines, a task of
its main structure, a differential not merged, an update of its rates. Asked revision by revision,
these facts made 110 statements for 24 revisions; they are read for a whole page at once
(``states.revision_states``), and ``state_of`` reads nothing. Here on two projects of one platform,
the same history once and three times as long, whose revisions bear, by turns, nothing, a task
alone, tasks and lines with a differential, the same without it, and tasks that the differential
alone holds; the last is current, opened the year after, its rates to update.
"""

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import YEAR, Costing, Lines, costing
from nodes_support import Tree, mark, opened
from planning_support import give_a_task
from projects_support import PROJECTS, Scene, create
from projects_support import scene as make_scene
from sqlalchemy import update
from statements_support import heard

from waterfall.core.cost_settings.interface import RateKey, set_hourly_rate
from waterfall.core.revisions.states import revision_state, revision_states
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5400")

# An instant of the year after the one the marked revisions are priced at.
LATER = datetime(YEAR + 1, 1, 12, 10, tzinfo=UTC)


@dataclass(frozen=True)
class Borne:
    """What a revision of the history bears, as its commands read it."""

    tasks_and_lines: bool = False
    main_task: bool = False
    unmerged_differential: bool = False
    rate_update: bool = False


NOTHING = Borne()
A_TASK_ALONE = Borne(main_task=True)
WITH_A_DIFFERENTIAL = Borne(tasks_and_lines=True, main_task=True, unmerged_differential=True)
ITS_DIFFERENTIAL_MERGED = Borne(tasks_and_lines=True, main_task=True)
IN_THE_DIFFERENTIAL_ALONE = Borne(tasks_and_lines=True, unmerged_differential=True)
CURRENT = Borne(tasks_and_lines=True, unmerged_differential=True, rate_update=True)


class History:
    """The revisions of a project, opened one after the other, and what each bears."""

    def __init__(self, api: ContractClient, stage: Scene, times: int) -> None:
        """Keep the project; each content is borne by ``times`` revisions."""
        self.api = api
        self.stage = stage
        self.times = times
        self.project_id = UUID(stage.project["project_id"])
        self.path = f"{PROJECTS}/{self.project_id}/revisions"
        self.borne: dict[UUID, Borne] = {}

    def open(self, borne: Borne) -> dict[str, Any]:
        """Open the next revision, which is to bear what is said."""
        revision = opened(self.api, self.stage)
        self.borne[UUID(revision["revision_id"])] = borne
        return revision

    def close(self, revision: dict[str, Any]) -> None:
        """Mark the revision, then its copies until ``times`` revisions bear what it bears."""
        mark(self.stage, revision, f"v{len(self.borne)}")
        borne = self.borne[UUID(revision["revision_id"])]
        for _ in range(self.times - 1):
            mark(self.stage, self.open(borne), f"v{len(self.borne)}")

    def amend(self, revision: dict[str, Any]) -> str:
        """Open a differential in the current revision, a copy of its main structure."""
        path = f"{self.path}/{revision['revision_id']}/structures"
        body = {"kind": "amendment", "label": f"Avenant {len(self.borne)}"}
        answer = self.api.post(path, headers=self.stage.manager.headers, json=body)
        assert answer.status_code == 201, answer.text
        return answer.json()["structure_id"]

    def empty_main(self, revision: dict[str, Any]) -> None:
        """Delete every task of the main structure, their lines with them, as the manager does."""
        tree = Tree(self.api, self.stage, revision)
        while tasks := [each for each in tree.items() if each["kind"] == "task"]:
            answer = self.api.delete(
                f"{tree.path}/nodes/{tasks[0]['node_id']}",
                headers=self.stage.manager.headers,
                params={"lock_version": tasks[0]["lock_version"]},
            )
            assert answer.status_code == 200, answer.text

    def read(self) -> list[dict[str, Any]]:
        """List the revisions of the project, the latest first."""
        answer = self.api.get(self.path, headers=self.stage.manager.headers)
        assert answer.status_code == 200, answer.text
        items: list[dict[str, Any]] = answer.json()["items"]
        return items


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the category and the role the lines name, rated this year and the next."""
    costs = costing(stage.database)
    with stage.database.transaction() as session:
        key = RateKey(costs.labour, LATER.year)
        set_hourly_rate(session, key, Decimal("70.00"), None, Act(None, utc_now()))
    return costs


@pytest.fixture
def histories(
    api: ContractClient, stage: Scene, costs: Costing, monkeypatch: pytest.MonkeyPatch
) -> tuple[History, History]:
    """Give the same history of two projects, the second three times as long."""
    longer = replace(stage, project=create(api, stage.manager, label="Poste de commande B"))
    made = History(api, stage, 1), History(api, longer, 3)
    for history in made:
        _live(history, costs)
    monkeypatch.setattr("waterfall.worker.opening.utc_now", lambda: LATER)
    for history in made:
        history.open(CURRENT)
    return made


def _live(history: History, costs: Costing) -> None:
    """Open and mark the revisions of a history, each content borne in turn."""
    owner = history.stage.owner
    history.close(history.open(NOTHING))

    revision = history.open(A_TASK_ALONE)
    with owner.begin() as connection:
        give_a_task(connection, UUID(revision["revision_id"]))
    history.close(revision)

    revision = history.open(WITH_A_DIFFERENTIAL)
    tree = Tree(history.api, history.stage, revision)
    line = {"quantity": "1", "resource_role_id": str(costs.role), "hours": "10"}
    Lines(tree).made(tree.made("Câblage"), **line)
    history.amend(revision)
    history.close(revision)

    # The merge written around the service, as ``test_revisions_courses`` does.
    revision = history.open(ITS_DIFFERENTIAL_MERGED)
    revision_id = UUID(revision["revision_id"])
    with owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.revision_id == revision_id, CostStructure.kind == "amendment")
            .values(is_merged=True)
        )
    history.close(revision)

    revision = history.open(IN_THE_DIFFERENTIAL_ALONE)
    history.amend(revision)
    history.empty_main(revision)
    history.close(revision)


def test_the_history_is_read_in_as_many_statements_whatever_the_number_of_its_revisions(
    histories: tuple[History, History], stage: Scene
) -> None:
    # « le nombre de ses requêtes ne croît pas avec le nombre de révisions » : the whole request,
    # its guards and its authors included, on histories of the same contents.
    counted: list[int] = []
    for history, expected in zip(histories, (6, 16), strict=True):
        with heard(stage.database.engine) as sent:
            read = history.read()
        assert [UUID(each["revision_id"]) for each in read] == list(reversed(history.borne))
        assert len(read) == expected
        counted.append(len(sent))
    short, long = counted
    assert long == short, f"{short} statements for 6 revisions, {long} for 16"


def test_the_facts_of_a_revision_are_its_own_read_alone_or_with_the_others(
    histories: tuple[History, History], stage: Scene
) -> None:
    # A page reads at once what a revision read alone answers: its state, and all it is described
    # by. Each revision bears what its history gave it, whatever its neighbours bear.
    short, long = histories
    for history in histories:
        with stage.database.transaction() as session:
            statuses = {
                each: "draft" if borne == CURRENT else "marked"
                for each, borne in history.borne.items()
            }
            together = revision_states(session, history.project_id, statuses)
            alone = {
                each: revision_state(session, history.project_id, each) for each in history.borne
            }
        assert together == alone
        assert {
            each: Borne(
                state.has_tasks_and_lines,
                state.has_main_task,
                state.unmerged_differential,
                state.rate_update_available,
            )
            for each, state in together.items()
        } == history.borne
    for listed in short.read():
        answer = short.api.get(
            f"{short.path}/{listed['revision_id']}", headers=stage.manager.headers
        )
        read = answer.json()
        # What a marked revision keeps of the reference is given by its reading alone.
        read.pop("snapshot", None)
        assert read == listed
    # The facts are those of the project named: a revision of another bears nothing in it.
    with stage.database.transaction() as session:
        foreign = dict.fromkeys(long.borne, "marked")
        found = revision_states(session, short.project_id, foreign).values()
        assert {
            (each.has_tasks_and_lines, each.has_main_task, each.unmerged_differential)
            for each in found
        } == {(False, False, False)}
