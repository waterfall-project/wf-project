# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The one way the tests write a node of the organisation straight into the table (US-4590).

The node takes the rank after the last of its siblings, written here, so that a rank the service
forgets to write is no longer given by the trigger that serves the version in place during an
update (``org_node_rank_of_a_writer_without_it``, WF-DAT-0140): the tests do not lean on it, and
the day a migration drops it, none of them breaks. ``ranked=False`` is for the tests that run at a
revision before the rank exists, and the tests of migration 0074 leave the rank out to try the
trigger.
"""

from typing import TYPE_CHECKING, Any

from project_rows import STAMP
from sqlalchemy import func, insert, select

from waterfall.core.resource_settings.tables import OrgNode

if TYPE_CHECKING:
    from sqlalchemy.engine import Connection
    from sqlalchemy.orm import Session


def insert_org_node(executor: Connection | Session, *, ranked: bool = True, **row: Any) -> None:
    """Write an active node (``id``, ``code``, ``label``, ``parent_id``…) after its siblings.

    The last rank is read, then the row written, with no lock: that is safe because the callers
    write in series inside one transaction, and would not be with concurrent writers.
    """
    values: dict[str, Any] = {"is_active": True, **STAMP, **row}
    if ranked:
        parent = values.get("parent_id")
        siblings = OrgNode.parent_id == parent if parent else OrgNode.parent_id.is_(None)
        last = executor.execute(select(func.max(OrgNode.rank)).where(siblings)).scalar()
        values["rank"] = (last or 0) + 1
    executor.execute(insert(OrgNode).values(**values))
