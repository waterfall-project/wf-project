// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the grids of a structure share (EP-02, « Grille dense »): the planning and the estimate
 * read the same tree (`listNodes`), the same tasks seen from the side of time or of money
 * (§3.5.1). Both number a row as the API does, indent it by its level, mark it by the icon of
 * its nature and show its label: two configurations of one grid, which differ by their columns
 * alone — and by what they ask of the server, the planning without the lines.
 */
import type { ListNodesAnswer } from "@/api/client";
import type { components, operations } from "@/api/generated/schema";

import type {
  GridColumn,
  GridTree,
  PastedBlock,
  PasteMode,
  PasteShown,
  RowPart,
  RowsWritten,
} from "./columns";
import { OriginMark } from "./origin-mark";
import { rowNature, RowNatureIcon } from "./row-nature";

/** A node of a structure, as the API reads it. */
export type Node = components["schemas"]["Node"];

/** The facet of a node that is a task. */
type TaskFacet = components["schemas"]["TaskFacet"];

/** The facet of a node that is a line of the estimate. */
type EstimateLineFacet = components["schemas"]["EstimateLineFacet"];

/** A field of the task of a node. */
export type TaskField = keyof TaskFacet;

/** A field of the line of the estimate of a node. */
export type LineField = keyof EstimateLineFacet;

/** The totals of a reading of the nodes, which the server computes. */
export type NodeTotals = components["schemas"]["NodeTotals"];

/**
 * What the API answers a write of a grid with: the nodes written, the tasks it rescheduled, the
 * lines and the tasks it moved in time, the ancestors of all recalculated, the totals of the
 * structure and the version it moved on to.
 */
export type NodesWritten = components["schemas"]["NodesWritten"];

/** The schedule of a task a write rescheduled without writing it. */
type NodeSchedule = components["schemas"]["NodeSchedule"];

/** The amounts of a line, or of a task, a write moved in time without writing it. */
type NodeInflation = components["schemas"]["NodeInflation"];

/** A column of a grid of a structure, as the contract names it. */
export type NodeColumn = components["schemas"]["NodeColumn"];

/**
 * The answer of `listNodes`: the nodes, depth first, and their totals. The nodes are read whole,
 * not projected (`ClientPaths`, `src/api/client.ts`, the one place that says so).
 */
export type NodeList = ListNodesAnswer;

/**
 * The structure a grid reads the nodes of: its project, its revision, the structure itself —
 * what a computed cell names, with its node, to ask what its value depends on.
 */
export type StructurePath = Omit<
  operations["getComputedValueDependencies"]["parameters"]["path"],
  "node_id"
>;

/**
 * What a reading of the nodes asks besides the fields it renders and its sort: the kinds it
 * renders, the search, the filters. A reading that asks any of them has totals of its own, which
 * those of the structure a write answers are not (`NodesWritten.totals`).
 */
export type NodeFilters = Omit<
  NonNullable<operations["listNodes"]["parameters"]["query"]>,
  "fields" | "sort_by" | "sort_order"
>;

/**
 * What a reading of the nodes is narrowed by, as a grid unfolds for it: what it asked besides its
 * fields and its sort, but the kinds of node it renders and what else is the scope of the grid —
 * the states of the tasks of the remaining to commit (WF-RAE-0040) —, which retain no row of their
 * own and are the same for every reading of the grid.
 */
export function nodeNarrowing(
  filters: NodeFilters,
  baseline: readonly (keyof NodeFilters)[] = [],
): Readonly<Record<string, unknown>> {
  const scope = new Set<string>(["kinds", ...baseline]);
  return Object.fromEntries(Object.entries(filters).filter(([name]) => !scope.has(name)));
}

/** A column of the contract the server sorts the nodes by. */
export type NodeSortColumn = NonNullable<
  NonNullable<operations["listNodes"]["parameters"]["query"]>["sort_by"]
>;

/** What a grid of a structure asks the server to render: the tasks, the lines. */
export type NodeKind = components["schemas"]["NodeKind"];

/** A field of a node itself, its facets aside: those are read field by field. */
export type NodeField = Exclude<keyof Node, "task" | "estimate_line">;

