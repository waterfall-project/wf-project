# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The export of the detail of the aggregated workload of the portfolio (US-4270/L2, WF-IHM-0130).

``portfolio_workload_detail``, registered at the import of the interface in the registry of the
exchanges (``register_exporter``). The exporter calls again the reading the screen presented —
``read_portfolio_workload``, which ``getPortfolioWorkload`` serves — with the parameters the screen
read it with (``PortfolioExportReading``), and hands its rows to the sheet of the exchanges
(``monthly_breakdown_sheet``): a role a row, in the order of the reading, its hours by month, the
months of the horizon in columns, the totals of the months the reading gives. Nothing is summed
here that the reading does not give, but the total of a role, which the reading leaves to its
months, and the total of the plan.

No revision judges the export. The account that asked is judged again when the task runs, by the
permission of the reading, as the reading judges it, and by its state: an account deactivated or
whose permission was withdrawn since the request gets no file, the task failing with the refusal
of the reading (404, WF-ADM-0110). The scope is resolved then, at the instant of the task: a project
that left it between the request and the execution is not exported (EP-42, "Modules du noyau et de
la plateforme").

The provenance at the head is that of the exported image of a chart of the portfolio: the scope —
the states retained, the number of projects, the organisation node —, the date of calculation and
the horizon, in fixed words, whoever exports (WF-INTF-0180).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, TypeIs, get_args

from waterfall.core.access_roles.interface import actor_of, require
from waterfall.core.exchanges.interface import (
    EXPORT_PERMISSIONS,
    BreakdownRow,
    ExportedFile,
    MonthlyBreakdown,
    monthly_breakdown_sheet,
)
from waterfall.core.portfolio.interface.scope import PortfolioAsked, PortfolioReading
from waterfall.core.portfolio.interface.workload import read_portfolio_workload
from waterfall.core.projects.interface import ProjectState
from waterfall.core.users.interface import read_account_label
from waterfall.platform.database import utc_now
from waterfall.platform.errors import NOT_FOUND, NotFoundError

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.exchanges.interface import (
        ExportKind,
        PortfolioExportOrder,
        PortfolioExportReading,
    )
    from waterfall.core.indicators.interface import Document

# The permission of the reading the export repeats (``getPortfolioWorkload``); the export is judged
# by the one the exchanges name for its kind, which this one is (``EXPORT_PERMISSIONS``, #6164).
# The kind of the export, under which its exporter is registered.
WORKLOAD_DETAIL_KIND: ExportKind = "portfolio_workload_detail"
WORKLOAD_READ = EXPORT_PERMISSIONS[WORKLOAD_DETAIL_KIND]
MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# The fixed labels of the file (WF-INTF-0180): the provenance, the states of the cycle of life.
VIEW = "Vue"
AGGREGATED_WORKLOAD = "Plan de charge agrégé du portefeuille"
STATES_RETAINED = "États retenus"
STATE_LABELS: dict[ProjectState, str] = {
    "created": "Créé",
    "pricing": "Chiffrage",
    "in_progress": "En cours",
    "completed": "Terminé",
    "lost": "Perdu",
    "abandoned": "Abandonné",
}
PROJECTS = "Projets retenus"
ORG_NODE = "Nœud d’organisation"
EVERY_ROLE = "Tous les rôles"
AS_OF = "Date de calcul"
HORIZON = "Horizon"
UNIT = "Unité"
IN_HOURS = "Heures"
HOURS_FORMAT = "#,##0.00"
ZERO = Decimal("0.00")


def _is_state(value: str) -> TypeIs[ProjectState]:
    return value in get_args(ProjectState.__value__)


def _states(kept: tuple[str, ...]) -> tuple[ProjectState, ...]:
    """Give the states a task keeps, as the reading takes them; one unknown is a fault of the task.

    The request admits the states of the contract alone (``ProjectState``).
    """
    states: list[ProjectState] = []
    for each in kept:
        if not _is_state(each):
            message = "an export of the portfolio keeps the states of the contract alone"
            raise ValueError(message)
        states.append(each)
    return tuple(states)


def _judge_requester(session: Session, user_id: UUID) -> None:
    """Refuse an account that may not read the aggregated workload now, as the reading does (404).

    An account deactivated, or that no longer holds the permission of the reading, is refused as the
    reading refuses it: the workload does not exist for it (WF-ADM-0110). The permission is the one
    the exchanges name for the kind, which judges the file again when it is served (#6164).
    """
    account = read_account_label(session, user_id)
    if account is None or not account.is_active:
        raise NotFoundError(NOT_FOUND)
    require(actor_of(session, user_id), EXPORT_PERMISSIONS[WORKLOAD_DETAIL_KIND])


def _hours(entries: list[Document]) -> tuple[tuple[str, Decimal], ...]:
    """Give the hours of each month of a row of the reading, as numbers."""
    return tuple((each["month"], Decimal(each["hours"])) for each in entries)


def _summed(months: tuple[tuple[str, Decimal], ...]) -> Decimal:
    return sum((hours for _, hours in months), ZERO)


def _workload_breakdown(
    session: Session, reading: PortfolioExportReading
) -> tuple[MonthlyBreakdown, str]:
    """Read the aggregated workload a reading asks, now; give what its sheet presents, its file.

    The file is named by the date of calculation, as the exported image of the chart is.
    """
    at = utc_now()
    asked = PortfolioAsked(
        states=_states(reading.states), as_of=reading.as_of, org_node_id=reading.org_node_id
    )
    document = read_portfolio_workload(
        session,
        asked,
        PortfolioReading(at),
        horizon_months=reading.horizon_months,
        under_load_threshold=reading.under_load_threshold,
    )
    scope = document["scope"]
    months: list[str] = document["months"]
    provenance = (
        (VIEW, AGGREGATED_WORKLOAD),
        (STATES_RETAINED, ", ".join(STATE_LABELS[state] for state in scope["states"])),
        (PROJECTS, str(scope["project_count"])),
        (ORG_NODE, scope["org_node_label"] or EVERY_ROLE),
        (AS_OF, scope["as_of"]),
        (HORIZON, f"{len(months)} mois, de {months[0]} à {months[-1]}"),
        (UNIT, IN_HOURS),
    )
    rows: list[BreakdownRow] = []
    for role in document["roles"]:
        figures = _hours(role["months"])
        rows.append(BreakdownRow(role["label"], 0, figures, _summed(figures)))
    totals = _hours(document["monthly_totals"])
    breakdown = MonthlyBreakdown(
        sheet="Plan de charge agrégé",
        provenance=provenance,
        computed_at=at,
        label_header="Rôle",
        number_format=HOURS_FORMAT,
        months=tuple(months),
        rows=tuple(rows),
        monthly_totals=totals,
        total=_summed(totals),
    )
    return breakdown, f"portefeuille-plan-de-charge-{scope['as_of']}.xlsx"


class PortfolioWorkloadDetailExporter:
    """The exporter of the detail of the aggregated workload (``PortfolioExporter``).

    ``export_portfolio`` judges the account that asked, then reads the workload in its name.
    """

    def export_portfolio(self, session: Session, order: PortfolioExportOrder) -> ExportedFile:
        """Write the aggregated workload the screen read, recomputed now, in a workbook."""
        _judge_requester(session, order.requested_by)
        breakdown, name = _workload_breakdown(session, order.reading)
        return ExportedFile(monthly_breakdown_sheet(breakdown), MEDIA_TYPE, name)


PORTFOLIO_WORKLOAD_DETAIL_EXPORTER = PortfolioWorkloadDetailExporter()
