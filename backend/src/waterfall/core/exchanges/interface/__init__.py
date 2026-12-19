# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the exchanges (FBS-4.3.4) offer to the API, the worker and the modules that serve a format.

One file per subject, each filled by the story that serves it and re-exported here: the names of a
file are imported in a statement of their own, below the comment that names the file, so that two
stories filling two files write two places of this one. Every function the design names (EP-06,
"Modules") is declared from US-1380/L1 on: it raises ``NotImplementedError`` naming the story that
fills it, but for those a caller relies on before (the purge), without effect until then. Another
module imports them from here, never from the file. The formats and the exporters are registered
by the modules that serve them, at the import of their interface (``register_format``,
``register_exporter``). The witness writes its imports as they ended (``load_import``, EP-09).
A workbook deposited is opened by ``opened_workbook`` alone, in a process apart under a limit of
its memory (US-5100), its tabs read by the ``bounded_rows`` of the workbook it gives.
"""

# ``abandoning`` (US-3250/L2b): the deposits of the imports a cascade takes away, expired first.
from waterfall.core.exchanges.interface.abandoning import (
    expire_revision_deposits as expire_revision_deposits,
)
from waterfall.core.exchanges.interface.abandoning import (
    expire_structure_deposits as expire_structure_deposits,
)

# ``breakdowns`` (US-4270/L1): the sheet of a monthly breakdown table, which its exporters fill.
from waterfall.core.exchanges.interface.breakdowns import (
    BreakdownRow as BreakdownRow,
)
from waterfall.core.exchanges.interface.breakdowns import (
    MonthlyBreakdown as MonthlyBreakdown,
)
from waterfall.core.exchanges.interface.breakdowns import (
    monthly_breakdown_sheet as monthly_breakdown_sheet,
)

# ``damages`` (US-1940): what a damaged workbook raises, one list for every reader of a workbook.
from waterfall.core.exchanges.interface.damages import (
    DAMAGES as DAMAGES,
)

# ``exports`` (US-4270/L2b): the permission of the reading each kind exports, in one place (#6164).
from waterfall.core.exchanges.interface.exports import (
    EXPORT_COMMANDS as EXPORT_COMMANDS,
)
from waterfall.core.exchanges.interface.exports import (
    EXPORT_PERMISSIONS as EXPORT_PERMISSIONS,
)

# ``exports`` (US-1380/L1; US-1430/L2): the exporters, the task that runs one, and its result.
from waterfall.core.exchanges.interface.exports import (
    ExportAsked as ExportAsked,
)
from waterfall.core.exchanges.interface.exports import (
    ExportedFile as ExportedFile,
)
from waterfall.core.exchanges.interface.exports import (
    Exporter as Exporter,
)
from waterfall.core.exchanges.interface.exports import (
    ExportKind as ExportKind,
)
from waterfall.core.exchanges.interface.exports import (
    ExportOrder as ExportOrder,
)

# ``exports`` (US-4270/L1): the reading a monthly breakdown table of a project exports, as asked.
from waterfall.core.exchanges.interface.exports import (
    ExportReading as ExportReading,
)
from waterfall.core.exchanges.interface.exports import (
    ExportResult as ExportResult,
)

# ``exports`` (US-4270/L2): the export of the portfolio, without project nor revision; (US-4270/L2b)
# the judge of the file served (#6164).
from waterfall.core.exchanges.interface.exports import (
    PortfolioExporter as PortfolioExporter,
)
from waterfall.core.exchanges.interface.exports import (
    PortfolioExportOrder as PortfolioExportOrder,
)
from waterfall.core.exchanges.interface.exports import (
    PortfolioExportReading as PortfolioExportReading,
)
from waterfall.core.exchanges.interface.exports import (
    ServedJudge as ServedJudge,
)
from waterfall.core.exchanges.interface.exports import (
    consumed as consumed,
)
from waterfall.core.exchanges.interface.exports import (
    exporters as exporters,
)
from waterfall.core.exchanges.interface.exports import (
    has_file as has_file,
)
from waterfall.core.exchanges.interface.exports import (
    register_exporter as register_exporter,
)
from waterfall.core.exchanges.interface.exports import (
    request_export as request_export,
)
from waterfall.core.exchanges.interface.exports import (
    request_portfolio_export as request_portfolio_export,
)
from waterfall.core.exchanges.interface.exports import (
    result_of as result_of,
)
from waterfall.core.exchanges.interface.exports import (
    run_export as run_export,
)

# ``imports`` (US-1380/L1; US-1420/L1): the formats, the deposit, the analysis and the application.
from waterfall.core.exchanges.interface.imports import (
    LARGEST_FILE as LARGEST_FILE,
)
from waterfall.core.exchanges.interface.imports import (
    Confirmer as Confirmer,
)
from waterfall.core.exchanges.interface.imports import (
    DepositedFile as DepositedFile,
)
from waterfall.core.exchanges.interface.imports import (
    DurationRule as DurationRule,
)
from waterfall.core.exchanges.interface.imports import (
    ExchangeKind as ExchangeKind,
)
from waterfall.core.exchanges.interface.imports import (
    Format as Format,
)
from waterfall.core.exchanges.interface.imports import (
    HeadToRead as HeadToRead,
)
from waterfall.core.exchanges.interface.imports import (
    ImportCounted as ImportCounted,
)
from waterfall.core.exchanges.interface.imports import (
    ImportList as ImportList,
)
from waterfall.core.exchanges.interface.imports import (
    ImportMeans as ImportMeans,
)
from waterfall.core.exchanges.interface.imports import (
    ImportOpening as ImportOpening,
)
from waterfall.core.exchanges.interface.imports import (
    ImportPage as ImportPage,
)
from waterfall.core.exchanges.interface.imports import (
    ImportRefused as ImportRefused,
)
from waterfall.core.exchanges.interface.imports import (
    ImportScope as ImportScope,
)
from waterfall.core.exchanges.interface.imports import (
    ImportTarget as ImportTarget,
)
from waterfall.core.exchanges.interface.imports import (
    ImportView as ImportView,
)
from waterfall.core.exchanges.interface.imports import (
    Judge as Judge,
)
from waterfall.core.exchanges.interface.imports import (
    ParsedHead as ParsedHead,
)
from waterfall.core.exchanges.interface.imports import (
    RuleChange as RuleChange,
)
from waterfall.core.exchanges.interface.imports import (
    abandon_import as abandon_import,
)
from waterfall.core.exchanges.interface.imports import (
    apply_import as apply_import,
)
from waterfall.core.exchanges.interface.imports import (
    counted_import as counted_import,
)
from waterfall.core.exchanges.interface.imports import (
    deposit as deposit,
)
from waterfall.core.exchanges.interface.imports import (
    formats as formats,
)
from waterfall.core.exchanges.interface.imports import (
    head_to_read as head_to_read,
)
from waterfall.core.exchanges.interface.imports import (
    judge_deposit as judge_deposit,
)
from waterfall.core.exchanges.interface.imports import (
    judge_room as judge_room,
)
from waterfall.core.exchanges.interface.imports import (
    kept as kept,
)
from waterfall.core.exchanges.interface.imports import (
    kept_refusal as kept_refusal,
)
from waterfall.core.exchanges.interface.imports import (
    list_imports as list_imports,
)
from waterfall.core.exchanges.interface.imports import (
    open_import as open_import,
)
from waterfall.core.exchanges.interface.imports import (
    parse_head as parse_head,
)
from waterfall.core.exchanges.interface.imports import (
    read_import as read_import,
)
from waterfall.core.exchanges.interface.imports import (
    register_format as register_format,
)
from waterfall.core.exchanges.interface.imports import (
    run_analysis as run_analysis,
)
from waterfall.core.exchanges.interface.imports import (
    run_apply as run_apply,
)
from waterfall.core.exchanges.interface.imports import (
    set_duration_rule as set_duration_rule,
)

# ``loading`` (US-1650/L2): an import of the witness, written as it ended, without file nor task.
from waterfall.core.exchanges.interface.loading import (
    ImportLoad as ImportLoad,
)
from waterfall.core.exchanges.interface.loading import (
    load_import as load_import,
)

# ``purge`` (US-1380/L1; US-1420/L2): the purge of the exchanges, and what the storage loses.
from waterfall.core.exchanges.interface.purge import (
    Purged as Purged,
)
from waterfall.core.exchanges.interface.purge import (
    Stored as Stored,
)
from waterfall.core.exchanges.interface.purge import (
    purge as purge,
)
from waterfall.core.exchanges.interface.purge import (
    remove_purged as remove_purged,
)
from waterfall.core.exchanges.interface.purge import (
    stored_before as stored_before,
)

# ``workbook_reading`` (US-5100/L1): the reading of a workbook in a process apart, under a limit of
# its memory, the only way a reader opens one.
from waterfall.core.exchanges.interface.workbook_reading import (
    ApartWorkbook as ApartWorkbook,
)
from waterfall.core.exchanges.interface.workbook_reading import (
    ReadingPeak as ReadingPeak,
)
from waterfall.core.exchanges.interface.workbook_reading import (
    WorkbookReadingError as WorkbookReadingError,
)
from waterfall.core.exchanges.interface.workbook_reading import (
    opened_workbook as opened_workbook,
)
from waterfall.core.exchanges.interface.workbook_reading import (
    serve_reading as serve_reading,
)

# ``workbooks`` (US-3190/L1): the opener of a workbook deposited, bounded, for every reader of one;
# (US-3190/L2b) the bounds of the other vectors, the cumul of the tabs read, a workbook openpyxl
# rejects by a TypeError (#4848); (US-3190b) the elements of the parts openpyxl parses into a tree;
# (US-3190/L3) their bytes, and the elements of the tabs and of the shared strings out of place.
from waterfall.core.exchanges.interface.workbooks import (
    LARGEST_INFLATED as LARGEST_INFLATED,
)
from waterfall.core.exchanges.interface.workbooks import (
    LARGEST_TREES as LARGEST_TREES,
)
from waterfall.core.exchanges.interface.workbooks import (
    LONGEST_TEXT as LONGEST_TEXT,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_CELL_ELEMENTS as MOST_CELL_ELEMENTS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_CELLS as MOST_CELLS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_COLUMNS as MOST_COLUMNS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_ELEMENTS as MOST_ELEMENTS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_FOREIGN as MOST_FOREIGN,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_MEMBERS as MOST_MEMBERS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_NAMES as MOST_NAMES,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_ROWS as MOST_ROWS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_STRING_ELEMENTS as MOST_STRING_ELEMENTS,
)
from waterfall.core.exchanges.interface.workbooks import (
    MOST_STRINGS as MOST_STRINGS,
)
from waterfall.core.exchanges.interface.workbooks import (
    STYLE_LISTS as STYLE_LISTS,
)
from waterfall.core.exchanges.interface.workbooks import (
    OpenedWorkbook as OpenedWorkbook,
)
from waterfall.core.exchanges.interface.workbooks import (
    WorkbookDamagedError as WorkbookDamagedError,
)
from waterfall.core.exchanges.interface.workbooks import (
    WorkbookOutOfBoundsError as WorkbookOutOfBoundsError,
)
from waterfall.core.exchanges.interface.workbooks import (
    opened_here as opened_here,
)

# ``xml`` (US-1380/L1): the hardened reader of an XML file deposited, for every XML format.
from waterfall.core.exchanges.interface.xml import (
    hardened_parser as hardened_parser,
)
from waterfall.core.exchanges.interface.xml import (
    hardened_target_parser as hardened_target_parser,
)

# ``judgments`` (US-2000/L2): the rule of the durations of an MS Project schedule in calendar gap,
# its two values those of the target of an import.
from waterfall.core.exchanges.judgments import (
    KEEP_DATES as KEEP_DATES,
)
from waterfall.core.exchanges.judgments import (
    KEEP_DURATIONS as KEEP_DURATIONS,
)
from waterfall.core.exchanges.listing import (
    ImportFilters as ImportFilters,
)
from waterfall.core.exchanges.listing import (
    ImportSort as ImportSort,
)

# ``running`` (US-4420): the refusal of an import applied, which ends it ``refused``.
from waterfall.core.exchanges.running import (
    RefusedError as RefusedError,
)

# ``unchanged`` (US-3210): what the planning answers of the structure an application writes.
from waterfall.core.exchanges.unchanged import (
    StructureGuard as StructureGuard,
)
from waterfall.core.exchanges.unchanged import (
    register_structure_guard as register_structure_guard,
)