/**
 * The fields a grid reads of a node: of the node itself, of its task, of its line. A page asks
 * `listNodes` for these alone (`fields`, `nodeFieldNames`), and hands its grid these alone
 * (`projectNodes`): a thousand tasks and their lines whole would weigh some four megabytes, in
 * the answer and in the page, and cost the second of §4.6.2. The projection stays behind the
 * request: a server may render more than asked — the fake back renders its example whole —, and
 * what crosses to the browser is what the grid shows, whatever the answer held.
 */
export interface NodeFields<
  N extends NodeField,
  T extends keyof TaskFacet,
  L extends keyof EstimateLineFacet,
> {
  readonly node: readonly N[];
  readonly task: readonly T[];
  readonly line: readonly L[];
}

/** Any list of the fields a grid reads. */
export type AnyNodeFields = NodeFields<NodeField, keyof TaskFacet, keyof EstimateLineFacet>;

/**
 * The fields every grid of a structure reads: the identity and the version of a node, which an
 * entry sends back, the fields the server computes on it and those it accepts (#219), its number,
 * its level and the node it is under, which the tree folds by, its kind and the flags of its
 * nature, its label, and the difference the structure read as a differential marks on it
 * (US-0500), which the server renders on every node of one and never on another.
 */
export const COMMON_FIELDS = {
  node: [
    "node_id",
    "lock_version",
    "computed_fields",
    "editable_fields",
    "row_number",
    "level",
    "parent_id",
    "position",
    "kind",
    "difference",
  ],
  task: ["label", "is_summary", "is_milestone"],
  line: ["label", "is_computed", "resource_role_id"],
} as const satisfies AnyNodeFields;

/**
 * The fields of a line a projection leaves out when they say nothing — null, or false for the
 * flag —, on six thousand lines of which most bear none (#349), or none before the first review
 * of the remaining to commit, the figures at the previous one (#424): a cell reads a field left
 * out as it reads a null one, empty.
 */
export const SPARSE_LINE_FIELDS = [
  "payment_delay_days",
  "subproject_id",
  "subproject_label",
  "uses_inactive_object",
  "previous_quantity",
  "previous_hours",
  "previous_unit_disbursement",
] as const;

/** A field of a line a projection leaves out when it says nothing. */
type SparseLineField = (typeof SPARSE_LINE_FIELDS)[number];

/** Some fields of a line, those that may say nothing made optional. */
type SparseLine<F extends keyof EstimateLineFacet> = Omit<
  Pick<EstimateLineFacet, F>,
  SparseLineField
> &
  Partial<Pick<EstimateLineFacet, F & SparseLineField>>;

/**
 * The fields of a node a projection leaves out when they say nothing — null, as on almost every
 * node of a structure: the risk a node came of. The grid reads an absent field as the null it was.
 */
export const SPARSE_NODE_FIELDS = ["origin_risk_id"] as const;

/** A field of a node a projection leaves out when it says nothing. */
type SparseNodeField = (typeof SPARSE_NODE_FIELDS)[number];

/**
 * Some fields of a node, those that may say nothing made optional, as `SparseLine` does for a line.
 */
type SparseNode<F extends keyof Node> = Omit<Pick<Node, F>, SparseNodeField> &
  Partial<Pick<Node, F & SparseNodeField>>;

/**
 * What a node of a comparison says besides the node: the values its base carried, their
 * differences.
 */
interface Compared {
  /** The values the base carried, of the fields that differ and the read returns (`base`). */
  readonly base?: components["schemas"]["ComparedNodeBase"] | null;
  /** The differences of its dates, durations and amounts, the revision read minus the base. */
  readonly deltas?: components["schemas"]["NodeDeltas"] | null;
}

/**
 * A node as a grid reads it: the fields every grid reads, and those `N` of the node, `T` of its
 * task and `L` of its line that its own columns read — a field of a line that says nothing may be
 * left out (`SPARSE_LINE_FIELDS`), as is the risk of a node (`SPARSE_NODE_FIELDS`).
 */
export type NodeRow<
  N extends NodeField = never,
  T extends keyof TaskFacet = never,
  L extends keyof EstimateLineFacet = never,
> = SparseNode<(typeof COMMON_FIELDS.node)[number] | N> &
  Compared & {
    readonly task?: Pick<TaskFacet, (typeof COMMON_FIELDS.task)[number] | T> | null;
    readonly estimate_line?: SparseLine<(typeof COMMON_FIELDS.line)[number] | L> | null;
  };

/** A node as a grid reads it, by the fields its columns read. */
export type RowOf<F extends AnyNodeFields> = NodeRow<
  F["node"][number],
  F["task"][number],
  F["line"][number]
