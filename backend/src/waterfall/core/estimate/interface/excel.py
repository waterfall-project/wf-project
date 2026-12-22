# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The format and the exporter ``estimate``: the workbook of an estimate (appendix B; US-1550).

Registered at the import of the interface in the registries of the exchanges (``register_format``,
``register_exporter``): the format reads the header of a workbook, analyses it against a structure
and applies its report, the exporter writes the estimate of a structure — XlsxWriter writes,
openpyxl reads (EP-07, "Le format Excel du devis"). ``sheet_name`` names a tab of a workbook from
a subproject (#2190), which EP-09 imports too.

Declared by US-1490/L1 and registered without effect (decision of 2026-11-08, #2370); the format
reads the header, analyses and applies a workbook from US-1550/L3: the header is read in the whole
file — a workbook is a zip, whose header no head of bytes holds; the opening holds it in memory
whole, 10 MiB at most (``HEADER_LENGTH``), and parses it before the lock of the project
(US-3190/L2) —, by the reader of US-1550/L2
(``excel/reader.py``), the analysis is ``importing``'s, the application ``applying``'s, on the
workbook the preparation read before any lock (#2582). The export
is filled by US-1550/L4: ``exporting`` reads the estimate of the structure of the order, the writer
of US-1550/L1 (``excel/writer.py``) turns it into the workbook. ``sheet_name`` is written by
US-1550/L1 (``excel/names.py``).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from waterfall.core.estimate import applying, exporting, importing
from waterfall.core.estimate.excel.names import sheet_name as named_sheet
from waterfall.core.estimate.excel.reader import check_workbook, read_workbook
from waterfall.core.estimate.excel.writer import write_workbook
from waterfall.core.exchanges.interface import LARGEST_FILE, ExportedFile, kept
from waterfall.core.projects.interface import (
    BEFORE_IN_PROGRESS,
    PROJECT_BEFORE_IN_PROGRESS,
    project_facts,
)
from waterfall.core.revisions.interface import structure_facts
from waterfall.platform.errors import STATE_FORBIDS_OPERATION, ConflictError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.excel.reader import WorkbookRead
    from waterfall.core.exchanges.interface import (
        ExportOrder,
        ImportScope,
        ImportTarget,
    )
    from waterfall.platform.audit import Act

# The bytes of a file the header is read in: the whole file, at most what a deposit holds. A
# workbook is a zip, whose directory is at its end: no head of bytes holds the header. The opening
# holds the file whole in memory, up to 10 MiB (``LARGEST_FILE``), and parses it before it takes
# the lock of the project (US-3190/L2): the opener of the exchanges judges the archive, then
# openpyxl, in read-only mode, gives the first rows of the first tab alone.
HEADER_LENGTH = LARGEST_FILE
# The states of a project whose main structure an estimate is imported in (WF-INTF-0100; C-358).
MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# The refusal of an estimate exported filtered opened on a structure that is no differential, whose
# lines absent from the file it would remove (WF-INTF-0100; #6460, #6766).
FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL = "FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL"


@dataclass(frozen=True, slots=True)
class EstimateHead:
    """What the opening reads of a workbook of an estimate: the mention of scope of a filtered one.

    ``scope`` none for a whole workbook (US-4950).
    """

    scope: str | None


class EstimateFormat:
    """The format of the workbook of an estimate, as the exchanges ask it (``Format``).

    It writes a structure of the current revision, under the permission to write the estimate.
    """

    header_length = HEADER_LENGTH
    judged_first = False
    scope: ImportScope = "structure"
    reading = "estimate.read"
    permission = "estimate.write"

    def parse_header(self, head: bytes) -> UnprocessableError | EstimateHead:
        """Keep, before any lock, the refusal of a file that is not the workbook of an estimate.

        A workbook of an unknown version is refused too (422 ``FILE_FORMAT_UNREADABLE``,
        ``expected_format`` and ``expected_version``; WF-INTF-0070), and so is one whose tab of
        lines lacks « ID ligne », « Quantité », « Heures » or « Débours unitaire »
        (``missing_columns``, each by its ``header`` and its ``sheet``; US-3200); for one it reads,
        its mention of scope, that of an export filtered (US-4950).
        """
        try:
            return EstimateHead(check_workbook(head))
        except UnprocessableError as refusal:
            return kept(refusal)

    def judge_header(
        self, session: Session, parsed: UnprocessableError | EstimateHead, target: ImportTarget
    ) -> None:
        """Refuse a file that is not the workbook of an estimate of a known version (422).

        Then an estimate exported filtered aimed at a structure that is no differential — the main
        structure, the own estimate of a risk —, whose lines absent from the file the import would
        remove (422 ``FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL``, without a parameter; WF-INTF-0100,
        #6766). On any differential it is analysed without removing anything, its own or another
        of the revision: the lineages decide (#6814).
        """
        if isinstance(parsed, UnprocessableError):
            raise parsed
        if parsed.scope is None:
            return
        structure_id = target.structure_id
        if (
            structure_id is None
            or not structure_facts(
                session, target.project_id, structure_id, lock=False
            ).is_differential
        ):
            raise UnprocessableError(FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL)

    def judge(self, session: Session, target: ImportTarget) -> None:
        """Refuse an estimate imported on the main structure of a project In progress (409).

        ``project_before_in_progress``, the condition the main structure names at the entry of its
        estimate (WF-INTF-0100; C-358); the project read under the lock its caller holds. A
        project without a revision yet aims at the main structure its import creates.
        """
        project_id, structure_id = target.project_id, target.structure_id
        if (
            structure_id is not None
            and not structure_facts(session, project_id, structure_id, lock=False).is_main
        ):
            return
        if project_facts(session, project_id).state not in BEFORE_IN_PROGRESS:
            missing = {"missing_condition": PROJECT_BEFORE_IN_PROGRESS}
            raise ConflictError(STATE_FORBIDS_OPERATION, missing)

    def analyse(self, session: Session, target: ImportTarget, content: bytes) -> Mapping[str, Any]:
        """Give the report of a workbook against a structure, writing nothing (``importing``)."""
        read = read_workbook(content)
        held = importing.aimed(session, target)
        return importing.report_of(held, read, importing.analyse(session, held, read))

    def prepare(self, content: bytes) -> WorkbookRead:
        """Read a whole workbook of an estimate, before any lock (``FILE_FORMAT_UNREADABLE``)."""
        return read_workbook(content)

    def apply(
        self,
        session: Session,
        target: ImportTarget,
        prepared: WorkbookRead,
        report: Mapping[str, Any],
        act: Act,
    ) -> None:
        """Write the report of a workbook read into a structure, judged again (``applying``)."""
        applying.apply(session, target, prepared, report, act)


class EstimateExporter:
    """The exporter of the workbook of an estimate, as the exchanges ask it (``Exporter``)."""

    def export(self, session: Session, order: ExportOrder) -> ExportedFile:
        """Write the estimate of a structure in a workbook, reading it in the task's transaction.

        The estimate of a current revision is the reference's; a marked one's is read on its images
        (``exporting``). The file is named after the project and the version of the revision.
        """
        estimate, name = exporting.estimate_of(session, order)
        return ExportedFile(write_workbook(estimate), MEDIA_TYPE, name)


def sheet_name(label: str, taken: Iterable[str] = ()) -> str:
    """Name a tab of a workbook from a label, as Excel admits it (#2190).

    The characters Excel refuses are replaced, the name is cut to 31 UTF-16 units, and it differs
    from every name of ``taken`` without regard to case, by a suffix `` (2)``, `` (3)``…
    """
    return named_sheet(label, taken)


ESTIMATE_FORMAT = EstimateFormat()
ESTIMATE_EXPORTER = EstimateExporter()
