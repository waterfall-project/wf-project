# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A revision holds one base by state of its main structure (EP-45, "Tables et migrations").

``cost_structure``: the branches born of the same state of the main structure share its base
(US-4880/L2), which bears the counter of that state (``main_lock_version``, ``0077``). The unique
index ``uq_cost_structure_base_counter``, partial on the kind ``base``, by project, revision and
counter, holds it: two births at one counter cannot make two bases. A base of no counter the main
structure bears (``0``, a base taken up out of date by the copy of a revision, or born for an own
estimate created again out of date) is never shared, and the index leaves it out. A differential
not merged names its base always: the check ``amendment_names_its_base``, which ``0077`` left open
while the tests wrote differentials without one.

No data is taken up (the decision of the author of 2026-12-13): the ascent refuses, saying it, while
two bases of one revision bear the same counter — what ``0077`` let a base of development hold,
each branch its own base —, or a differential not merged names none, as ``0077`` refuses a branch;
the database is made again. The descent drops the index and the check alone.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0078"
down_revision: str | None = "0077"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "cost_structure"
INDEX = "uq_cost_structure_base_counter"
SHARED = "kind = 'base' AND main_lock_version <> 0"
BASED = "kind <> 'amendment' OR is_merged OR base_id IS NOT NULL"

# The refusal of the ascent over two bases of one state, which no data of this migration merges.
REFUSE_ASCENT = """
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.cost_structure
        WHERE kind = 'base' AND main_lock_version <> 0
        GROUP BY project_id, revision_id, main_lock_version
        HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'two bases of a revision bear the same counter: no base that holds them '
            'is migrated, make the database again (EP-45)'
            USING ERRCODE = 'object_not_in_prerequisite_state';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.cost_structure
        WHERE kind = 'amendment' AND NOT is_merged AND base_id IS NULL
    ) THEN
        RAISE EXCEPTION 'a differential names no base: no base that holds one is migrated, make '
            'the database again (EP-45)'
            USING ERRCODE = 'object_not_in_prerequisite_state';
    END IF;
END
$$
"""


def upgrade() -> None:
    """Index the bases of a revision by the counter of the state they are; a differential based."""
    op.execute(REFUSE_ASCENT)
    op.create_check_constraint("amendment_names_its_base", TABLE, BASED)
    op.create_index(
        INDEX,
        TABLE,
        ["project_id", "revision_id", "main_lock_version"],
        unique=True,
        postgresql_where=sa.text(SHARED),
    )


def downgrade() -> None:
    """Drop the index of a base by counter, and the check of the base of a differential."""
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_constraint(op.f(f"ck_{TABLE}_amendment_names_its_base"), TABLE, type_="check")