>;

/** A node as every grid of a structure reads it: what the tree, the number and the label read. */
export type GridNode = NodeRow;

/** The signed difference of two totals of a comparison, field by field (`totals_delta`). */
export type NodeTotalsDelta = components["schemas"]["NodeTotalsDelta"];

/** The differences of amounts by nature of cost and by sub-project of a comparison. */
export type AmountDelta = components["schemas"]["RevisionComparison"]["amount_deltas"][number];

/**
 * What a comparison to a base says besides the rows (WF-IHM-0160): the totals of the base, their
 * difference to the totals of the revision read, and the differences of amounts by nature of cost
 * and by sub-project, all as the server gives them, on the rows it retains: the grid sums nothing.
 */
export interface NodesComparison {
  readonly base: NodeTotals;
  readonly delta: NodeTotalsDelta;
  readonly amounts: readonly AmountDelta[];
}

/** The rows a grid shows, the totals of the answer they come from, and those of its comparison. */
export interface NodeRows<Row> {
  readonly items: readonly Row[];
  readonly totals: NodeTotals;
  /** What the answer says of the base, when the grid reads a comparison. */
  readonly comparison?: NodesComparison;
}

/**
 * A reading of the nodes alone, as a grid shows it: its rows and their totals, and the instant of
 * the last calculation of the dates of the structure (`meta.scheduled_at`).
 */
export interface NodesRead<Row> {
  readonly nodes: NodeRows<Row>;
  readonly scheduledAt: string;
}

/** The answer of `listNodes`, or the comparison that has its shape and says more of the base. */
export type NodesAnswer = NodeList &
  Partial<
    Pick<
      components["schemas"]["RevisionComparison"],
      "base_totals" | "totals_delta" | "amount_deltas"
    >
  >;

/**
 * What an answer says of the base: all of it or nothing — an answer that gives some and not the
 * rest is one the contract rules out, and fails rather than show a comparison half given.
 */
function comparisonOf(list: NodesAnswer): NodesComparison | undefined {
  const { base_totals: base, totals_delta: delta, amount_deltas: amounts } = list;
  if (base === undefined && delta === undefined && amounts === undefined) {
    return undefined;
  }
  if (base === undefined || delta === undefined || amounts === undefined) {
    throw new RangeError("A comparison without its base totals, their difference or its amounts");
  }
  return { base, delta, amounts };
}

/**
 * The names `listNodes` takes in `fields` for what a grid reads: the fields every grid reads and
 * those its columns read — of the node as they are, of its task and of its line prefixed by their
 * facet (`task.label`).
 */
export function nodeFieldNames(fields: AnyNodeFields): string[] {
  const facet = (name: "task" | "estimate_line", names: readonly string[]) =>
    names.map((field) => `${name}.${field}`);
  return [
    ...new Set([
      ...COMMON_FIELDS.node,
      ...fields.node,
      ...facet("task", [...COMMON_FIELDS.task, ...fields.task]),
      ...facet("estimate_line", [...COMMON_FIELDS.line, ...fields.line]),
    ]),
  ];
}

/**
 * Some fields of an object: those it has — a field the contract leaves optional and the answer
 * leaves out stays out, as it came.
 */
function pick<T extends object, K extends keyof T>(source: T, keys: readonly K[]): Pick<T, K> {
  const picked: Partial<Pick<T, K>> = {};
  for (const key of keys) {
    if (key in source) {
      picked[key] = source[key];
    }
  }
  // Each key the source has is copied; the others are optional in the contract.
  return picked as Pick<T, K>;
}

/** Some fields of a line, but those that say nothing (`SPARSE_LINE_FIELDS`). */
function pickLine<K extends keyof EstimateLineFacet>(
  line: EstimateLineFacet,
  keys: readonly K[],
): SparseLine<K> {
  const sparse = new Set<string>(SPARSE_LINE_FIELDS);
  return pick(
    line,
    keys.filter((key) => !sparse.has(key) || (line[key] !== null && line[key] !== false)),
  );
}

/** A node as a grid reads it: the fields every grid reads, and those its columns read. */
export function projectNode<
  N extends NodeField,
  T extends keyof TaskFacet,
  L extends keyof EstimateLineFacet,
