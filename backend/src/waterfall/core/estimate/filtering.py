# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the estimate of a differential exported filtered keeps, private to the module (US-4950).

Pure: the tasks of the differential, its lines and those of its base as the workbook writes them,
in, what the file carries out (WF-INTF-0110). By lineage, as the differential is read against its
base (WF-REV-0100):

- **a line** is kept when it is added — its lineage is not in the base — or modified: the base
  carries it under another task, or written otherwise, its quantities and its amounts as the grid of
  the differential shows them; a line unchanged is not kept, even under a task modified;
- **a task** is kept when the differential adds or modifies it (``designated``, the gap of the
  planning), or bears a line kept, and every ancestor of a task kept with it, to place what it
  bears, without its own lines unchanged;
- **what the differential removes** is not in the file, which the format cannot say removed: the
  lines of the base it no longer holds are counted, as the planning counts its tasks.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from uuid import UUID

    from waterfall.core.estimate.excel.model import Line

# A line as the filter compares it: the lineage of the task that bears it, and the line as the
# workbook writes it.
type Borne = tuple[UUID, Line]


@dataclass(frozen=True, slots=True)
class Kept:
    """What a filtered export carries, by lineage, and the lines of the base it no longer holds."""

    tasks: frozenset[UUID]
    lines: frozenset[UUID]
    removed_lines: int


def kept(
    parents: Mapping[UUID, UUID | None],
    lines: tuple[Mapping[UUID, Borne], Mapping[UUID, Borne]],
    designated: Collection[UUID],
) -> Kept:
    """Give what the estimate of a differential exported filtered carries.

    ``parents`` the parent of each task of the differential, by lineage, none at the first level;
    ``lines`` those of its base, then its own, each by lineage with the task that bears it;
    ``designated`` the tasks the differential adds or modifies.
    """
    base, own = lines
    held = frozenset(lineage for lineage, borne in own.items() if base.get(lineage) != borne)
    tasks: set[UUID] = set()
    for each in {*designated, *(own[lineage][0] for lineage in held)}:
        task: UUID | None = each
        while task is not None and task not in tasks and task in parents:
            tasks.add(task)
            task = parents[task]
    return Kept(frozenset(tasks), held, sum(1 for lineage in base if lineage not in own))
