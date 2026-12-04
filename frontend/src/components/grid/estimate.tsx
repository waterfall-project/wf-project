// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of the grid of the estimate (WF-DEV-0050): the common tree of a structure
 * (`listNodes`), its tasks and the lines they bear, each row numbered and marked by the icon of
 * its nature; the label, the quantity, the effort, the unit disbursement, and the two amounts the
 * server computes and never lets anyone enter, of a line as of a task, summary included — the
 * amount at the rates of the year of reference, before inflation (`base_amount`, WF-DEV-0030), and
 * the amount re-estimated, inflation included, projected on the year of consumption
 * (`reestimated_amount`, WF-DEV-0020, WF-DEV-0050) —, never the budgeted amount, which is that of
 * the reference and not of this grid. The figures and the sub-project
 * of a provision are computed too, from its risk, which its node says (`computed_fields`,
 * WF-IHM-0030). The totals are those of the answer: the hours and the two amounts of the lines
 * retained, never the amounts of the tasks, which would count them twice.
 *
 * Each column sorts by the column of the contract of the same name. The category, the role and
 * the sub-project of a line are named by the labels the server resolves, the object active or
 * deactivated (#305) — never by bringing the lists of the reference data together here
 * (WF-ARC-0020). A line that employs a deactivated object of the reference data says so
 * (`uses_inactive_object`), and the grid marks it by a mark of its own, named — no zone of the
 * scale of signals, which the server alone gives —, without deducing anything from the lists
 * (WF-REF-0010, #349); the payment delay and the sub-project are shown with it (WF-DEV-0050).
 *
 * A line is entered whole from the keyboard (WF-IHM-0040): its label, its category and its role,
 * chosen from their lists, its quantity, its effort, its unit disbursement and
 * its payment delay, each written alone by `updateEstimateLine`, where the node names the field
 * among those it accepts (`editable_fields`, #219) and not among those it computes — a line of
 * labour takes no unit disbursement, another no role nor effort, a provision none of them
 * (WF-DEV-0020), which the grid never deduces from the nature of the category —; the label of a
 * task by `updateTaskFacet` (`estimateGrid`). Its sub-project is chosen in the menu of its cell,
 * not entered in its column: hidden until shown, the column only reads it (US-0480).
 */
import { ToggleLeft } from "lucide-react";

import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";

import {
  type CellValue,
  type Choice,
  type EntryKind,
  type EntryPick,
  type GridColumn,
  type GridConfig,
  type GridPaste,
  type RowsWritten,
  sortColumns,
} from "./columns";
import { computedAmount, computedWhereNamed } from "./computed-nodes";
import { InactiveObjectCell } from "./estimate-cells";
import type { EntryReference } from "./structure-rules";
import {
  type AnyNodeFields,
  type GridNode,
  LABEL_COLUMN,
  nodeFresher,
  nodeKey,
  nodeNumber,
  ORIGIN_TREE,
  type NodeSortColumn,
  type NodeRows,
  type NodeTotals,
  type RowOf,
} from "./nodes";

/**
 * What the columns of the estimate read of a node, beyond what every grid reads: the state of a
 * task, which a refusal to delete it reads (WF-PLA-0070), the amounts of a task, the figures of a
 * line, its amounts, the labels of its category, its role and its sub-project, the identifiers of
 * its category and its sub-project, which an entry starts from, its payment delay, and whether it
 * employs a deactivated object. The page asks for these alone (`fields`) and hands the grid these
 * alone (`projectNodes`).
 */
export const ESTIMATE_FIELDS = {
  node: ["origin_risk_id"],
  task: ["progress", "base_amount", "reestimated_amount"],
  line: [
    "cost_category_id",
    "cost_category_label",
    "resource_role_label",
    "quantity",
    "hours",
    "unit_disbursement",
    "subproject_id",
    "subproject_label",
    "payment_delay_days",
    "uses_inactive_object",
    "base_amount",
    "reestimated_amount",
  ],
} as const satisfies AnyNodeFields;

/** A node as the grid of the estimate reads it. */
export type EstimateNode = RowOf<typeof ESTIMATE_FIELDS>;

/** The grid of the estimate. */
export const ESTIMATE_GRID: GridConfig<EstimateNode, NodeSortColumn, NodeTotals> = {
  key: "estimate",
  searched: true,
  name: "estimate",
  creates: "lines",
  rowKey: nodeKey,
  fresher: nodeFresher,
  rowNumber: nodeNumber,
  tree: ORIGIN_TREE,
  columns: [
    LABEL_COLUMN,
    // A category and a role are named by the label the server resolves; an entry starts from
    // their identifier (`estimateGrid`).
    {
      key: "cost_category",
      label: "category",
      help: "estimate.category",
      format: "text",
      width: 160,
      // The category of a line of labour is the one of its role, computed (WF-DEV-0020, F-09): the
      // cell says so where the node names it among its computed fields.
      computed: computedWhereNamed("estimate_line.cost_category_id"),
      contract: "cost_category",
      value: (node) => node.estimate_line?.cost_category_label,
    },
    {
      key: "resource_role",
      label: "role",
      help: "estimate.role",
      format: "text",
      width: 160,
      contract: "resource_role",
      value: (node) => node.estimate_line?.resource_role_label,
    },
    {
      key: "quantity",
      label: "quantity",
      help: "estimate.quantity",
      format: "decimal",
      width: 72,
      computed: computedWhereNamed("estimate_line.quantity"),
      contract: "quantity",
      value: (node) => node.estimate_line?.quantity,
    },
    {
      key: "hours",
      label: "hours",
      help: "estimate.hours",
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
      help: "estimate.unitDisbursement",
      format: "money",
      width: 128,
      computed: computedWhereNamed("estimate_line.unit_disbursement"),
      contract: "unit_disbursement",
      value: (node) => node.estimate_line?.unit_disbursement,
    },
    // The sub-project is named by the label the server resolves (#349), computed where the node
    // says so — a provision's, the one its risk designates (EP-14/L42p); hidden until the account
    // shows it, and read only: it is chosen in the menu of the cell (US-0480). The payment delay is
    // a whole number of days, which the cumulative cost curve shifts the line by (WF-IND-0100).
    {
      key: "subproject",
      label: "subproject",
      help: "estimate.subproject",
      format: "text",
      width: 160,
      hidden: true,
      computed: computedWhereNamed("estimate_line.subproject_id"),
      contract: "subproject",
      value: (node) => node.estimate_line?.subproject_label ?? null,
    },
    {
      key: "payment_delay_days",
      label: "paymentDelay",
      help: "estimate.paymentDelay",
      format: "decimal",
      width: 128,
      contract: "payment_delay_days",
      value: (node) => paymentDelay(node),
    },
    // A line that employs a deactivated object of the reference data, which the server says
    // (WF-REF-0010): a mark of its own, a narrow column headed by the same icon; the server sorts
    // by no such column, and the column offers no value to sort by.
    {
      key: "inactive_object",
      label: "inactiveObject",
      help: "estimate.inactiveObject",
      format: "text",
      align: "center",
      width: 44,
      icon: ToggleLeft,
      value: () => undefined,
      render: (node) => <InactiveObjectCell node={node} />,
    },
    // The two amounts of WF-DEV-0050, of a line, of a task — the sum of its subtree — and of
    // the totals, as the server gives them: the amount at the rates of the year of reference, and
    // the amount re-estimated, inflation included, whose header names the year and the rate.
    {
      key: "base_amount",
      label: "referenceAmount",
      help: "estimate.referenceAmount",
      format: "money",
      width: 160,
      computed: computedAmount("base_amount"),
      contract: "base_amount",
      value: (node) => node.task?.base_amount ?? node.estimate_line?.base_amount,
      total: (totals) => totals.base_amount,
    },
    {
      key: "reestimated_amount",
      label: "reestimatedAmount",
      help: "estimate.reestimatedAmountStatic",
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
 * The payment delay of a line, as the exact text of the whole number of days the contract gives;
 * none for a task, or a line without one — left out by the projection or null alike.
 */
function paymentDelay(node: EstimateNode): CellValue {
  const days = node.estimate_line?.payment_delay_days;
  return days === undefined || days === null ? null : String(days);
}

/**
 * The rows of a grid that takes no entry of a sub-project — a revision not open to entry, or a
 * list of the sub-projects the API refused —: without the identifier of the sub-project of a line,
 * which only an entry starts from, the label shown as it is.
 */
export function withoutSubprojectIds(rows: NodeRows<EstimateNode>): NodeRows<EstimateNode> {
  return {
    ...rows,
    items: rows.items.map((node) => {
      const line = node.estimate_line;
      if (line?.subproject_id === undefined) {
        return node;
      }
      const shown = { ...line };
      delete shown.subproject_id;
      return { ...node, estimate_line: shown };
    }),
  };
}

/** The columns of the contract the grid of the estimate sorts by. */
export const ESTIMATE_SORT_COLUMNS = sortColumns(ESTIMATE_GRID);

/** What a write of the grid of the estimate answers, as the grid reads it. */
export type EstimateWritten = RowsWritten<EstimateNode, NodeTotals>;

/** The fields of a line of the estimate an entry writes: the cell entered, nothing else (#178). */
export type LineChange = Partial<
  Pick<
    components["schemas"]["EstimateLineUpdate"],
    | "label"
    | "cost_category_id"
    | "resource_role_id"
    | "quantity"
    | "hours"
    | "unit_disbursement"
    | "payment_delay_days"
  >
>;

/**
 * How the grid of the estimate writes a cell: a field of a line, the label of a task — the row
 * answered as the grid reads it. The label of a task is the planning's (`updateTaskFacet`): none,
 * and a task's label is not entered here. A block pasted from a spreadsheet is written in two
 * steps, by the structure (`previewPaste`, `applyPaste`, WF-IHM-0050).
 */
export interface EstimateWrites {
  readonly line: (node: EstimateNode, change: LineChange) => Promise<Outcome<EstimateWritten>>;
  readonly task?:
    ((node: EstimateNode, label: string) => Promise<Outcome<EstimateWritten>>) | undefined;
  readonly paste: GridPaste<EstimateNode, NodeSortColumn, NodeTotals>;
  /** Read anew the totals of a reading the writes do not answer them for; none, they do. */
  readonly totals?: (() => Promise<Outcome<NodeTotals>>) | undefined;
}

/**
 * The reference data the grid offers the categories and the roles of the lines from, and the
 * sub-projects of the project, each by its code and its label — those of the submenu of the cells,
 * never of a column (US-0480); a list the API refused is none — its column is not entered, nor the
 * submenu offered, and still named by the server.
 */
export interface EstimateReference {
  readonly categories: readonly Choice[] | undefined;
  readonly roles: readonly Choice[] | undefined;
  readonly subprojects: readonly Choice[] | undefined;
  /** What a line is created from, whole, for the dialog « Insérer une ligne » (US-3650). */
  readonly entry: EntryReference | undefined;
}

/** A field of a facet a node may accept, as the contract names it. */
type EditableField = components["schemas"]["EditableField"];

/**
 * How a column of a line is entered: what it takes, the field the node must accept for it, what
 * it writes, what it starts from.
 */
interface Entered {
  readonly kind: EntryKind;
  readonly field: (node: GridNode) => EditableField;
  readonly change: (value: string | null) => LineChange;
  /** The value of the contract an entry starts from; by default, what the column shows. */
  readonly read?: (node: EstimateNode) => CellValue;
}

/**
 * How a list of the reference data is entered: its choices, the field it writes, the value it
 * starts from — a cell whose identifier the list does not know is not entered, so that no first
 * choice is written for it unseen.
 */
function listEntered(
  choices: readonly Choice[],
  field: EditableField,
  nullable: boolean,
  read: (node: EstimateNode) => CellValue,
  change: (value: string | null) => LineChange,
  picker?: EntryPick,
): Entered & { readonly known: (node: EstimateNode) => boolean } {
  const ids = new Set(choices.map((choice) => choice.id));
  return {
    kind: { type: "choice", choices: () => choices, nullable, picker },
    field: () => field,
    change,
    read,
    known: (node) => {
      const id = read(node);
      return id === null || id === undefined || ids.has(id);
    },
  };
}

/**
 * The columns of a line whose entry is a number, and the kind of each: the entry reads it, and the
 * report of a paste takes from it the example of a number not read (`numberTypeOf`, #5694).
 */
const NUMBER_KINDS = {
  quantity: { type: "decimal", nullable: false },
  hours: { type: "decimal", nullable: true },
  unit_disbursement: { type: "money", nullable: true },
  // A whole number of days, which the entry validates as such: the contract takes an integer.
  payment_delay_days: { type: "integer", nullable: true },
} as const satisfies Readonly<Record<string, EntryKind>>;

/** The type of the entry of a column of a line that takes a number; none for any other column. */
export function numberTypeOf(column: string): EntryKind["type"] | undefined {
  return Object.hasOwn(NUMBER_KINDS, column)
    ? NUMBER_KINDS[column as keyof typeof NUMBER_KINDS].type
    : undefined;
}

/**
 * The columns of a line that take an entry, the lists of a category, a role and a sub-project
 * among them.
 */
function enteredColumns(
  reference: EstimateReference,
  employed: () => readonly string[],
): Readonly<Record<string, Entered & { readonly known?: (node: EstimateNode) => boolean }>> {
  const { categories, roles, entry } = reference;
  // The search of the picker where the reference data are whole; a native list otherwise.
  const pick = (kind: EntryPick["kind"]): EntryPick | undefined =>
    entry === undefined ? undefined : { kind, entry, employed };
  return {
    // The contract takes a label of 1 to 300 characters: a task's, or a line's.
    label: {
      kind: { type: "text", maxLength: 300 },
      field: (node) => (bearsLine(node) ? "estimate_line.label" : "task.label"),
      change: (value) => ({ label: value ?? "" }),
    },
    ...(categories === undefined
      ? {}
      : {
          cost_category: listEntered(
            categories,
            "estimate_line.cost_category_id",
            false,
            (node) => node.estimate_line?.cost_category_id,
            (value) => (value === null ? {} : { cost_category_id: value }),
            pick("category"),
          ),
        }),
    ...(roles === undefined
      ? {}
      : {
          resource_role: listEntered(
            roles,
            "estimate_line.resource_role_id",
            // Nullable for the native list alone, whose « Aucun » is the one way to write no role.
            true,
            (node) => node.estimate_line?.resource_role_id,
            (value) => ({ resource_role_id: value }),
            pick("role"),
          ),
        }),
    quantity: {
      kind: NUMBER_KINDS.quantity,
      field: () => "estimate_line.quantity",
      change: (value) => (value === null ? {} : { quantity: value }),
    },
    hours: {
      kind: NUMBER_KINDS.hours,
      field: () => "estimate_line.hours",
      change: (value) => ({ hours: value }),
    },
    unit_disbursement: {
      kind: NUMBER_KINDS.unit_disbursement,
      field: () => "estimate_line.unit_disbursement",
      change: (value) => ({ unit_disbursement: value }),
    },
    payment_delay_days: {
      kind: NUMBER_KINDS.payment_delay_days,
      field: () => "estimate_line.payment_delay_days",
      change: (value) => ({ payment_delay_days: value === null ? null : Number(value) }),
    },
  };
}

/** Whether a node bears a line of the estimate. */
function bearsLine(node: GridNode): boolean {
  return node.estimate_line !== undefined && node.estimate_line !== null;
}

/**
 * Whether the cell of a column takes an entry in a row: the node accepts the field it writes —
 * which the node says, never the grid by the nature of its category (#219) —, and, for the label
 * of a task, the planning may be entered.
 */
function takes(label: boolean, writes: EstimateWrites, spec: Entered, node: EstimateNode): boolean {
  const accepted = node.editable_fields.includes(spec.field(node));
  return accepted && (label && !bearsLine(node) ? writes.task !== undefined : bearsLine(node));
}

/** A column of the estimate, entered through `writes`: the fields of a line, and a task's label. */
function entered(
  column: GridColumn<EstimateNode, NodeSortColumn, NodeTotals>,
  spec: (Entered & { readonly known?: (node: EstimateNode) => boolean }) | undefined,
  writes: EstimateWrites | undefined,
): GridColumn<EstimateNode, NodeSortColumn, NodeTotals> {
  if (spec === undefined || writes === undefined) {
    return column;
  }
  const label = column.key === "label";
  return {
    ...column,
    entry: {
      kind: spec.kind,
      in: (node) =>
        takes(label, writes, spec, node) &&
        column.computed?.in(node) !== true &&
        spec.known?.(node) !== false,
      value: spec.read ?? column.value,
      write: (node, value) => {
        const task = label && !bearsLine(node) ? writes.task : undefined;
        return task === undefined ? writes.line(node, spec.change(value)) : task(node, value ?? "");
      },
    },
  };
}

/**
 * What the amount re-estimated, inflation included, is corrected by, as its header names it
 * (WF-IHM-0140): the year of reference of the revision and the rate of inflation it keeps,
 * formatted.
 */
export interface EstimateInflation {
  readonly year: string;
  readonly rate: string;
}

/**
 * The column of the amount re-estimated, defined by the year and the rate that correct it: its
 * definition is a sentence with its values, which only the screen that reads the revision knows;
 * without them the column keeps a definition that names neither; the other columns are as they are.
 */
function inflated(
  column: GridColumn<EstimateNode, NodeSortColumn, NodeTotals>,
  inflation: EstimateInflation | undefined,
): GridColumn<EstimateNode, NodeSortColumn, NodeTotals> {
  return inflation === undefined || column.key !== "reestimated_amount"
    ? column
    : { ...column, help: "estimate.reestimatedAmount", helpValues: { ...inflation } };
}

/**
 * The grid of the estimate: its cells entered and a block pasted through `writes`; none, and the
 * grid is read only, taking neither entry nor paste. A line takes its label, category, role,
 * quantity, effort, unit disbursement and payment delay, where its node accepts the
 * field and the server does not compute it — a category or a role from the lists
 * of the reference data, which must know the one the line bears, a deactivated one included —; a
 * task, its label, where its node accepts it and the planning is entered.
 */
export function estimateGrid(
  reference: EstimateReference,
  writes?: EstimateWrites,
  inflation?: EstimateInflation,
  employed: () => readonly string[] = () => [],
): GridConfig<EstimateNode, NodeSortColumn, NodeTotals> {
  const specs = enteredColumns(reference, employed);
  return {
    ...ESTIMATE_GRID,
    paste: writes?.paste,
    retotal: writes?.totals,
    columns: ESTIMATE_GRID.columns.map((column) =>
      entered(inflated(column, inflation), specs[column.key], writes),
    ),
  };
}