>(node: Node, fields: NodeFields<N, T, L>): NodeRow<N, T, L> {
  const { task, estimate_line: line } = node;
  const sparse = new Set<string>(SPARSE_NODE_FIELDS);
  const compared = node as Node & Compared;
  return {
    ...pick(
      node,
      [...COMMON_FIELDS.node, ...fields.node].filter(
        (key) => !sparse.has(key) || node[key] !== null,
      ),
    ),
    // What a comparison says of the node comes with it, whatever `fields` named (`base`, `deltas`).
    ...(compared.base === undefined ? {} : { base: compared.base }),
    ...(compared.deltas === undefined ? {} : { deltas: compared.deltas }),
    ...(task === undefined
      ? {}
      : { task: task === null ? null : pick(task, [...COMMON_FIELDS.task, ...fields.task]) }),
    ...(line === undefined
      ? {}
      : {
          estimate_line:
            line === null ? null : pickLine(line, [...COMMON_FIELDS.line, ...fields.line]),
        }),
  };
}

/**
 * The rows of an answer of `listNodes` as a grid reads them, in the order of the answer, with its
 * totals: what a page hands its grid. A reading that asked for some kinds (`kinds`) keeps the
 * nodes of these alone, the server being free to render more than asked as it is of the fields —
 * the fake back renders its example whole, lines of an estimate under the tasks of a planning
 * (#1397). Nothing is computed: a node is kept or left out, the totals are the server's. A node
 * that does not say its kind is kept, being none the grid can tell from the ones it asked.
 */
export function projectNodes<
  N extends NodeField,
  T extends keyof TaskFacet,
  L extends keyof EstimateLineFacet,
>(
  list: NodesAnswer,
  fields: NodeFields<N, T, L>,
  kinds?: readonly NodeKind[],
): NodeRows<NodeRow<N, T, L>> {
  const asked =
    kinds === undefined ? list.items : list.items.filter((node) => isOfKind(node, kinds));
  const comparison = comparisonOf(list);
  return {
    items: asked.map((node) => projectNode(node, fields)),
    totals: list.totals,
    ...(comparison === undefined ? {} : { comparison }),
  };
}

/** Whether a node is of one of the kinds a reading asked for, or says no kind. */
export function isOfKind(node: { readonly kind?: NodeKind }, kinds: readonly NodeKind[]): boolean {
  return node.kind === undefined || kinds.includes(node.kind);
}

/**
 * The fields of the schedule of a task a write may reschedule without writing it
 * (`NodesWritten.rescheduled`), under their names on the task.
 */
const SCHEDULE = [
  "start",
  "finish",
  "total_float",
  "is_critical",
  "link_conflicts",
  "finish_overdue",
] as const;

/** The dates of a task a write may reschedule, as its base names them. */
const BASE_DATES = ["start", "finish"] as const;

/**
 * The base of a row a write rescheduled on a branch: the dates the server answered in place of
 * those of the base read, the other values of the base kept (`NodeSchedule.base`, #6985); none for
 * a task the write left added or unchanged, which no base has.
 */
function rescheduledBase(
  read: Compared["base"],
  given: components["schemas"]["NodeScheduleBase"] | null,
): Compared["base"] {
  if (given === null) {
    return null;
  }
  const task: components["schemas"]["ComparedTaskFacet"] = { ...read?.task };
  delete task.start;
  delete task.finish;
  Object.assign(task, pick(given.task ?? {}, BASE_DATES));
  const base: components["schemas"]["ComparedNodeBase"] = { ...read };
  delete base.task;
  return Object.keys(task).length === 0 ? base : { ...base, task };
}

/**
 * The mark of a row a write rescheduled, and its base: on a branch, the difference the server
 * answered and the dates of the base in place of those read (`NodeSchedule`); on the main
 * structure, which gives none, the row as it was.
 */
function rescheduledMark<Row extends Compared & { readonly difference?: Node["difference"] }>(
  row: Row,
  { difference, base }: NodeSchedule,
): Row {
  return difference === null || difference === undefined
    ? row
    : { ...row, difference, base: rescheduledBase(row.base, base ?? null) };
}

/**
 * A row a write rescheduled: the fields of its schedule the grid reads, as the server answered
 * them, the others as they were — a grid that shows no date takes nothing of it —, and, on a
 * branch, its mark and the dates of its base.
 */
function rescheduled<
  N extends NodeField,
  T extends keyof TaskFacet,
  L extends keyof EstimateLineFacet,
