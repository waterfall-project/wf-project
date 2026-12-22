# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The format ``actual_costs``: the extraction of the actual costs of the ERP (FLX-07; US-1610).

Registered at the import of the interface in the registry of the exchanges (``register_format``):
the format reads the header of an extraction against the mapping of the cost settings, analyses
its lines against those of the project — the WBS element, the document and its item, the date, the
amount, the columns kept — and applies its report, an entry of the log and the lines inserted or
updated on their document and item (EP-09, "Les coûts réels"). An import of the actual costs writes
in the project, under the permission to write its actual costs; it aims at no structure.

Declared by US-1580/L1; US-1610/L1 judges an import on the state of its project and the mapping,
reads the header at the opening (``extraction``) and analyses (``analysing``); US-1610/L2 applies
(``applying``), on the rows the preparation read before any lock (US-1610/L4, #2739). US-3190/L2
splits the header: its row is read from the workbook before the lock of the project, and judged
against the mapping under it — the mapping is read at the judgment alone.
"""

from typing import TYPE_CHECKING, Any

from waterfall.core.cost_settings.interface import read_actual_cost_mapping
from waterfall.core.costs import analysing, applying
from waterfall.core.costs.applying import Applied
from waterfall.core.costs.extraction import HEADER_ROW, read_header, sheet_rows
from waterfall.core.exchanges.interface import LARGEST_FILE, kept
from waterfall.core.projects.interface import (
    NO_BACKGROUND_TASK_RUNNING,
    no_background_task_running,
    project_facts,
)
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.exchanges.interface import ImportScope, ImportTarget
    from waterfall.platform.audit import Act

# The conditions of ``ProjectCommand.import_actual_costs``, in its order (WF-REF-0190; D-04).
PROJECT_IN_PROGRESS = "project_in_progress"
ACTUAL_COST_MAPPING_COMPLETE = "actual_cost_mapping_complete"
IN_PROGRESS = "in_progress"
# The bytes of a file the header is read in: the whole file, at most what a deposit holds. A
# workbook is a zip, whose directory is at its end: no head of bytes holds the header. It is parsed
# before the lock of the project: the opener of the exchanges judges the archive, then openpyxl, in
# read-only mode, gives the first row of the first tab alone.
HEADER_LENGTH = LARGEST_FILE


def _refused(condition: str, **params: Any) -> ConflictError:
    return ConflictError(STATE_FORBIDS_OPERATION, {"missing_condition": condition, **params})


class ActualCostsFormat:
    """The format of an extraction of the actual costs, as the exchanges ask it (``Format``).

    It writes in the project, under the permission to write its actual costs.
    """

    header_length = HEADER_LENGTH
    judged_first = False
    scope: ImportScope = "project"
    reading = "actual_costs.read"
    permission = "actual_costs.write"

    def parse_header(self, head: bytes) -> tuple[Any, ...] | UnprocessableError:
        """Read the row of the headers of an extraction, before any lock, reading no mapping.

        The cells of the first row of the first tab, none for an empty tab; the refusal of a file
        that is no workbook, or beyond the bounds of the opener, kept (422
        ``FILE_FORMAT_UNREADABLE``, ``expected_format`` ``actual_costs``).
        """
        try:
            rows = sheet_rows(head, max_row=HEADER_ROW)
        except UnprocessableError as refusal:
            return kept(refusal)
        return rows[0] if rows else ()

    def judge_header(
        self,
        session: Session,
        parsed: tuple[Any, ...] | UnprocessableError,
        target: ImportTarget,
    ) -> None:
        """Refuse an incomplete mapping, then a file that is no extraction or lacks a column.

        First a mapping whose required columns lack a label (409 ``actual_cost_mapping_complete``,
        ``params.columns`` those, in the order of the mapping; WF-REF-0190): the exchanges ask
        ``judge_header`` at the opening only, after ``judge``, so that the order of the conditions
        stays that of ``ProjectCommand.import_actual_costs``. Then the refusal the parse kept, and
        the headers against the mapping read now, under the lock of the project:
        ``FILE_FORMAT_UNREADABLE``, ``expected_format`` ``actual_costs``, and ``missing_columns``
        for the columns they do not name (WF-INTF-0070, WF-REF-0190). An import analysed is applied
        as it was analysed, whatever the mapping became. The structure aimed at is not read: an
        extraction writes to none.
        """
        del target
        missing = read_actual_cost_mapping(session).missing_columns
        if missing:
            raise _refused(ACTUAL_COST_MAPPING_COMPLETE, columns=list(missing))
        if isinstance(parsed, UnprocessableError):
            raise parsed
        read_header(session, parsed)

    def judge(self, session: Session, target: ImportTarget) -> None:
        """Refuse an import of the actual costs on its project or its tasks (409).

        In the order of ``ProjectCommand.import_actual_costs``, after the terminal project the
        exchanges refuse: a project not In progress (``project_in_progress``), then a task of the
        background that writes in it, but the application that asks
        (``no_background_task_running``). The mapping is not judged here, which the application
        replays: an import analysed is applied as it was analysed (``judge_header`` judges it at the
        opening; WF-REF-0190). The project is read under the lock its caller holds.
        """
        project_id = target.project_id
        if project_facts(session, project_id).state != IN_PROGRESS:
            raise _refused(PROJECT_IN_PROGRESS)
        if not no_background_task_running(session, project_id, target.running):
            raise _refused(NO_BACKGROUND_TASK_RUNNING)

    def analyse(self, session: Session, target: ImportTarget, content: bytes) -> Mapping[str, Any]:
        """Give the report of an extraction against the lines of the project, writing nothing."""
        return analysing.analyse(session, target.project_id, content)

    def prepare(self, content: bytes) -> list[tuple[Any, ...]]:
        """Read the rows of the first tab of an extraction, before any lock (#2739).

        Every row, the headers with them: the application reads them by the header the report
        keeps. A file openpyxl cannot read is ``FILE_FORMAT_UNREADABLE``.
        """
        return sheet_rows(content)

    def apply(
        self,
        session: Session,
        target: ImportTarget,
        prepared: list[tuple[Any, ...]],
        report: Mapping[str, Any],
        act: Act,
    ) -> None:
        """Write the report of an extraction: the entry of the log, then the lines (``applying``).

        Under the lock of the project, in the transaction of the task, for the account that
        confirmed the import: an application without an import or without an account is a defect
        of its caller, never an import of the platform (WF-DAT-0070).
        """
        if target.import_id is None or act.author is None:
            msg = "an extraction is applied by the task of its import, for an account"
            raise ValueError(msg)
        applied = Applied(
            target.project_id, target.import_id, act.author, target.period_from, target.period_to
        )
        applying.apply(session, applied, prepared, report, act)


ACTUAL_COSTS_FORMAT = ActualCostsFormat()
