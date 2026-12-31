# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The curves of a project, on a scope (``getCostCurve``, ``getEarnedValueCurves``; US-1690).

The cumulative costs — the reference budget, the actual cost, the projection of the project
manager —, with or without the payment delays, which give the cash-out (WF-IND-0100); the planned
value, the earned value and the actual cost (WF-IND-0110): one point by end of month, the date of
the computation a point besides; the earned value curves carry, at each of their points, the cost
and schedule indices (WF-IND-0130; US-4700). Computed on the current day (US-1690/L2), or read as a
marking kept them (US-1690/L3). Given the cache of the process, the curves of the day are read in
the entry of their scope for the key of the project (US-1720/L2; one entry by scope, US-2420,
#3628).

Declared by US-1660/L1, the socle of EP-10; filled by US-1690/L2 for the current day. The curve of
the day of a revision the caller selected (``day_cost_curve``) is US-5390's (#4339).
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from waterfall.core.cost_settings.interface import read_reference_settings
from waterfall.core.costs.interface import PROJECT
from waterfall.core.indicators.caching import cached_scopes
from waterfall.core.indicators.computing import day_documents
from waterfall.core.indicators.curving import (
    cost_curve_document,
    curve_indices,
    earned_value_curves_document,
    read_curves,
)
from waterfall.core.indicators.interface.project_indicators import day_reading
from waterfall.core.indicators.interface.stored_documents import kept_revision, stored_document
from waterfall.core.projects.interface import current_day
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.costs.interface import CostScope
    from waterfall.core.indicators.interface.documents import Document, IndicatorKind
    from waterfall.core.indicators.interface.project_indicators import DayReading
    from waterfall.core.indicators.interface.reading import IndicatorsReading
    from waterfall.platform.cache import IndicatorsCache

EARNED_VALUE: IndicatorKind = "earned_value_curves"


def _kept_curves(
    session: Session, project_id: UUID, asked: IndicatorsReading, kind: IndicatorKind
) -> tuple[Document, Document | None]:
    """Give the curves a marking kept, with the indicators it kept for the same scope.

    Of the marked revision named or of the date asked, as the marking wrote them, ``is_stored``
    true; the 409 ``STATE_FORBIDS_OPERATION`` when the revision kept none — marked before In
    progress, or before the subproject existed. The indicators come with the earned value only,
    which reads the planned value of the day in them (``curve_indices``).
    """
    revision_id = kept_revision(session, project_id, asked.revision_id, asked.as_of)
    found = stored_document(session, revision_id, kind, asked.scope)
    card = None
    if kind == EARNED_VALUE:
        card = stored_document(session, revision_id, "project", asked.scope)
    if found is None or (kind == EARNED_VALUE and card is None):
        raise ConflictError(STATE_FORBIDS_OPERATION)
    return found, card


def _day_curve(
    session: Session,
    found: DayReading,
    scope: CostScope,
    kind: IndicatorKind,
    cache: IndicatorsCache | None,
) -> tuple[Document, Document | None]:
    """Give a curve of the day with the indicators of its scope, read in ``cache`` when given."""
    basis, context = found.basis, found.context
    if cache is not None:
        entry = cached_scopes(session, basis, context, (scope,), cache)[scope]
        return entry[kind], entry["project"] if kind == EARNED_VALUE else None
    reading = read_curves(session, basis, current_day(context.computed_at), scope)
    if kind != EARNED_VALUE:
        return cost_curve_document(reading, context, payment_delays=kind != "cost_curve"), None
    card = day_documents(session, basis, context, (scope,))[scope]
    return earned_value_curves_document(reading, context), card


def _curve(
    session: Session,
    project_id: UUID,
    asked: IndicatorsReading,
    kind: IndicatorKind,
    cache: IndicatorsCache | None,
) -> Document:
    """Give a curve of a kind on the scope a reading asks: of the day, or as a marking kept it.

    The refusals are those of ``getProjectIndicators``. The curve of the day is read in ``cache``
    when one is given (US-1720/L2), drawn on the current revision, or on the last marked one
    without it; a marked revision named, or a date, reads what its marking kept. The earned value
    curves then carry the indices of each month, deduced at the reading from their series and
    classified on the thresholds of the day, for the curves of the day and the ones a marking kept
    alike; the cost curves carry none (WF-IND-0130, US-4700).
    """
    found = day_reading(session, project_id, asked)
    if found is None:
        curves, card = _kept_curves(session, project_id, asked, kind)
    else:
        curves, card = _day_curve(session, found, asked.scope, kind, cache)
    if card is None:
        return {**curves, "indices": None}
    thresholds = read_reference_settings(session).index_thresholds
    return {**curves, "indices": curve_indices(curves, Decimal(card["planned_value"]), thresholds)}


def cost_curve(
    session: Session,
    project_id: UUID,
    asked: IndicatorsReading,
    *,
    payment_delays: bool,
    cache: IndicatorsCache | None = None,
) -> Document:
    """Give the cumulative costs of a project on a scope, shifted by the payment delays or not.

    The reference budget, the actual cost up to the day, then the projection of the project
    manager; computed on the current revision, or on the last marked one without it, the refusals
    those of ``project_indicators`` (WF-IND-0100).
    """
    return _curve(session, project_id, asked, _cost_kind(payment_delays=payment_delays), cache)


def _cost_kind(*, payment_delays: bool) -> IndicatorKind:
    return "cost_curve_payment_delays" if payment_delays else "cost_curve"


def day_cost_curve(
    session: Session,
    reading: DayReading,
    *,
    payment_delays: bool,
    cache: IndicatorsCache | None = None,
) -> Document:
    """Give the cumulative costs of the project on the revision ``reading`` computes the day on.

    For the portfolio, which selects the revision of each project once (``RetainedProject``) and
    says it to ``day_reading_of``: the curve of the day even of a project Completed, whose revision
    is not current, never the curve a marking kept. It is read in the same entry of ``cache`` as the
    curve ``cost_curve`` gives on that revision.
    """
    kind = _cost_kind(payment_delays=payment_delays)
    curves, _ = _day_curve(session, reading, PROJECT, kind, cache)
    return {**curves, "indices": None}


def earned_value_curves(
    session: Session,
    project_id: UUID,
    asked: IndicatorsReading,
    cache: IndicatorsCache | None = None,
) -> Document:
    """Give the planned value, the earned value and the actual cost of a project on a scope.

    Computed on the current revision, or on the last marked one without it, the refusals those of
    ``project_indicators`` (WF-IND-0110).
    """
    return _curve(session, project_id, asked, "earned_value_curves", cache)
