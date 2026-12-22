# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The exporters of the monthly breakdown tables of a project (US-4270/L1, WF-IHM-0130).

``spending_detail`` and ``workload_detail``, registered at the import of the interface in the
registry of the exchanges (``register_exporter``). Each calls again the reading the screen
presented — ``project_spending``, which ``getProjectSpending`` serves, and ``workload``, which
``getProjectWorkload`` serves — with the parameters the screen read it with
(``ExportOrder.reading``), and hands its rows to the sheet of the exchanges
(``monthly_breakdown_sheet``): the same rows in the same order, the months of the reading in
columns, its totals of the months. Nothing is summed here
that the reading does not give, but the total of a role of the workload, which the reading leaves
to its months, and the total of the workload.

The revision of the order judged the export (``export_estimate``); the reading takes it on the basis
``marked_remaining`` alone, as the parameter ``revision_id`` of the operation, and on the two other
bases the reference revision or the current one, as it does. What the reading refuses, the task
does, with the refusal of the reading (US-4270; #5977). The provenance at the head is that of the
exported image of a chart: the project, the revision the reading computed, its basis and its date of
calculation; and the filters of the screen, the subproject and the payment delays of the
projection, the organisation node of the workload.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.cost_settings.interface import read_reference_settings
from waterfall.core.costs.interface import UNASSIGNED
from waterfall.core.estimate.exporting import file_name
from waterfall.core.estimate.interface.spending import project_spending
from waterfall.core.estimate.interface.workload import workload
from waterfall.core.estimate.spending import SpendingAsked
from waterfall.core.estimate.workloading import WorkloadAsked, WorkloadBasis
from waterfall.core.exchanges.interface import (
    BreakdownRow,
    ExportedFile,
    MonthlyBreakdown,
    monthly_breakdown_sheet,
)
from waterfall.core.projects.interface import NOBODY, read_project, subproject_labels
from waterfall.core.revisions.interface import (
    read_revision,
    DRAFT,
)
from waterfall.platform.database import utc_now
from waterfall.platform.identifiers import read_identifier

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.spending import SpendingView
    from waterfall.core.estimate.workloading import WorkloadView
    from waterfall.core.exchanges.interface import ExportOrder, ExportReading

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# The fixed labels of the file (WF-INTF-0180): the provenance, the bases, the scopes.
PROJECT = "Projet"
CODE = "Code du projet"
REVISION = "Révision"
BASIS = "Base"
IN_PROGRESS = "En cours"
UNNAMED = "Sans nom"
BASES = {
    WorkloadBasis.REFERENCE_BUDGET: "Budget de la révision de référence",
    WorkloadBasis.MARKED_REMAINING: "Reste à engager d’une révision marquée",
    WorkloadBasis.CURRENT_REMAINING: "Reste à engager de la révision en cours",
}
SUBPROJECT = "Sous-projet"
WHOLE_PROJECT = "Tout le projet"
OUTSIDE_SUBPROJECTS = "Hors sous-projet"
PAYMENT_DELAYS = "Délais de paiement"
YES, NO = "Oui", "Non"
CURRENCY = "Devise"
ORG_NODE = "Nœud d’organisation"
EVERY_ROLE = "Tous les rôles"
UNIT = "Unité"
HOURS = "Heures"
HOURS_FORMAT = "#,##0.00"
ZERO = Decimal("0.00")

type Facts = tuple[tuple[str, str], ...]


def _reading(order: ExportOrder) -> tuple[ExportReading, WorkloadBasis, UUID | None]:
    """Give the reading an order asks, its basis, and the revision the reading is asked to take."""
    reading = order.reading
    if reading is None:
        message = "a monthly breakdown table is exported with the reading it presents"
        raise ValueError(message)
    basis = WorkloadBasis(reading.basis)
    revision = order.revision_id if basis is WorkloadBasis.MARKED_REMAINING else None
    return reading, basis, revision


def _head(
    session: Session, project_id: UUID, read: tuple[UUID, str], basis: WorkloadBasis, kind: str
) -> tuple[Facts, str]:
    """Give the provenance of a reading — project, revision read, basis — and the name of its file.

    ``read`` is the revision the reading computed and its status: the one under way is « En
    cours », a marked one is named by its version; ``kind`` ends the name of the file.
    """
    revision_id, status = read
    project = read_project(session, project_id, NOBODY)
    revision = read_revision(session, project_id, revision_id, NOBODY)
    version = None if status == DRAFT else revision.version_name
    named = IN_PROGRESS if status == DRAFT else (version or UNNAMED)
    facts: Facts = ((PROJECT, project.label),)
    if project.code:
        facts = (*facts, (CODE, project.code))
    facts = (*facts, (REVISION, named), (BASIS, BASES[basis]))
    return facts, file_name(project.code, project.label, (version, revision_id), kind)


def _scope(session: Session, project_id: UUID, scope: str) -> str:
    """Name the scope of a projection: the whole project, what falls under no subproject, or one."""
    if scope == "project":
        return WHOLE_PROJECT
    if scope == UNASSIGNED:
        return OUTSIDE_SUBPROJECTS
    subproject_id = read_identifier(scope)
    found = {} if subproject_id is None else subproject_labels(session, project_id, [subproject_id])
    return next(iter(found.values()), scope)


def spending_breakdown(session: Session, order: ExportOrder) -> tuple[MonthlyBreakdown, str]:
    """Give the detail of the spending projection an order asks for, and the name of its file."""
    reading, basis, revision = _reading(order)
    asked = SpendingAsked(
        basis, revision, reading.subproject_id, reading.payment_delays, utc_now(), NOBODY
    )
    view: SpendingView = project_spending(session, order.project_id, asked)
    read = (view.revision_id, view.revision_status)
    facts, name = _head(session, order.project_id, read, basis, "depenses")
    currency = read_reference_settings(session).currency_code
    facts = (
        *facts,
        (SUBPROJECT, _scope(session, order.project_id, view.scope)),
        (PAYMENT_DELAYS, YES if view.payment_delays else NO),
        (CURRENCY, currency),
    )
    rows: list[BreakdownRow] = []
    for nature in view.cost_types:
        rows.append(BreakdownRow(nature.label, 0, nature.months, nature.total))
        rows.extend(
            BreakdownRow(each.label, 1, each.months, each.total) for each in nature.categories
        )
    breakdown = MonthlyBreakdown(
        sheet="Dépenses",
        provenance=facts,
        computed_at=view.computed_at,
        label_header="Nature / catégorie de coût",
        number_format=f'#,##0.00 "{currency}"',
        months=tuple(month for month, _ in view.monthly_totals),
        rows=tuple(rows),
        monthly_totals=view.monthly_totals,
        total=view.total,
    )
    return breakdown, name


def _summed(months: tuple[tuple[str, Decimal], ...]) -> Decimal:
    return sum((hours for _, hours in months), ZERO)


def workload_breakdown(session: Session, order: ExportOrder) -> tuple[MonthlyBreakdown, str]:
    """Give the detail of the workload an order asks for, in hours, and the name of its file."""
    reading, basis, revision = _reading(order)
    asked = WorkloadAsked(basis, revision, reading.org_node_id, utc_now(), NOBODY)
    view: WorkloadView = workload(session, order.project_id, asked)
    read = (view.revision_id, view.revision_status)
    facts, name = _head(session, order.project_id, read, basis, "plan-de-charge")
    facts = (*facts, (ORG_NODE, view.org_node_label or EVERY_ROLE), (UNIT, HOURS))
    rows: list[BreakdownRow] = []
    for role in view.roles:
        months = tuple((each.month, each.hours) for each in role.months)
        rows.append(BreakdownRow(role.label, 0, months, _summed(months)))
        rows.extend(BreakdownRow(each.label, 1, each.months, each.hours) for each in role.tasks)
    breakdown = MonthlyBreakdown(
        sheet="Plan de charge",
        provenance=facts,
        computed_at=view.computed_at,
        label_header="Rôle / tâche",
        number_format=HOURS_FORMAT,
        months=tuple(month for month, _ in view.monthly_totals),
        rows=tuple(rows),
        monthly_totals=view.monthly_totals,
        total=_summed(view.monthly_totals),
    )
    return breakdown, name


class SpendingDetailExporter:
    """The exporter of the detail of the spending projection of a project (``Exporter``)."""

    def export(self, session: Session, order: ExportOrder) -> ExportedFile:
        """Write the projection the screen read, recomputed, in a workbook of one sheet."""
        breakdown, name = spending_breakdown(session, order)
        return ExportedFile(monthly_breakdown_sheet(breakdown), MEDIA_TYPE, name)


class WorkloadDetailExporter:
    """The exporter of the detail of the workload of a project, in hours (``Exporter``)."""

    def export(self, session: Session, order: ExportOrder) -> ExportedFile:
        """Write the workload the screen read, recomputed, in a workbook of one sheet."""
        breakdown, name = workload_breakdown(session, order)
        return ExportedFile(monthly_breakdown_sheet(breakdown), MEDIA_TYPE, name)


SPENDING_DETAIL_EXPORTER = SpendingDetailExporter()
WORKLOAD_DETAIL_EXPORTER = WorkloadDetailExporter()
