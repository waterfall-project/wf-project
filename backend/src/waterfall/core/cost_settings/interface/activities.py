# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activities of the installation.

Read, listed, created, changed, deactivated and reactivated (WF-REF-0200): who consumes the work,
a flat list that is empty at installation, the installation writing none.

The code of an activity is unique among the activities, deactivated ones included (WF-DAT-0090),
compared character by character: a code another activity holds is refused naming it (409). A code
or a label that is missing, too long or blank is refused by the contract before it gets here; the
table refuses them anyway. The deactivation of an activity is never refused: the project that
carries it keeps it (WF-REF-0200), and the reactivation is always available. Nothing is deleted.

The other modules name an activity by its code and its label (``activities_named``), and judge the
one a project is created with (``activity_fault``, US-4170): unknown or deactivated, it is refused
at its field.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from sqlalchemy import ColumnElement, func, insert, not_, or_, select
from sqlalchemy.exc import IntegrityError

from waterfall.core.cost_settings.commands import CommandAvailability, state_command
from waterfall.core.cost_settings.records import (
    Audit,
    Page,
    already_exists,
    audits_of,
    change_row,
    identifier_taken,
    lock_row,
    value_taken,
)
from waterfall.core.cost_settings.tables import Activity
from waterfall.platform.database import contains, unique_violated
from waterfall.platform.errors import FieldError
from waterfall.platform.identifiers import new_id

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence
    from uuid import UUID

    from sqlalchemy import SQLColumnExpression
    from sqlalchemy.orm import Session

    from waterfall.platform.audit import Act

CODE_INDEX = "uq_activity_code"
IDENTIFIER_INDEX = "pk_activity"
UNKNOWN_ACTIVITY = "UNKNOWN_ACTIVITY"
INACTIVE_REFERENCE_OBJECT = "INACTIVE_REFERENCE_OBJECT"

type ActivityColumn = Literal["code", "label", "is_active"]


@dataclass(frozen=True, slots=True)
class ActivityView:
    """An activity as it is read: its state, its commands, its audit."""

    activity_id: UUID
    code: str
    label: str
    is_active: bool
    commands: tuple[CommandAvailability, ...]
    audit: Audit


@dataclass(frozen=True, slots=True)
class ActivityFilters:
    """What the table keeps; a filter absent keeps everything (WF-IHM-0130).

    ``states`` are the values of ``is_active`` kept: the active activities alone unless asked.
    """

    search: str | None = None
    states: frozenset[bool] = frozenset({True})


@dataclass(frozen=True, slots=True)
class ActivitySort:
    """The column of the sort and its direction; the code unless said otherwise (WF-IHM-0060)."""

    column: ActivityColumn = "code"
    descending: bool = False


@dataclass(frozen=True, slots=True)
class ActivityPage:
    """A page of the activities the filters keep, and how many they keep in all."""

    activities: list[ActivityView]
    total: int


@dataclass(frozen=True, slots=True)
class ActivityNamed:
    """An activity as another object names it: its code, its label of the day, its state."""

    activity_id: UUID
    code: str
    label: str
    is_active: bool


@dataclass(frozen=True, slots=True)
class ActivityDraft:
    """What an activity is created or changed with."""

    code: str
    label: str


def _views(
    session: Session, activities: Sequence[Activity], *, may_change: bool
) -> list[ActivityView]:
    audits = audits_of(session, activities)
    return [
        ActivityView(
            activity_id=activity.id,
            code=activity.code,
            label=activity.label,
            is_active=activity.is_active,
            # Only the command of the state, never lacking a condition (WF-REF-0200).
            commands=(state_command(is_active=activity.is_active),) if may_change else (),
            audit=audit,
        )
        for activity, audit in zip(activities, audits, strict=True)
    ]


def _criteria(filters: ActivityFilters) -> list[ColumnElement[bool]]:
    criteria: list[ColumnElement[bool]] = [Activity.is_active.in_(filters.states)]
    if filters.search is not None:
        criteria.append(
            or_(contains(Activity.code, filters.search), contains(Activity.label, filters.search))
        )
    return criteria


def _key(column: ActivityColumn) -> SQLColumnExpression[object]:
    keys: dict[ActivityColumn, SQLColumnExpression[object]] = {
        "code": Activity.code,
        "label": Activity.label,
        # False before true: the active activities first in the ascending order.
        "is_active": not_(Activity.is_active),
    }
    return keys[column]


def list_activities(
    session: Session,
    filters: ActivityFilters,
    sort: ActivitySort,
    page: Page,
    *,
    may_change: bool,
) -> ActivityPage:
    """Read a page of the activities the filters keep, in the order of the sort, and count them.

    Equals are ordered as the table is unsorted — by the code — then by identifier, ascending
    whatever the direction (WF-IHM-0060). A page beyond the last one is empty, and counts the same.
    ``may_change``: the reader may change the cost settings, which gives the commands.
    """
    criteria = _criteria(filters)
    total = session.scalars(select(func.count()).select_from(Activity).where(*criteria)).one()
    asked = _key(sort.column)
    order = (asked.desc() if sort.descending else asked, Activity.code, Activity.id)
    activities = session.scalars(
        select(Activity).where(*criteria).order_by(*order).limit(page.limit).offset(page.offset)
    ).all()
    return ActivityPage(_views(session, activities, may_change=may_change), total)


