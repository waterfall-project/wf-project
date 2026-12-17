# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4590] The rank of the nodes of the organisation: migration 0074 (#6259).

Each node that exists takes its rank among its siblings, the roots among themselves, in the order
the tree was read in before it — the label in the order of the code points, then the identifier —:
no tree changes its look. The key of the ranks holds under a parent and among the roots, checked at
the end of the statement; the check refuses a rank under one. A node the code before the rank
writes — created without one, or moved under another parent with the one it had — goes after the
last of its siblings. The descent drops it all.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from project_rows import STAMP
from sqlalchemy import insert, select, text, update
from sqlalchemy.exc import IntegrityError

from waterfall.core.resource_settings.interface import NodeFilters, list_nodes
from waterfall.core.resource_settings.tables import OrgNode
from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.database import Database

if TYPE_CHECKING:
    from sqlalchemy import Engine

# Labels whose order of the code points is not a language's: capitals, then lowercase, then
# accents; and two roots of one label, ordered by their identifiers.
ROOTS = ("Zèbre", "Zed", "abc", "Édith", "Même", "Même")
CHILDREN = ("é", "b", "B", "Z")
POSED = text(
    "SELECT conname, convalidated FROM pg_constraint "
    "WHERE conrelid = 'org_node'::regclass AND conname = ANY(:names)"
)
TRIGGERS = text(
    "SELECT tgname FROM pg_trigger WHERE tgrelid = 'org_node'::regclass AND NOT tgisinternal"
)
KEY, CHECK = "uq_org_node_parent_id", "ck_org_node_rank_positive"


def node(label: str, parent: UUID | None = None, **values: Any) -> dict[str, Any]:
    """Give the row of an active node, its code drawn, without a rank unless one is given."""
    return {
        "id": uuid4(),
        "code": uuid4().hex[:20],
        "label": label,
        "parent_id": parent,
        "is_active": True,
        **STAMP,
        **values,
    }


def ranks(engine: Engine) -> dict[UUID, int]:
    """Read the rank of every node."""
    with engine.connect() as connection:
        return dict(connection.execute(select(OrgNode.id, OrgNode.rank)).all())


def version(engine: Engine) -> str:
    """Read the version the database is at."""
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


@pytest.mark.story("US-4590")
def test_the_nodes_that_exist_are_ranked_in_the_order_they_were_read_in_and_the_descent_drops_it(
    empty_engine: Engine,
) -> None:
    # [US-4590] « la migration donne à chaque nœud existant son rang dans l'ordre d'aujourd'hui,
    # par libellé puis identifiant : aucun arbre ne change d'aspect » ; the key and the check are
    # validated, the descent drops them with the trigger and the column.
    upgrade(empty_engine, "0073")
    roots = [node(label) for label in ROOTS]
    under = roots[1]["id"]
    children = [node(label, under) for label in CHILDREN]
    with empty_engine.begin() as connection:
        connection.execute(insert(OrgNode), roots)
        connection.execute(insert(OrgNode), children)
    upgrade(empty_engine, "0074")
    assert version(empty_engine) == "0074"
    ranked = ranks(empty_engine)
    for rows in (roots, children):
        by_label = sorted(rows, key=lambda each: (each["label"], each["id"]))
        assert [ranked[each["id"]] for each in by_label] == list(range(1, len(rows) + 1))
    with Database(empty_engine).transaction() as session:
        read = list_nodes(session, NodeFilters(), may_change=False)
    assert [view.label for view in read] == [
        "Même",
        "Même",
        "Zed",
        "B",
        "Z",
        "b",
        "é",
        "Zèbre",
        "abc",
        "Édith",
    ]
    with empty_engine.connect() as connection:
        assert dict(connection.execute(POSED, {"names": [KEY, CHECK]}).all()) == {
            KEY: True,
            CHECK: True,
        }
        assert list(connection.execute(TRIGGERS).scalars()) == [
            "org_node_rank_of_a_writer_without_it"
        ]
    downgrade(empty_engine, "0073")
    assert version(empty_engine) == "0073"
    with empty_engine.connect() as connection:
        assert connection.execute(POSED, {"names": [KEY, CHECK]}).all() == []
        assert connection.execute(TRIGGERS).all() == []
        columns = text(
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_name = 'org_node' AND column_name = 'rank'"
        )
        assert connection.execute(columns).scalar_one() == 0


@pytest.mark.story("US-4590")
def test_two_siblings_of_one_rank_or_a_rank_under_one_are_refused_and_a_swap_in_a_statement_passes(
    empty_engine: Engine,
) -> None:
    # [US-4590] « entier, positif, unique par parent (un index pour les racines) » : two roots of
    # one rank, two children of one parent of one rank, a rank of 0 are refused, each naming its
    # constraint; one rank under two parents is kept, and two siblings swap their ranks in one
    # statement, the key checked at its end.
    upgrade(empty_engine)
    root, other = node("R", rank=1), node("O", rank=2)
    first, second = node("A", root["id"], rank=1), node("B", root["id"], rank=2)
    with empty_engine.begin() as connection:
        connection.execute(insert(OrgNode), [root, other, first, second])
        connection.execute(insert(OrgNode).values(node("X", other["id"], rank=1)))
        connection.execute(
            update(OrgNode)
            .where(OrgNode.id.in_([first["id"], second["id"]]))
            .values(rank=3 - OrgNode.rank)
        )
    assert (ranks(empty_engine)[first["id"]], ranks(empty_engine)[second["id"]]) == (2, 1)
    for row, name in (
        (node("S", rank=1), KEY),
        (node("C", root["id"], rank=2), KEY),
        (node("D", root["id"], rank=0), CHECK),
    ):
        with pytest.raises(IntegrityError, match=name), empty_engine.begin() as connection:
            connection.execute(insert(OrgNode).values(row))


@pytest.mark.story("US-4590")
def test_a_node_the_code_before_the_rank_writes_goes_after_the_last_of_its_siblings(
    empty_engine: Engine,
) -> None:
    # [US-4590] WF-DAT-0140: the code before 0074 writes no rank. A node it creates goes after the
    # last of its siblings, a root after the last root; one it moves under another parent with
    # the rank it had, after the last of its new siblings; a rank written is kept.
    upgrade(empty_engine)
    root = node("R", rank=4)
    first, last = node("A", root["id"], rank=1), node("B", root["id"], rank=3)
    with empty_engine.begin() as connection:
        connection.execute(insert(OrgNode), [root, first, last])
        added, new_root = node("C", root["id"]), node("S")
        connection.execute(insert(OrgNode).values(added))
        connection.execute(insert(OrgNode).values(new_root))
        moved = node("M", new_root["id"], rank=1)
        connection.execute(insert(OrgNode).values(moved))
        connection.execute(
            update(OrgNode).where(OrgNode.id == moved["id"]).values(parent_id=root["id"])
        )
    held = ranks(empty_engine)
    assert (held[added["id"]], held[new_root["id"]], held[moved["id"]]) == (4, 5, 5)
    with empty_engine.begin() as connection:
        connection.execute(
            update(OrgNode)
            .where(OrgNode.id == moved["id"])
            .values(parent_id=new_root["id"], rank=7)
        )
        connection.execute(update(OrgNode).where(OrgNode.id == first["id"]).values(label="Autre"))
    assert ranks(empty_engine)[moved["id"]] == 7
    assert ranks(empty_engine)[first["id"]] == 1