>(row: NodeRow<N, T, L>, schedule: NodeSchedule): NodeRow<N, T, L> {
  const { task } = row;
  if (task === undefined || task === null) {
    return row;
  }
  const read = SCHEDULE.filter((field) => field in task);
  return read.length === 0
    ? row
    : rescheduledMark({ ...row, task: { ...task, ...pick(schedule, read) } }, schedule);
}

/**
 * The fields of a line a write may move in time without writing it (`NodesWritten.reinflated`),
 * under their names on the line.
 */
const INFLATION = ["budgeted_amount", "reestimated_amount", "consumption_year"] as const;

/** The field of a task, not a summary, a write may move in time without writing it. */
const TASK_INFLATION = ["budgeted_amount", "reestimated_amount"] as const;

/**
 * A row a write moved in time — a line, or a task its lines moved —: the fields of its amounts the
 * grid reads, as the server answered them, the others as they were — a grid that shows no amount
 * takes nothing of it.
 */
function reinflated<
  N extends NodeField,
  T extends keyof TaskFacet,
  L extends keyof EstimateLineFacet,
>(row: NodeRow<N, T, L>, inflation: NodeInflation): NodeRow<N, T, L> {
  const { task, estimate_line: line } = row;
  if (line !== undefined && line !== null) {
    const read = INFLATION.filter((field) => field in line);
    return read.length === 0
      ? row
      : { ...row, estimate_line: { ...line, ...pick(inflation, read) } };
  }
  if (task !== undefined && task !== null) {
    const read = TASK_INFLATION.filter((field) => field in task);
    return read.length === 0 ? row : { ...row, task: { ...task, ...pick(inflation, read) } };
  }
  return row;
}

/**
 * The parts of rows a write answered, one by row: those of a same row — a task both rescheduled and
 * moved in time — laid one over the other, each setting its own fields.
 */
function composed<Row>(parts: readonly RowPart<Row>[]): RowPart<Row>[] {
  const byKey = new Map<string, RowPart<Row>["change"]>();
  for (const { key, change } of parts) {
    const before = byKey.get(key);
    byKey.set(key, before === undefined ? change : (row) => change(before(row)));
  }
  return [...byKey].map(([key, change]) => ({ key, change }));
}

/**
 * What a write of a grid answered, as the grid reads it (#218): the nodes written, each ancestor
 * recalculated whole, each task rescheduled by the part of its schedule the grid reads — none for
 * a grid that reads no date —, each line or task moved in time by the part of its amounts the grid
 * reads — none for a grid that reads none —, the totals of the structure when the grid reads it
 * whole — a filtered grid reads its own anew (`GridConfig.retotal`) —, in the order of the version
 * the structure moved on to, which each write moves on.
 */
export function nodesWritten<
  N extends NodeField,
  T extends keyof TaskFacet,
  L extends keyof EstimateLineFacet,
>(
  written: NodesWritten,
  fields: NodeFields<N, T, L>,
  whole: boolean,
): RowsWritten<NodeRow<N, T, L>, NodeTotals> {
  const schedule = new Set<string>(SCHEDULE);
  const dated = fields.task.some((field) => schedule.has(field));
  const inflation = new Set<string>(INFLATION);
  const priced = [...fields.line, ...fields.task].some((field) => inflation.has(field));
  return {
    rows: written.nodes.map((node) => projectNode(node, fields)),
    changed: written.ancestors.map((node) => projectNode(node, fields)),
    parts: composed([
      ...(dated
        ? written.rescheduled.map((schedule) => ({
            key: schedule.node_id,
            change: (row: NodeRow<N, T, L>) => rescheduled(row, schedule),
          }))
        : []),
      ...(priced
        ? written.reinflated.map((amounts) => ({
            key: amounts.node_id,
            change: (row: NodeRow<N, T, L>) => reinflated(row, amounts),
          }))
        : []),
    ]),
    totals: whole ? written.totals : undefined,
    order: written.structure_lock_version,
  };
}

/**
 * The columns of the contract, in its order (`NodeColumn`): the columns of the planning
 * (WF-PLA-0080), then those of the estimate and of the remaining to commit (WF-DEV-0050,
 * WF-RAE-0040), each in the order its grid presents them — the order a paste fills them in.
 */
