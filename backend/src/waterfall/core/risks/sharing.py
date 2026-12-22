# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reserve for risks: the shares of the reference, private to the module (US-2610/L1).

A revision becomes the reference of its project by a designation, or by a merge that designates the
revision it marks (``register_designation``): the module then writes, for each risk the revision
evaluates, the provision the risk bears in that reference (``risk_reference_share``, M-01) —

- identified in the revision, the provision its line carries: the severity weighted by the
  probability, to the cent (WF-RIS-0010);
- occurred or dismissed before it, the share it had in the reference before, nought when it had
  none: the reserve keeps what it owed to the risks that left the identified state, and an amendment
  never decreases it.

The reserve is their sum, and nothing writes it again: a review, a variance, an occurrence, the
entry of an own estimate do not move it. A designation that corrects the previous one (WF-REV-0040:
no revision was marked since) takes its shares back and writes the revision's own, from the
reference before the one it replaces (the order of their inscriptions in the journal, not the
instants, which may be equal); a revision designated again writes its shares anew.
"""

from typing import TYPE_CHECKING

from sqlalchemy import delete, func, select

from waterfall.core.risks.commands import IDENTIFIED
from waterfall.core.risks.reading import NOUGHT, provision_of, recorded_severity
from waterfall.core.risks.tables import RiskEvaluation, RiskReferenceShare
from waterfall.platform.audit import AuditEntry

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.revisions.interface import ReferenceDesignated


def _delete_shares(session: Session, project_id: UUID, revision_id: UUID) -> None:
    session.execute(
        delete(RiskReferenceShare)
        .where(
            RiskReferenceShare.project_id == project_id,
            RiskReferenceShare.revision_id == revision_id,
        )
        .execution_options(synchronize_session=False)
    )


def _reference_before(session: Session, project_id: UUID) -> UUID | None:
    """Give the reference that holds shares and was designated last.

    Only a correction needs it, once the shares of the revision designated and of the reference it
    replaces are gone, so that neither is found: the order is that of the inscriptions of the
    designations in the journal, whose identifiers are drawn in time order, never the instants of
    the designations, which the witness may impose twice the same. The order of the identifiers
    (uuid7) is strict only within one process: two processes drawing in the same millisecond are
    not ordered. It is enough, the designations of a project being serialized by its lock (#4182).
    """
    return session.scalar(
        select(RiskReferenceShare.revision_id)
        .join(AuditEntry, AuditEntry.object_id == RiskReferenceShare.revision_id)
        .where(
            RiskReferenceShare.project_id == project_id,
            AuditEntry.action == "reference_designate",
        )
        .order_by(AuditEntry.id.desc())
        .limit(1)
    )


def shares_of(session: Session, project_id: UUID, revision_id: UUID) -> dict[UUID, Decimal]:
    """Give the share of each risk in a reference revision, in one statement."""
    return dict(
        session.execute(
            select(RiskReferenceShare.risk_id, RiskReferenceShare.provision_amount).where(
                RiskReferenceShare.project_id == project_id,
                RiskReferenceShare.revision_id == revision_id,
            )
        ).all()
    )


def reserve_of(session: Session, project_id: UUID, reference_id: UUID | None) -> Decimal:
    """Give the reserve a reference revision conserves: its shares summed, nought without one."""
    if reference_id is None:
        return NOUGHT
    total = session.scalar(
        select(func.sum(RiskReferenceShare.provision_amount)).where(
            RiskReferenceShare.project_id == project_id,
            RiskReferenceShare.revision_id == reference_id,
        )
    )
    return NOUGHT if total is None else total


def shares_written(
    evaluations: Iterable[RiskEvaluation], held: Mapping[UUID, Decimal]
) -> dict[UUID, Decimal]:
    """Give the share of each risk a revision evaluates, by risk, as its designation writes it.

    Pure: identified, the provision of the risk; occurred or dismissed, the share it had in the
    reference before (``held``), nought without one. The numeric examples of WF-RIS-0050 replay it
    (US-4730).
    """
    return {
        each.risk_id: (
            provision_of(recorded_severity(each), each.probability)
            if each.state == IDENTIFIED
            else held.get(each.risk_id, NOUGHT)
        )
        for each in evaluations
    }


def write_shares(designation: ReferenceDesignated) -> None:
    """Write the shares of a revision that has just become the reference of its project.

    In the transaction of the designation, under the lock of the project: the revision is marked,
    its evaluations no longer change. A correction takes back the shares of the reference it
    replaces first, so that the previous reference is the one before.
    """
    session, project_id = designation.session, designation.project_id
    revision_id = designation.revision_id
    _delete_shares(session, project_id, revision_id)
    before = designation.previous_id
    if designation.corrects and before is not None:
        _delete_shares(session, project_id, before)
        session.flush()
        before = _reference_before(session, project_id)
    session.flush()
    evaluations = session.scalars(
        select(RiskEvaluation)
        .where(RiskEvaluation.project_id == project_id, RiskEvaluation.revision_id == revision_id)
        .order_by(RiskEvaluation.risk_id)
    ).all()
    # A revision without evaluation writes no share and loses none: the evaluations of a reference
    # are copied to each revision after it, and a risk occurred or dismissed is never deleted
    # (``risk_not_cited``, ``risk_not_occurred``), so no share held by the reference before is left
    # without an evaluation to carry it.
    if not evaluations:
        return
    held = {} if before is None else shares_of(session, project_id, before)
    for risk_id, share in shares_written(evaluations, held).items():
        session.add(
            RiskReferenceShare(
                project_id=project_id,
                revision_id=revision_id,
                risk_id=risk_id,
                provision_amount=share,
                created_at=designation.at,
                created_by=designation.author,
            )
        )
    session.flush()