def _read_view(session: Session, activity_id: UUID) -> ActivityView:
    activity = session.get_one(Activity, activity_id, populate_existing=True)
    return _views(session, [activity], may_change=True)[0]


def _refuse_taken(session: Session, code: str, *, besides: UUID | None) -> None:
    """Refuse a code another activity holds, deactivated or not, naming it (409)."""
    query = select(Activity.id).where(Activity.code == code)
    if besides is not None:
        query = query.where(Activity.id != besides)
    holder = session.scalars(query).first()
    if holder is not None:
        raise already_exists([value_taken("/code", holder)])


def _collision(
    session: Session, error: IntegrityError, write: ActivityDraft, activity_id: UUID
) -> Exception:
    """Say which rule a write broke, when a concurrent one took the code first (409)."""
    broken = unique_violated(error)
    if broken == IDENTIFIER_INDEX:
        return identifier_taken(activity_id)
    if broken == CODE_INDEX:
        holder = session.scalars(
            select(Activity.id).where(Activity.code == write.code, Activity.id != activity_id)
        ).first()
        return already_exists([value_taken("/code", holder)])
    return error


def create_activity(
    session: Session, write: ActivityDraft, act: Act, identifier: UUID | None = None
) -> ActivityView:
    """Create an active activity, with a code no activity holds.

    ``identifier`` is the one the demonstration set imposes; the service draws its own otherwise.

    A code another activity holds, deactivated or not, is refused naming it (409): the unique index
    decides when two creations meet, the second one waits for the first and is refused.
    """
    _refuse_taken(session, write.code, besides=None)
    activity_id = new_id() if identifier is None else identifier
    try:
        with session.begin_nested():
            session.execute(
                insert(Activity).values(
                    id=activity_id,
                    code=write.code,
                    label=write.label,
                    is_active=True,
                    created_at=act.at,
                    created_by=act.author,
                    updated_at=act.at,
                    updated_by=act.author,
                )
            )
    except IntegrityError as error:
        raise _collision(session, error, write, activity_id) from None
    return _read_view(session, activity_id)


def update_activity(
    session: Session, activity_id: UUID, write: ActivityDraft, lock_version: int, act: Act
) -> ActivityView:
    """Change the code and the label of an activity, deactivated or not, at the version read.

    Refused if unknown (404) or stale (412); a code another activity holds (409). The marked
    revisions keep the code and the label of their marking: nothing here reaches them.
    """
    lock_row(session, Activity, activity_id, lock_version)
    _refuse_taken(session, write.code, besides=activity_id)
    values: dict[str, object] = {"code": write.code, "label": write.label}
    try:
        with session.begin_nested():
            change_row(session, Activity, activity_id, values, (lock_version, act))
    except IntegrityError as error:
        raise _collision(session, error, write, activity_id) from None
    return _read_view(session, activity_id)


def set_activity_activation(
    session: Session, activity_id: UUID, *, is_active: bool, lock_version: int, act: Act
) -> ActivityView:
    """Deactivate or reactivate an activity whose version is the one read.

    Refused if unknown (404) or stale (412), and never for any other cause: the deactivation of an
    activity is not refused, the project that carries it keeps it (WF-REF-0200). An activity
    already in the state asked for is not written.
    """
    activity = lock_row(session, Activity, activity_id, lock_version)
    if activity.is_active != is_active:
        change_row(session, Activity, activity_id, {"is_active": is_active}, (lock_version, act))
    return _read_view(session, activity_id)


def activities_named(session: Session, activity_ids: Collection[UUID]) -> dict[UUID, ActivityNamed]:
    """Give the code, the label and the state of each activity named, deactivated included.

    In one statement; an identifier of no activity is absent from the result.
    """
    if not activity_ids:
        return {}
    rows = session.execute(
        select(Activity.id, Activity.code, Activity.label, Activity.is_active).where(
            Activity.id.in_(activity_ids)
        )
    )
    return {row[0]: ActivityNamed(*row) for row in rows}


def activity_fault(
    session: Session, activity_id: UUID, pointer: str, *, lock: bool = True
) -> FieldError | None:
    """Judge an activity entered at ``pointer``: none if it is active, the refusal otherwise.

    Unknown, ``UNKNOWN_ACTIVITY``; deactivated, ``INACTIVE_REFERENCE_OBJECT``: it is no longer
    offered for entry (WF-REF-0200). The row is read ``FOR SHARE`` and held to the commit: a
    deactivation waits for the write that entered it, which it then leaves to its project.
    ``lock`` false reads it without, for a refusal that writes nothing (US-5410).
    """
    stored = select(Activity.is_active).where(Activity.id == activity_id)
    active = session.scalar(stored.with_for_update(read=True) if lock else stored)
    if active is None:
        return FieldError(pointer, UNKNOWN_ACTIVITY)
    if not active:
        return FieldError(pointer, INACTIVE_REFERENCE_OBJECT)
    return None
