# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What a change of a project is judged by, and the locks it takes first (``updateProject``).

Private to the module of the projects; ``update_project`` holds the order of the whole.
"""

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from waterfall.core.cost_settings.interface import activity_fault, share_natures
from waterfall.core.projects.commands import (
    BEFORE_IN_PROGRESS,
    NO_BACKGROUND_TASK_RUNNING,
    PROJECT_BEFORE_IN_PROGRESS,
    PROJECT_NOT_TERMINAL,
    TERMINAL,
    state_conditions,
)
from waterfall.core.projects.interface.bounds import RATIO_MAXIMUM, RATIO_MINIMUM
from waterfall.core.projects.interface.contributors import require_project_manager
from waterfall.core.projects.interface.estimate_facts import hold_estimate, seize_estimate
from waterfall.core.projects.interface.lifecycle import (
    no_background_task_running,
    refuse_while_task_runs,
)
from waterfall.core.projects.tables import Project
from waterfall.platform.errors import (
    NOT_FOUND,
    STALE_LOCK_VERSION,
    STATE_FORBIDS_OPERATION,
    VALIDATION_FAILED,
    ConflictError,
    FieldError,
    NotFoundError,
    PreconditionFailedError,
    UnprocessableError,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.projects.interface.projects import ProjectChange, Viewer

VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
RATIOS = ("win_probability", "inflation_rate")
# Where the contract names the activity of a project created (``ProjectCreate.activity_id``).
ACTIVITY_POINTER = "/activity_id"
# The decimals the columns of the rates keep (``Numeric(5, 4)``): a value that has more would be
# rounded by the base, which WF-DAT-0100 forbids, so it is refused.
RATIO_DECIMALS = 4


def ratio_faults(values: Mapping[str, object]) -> list[FieldError]:
    """Point at a rate or a probability out of the range 0 to 1, naming the bound crossed.

    A value in range that has more decimals than the column keeps is refused too (the base would
    round it), as a plain validation failure of its field.
    """
    faults: list[FieldError] = []
    for name in RATIOS:
        value = values.get(name)
        if not isinstance(value, Decimal):
            continue
        if not RATIO_MINIMUM <= value <= RATIO_MAXIMUM:
            bound = (
                {"minimum": str(RATIO_MINIMUM)}
                if value < RATIO_MINIMUM
                else {"maximum": str(RATIO_MAXIMUM)}
            )
            faults.append(FieldError(f"/{name}", VALUE_OUT_OF_RANGE, bound))
        elif _decimals(value) > RATIO_DECIMALS:
            faults.append(FieldError(f"/{name}", VALIDATION_FAILED))
    return faults


def _decimals(value: Decimal) -> int:
    """Count the decimals a value needs, a useless zero not counted: ``0.0350`` needs three."""
    exponent = value.normalize().as_tuple().exponent
    return max(0, -exponent) if isinstance(exponent, int) else 0


def hold_followers(
    session: Session, project_id: UUID, change: ProjectChange, viewer: Viewer
) -> None:
    """Take, before the project, the locks of what follows a new activity or rate of inflation.

    A new activity takes those of a rate written (``setHourlyRate``), in its order: the natures of
    cost shared, then the current revision seized, which a write of its lines or of a rate shares
    and waits for (#6095). A new rate of inflation shares the current revision, which it prices
    again. Each before the project, the order of the marking.

    The locks are taken for a project manager only, and only if the activity or the rate sent
    differs from the one read: whoever may not write waits for no write of a rate or of a line
    before its refusal, and a value sent unchanged waits for none (the seizure of the revision
    of a new activity holds the share of a new rate as well). The activity is read again
    under the lock of the project, which decides (``update_project``): an activity changed in
    between has raised the version, and the write is refused at 412 before it keeps any rate.

    Before those locks, which a marking holds or keeps waiting, such a change is refused while a
    background task writes (``refuse_while_task_runs``, US-5410), after what the contract names
    before the task, judged without a lock.
    """
    values = change.values
    if "activity_id" not in values and "inflation_rate" not in values:
        return
    read = session.execute(
        select(Project.activity_id, Project.inflation_rate).where(Project.id == project_id)
    ).one_or_none()
    if read is None:
        raise NotFoundError(NOT_FOUND)
    require_project_manager(session, project_id, viewer)
    new_activity = "activity_id" in values and read[0] != values["activity_id"]
    new_rate = "inflation_rate" in values and read[1] != values["inflation_rate"]
    if not (new_activity or new_rate):
        return
    refuse_while_task_runs(
        session,
        project_id,
        earlier=lambda: judge_change(
            session, session.get_one(Project, project_id), change, lock=False
        ),
    )
    if new_activity:
        share_natures(session)
        seize_estimate(session, project_id)
    else:
        hold_estimate(session, project_id)


def judge_change(session: Session, project: Project, change: ProjectChange, *, lock: bool) -> None:
    """Refuse a change by what the contract names before a background task, in its order.

    Another version (412), the probability of a project that has reached In progress (409), a
    terminal project (409), the code of a project In progress cleared (409), then a new activity
    unknown or deactivated (422) — the one the project carries, deactivated since, is not changed,
    and not judged. ``project`` as its caller read it: under its lock (``lock``, the activity
    entered then shared to the commit), or without any, before the refusal of a change while a
    background task writes.
    """
    values = change.values
    if project.lock_version != change.lock_version:
        raise PreconditionFailedError(
            STALE_LOCK_VERSION, {"expected_lock_version": project.lock_version}
        )
    if "win_probability" in values:
        lacking = state_conditions(
            "update_win_probability",
            project.state,
            project.current_revision_id,
            no_task_running=True,
        )
        if lacking:
            raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": lacking[0]})
    if project.state in TERMINAL:
        raise ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": PROJECT_NOT_TERMINAL})
    if "code" in values and values["code"] is None and project.state not in BEFORE_IN_PROGRESS:
        # The code of a project In progress is corrected, not cleared: the import of the actual
        # costs finds the project by it (WF-PRJ-0010, US-4110).
        raise ConflictError(
            STATE_FORBIDS_OPERATION, {"missing_condition": PROJECT_BEFORE_IN_PROGRESS}
        )
    taken = values.get("activity_id")
    if isinstance(taken, UUID) and taken != project.activity_id:
        fault = activity_fault(session, taken, ACTIVITY_POINTER, lock=lock)
        if fault is not None:
            raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))


def judge_followed_task(session: Session, project_id: UUID, changed: Mapping[str, object]) -> None:
    """Refuse a new rate or activity while a background task targets the project (409).

    Read under the lock of the project: the rate would price the current revision again, and the
    activity keep its rates, under the task that writes in it (WF-PRJ-0040, WF-PRJ-0100,
    WF-ARC-0100, US-4110).
    """
    following = {"inflation_rate", "activity_id"} & changed.keys()
    if following and not no_background_task_running(session, project_id):
        raise ConflictError(
            STATE_FORBIDS_OPERATION, {"missing_condition": NO_BACKGROUND_TASK_RUNNING}
        )
