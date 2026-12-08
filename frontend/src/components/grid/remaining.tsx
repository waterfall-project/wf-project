// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of the grid of the remaining to commit (WF-RAE-0040): the common tree of a
 * structure (`listNodes`), its tasks and the lines they bear, each row numbered and marked by the
 * icon of its nature; the progress of a task, an icon named for its state — a task is completed or
 * it is not, and no percentage is entered anywhere (US-0230) —, its finish, never entered here, and
 * the mark of a task started whose finish is past the date of calculation, which the server says
 * (`finish_overdue`); of a line, its budgeted amount, its figures — quantity, effort, unit
 * disbursement — and its amount re-estimated at the previous remaining to commit, and its figures
 * and its amount re-estimated now (WF-RAE-0040, #424), the three amounts computed by the server
 * and never entered, the figures at the previous remaining to commit kept by the server and never
 * entered either — none before the first review. The totals are those of the answer: the hours and
 * the amounts of the lines retained.
 *
 * The re-estimation is entered on the figures (WF-RAE-0040, WF-DEV-0020), each written alone by
 * `setLineRemaining`: where the node accepts the field (`editable_fields`) and does not compute it
 * (`computed_fields`), and where the line says it takes a re-estimation (`remaining_entry`) — the
 * lines of a task completed do not —, never deduced here from the progress of its task.
 *
 * A block pasted from a spreadsheet re-estimates the figures of the lines shown, by the rules and
 * the refusals of the same entry, in two steps by the structure (`previewPaste`, `applyPaste`,
 * WF-IHM-0050, US-4010): the budget and the previous review, computed, are set aside by the
 * server and named in the preview, which also reads the headers of the export of the remaining to
 * commit. The rows are copied with the columns shown, and a line is duplicated (WF-IHM-0180).
 */
import { CalendarX2, Contrast, ListTodo, ToggleLeft } from "lucide-react";

import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";

import {
  type ComputedCells,
  type EntryKind,
  type GridColumn,
  type GridConfig,
  type GridPaste,
  type RowsWritten,
  sortColumns,
} from "./columns";
import { computedAmount, computedWhereNamed } from "./computed-nodes";
import {
  type AnyNodeFields,
  type GridNode,
  LABEL_COLUMN,
  NODE_TREE,
  nodeFresher,
  nodeKey,
  nodeNumber,
  type NodeSortColumn,
  type NodeTotals,
  type RowOf,
} from "./nodes";
import { InactiveObjectCell } from "./estimate-cells";
import { ProgressCell } from "./planning-cells";
import { OverdueCell, OwnLinesCell } from "./remaining-cells";

/**
 * What the columns of the remaining to commit read of a node, beyond what every grid reads: the
 * progress, the finish and its overrun of a task, and its amounts; the figures of a line, its
 * amounts, whether it takes a re-estimation, and its category, which the dialog « Insérer une
 * ligne » reads for the nature it proposes and the categories it lists first (US-3650). The page
 * asks for these alone (`fields`) and hands the grid these alone (`projectNodes`).
 */
export const REMAINING_FIELDS = {
  node: [],
  task: [
    "progress",
    "finish",
    "finish_overdue",
    "awaiting_own_lines",
    "budgeted_amount",
    "reestimated_amount",
  ],
  line: [
    "quantity",
    "hours",
    "unit_disbursement",
    "budgeted_amount",
    "reestimated_amount",
    "previous_quantity",
    "previous_hours",
    "previous_unit_disbursement",
    "previous_reestimated_amount",
    "remaining_entry",
    "uses_inactive_object",
    "subproject_id",
    "subproject_label",
    "cost_category_id",
  ],
} as const satisfies AnyNodeFields;

/** A node as the grid of the remaining to commit reads it. */
export type RemainingNode = RowOf<typeof REMAINING_FIELDS>;

/**
 * The cells of the amount re-estimated at the previous remaining to commit: computed in every
 * line, a task bearing none (`EstimateLineFacet.previous_reestimated_amount`).
 */
const COMPUTED_PREVIOUS: ComputedCells<GridNode> = {
  whole: true,
  in: (node) => node.kind === "estimate_line",
  field: () => "estimate_line.previous_reestimated_amount",
};

/**
 * The grid of the remaining to commit, read only. The server sorts the lines under each task and
 * leaves the tasks in the order of the tree (`sort_by`, WF-IHM-0060, #526): the progress and the
 * finish, columns of the task alone, would sort nothing, and offer no sort.
 */
export const REMAINING_GRID: GridConfig<RemainingNode, NodeSortColumn, NodeTotals> = {
  key: "remaining",
  searched: true,
  name: "remaining",
  creates: "lines",
  rowKey: nodeKey,
  fresher: nodeFresher,
  rowNumber: nodeNumber,
  tree: NODE_TREE,
  columns: [
    LABEL_COLUMN,
    {
      key: "progress",
      label: "progress",
      help: "remaining.progress",
      format: "text",
      align: "center",
      width: 44,
      icon: Contrast,
      sorts: false,
      value: (node) => node.task?.progress,
      render: (node) => <ProgressCell node={node} />,
    },
    // The finish of a task, a date and the hours of work elapsed that day (WF-DAT-0100): the grid
    // shows the date, and enters none (WF-RAE-0040).
    {
      key: "finish",
      label: "finishDate",
      help: "remaining.finishDate",
      format: "date",
      width: 100,
      contract: "finish",
      sorts: false,
      value: (node) => node.task?.finish?.date,
    },
    // A narrow column headed by the icon of its mark; the server sorts by no such column.
    {
      key: "finish_overdue",
      label: "finishOverdue",
      help: "remaining.finishOverdue",
      format: "text",
      align: "center",
      width: 44,
      icon: CalendarX2,
      value: () => undefined,
      render: (node) => <OverdueCell node={node} />,
    },
    // The own lines still open of a summary task, and the lines but the provisions (WF-PLA-0040);
    // the server says it of the task alone, the cell reads the task of a line (`OwnLinesOpen`).
    {
      key: "own_lines_open",
      label: "ownLinesOpen",
      help: "remaining.ownLinesOpen",
      format: "text",
      width: 168,
      icon: ListTodo,
      sorts: false,
      value: () => undefined,
      render: (node) => <OwnLinesCell node={node} />,
    },
    // A line that employs a deactivated object of the reference data, which the server says and
    // the grid keeps readable (WF-REF-0010): the mark of the estimate's, a narrow column headed by
    // the same icon, sorted by none.
    {
      key: "inactive_object",
      label: "inactiveObject",
      help: "remaining.inactiveObject",
      format: "text",
      align: "center",
      width: 44,
      icon: ToggleLeft,
      sorts: false,
      value: () => undefined,
      render: (node) => <InactiveObjectCell node={node} />,
    },
    {
      key: "budgeted_amount",
      label: "budgetedAmount",
      help: "remaining.budgetedAmount",
      format: "money",
      width: 128,
      computed: computedAmount("budgeted_amount"),
      contract: "budgeted_amount",
      value: (node) => node.task?.budgeted_amount ?? node.estimate_line?.budgeted_amount,
      total: (totals) => totals.budgeted_amount,
    },
    // The figures at the previous remaining to commit, kept by the server and never entered; left
    // out by the projection or null alike when the line has none.
    {
      key: "previous_quantity",
      label: "previousQuantity",
      help: "remaining.previousQuantity",
      format: "decimal",
      width: 144,
      contract: "previous_quantity",
      value: (node) => node.estimate_line?.previous_quantity ?? null,
    },
    {
      key: "previous_hours",
      label: "previousHours",
      help: "remaining.previousHours",
      format: "decimal",
      width: 168,
      contract: "previous_hours",
      value: (node) => node.estimate_line?.previous_hours ?? null,
    },
    {
      key: "previous_unit_disbursement",
      label: "previousUnitDisbursement",
      help: "remaining.previousUnitDisbursement",
      format: "money",
      width: 168,
      contract: "previous_unit_disbursement",
      value: (node) => node.estimate_line?.previous_unit_disbursement ?? null,
    },
    {
      key: "previous_reestimated_amount",
      label: "previousReestimatedAmount",
      help: "remaining.previousReestimatedAmount",
      format: "money",
      width: 168,
      computed: COMPUTED_PREVIOUS,
      contract: "previous_reestimated_amount",
      value: (node) => node.estimate_line?.previous_reestimated_amount,
    },
    {
      key: "quantity",
      label: "quantity",
      help: "remaining.quantity",
      format: "decimal",
      width: 72,
      computed: computedWhereNamed("estimate_line.quantity"),
      contract: "quantity",
      value: (node) => node.estimate_line?.quantity,
    },
    {
      key: "hours",
      label: "hours",
      help: "remaining.hours",
      format: "decimal",
      width: 96,
      computed: computedWhereNamed("estimate_line.hours"),
      contract: "hours",
      value: (node) => node.estimate_line?.hours,
      total: (totals) => totals.hours,
    },
    {
      key: "unit_disbursement",
      label: "unitDisbursement",
      help: "remaining.unitDisbursement",
      format: "money",
      width: 128,
      computed: computedWhereNamed("estimate_line.unit_disbursement"),
      contract: "unit_disbursement",
      value: (node) => node.estimate_line?.unit_disbursement,
    },
    // The sub-project of a line, by the label the server resolves; hidden until the account shows
    // it, and read only: it is chosen in the menu of the cell (US-0480).
    {
      key: "subproject",
      label: "subproject",
      help: "remaining.subproject",
      format: "text",
      width: 160,
      hidden: true,
      computed: computedWhereNamed("estimate_line.subproject_id"),
      contract: "subproject",
      value: (node) => node.estimate_line?.subproject_label ?? null,
    },
    {
      key: "reestimated_amount",
      label: "reestimatedAmount",
      help: "remaining.reestimatedAmount",
      format: "money",
      width: 128,
      computed: computedAmount("reestimated_amount"),
      contract: "reestimated_amount",
      value: (node) => node.task?.reestimated_amount ?? node.estimate_line?.reestimated_amount,
      total: (totals) => totals.reestimated_amount,
    },
  ],
};

/**
 * The columns of the contract the grid of the remaining to commit sorts by: those of the lines; a
 * sort by a column of the task alone, in the address or kept by the account, is not asked.
 */
export const REMAINING_SORT_COLUMNS = sortColumns(REMAINING_GRID);

/** What a write of the grid of the remaining to commit answers, as the grid reads it. */
export type RemainingWritten = RowsWritten<RemainingNode, NodeTotals>;

/**
 * Whether the service refused an entry for want of the date that completes the task
 * (`COMPLETION_DATE_REQUIRED` on `/completed_on`, a refusal by field of a 422): the screen asks the
 * date and replays the entry (WF-RAE-0040).
 */
export function needsCompletionDate(outcome: Outcome<unknown>): boolean {
  return (
    "problem" in outcome &&
    outcome.problem.status === 422 &&
    (outcome.problem.fields ?? []).some(
      (field) => field.code === "COMPLETION_DATE_REQUIRED" && field.pointer === "/completed_on",
    )
  );
}

/** The figures of a re-estimation an entry writes: the cell entered, nothing else. */
export type RemainingBasis = components["schemas"]["RemainingUpdate"]["reestimated_amount_basis"];

/**
 * How the grid of the remaining to commit writes a cell: a figure of a line re-estimated, the row
 * answered as the grid reads it; and how it reads anew the totals of a reading the writes do not
 * answer them for — none, they do.
 */
export interface RemainingWrites {
  readonly line: (node: RemainingNode, basis: RemainingBasis) => Promise<Outcome<RemainingWritten>>;
  /** How a block pasted from a spreadsheet is written, in two steps (WF-IHM-0050, US-4010). */
  readonly paste: GridPaste<RemainingNode, NodeSortColumn, NodeTotals>;
  readonly totals?: (() => Promise<Outcome<NodeTotals>>) | undefined;
}

/** A field of a facet a node may accept, as the contract names it. */
type EditableField = components["schemas"]["EditableField"];

/**
 * How a figure of a line is entered: what it takes, the field the node must accept, what it
 * writes.
 */
interface Entered {
  readonly kind: EntryKind;
  readonly field: EditableField;
  readonly basis: (value: string | null) => RemainingBasis;
}

/** The figures of a line a re-estimation is entered on, by the key of their column. */
const ENTERED: Readonly<Record<string, Entered>> = {
  quantity: {
    kind: { type: "decimal", nullable: false },
    field: "estimate_line.quantity",
    basis: (value) => (value === null ? {} : { quantity: value }),
  },
  hours: {
    kind: { type: "decimal", nullable: true },
    field: "estimate_line.hours",
    basis: (value) => ({ hours: value }),
  },
  unit_disbursement: {
    kind: { type: "money", nullable: true },
    field: "estimate_line.unit_disbursement",
    basis: (value) => ({ unit_disbursement: value }),
  },
};

/**
 * Whether a line takes the re-estimation of a figure: it says it takes one (`remaining_entry`), and
 * its node accepts the field.
 */
function takes(node: RemainingNode, field: EditableField): boolean {
  return (
    node.estimate_line?.remaining_entry.is_available === true &&
    node.editable_fields.includes(field)
  );
}

/** A column of the remaining to commit, entered through `writes` when it is a figure of a line. */
function entered(
  column: GridColumn<RemainingNode, NodeSortColumn, NodeTotals>,
  writes: RemainingWrites,
): GridColumn<RemainingNode, NodeSortColumn, NodeTotals> {
  const spec = ENTERED[column.key];
  if (spec === undefined) {
    return column;
  }
  return {
    ...column,
    entry: {
      kind: spec.kind,
      in: (node) => takes(node, spec.field) && column.computed?.in(node) !== true,
      value: column.value,
      write: (node, value) => writes.line(node, spec.basis(value)),
    },
  };
}

/**
 * The grid of the remaining to commit: its figures re-estimated and a block pasted through
 * `writes`; none, and the grid is read only, taking neither entry nor paste.
 */
export function remainingGrid(
  writes?: RemainingWrites,
): GridConfig<RemainingNode, NodeSortColumn, NodeTotals> {
  if (writes === undefined) {
    return REMAINING_GRID;
  }
  return {
    ...REMAINING_GRID,
    paste: writes.paste,
    retotal: writes.totals,
    columns: REMAINING_GRID.columns.map((column) => entered(column, writes)),
  };
}
