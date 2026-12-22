# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A reserve of partitions of size nought leaves before it takes any lock (US-5130, #5056).

``reserve_project_partitions(project, size)`` (``0055``) made whole the sets of the reserve that
were not, under the locks of ``create_project_partitions`` (``0026``), before it counted the reserve
against ``size``: with a size of 0 (``WATERFALL_PARTITION_RESERVE_SIZE=0``, the reserve
inhibited) it took those locks, without waiting, to complete a set no one asks for. It now returns
false as soon as the size is read as 0, before the advisory lock of the partitions and before any
table lock: with 0 the count of the reserve is never below the size, so the answer is the same, and
nothing is taken. A negative or null size is still refused.

The function replaced is the one ``0076`` (``0076_guards_by_statement``, EP-45) leaves, which puts
the guards by statement on each partition it makes; the exit at nought comes before its lock, the
rest unchanged. The migration was written on ``0075`` as ``0076``, and renumbered ``0080`` when
``main``, which had its own ``0076`` to ``0079``, was taken back into ``epic/EP-39``.

The function is replaced in place (``CREATE OR REPLACE``): its owner, its ``SECURITY DEFINER``, its
search path and the rights of the role of the service stay. The descent gives back the function of
``0076``, read from its module.
"""

import importlib
from typing import TYPE_CHECKING

from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0080"
down_revision: str | None = "0079"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

START = "CREATE OR REPLACE FUNCTION reserve_project_partitions("
LOCK = "    -- PARTITIONS_LOCK (core/revisions/interface/revisions.py)"
EXIT = """    IF size = 0 THEN
        -- The reserve is inhibited: no set is made whole, and no lock is taken (#5056).
        RETURN false;
    END IF;
"""


def _function_of_0076() -> str:
    """Give the text of ``reserve_project_partitions`` as ``0076`` replaces it, guards included."""
    module = importlib.import_module("waterfall.migrations.versions.0076_guards_by_statement")
    functions: str = module.partition_functions(guarded=True)
    return functions[functions.index(START) :]


def upgrade() -> None:
    """Replace the function by the one that leaves at size nought, before any lock."""
    former = _function_of_0076()
    if LOCK not in former:
        message = "the function of 0076 is not the one this migration replaces"
        raise RuntimeError(message)
    op.execute(former.replace(LOCK, EXIT + LOCK, 1))


def downgrade() -> None:
    """Give back the function of ``0076``."""
    op.execute(_function_of_0076())
