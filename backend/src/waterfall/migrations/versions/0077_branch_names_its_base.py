# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A branch names its base, and an own estimate says it is pruned (EP-45, "Tables et migrations").

``cost_structure``: the link between a branch and its base is turned round. The base no longer names
its differential (``differential_id``, ``0038``, its key, its check ``differential_of_its_kind`` and
the index ``uq_cost_structure_base``, one base by differential, all gone); a differential and the
own estimate of a risk name their base (``base_id``), a key to a structure of the same project and
the same revision, which several branches may name. The check ``base_of_its_kind`` says who names
one: a differential or an own estimate, no other kind; a differential written around the service
without one stays admitted, as it was before (``0038`` held the key of the base alone). A base
bears the counter of the state of the main structure it is (``main_lock_version``): the check
``main_counter_of_its_kind`` extends to the kind ``base``. ``pruned``, true for an own estimate
pruned; ``pruned_of_its_kind`` rewritten: a pruned one names the marked revision or its base, one
of the two, and a marked revision is named by a pruned one alone. The column is added with the
default false, which the main structures take, and keeps it: a structure is born whole.

The index of a base by counter, which makes two branches born of the same state share it, is
US-4880/L2's.

No data is taken up (the decision of the author of 2026-12-13): the migration refuses to apply,
saying it, while a structure of the kind ``amendment``, ``risk`` or ``base`` exists, as ``0062``
does; the databases of development are made again, the witness loaded again, and the platform of
trials, with its real data, is to be loaded again. The descent refuses likewise.
"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0077"
down_revision: str | None = "0076"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "cost_structure"
BASE_INDEX = "uq_cost_structure_base"
# The key of a base to its differential (``0038``), then of a branch to its base: the convention
# names both by their first column, the project.
KEY = f"fk_{TABLE}_project_id_{TABLE}"
# The kinds that keep the counter of the main structure, before and after.
FORMER_COUNTED = "kind IN ('amendment', 'risk')"
COUNTED = "kind IN ('amendment', 'risk', 'base')"
FORMER_PRUNED = "pruned_revision_id IS NULL OR kind = 'risk'"
PRUNED = (
    "(pruned_revision_id IS NULL OR pruned)"
    " AND (NOT pruned OR (kind = 'risk' AND (pruned_revision_id IS NULL) <> (base_id IS NULL)))"
)
BASE_OF_ITS_KIND = "base_id IS NULL OR kind IN ('amendment', 'risk')"

# The refusal of the ascent over a branch or a base of before, which no data of this migration takes
# up (the decision of the author of 2026-12-13).
REFUSE_ASCENT = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.cost_structure WHERE kind IN ('amendment', 'risk', 'base')) THEN
        RAISE EXCEPTION 'a differential, an own estimate or a base exists: no base that holds one '
            'is migrated, make the database again (EP-45)'
            USING ERRCODE = 'object_not_in_prerequisite_state';
    END IF;
END
$$
"""
# The refusal of the descent over a branch or a base, whose link 0076 cannot hold.
REFUSE_DESCENT = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.cost_structure WHERE kind IN ('amendment', 'risk', 'base')) THEN
        RAISE EXCEPTION 'a differential, an own estimate or a base exists: no base that holds one '
            'is taken back to 0076, make the database again (EP-45)'
            USING ERRCODE = 'object_not_in_prerequisite_state';
    END IF;
END
$$
"""


def _check(name: str, clause: str) -> None:
    """Replace a check of the table by the clause given, under the same name."""
    op.drop_constraint(op.f(f"ck_{TABLE}_{name}"), TABLE, type_="check")
    op.create_check_constraint(name, TABLE, clause)


def upgrade() -> None:
    """Turn the link of a base round; say an own estimate pruned; a base keeps its counter."""
    op.execute(REFUSE_ASCENT)
    op.drop_index(BASE_INDEX, table_name=TABLE)
    op.drop_constraint(KEY, TABLE, type_="foreignkey")
    op.drop_constraint(op.f(f"ck_{TABLE}_differential_of_its_kind"), TABLE, type_="check")
    op.drop_column(TABLE, "differential_id")
    op.add_column(TABLE, sa.Column("base_id", sa.Uuid(), nullable=True))
    op.add_column(
        TABLE, sa.Column("pruned", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.create_foreign_key(
        None,
        TABLE,
        TABLE,
        ["project_id", "base_id", "revision_id"],
        ["project_id", "id", "revision_id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint("base_of_its_kind", TABLE, BASE_OF_ITS_KIND)
    _check("main_counter_of_its_kind", f"(main_lock_version IS NOT NULL) = ({COUNTED})")
    _check("pruned_of_its_kind", PRUNED)


def downgrade() -> None:
    """Make the base name its differential again; refused while a branch or a base exists."""
    op.execute(REFUSE_DESCENT)
    _check("pruned_of_its_kind", FORMER_PRUNED)
    _check("main_counter_of_its_kind", f"(main_lock_version IS NOT NULL) = ({FORMER_COUNTED})")
    op.drop_constraint(op.f(f"ck_{TABLE}_base_of_its_kind"), TABLE, type_="check")
    op.drop_constraint(KEY, TABLE, type_="foreignkey")
    op.drop_column(TABLE, "pruned")
    op.drop_column(TABLE, "base_id")
    op.add_column(TABLE, sa.Column("differential_id", sa.Uuid(), nullable=True))
    op.create_check_constraint(
        "differential_of_its_kind", TABLE, "(differential_id IS NOT NULL) = (kind = 'base')"
    )
    op.create_foreign_key(
        None,
        TABLE,
        TABLE,
        ["project_id", "differential_id", "revision_id"],
        ["project_id", "id", "revision_id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        BASE_INDEX,
        TABLE,
        ["project_id", "differential_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'base'"),
    )