export const NODE_COLUMNS = [
  "label",
  "description",
  "scheduling_mode",
  "duration",
  "start",
  "finish",
  "physical_progress",
  "total_float",
  "is_critical",
  "started_on",
  "completed_on",
  "predecessors",
  "work_breakdown",
  "cost_category",
  "resource_role",
  "quantity",
  "hours",
  "unit_disbursement",
  "subproject",
  "payment_delay_days",
  "consumption_year",
  "base_amount",
  "budgeted_amount",
  "reestimated_amount",
  "previous_quantity",
  "previous_hours",
  "previous_unit_disbursement",
  "previous_reestimated_amount",
] as const satisfies readonly NodeColumn[];

/**
 * The request of the preview of a block pasted on the cell of a node, in a mode (`PastePreview`,
 * #3339): the grid that pastes, the language its cells are read in, the columns it shows with their
 * headers, the nodes it shows from the active row — in replacing, the only mode that writes them —
 * and whether its reading is partial.
 */
export function pasteRequest<Row extends Pick<GridNode, "node_id">, Sort extends NodeColumn>(
  grid: components["schemas"]["PasteGrid"],
  language: components["schemas"]["Language"],
  mode: PasteMode,
  at: { readonly node: Row; readonly column: Sort },
  block: PastedBlock,
  shown: PasteShown<Row, Sort>,
  source?: components["schemas"]["PasteSource"],
): components["schemas"]["PastePreview"] {
  return {
    mode,
    grid,
    language,
    shown_columns: shown.columns.map(({ column, header }) => ({ column, header })),
    // `target_rows` is absent in inserting, which writes none of the rows shown.
    ...(mode === "replace" ? { target_rows: shown.rows.map((node) => node.node_id) } : {}),
    partial_reading: shown.partial,
    // The rows copied from a grid are copied whole by the service in inserting; replacing reads
    // their text alone.
    ...(mode === "insert" && source !== undefined ? { source } : {}),
    target_node_id: at.node.node_id,
    target_column: at.column,
    rows: block.map((cells) => [...cells]),
  };
}

/** How the label of a node stands out: a summary in bold, a provision muted. */
function emphasis(node: GridNode): "strong" | "muted" | undefined {
  const nature = rowNature(node);
  if (nature === "summary") {
    return "strong";
  }
  return nature === "provision" ? "muted" : undefined;
}

/**
 * The tree of a structure: the level the API computes, the icon of the nature of a node, and its
 * parent, by which it folds — a summary over its tasks, a task over its lines.
 */
export const NODE_TREE: GridTree<GridNode> = {
  level: (node) => node.level,
  nature: (node) => <RowNatureIcon node={node} />,
  emphasis,
  parent: (node) => node.parent_id,
};

/**
 * The tree of a structure whose grid reads the risk a node came of (`origin_risk_id`, US-1020): the
 * planning and the estimate, which mark the tasks and the lines a risk occurred merged after the
 * icon of their nature.
 */
export const ORIGIN_TREE: GridTree<GridNode> = {
  ...NODE_TREE,
  nature: (node) => (
    <>
      <RowNatureIcon node={node} />
      <OriginMark node={node} />
    </>
  ),
};

/** The difference a node bears with the structure it is read against (`GridConfig.difference`). */
export function nodeDifference(node: GridNode): GridNode["difference"] {
  return node.difference;
}

/** Whether a differential removes a node: it is read in its place, and nothing is done to it. */
export function isRemoved(node: GridNode): boolean {
  return node.difference === "removed";
}

/** The identity of a node, stable from one answer to the next. */
export function nodeKey(node: GridNode): string {
  return node.node_id;
}

/**
 * Whether a node answered is newer than the same node read, by their versions: a greater one is
 * newer, a lesser one older; the same says nothing — a summary recalculated keeps its version.
 */
export function nodeFresher(answered: GridNode, read: GridNode): boolean | undefined {
  return answered.lock_version === read.lock_version
    ? undefined
    : answered.lock_version > read.lock_version;
}

/** The number of a node, as the API computes it at the reading. */
export function nodeNumber(node: GridNode): number {
  return node.row_number;
}

/**
 * The label of a node, pinned at the start: that of the task, or of the line. Each grid says how
 * it is entered, if it is: an entry answers the row a grid reads.
 */
export const LABEL_COLUMN: Omit<GridColumn<GridNode, NodeSortColumn, NodeTotals>, "entry"> = {
  key: "label",
  label: "label",
  help: "nodes.label",
  format: "text",
  width: 320,
  pinned: true,
  contract: "label",
  value: (node) => node.task?.label ?? node.estimate_line?.label,
};
