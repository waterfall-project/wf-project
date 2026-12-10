# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The course of the differentials through the history of a project (US-4250, WF-REV-0070).

Computed at the reading, from the structures of kind ``amendment`` of the project, followed from one
revision to the next by their lineage, which the copy of a revision keeps; nothing else keeps it
(EP-42, « Décisions »). The revisions of a project form a chain: each is opened as the copy of the
last marked one, its source (``source_revision_id``), and a current revision abandoned whole is
deleted with its rows. A lineage is thus carried by a run of revisions of the chain:

- created in the first of them;
- merged in the one whose structure is merged (``is_merged``): the copy does not take up a merged
  differential, so that revision is the last of the run;
- abandoned in the revision that follows the last of the run, when that one carries it not merged
  and is followed: the differential was deleted from it while it was current
  (``deleteCostStructure``). The abandonment is an absence: that revision names it abandoned, its
  last mention, without structure and under the label it bore last. Deleted in the revision of its
  creation, before any marking, a differential has no row left, and appears nowhere. The last
  revision of the chain, current or marked, has no follower: a differential it carries goes on —
  the abandonment of a whole current revision abandons none, the next revision taking it up.

``outcome`` says what becomes of the differential in the revision read (#6025, point 2): ``carried``
on each revision of its run but the one of its merge, ``merged`` there, ``abandoned`` on the mention
of its abandonment; ``ended_revision_id`` the revision of its merge or of its abandonment, the same
on each, null while it is neither. The differentials of a revision come in the order of their
labels.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from sqlalchemy import select

from waterfall.core.revisions.interface.shared import AMENDMENT
from waterfall.core.revisions.tables import CostStructure, Revision

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

# What becomes of a differential in a revision, as the contract says it (``DifferentialOutcome``).
type DifferentialOutcome = Literal["carried", "merged", "abandoned"]


@dataclass(frozen=True, slots=True)
class DifferentialCourse:
    """A differential as a revision of the history carries it (``RevisionDifferential``).

    ``structure_id`` its structure in the revision, none on the mention of its abandonment.
    """

    lineage_id: UUID
    structure_id: UUID | None
    label: str
    created_revision_id: UUID
    outcome: DifferentialOutcome
    ended_revision_id: UUID | None


@dataclass(frozen=True, slots=True)
class _Carried:
    """A structure of a differential, in the revision that carries it."""

    revision_id: UUID
    structure_id: UUID
    label: str
    is_merged: bool


def _ranks(sources: Mapping[UUID, UUID | None]) -> dict[UUID, int]:
    """Give each revision its place in the chain: 0 for the first, one more than its source."""
    ranks: dict[UUID, int] = {}
    for revision in sources:
        path: list[UUID] = []
        at: UUID | None = revision
        while at is not None and at not in ranks:
            path.append(at)
            at = sources.get(at)
        rank = -1 if at is None else ranks[at]
        for each in reversed(path):
            rank += 1
            ranks[each] = rank
    return ranks


def _course(
    lineage_id: UUID,
    carried: list[_Carried],
    followers: Mapping[UUID, UUID],
) -> list[tuple[UUID, DifferentialCourse]]:
    """Give the mentions of one lineage, by revision, its carriers ordered along the chain."""
    created, last = carried[0].revision_id, carried[-1]
    abandoned = None if last.is_merged else followers.get(last.revision_id)
    ended = last.revision_id if last.is_merged else abandoned
    mentions = [
        (
            each.revision_id,
            DifferentialCourse(
                lineage_id,
                each.structure_id,
                each.label,
                created,
                "merged" if each.is_merged else "carried",
                ended,
            ),
        )
        for each in carried
    ]
    if abandoned is not None:
        mentions.append(
            (
                abandoned,
                DifferentialCourse(lineage_id, None, last.label, created, "abandoned", abandoned),
            )
        )
    return mentions


def differential_courses(
    session: Session, project_id: UUID
) -> dict[UUID, tuple[DifferentialCourse, ...]]:
    """Give, by revision of a project, the differentials it carries and their course; see above.

    A revision that carries none and names no abandonment is absent.
    """
    sources: dict[UUID, UUID | None] = {
        row.id: row.source_revision_id
        for row in session.execute(
            select(Revision.id, Revision.source_revision_id).where(
                Revision.project_id == project_id
            )
        )
    }
    ranks = _ranks(sources)
    followers = {source: revision for revision, source in sources.items() if source is not None}
    lineages: dict[UUID, list[_Carried]] = defaultdict(list)
    for revision, structure, lineage, label, is_merged in session.execute(
        select(
            CostStructure.revision_id,
            CostStructure.id,
            CostStructure.lineage_id,
            CostStructure.label,
            CostStructure.is_merged,
        ).where(CostStructure.project_id == project_id, CostStructure.kind == AMENDMENT)
    ):
        lineages[lineage].append(_Carried(revision, structure, label, is_merged))
    courses: dict[UUID, list[DifferentialCourse]] = defaultdict(list)
    for lineage, carried in lineages.items():
        carried.sort(key=lambda each: ranks[each.revision_id])
        for revision, mention in _course(lineage, carried, followers):
            courses[revision].append(mention)
    return {
        revision: tuple(sorted(mentions, key=lambda each: (each.label, str(each.lineage_id))))
        for revision, mentions in courses.items()
    }
