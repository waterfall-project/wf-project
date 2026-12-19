# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The base of a branch: found, kept apart, and the state of its branches carried over.

The base of a differential is the copy of the main structure it was taken from (EP-08, "La base
d'un différentiel et sa mise à jour"): created with its differential (``create_differential``),
deleted with it (``abandon_structure``), taken up with it by the copy of a revision
(``copy_structures``) — all in ``structures``. A branch — a differential, the own estimate of a
risk — names its base (``base_id``), which several may name (EP-45, "Le modèle des branches").
This module gives what the other modules ask of it: the base of a branch, which its reading
compares it to (``branch_base``, ``branch_bases`` for many), that of a branch whole alone
(``whole_base``, US-4890), and the branches of a base, by which a refusal that concerns a task of
the base names the task of a branch (``base_branches``, #4213); the conditions that a column of
structures names no base (``not_a_base``, ``in_no_base`` across the projects), which what counts
the nodes or the lines of a revision or of a project leaves out, and only structures that hold
their lineages alone (``holds_its_lineages``), which a reading by lineage reads; whether a
structure is read as a diff (``read_against_base``), a differential or the own estimate of a risk,
whole or pruned (EP-30); whether a differential is up to date (``differential_up_to_date``), which
the loader of the witness asks before a merge (US-2560/L2); and, at the end of the copy of a
revision, the state of each differential it took up, up to date or out of date, as it was in the
revision marked
(``keep_differential_states``).

Written by US-3050/L2; the link turned round by US-4880/L1; ``whole_base`` by US-4890/L1.
"""

from typing import TYPE_CHECKING

from sqlalchemy import exists, select, update

from waterfall.core.revisions.interface.own_estimates import pruned_against
from waterfall.core.revisions.interface.shared import MAIN, bears_main_counter, main_counter
from waterfall.core.revisions.interface.structures import AMENDMENT, BASE, RISK
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from sqlalchemy import ColumnElement, SQLColumnExpression
    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface.revisions import RevisionCopy
    from waterfall.core.revisions.interface.structures import StructureFacts


def branch_base(session: Session, project_id: UUID, structure_id: UUID) -> UUID | None:
    """Give the base a branch names, in its revision; ``None`` for a structure that names none.

    A differential merged keeps its base in the revision its merge marks: it is read against it
    there (WF-REV-0100).
    """
    return session.scalar(
        select(CostStructure.base_id).where(
            CostStructure.project_id == project_id,
            CostStructure.id == structure_id,
            CostStructure.kind.in_((AMENDMENT, RISK)),
        )
    )


def whole_base(session: Session, project_id: UUID, structure_id: UUID) -> UUID | None:
    """Give the base a branch whole names; ``None`` for one pruned, or a structure that names none.

    An own estimate pruned against its base names it still, but holds what it designates alone
    (US-4890): what compares a whole branch to its base — the gap its severity is — does not read
    it.
    """
    return session.scalar(
        select(CostStructure.base_id).where(
            CostStructure.project_id == project_id,
            CostStructure.id == structure_id,
            CostStructure.kind.in_((AMENDMENT, RISK)),
            CostStructure.pruned.is_(False),
        )
    )


def branch_bases(
    session: Session, project_id: UUID, structure_ids: Collection[UUID]
) -> dict[UUID, UUID]:
    """Give the base of each branch named, in one statement; one that names none is left out.

    ``branch_base`` for many: a reading of the differentials of a revision does not ask once for
    each.
    """
    if not structure_ids:
        return {}
    rows = session.execute(
        select(CostStructure.id, CostStructure.base_id).where(
            CostStructure.project_id == project_id,
            CostStructure.id.in_(structure_ids),
            CostStructure.kind.in_((AMENDMENT, RISK)),
            CostStructure.base_id.is_not(None),
        )
    )
    return {structure_id: base_id for structure_id, base_id in rows if base_id is not None}


def base_branches(session: Session, project_id: UUID, structure_id: UUID) -> tuple[UUID, ...]:
    """Give the branches that name a base, by their identifiers; none for a structure no base.

    A differential and the own estimate of a risk name their base (EP-45, "Le modèle des
    branches"): several may name the same.
    """
    return tuple(
        session.scalars(
            select(CostStructure.id)
            .where(
                CostStructure.project_id == project_id,
                CostStructure.base_id == structure_id,
                CostStructure.kind.in_((AMENDMENT, RISK)),
            )
            .order_by(CostStructure.id)
        ).all()
    )


def not_a_base(
    structure: SQLColumnExpression[UUID],
    project: UUID | SQLColumnExpression[UUID],
    revision: UUID | SQLColumnExpression[UUID] | None = None,
) -> ColumnElement[bool]:
    """Say of a column of structures that it names no base of a differential (US-3050).

    For the tables of the planning, which hold the column and do not name this table: what counts
    the nodes or the lines of a project — of a revision, ``revision`` given — leaves the bases out,
    in the statement that counts. ``project`` and ``revision``, a value or the column of the row.
    """
    criteria = [CostStructure.project_id == project, CostStructure.kind == BASE]
    if revision is not None:
        criteria.append(CostStructure.revision_id == revision)
    return structure.not_in(select(CostStructure.id).where(*criteria))


def in_no_base(
    structure: SQLColumnExpression[UUID], project: SQLColumnExpression[UUID]
) -> ColumnElement[bool]:
    """Say of a column of structures that it names no base, the project being a column of the row.

    ``not_a_base`` for a statement that reads the lines of many projects: its ``NOT IN`` is
    correlated on the project of each row, so the database runs it once for each row — two minutes,
    on the 2.7 million lines of the reference set —, where this ``NOT EXISTS`` is a join
    (US-2990/L5, #4486).
    """
    return ~(
        exists()
        .where(
            CostStructure.project_id == project,
            CostStructure.id == structure,
            CostStructure.kind == BASE,
        )
        .correlate_except(CostStructure)
    )


def holds_its_lineages(
    structure: SQLColumnExpression[UUID], project: UUID, revision: UUID
) -> ColumnElement[bool]:
    """Say of a column of structures that it is one of a revision that holds its lineages alone.

    The main structure alone: a differential, the own estimate of a risk and their bases copy the
    main structure under its lineages (US-3050, EP-30), and a reading by lineage reads none of them.
    """
    return structure.in_(
        select(CostStructure.id).where(
            CostStructure.project_id == project,
            CostStructure.revision_id == revision,
            CostStructure.kind == MAIN,
        )
    )


def read_against_base(session: Session, project_id: UUID, facts: StructureFacts) -> bool:
    """Tell whether a structure is read as a diff: a differential, an own estimate whole or pruned.

    The own estimate of a risk is read so while it is whole, against its base, as a differential is,
    and once pruned, against what it is exact against: the main structure of the marked revision it
    names, or its base (EP-30, "La lecture", US-3070/L4, US-4890); one that has neither — consumed
    and taken up empty by the next revision — is read as it is.
    """
    if facts.is_differential:
        return True
    if not facts.is_own_estimate:
        return False
    return (
        branch_base(session, project_id, facts.structure_id) is not None
        or pruned_against(session, project_id, facts.structure_id) is not None
    )


def differential_up_to_date(session: Session, project_id: UUID, structure_id: UUID) -> bool:
    """Tell whether a differential is up to date; false for a structure that is no differential.

    Up to date while the main structure of its revision bears the counter its base was taken at
    (US-3050).
    """
    row = session.scalars(
        select(CostStructure).where(
            CostStructure.project_id == project_id,
            CostStructure.id == structure_id,
            CostStructure.kind == AMENDMENT,
        )
    ).first()
    if row is None:
        return False
    return bears_main_counter(row, main_counter(session, project_id, row.revision_id))


def keep_differential_states(copy: RevisionCopy) -> None:
    """Give each differential, and own estimate, the copy took up the state it had in the source.

    Called once every table is copied, the main structure of the copy redated: a differential up
    to date in the revision marked bears the counter of the main structure of the copy, and is up
    to date in it; one out of date keeps ``NEVER_BORNE``, which the main structure never bears
    (``FIRST_VERSION`` and after), and stays out of date until its update (WF-REV-0100, US-3050).
    The own estimate of a risk keeps its state alike (EP-30, "Les états d'un devis propre"). The
    base of the state of the main structure of the source — the one its up-to-date branches name,
    taken up once — is the state of the main structure of the copy, and bears its counter; another
    keeps ``NEVER_BORNE``, a state no birth finds (EP-45).
    """
    source_counter = main_counter(copy.session, copy.project_id, copy.source)
    held = copy.session.scalars(
        select(CostStructure.id).where(
            CostStructure.project_id == copy.project_id,
            CostStructure.revision_id == copy.source,
            CostStructure.kind.in_((AMENDMENT, RISK, BASE)),
            CostStructure.is_merged.is_(False),
            CostStructure.main_lock_version == source_counter,
        )
    ).all()
    copies = [copy.identifiers[each] for each in held if each in copy.identifiers]
    if not copies:
        return
    copy.session.execute(
        update(CostStructure)
        .where(CostStructure.project_id == copy.project_id, CostStructure.id.in_(copies))
        .values(main_lock_version=main_counter(copy.session, copy.project_id, copy.target))
        .execution_options(synchronize_session=False)
    )
