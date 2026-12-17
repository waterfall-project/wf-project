// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of the dense grid of the journal of the imports of actual costs (WF-CRE-0050,
 * WF-IHM-0130): each import with its date, in the local time of the workstation, its author, the
 * start and the end of the period extracted — empty when the import declared none — and its four
 * counts of lines created, updated, unchanged and rejected, figures the server counted. Read only:
 * nothing modifies a journal. The server sorts the imports both ways on each column (WF-IHM-0060),
 * the most recent first unasked; the journal is always sorted by one of them, its sort never
 * lifted, and the date header asks the most recent first, as the server gives them. The grid shares
 * its screen with the costs: it writes its sort, its page and its size after the prefix `imports_`
 * (`IMPORTS_ADDRESS`).
 *
 * Neither server nor client: the page reads the key and the columns sorted; the grid, in the
 * browser, the rest.
 */
import type { components } from "@/api/generated/schema";
import {
  type ColumnHelp,
  type GridColumn,
  type GridConfig,
  sortColumns,
} from "@/components/grid/columns";
import type { GridSort } from "@/components/grid/query";
import { LocalTime } from "@/components/local-time";
import { Actor } from "@/components/projects/project-tables";

import { COST_IMPORT_GRID_KEY, IMPORTS_ADDRESS } from "./address";
import type { ImportCount, ImportSortColumn } from "./import-address";

export type { ImportSortColumn };

/** An entry of the journal, as the contract gives it. */
export type CostImport = components["schemas"]["CostImport"];

/** Where a page stands in the journal: the number of imports the filters retain. */
export type ImportPage = components["schemas"]["PaginationMeta"];

/** The sort of the journal unasked, as the server gives it: the most recent first. */
export const NEWEST_IMPORT_FIRST: GridSort<ImportSortColumn> = {
  column: "imported_at",
  order: "desc",
};

/** A column of one of the four counts of an import. */
function countColumn(
  count: ImportCount,
  label: GridColumn<CostImport, ImportSortColumn, ImportPage>["label"],
  help: ColumnHelp,
): GridColumn<CostImport, ImportSortColumn, ImportPage> {
  return {
    key: count,
    label,
    help,
    format: "decimal",
    width: 112,
    contract: count,
    value: (entry) => String(entry[count]),
  };
}

/** The grid of the journal of the imports of actual costs. */
export const COST_IMPORT_GRID: GridConfig<CostImport, ImportSortColumn, ImportPage> = {
  key: COST_IMPORT_GRID_KEY,
  name: "costImports",
  searched: false,
  paged: true,
  lifts: false,
  address: IMPORTS_ADDRESS,
  rowKey: (entry) => entry.cost_import_id,
  columns: [
    {
      key: "imported_at",
      label: "importedAt",
      help: "costImports.importedAt",
      format: "text",
      width: 180,
      pinned: true,
      contract: "imported_at",
      descendingFirst: true,
      value: (entry) => entry.imported_at,
      render: (entry) => <LocalTime value={entry.imported_at} />,
    },
    {
      key: "actor",
      label: "importedBy",
      help: "costImports.importedBy",
      format: "text",
      width: 180,
      contract: "actor",
      value: (entry) => entry.actor.display_name ?? entry.actor.kind,
      render: (entry) => <Actor actor={entry.actor} />,
    },
    {
      key: "period_from",
      label: "periodStart",
      help: "costImports.periodStart",
      format: "date",
      width: 130,
      contract: "period_from",
      value: (entry) => entry.period_from,
    },
    {
      key: "period_to",
      label: "periodEnd",
      help: "costImports.periodEnd",
      format: "date",
      width: 130,
      contract: "period_to",
      value: (entry) => entry.period_to,
    },
    countColumn("created_count", "createdCount", "costImports.createdCount"),
    countColumn("updated_count", "updatedCount", "costImports.updatedCount"),
    countColumn("unchanged_count", "unchangedCount", "costImports.unchangedCount"),
    countColumn("rejected_count", "rejectedCount", "costImports.rejectedCount"),
  ],
};

/** The columns of the contract the server sorts the journal by. */
export const IMPORT_SORT_COLUMNS = sortColumns(COST_IMPORT_GRID);
