# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The copy of a structure checks its references by the key of the nodes (US-5660, #7517).

A structure copied is one the statistics do not know. Once their most common values cover the whole
column, PostgreSQL believes it empty, and checks the parent of each node copied, the node of each
task, the two tasks of each link and the node of each conflict by the index of the structures: every
check reads again all the rows already copied. The change of the default calendar, which copies a
base an amendment and an own estimate share (``split_shared_bases``), took fifteen seconds so in the
queue. Held here by the rows the copy reads through that index, not by a duration.
"""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from nodes_support import opened
from planning_support import link_row, main_structure, node_row, task_row
from project_rows import projects_with_partitions
from projects_support import scene as make_scene
from sqlalchemy import func, insert, select, text

from waterfall.core.planning.interface import open_differential
from waterfall.core.planning.tables import Node, Task, TaskLink, TaskLinkConflict
from waterfall.core.planning.writing import Writer
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

if TYPE_CHECKING:
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient

    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5660")

# The tasks of the structure copied: enough for the server to prefer an index to the whole table.
TASKS = 1000
# How many times the two copies may read the rows of a structure by its index: none is needed, a few
# are no fault. The checks that read them again read millions of rows here.
READINGS = 4
# The projects beside the one copied: a plan without the values prices the partition of each, so the
# server keeps planning each check with its values, as it does on a platform in use.
PROJECTS = 15


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def read_by_structure(session: Session, project_id: UUID) -> int:
    """Count the rows the transaction has read by the index of the structures of the nodes."""
    read = session.scalar(
        text(
            "SELECT sum(pg_stat_get_xact_tuples_returned(entry.indexrelid)) "
            "FROM pg_index AS entry JOIN pg_attribute AS first "
            "ON first.attrelid = entry.indrelid AND first.attnum = entry.indkey[0] "
            "WHERE entry.indrelid = to_regclass(:partition) AND first.attname = 'structure_id'"
        ),
        {"partition": f"node_p_{project_id.hex}"},
    )
    assert read is not None
    return int(read)


def test_the_copy_of_a_structure_does_not_read_again_what_it_copied(
    api: ContractClient, stage: Scene
) -> None:
    # A criterion of US-5660: the partition, analysed when it held the main structure alone, says
    # its one value covers it whole; the differential opened copies a tree, its links and their
    # conflicts twice, for itself and for its base.
    revision_id = UUID(opened(api, stage)["revision_id"])
    summary, tasks = uuid4(), [uuid4() for _ in range(TASKS)]
    with stage.owner.begin() as connection:
        project_id, main = main_structure(connection, revision_id)
        place = (project_id, revision_id, main)
        connection.execute(insert(Node).values(**node_row(*place, id=summary)))
        connection.execute(
            insert(Node),
            [
                node_row(*place, id=each, parent_id=summary, rank=rank)
                for rank, each in enumerate(tasks, start=1)
            ],
        )
        connection.execute(
            insert(Task), [task_row(project_id, each, main) for each in (summary, *tasks)]
        )
        links = [
            link_row(*place, *pair, in_conflict=True)
            for pair in zip(tasks[::2], tasks[1::2], strict=True)
        ]
        connection.execute(insert(TaskLink), links)
        in_place = {"project_id": project_id, "revision_id": revision_id, "structure_id": main}
        connection.execute(
            insert(TaskLinkConflict),
            [{**in_place, "link_id": row["id"], "node_id": row["successor_id"]} for row in links],
        )
        connection.execute(text(f"ANALYZE node_p_{project_id.hex}"))
    writer = Writer(Act(stage.manager.user_id, utc_now()), None)
    with projects_with_partitions(stage.owner, PROJECTS), stage.database.transaction() as session:
        before = read_by_structure(session, project_id)
        copy = open_differential(session, (project_id, revision_id), "Avenant", writer)
        read = read_by_structure(session, project_id) - before
        assert read <= READINGS * TASKS
        # What the copy writes is whole: its nodes under the copy of their parent, its links and
        # their conflicts.
        parent = select(Node.id).where(Node.structure_id == copy, Node.parent_id.is_(None))
        children = select(func.count()).where(
            Node.structure_id == copy, Node.parent_id == parent.scalar_subquery()
        )
        assert session.scalar(children) == TASKS
        linked = select(func.count()).where(TaskLink.structure_id == copy)
        assert session.scalar(linked) == TASKS // 2
        conflicting = select(func.count()).where(TaskLinkConflict.structure_id == copy)
        assert session.scalar(conflicting) == TASKS // 2
        assert session.scalar(select(func.current_setting("plan_cache_mode"))) == "auto"
