// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the gestures of structure of a grid are (US-0460): which a row — or the selection of
 * contiguous rows it stands in — takes, which a key asks, and the body of the node each creates
 * (`NodeCreate`) or of the move it makes (`NodeMove`), from a gesture or from rows dropped. Pure,
 * neither server nor client: the grid offers a gesture the structure it reads lists available
 * (`tasks`, `lines`), a move only where the rows shown hold the neighbour it rests on, and the
 * server judges the rest.
 */
import type { components } from "@/api/generated/schema";
import { pressesKey, type ShortcutId, shortcutKeys } from "@/components/commands/shortcuts";

import { type GridNode, isRemoved, type StructurePath } from "./nodes";
import type { DropPlace } from "./row-selection";

/** The body of a node created. */
type NodeCreate = components["schemas"]["NodeCreate"];

/** The body of nodes moved. */
type NodeMove = components["schemas"]["NodeMove"];

/** The type of the cost of a category (`CostTypeKind`): labour, expense or provision for risks. */
type CostTypeKind = components["schemas"]["CostTypeKind"];

/**
 * What a line is created from: a role, which makes it a line of labour whose category the server
 * computes, or a category of expense (WF-DEV-0020).
 */
export interface LineEntry {
  readonly kind: "role" | "category";
  readonly id: string;
}

/**
 * Whether a type of cost is that of a line: any but the provision for risks, which the risks alone
 * create (WF-RIS-0010); an unknown type is not.
 */
export function makesLines(kind: CostTypeKind | undefined): boolean {
  return kind !== undefined && kind !== "provision";
}

/**
 * The reference data a line is created from, as the contract gives it: the cost types, whose active
 * ones but the provision are its natures, the categories, the roles and the tree of the
 * organisation (`EntryPicker`). A grid that reads none of it offers no line.
 */
export interface EntryReference {
  readonly costTypes: readonly components["schemas"]["CostType"][];
  readonly categories: readonly components["schemas"]["CostCategory"][];
  readonly roles: readonly components["schemas"]["ResourceRole"][];
  readonly nodes: readonly components["schemas"]["OrgNode"][];
}

/**
 * Whether a line may be created from the reference data: an active category that is not the
 * provision for risks — labour counting only where an active role belongs to it.
 */
function entryOffered(entry: EntryReference | undefined): boolean {
  return (
    entry?.categories.some(
      (category) =>
        category.is_active &&
        category.cost_type_is_active &&
        makesLines(category.cost_type_kind) &&
        (category.cost_type_kind !== "labor" ||
          entry.roles.some(
            (role) => role.is_active && role.cost_category_id === category.cost_category_id,
          )),
    ) === true
  );
}

/**
 * What a grid offers of the gestures of structure, as the structure it reads lists its commands.
 */
export interface StructureGestures {
  /** The structure the gestures write in. */
  readonly structure: StructurePath;
  /** Whether tasks are created and deleted: the grid lists the command that writes the planning. */
  readonly tasks: boolean;
  /** Whether lines are created and deleted. */
  readonly lines: boolean;
  /** What a line is created from: none, and no line is created. */
  readonly entry: EntryReference | undefined;
  /** The roles and the categories the lines of the revision carry, which the dialog lists first. */
  readonly employed: readonly string[];
  /**
   * The rows the grid shows, in the order of the tree, those a search or a filter leaves out
   * missing: what precedes a task among its siblings, and what bears it, only when shown.
   */
  readonly rows: readonly GridNode[];
  /** The version of the structure read, which a move carries (`NodeMove.lock_version`). */
  readonly version: number;
  /** The order of the gestures, the key of Insert and the main button of the grid (US-3670). */
  readonly layout: GestureLayout;
  /**
   * Whether the grid duplicates its rows (US-4000): it copies and pastes them, and the duplication
   * is the paste of the rows acted on, in inserting, after the last one. Absent, none.
   */
  readonly duplicates?: boolean | undefined;
  /**
   * Whether a task typed in the empty row at the end of the grid is created (US-4450): the planning
   * alone. Absent, none.
   */
  readonly typed?: boolean | undefined;
}

/**
 * The gestures: a first task, a task below a row, a sub-task, a line, a duplication of the rows
 * acted on, an indentation, an outdentation, a move up or down by a rank, a deletion.
 */
export type Gesture =
  | "first"
  | "below"
  | "child"
  | "line"
  | "duplicate"
  | "indent"
  | "outdent"
  | "up"
  | "down"
  | "delete";

/** The gestures that move nodes in the tree, with no dialog to ask. */
export type Moving = "indent" | "outdent" | "up" | "down";

const MOVING: readonly Gesture[] = ["indent", "outdent", "up", "down"] satisfies Moving[];

/** Whether a gesture moves nodes. */
export function moves(gesture: Gesture): gesture is Moving {
  return MOVING.includes(gesture);
}

/**
 * What a dialog of creation gathered: the label — empty for a line, which the server then names —,
 * and for a line its role or its category and its quantity.
 */
export interface Entered {
  readonly label: string;
  readonly line: { readonly entry: LineEntry; readonly quantity: string } | undefined;
}

/** The label of a row, task or line. */
export function labelOf(row: GridNode): string {
  return row.task?.label ?? row.estimate_line?.label ?? "";
}

/** Whether a line may be created: the grid lists it, and a role or a category may be chosen. */
function linesOffered(scope: StructureGestures): boolean {
  return scope.lines && entryOffered(scope.entry);
}

/**
 * The sibling of a row at a rank (`Node.position`, from 1, the lines of a task counting before its
 * sub-tasks), if the rows the grid shows hold it. A rank names the true neighbour whatever the grid
 * leaves out: a search, a filter, the states the remaining to commit retains or the planning, which
 * reads no line, leave rows out, and the row shown above a task is not always the one the server
 * would put it under.
 */
function siblingAt(row: GridNode, rank: number, rows: readonly GridNode[]): GridNode | undefined {
  return rows.find((each) => each.parent_id === row.parent_id && each.position === rank);
}

/**
 * The nodes of a selection that bear the others — those none of whose ancestors is selected —, in
 * the order of the grid: a summary moved carries its subordinates, which the server would refuse to
 * move again under it. The ancestors are read up the rows shown, which a tree shows above each row.
 */
export function topsOf<Node extends GridNode>(
  nodes: readonly Node[],
  rows: readonly GridNode[],
): Node[] {
  const chosen = new Set(nodes.map((each) => each.node_id));
  const parents = new Map(rows.map((each) => [each.node_id, each.parent_id]));
  return nodes.filter((node) => {
    let above: string | null | undefined = node.parent_id;
    while (above !== null && above !== undefined) {
      if (chosen.has(above)) {
        return false;
      }
      above = parents.get(above);
    }
    return true;
  });
}

/** Whether nodes follow each other rank by rank among the same siblings, of one kind. */
function inRun(nodes: readonly GridNode[]): boolean {
  return nodes.every((node, at) => {
    const before = nodes[at - 1];
    return (
      before === undefined ||
      (node.parent_id === before.parent_id &&
        node.kind === before.kind &&
        node.position === before.position + 1)
    );
  });
}

/**
 * Whether the grid lets nodes move: tasks where it lists tasks, lines where it lists lines, none a
 * differential removes, which is read in its place and is no more of the structure.
 */
function movable(nodes: readonly GridNode[], scope: StructureGestures): boolean {
  return nodes.every(
    (node) => !isRemoved(node) && (node.kind === "task" ? scope.tasks : scope.lines),
  );
}

/** A move without the version it carries. */
type Placed = Omit<NodeMove, "lock_version">;

/**
 * The move by a rank of contiguous siblings of one kind: up, the sibling just above the first goes
 * after the last; down, they go after the sibling just below the last — each of their kind, and
 * shown.
 */
function byRank(
  gesture: "up" | "down",
  first: GridNode,
  last: GridNode,
  rows: readonly GridNode[],
): Placed | undefined {
  const neighbour =
    gesture === "up"
      ? siblingAt(first, first.position - 1, rows)
      : siblingAt(last, last.position + 1, rows);
  if (neighbour?.kind !== first.kind || isRemoved(neighbour)) {
    return undefined;
  }
  return gesture === "up"
    ? { node_ids: [neighbour.node_id], parent_id: first.parent_id, after_node_id: last.node_id }
    : { node_ids: [], parent_id: first.parent_id, after_node_id: neighbour.node_id };
}

/**
 * The move by a level of contiguous sibling tasks: an indentation puts them under the task just
 * above the first one, last (`after_node_id` absent) — none under a milestone, which bears nothing
 * —; an outdentation after their parent, under the parent of that one.
 */
function byLevel(
  gesture: "indent" | "outdent",
  first: GridNode,
  rows: readonly GridNode[],
): Placed | undefined {
  if (first.kind !== "task") {
    return undefined;
  }
  if (gesture === "indent") {
    const above = siblingAt(first, first.position - 1, rows);
    return above?.kind !== "task" || above.task?.is_milestone === true || isRemoved(above)
      ? undefined
      : { node_ids: [], parent_id: above.node_id };
  }
  const parent = rows.find((each) => each.node_id === first.parent_id);
  return parent === undefined
    ? undefined
    : { node_ids: [], parent_id: parent.parent_id, after_node_id: parent.node_id };
}

/**
 * The move a gesture makes of the nodes that bear a selection, contiguous siblings of one kind, as
 * MS Project does (`byLevel`, `byRank`), the nodes moved being those, but for a move up, which
 * moves the sibling above them. None where the grid does not show the neighbour or the parent the
 * move rests on: the place never rests on a row the grid leaves out.
 */
function placeOf(
  gesture: Moving,
  tops: readonly GridNode[],
  rows: readonly GridNode[],
): Placed | undefined {
  const [first] = tops;
  const last = tops.at(-1);
  if (first === undefined || last === undefined || !inRun(tops)) {
    return undefined;
  }
  const place =
    gesture === "up" || gesture === "down"
      ? byRank(gesture, first, last, rows)
      : byLevel(gesture, first, rows);
  if (place === undefined) {
    return undefined;
  }
  return place.node_ids.length > 0
    ? place
    : { ...place, node_ids: tops.map((each) => each.node_id) };
}

/** The moves the nodes that bear the rows acted on take, in the order they are offered. */
function movesOf(rows: readonly GridNode[], scope: StructureGestures): readonly Moving[] {
  const tops = topsOf(rows, scope.rows);
  if (!movable(tops, scope)) {
    return [];
  }
  return (["indent", "outdent", "up", "down"] as const).filter(
    (gesture) => placeOf(gesture, tops, scope.rows) !== undefined,
  );
}

/**
 * Whether the rows acted on are duplicated: the grid duplicates, and every row is a task where it
 * lists tasks or a line where it lists lines, none a differential removes (US-4000).
 */
function duplicable(acted: readonly GridNode[], scope: StructureGestures): boolean {
  return (
    scope.duplicates === true &&
    acted.length > 0 &&
    acted.every((node) => !isRemoved(node) && (node.kind === "task" ? scope.tasks : scope.lines))
  );
}

/**
 * The gestures a row takes, in the order they are offered, none the grid does not list: a task a
 * task below it, a sub-task unless it is a milestone, a line unless it is a summary or a milestone;
 * a line a line below it; no row — the header, an empty grid — a first task. The moves are those of
 * the rows acted on — the selection the row stands in, or the row alone —, which are duplicated
 * where the grid duplicates (`duplicable`): an indentation unless
 * the first is the first of its siblings, follows a milestone, or has the grid not show the sibling
 * that precedes it, an outdentation unless it is at the root or the grid does not show its parent,
 * up and down where the grid shows the sibling of their kind just above or just below. The deletion
 * is that of the row alone, offered where no selection of several rows is acted on.
 */
export function gesturesOn(
  row: GridNode | undefined,
  scope: StructureGestures,
  acted: readonly GridNode[] = row === undefined ? [] : [row],
): readonly Gesture[] {
  if (row === undefined) {
    return scope.tasks ? ["first"] : [];
  }
  // A node a differential removes is read in its place: nothing is created beside it nor under it,
  // it is not deleted, and `movable` keeps it from moving (#1185).
  if (isRemoved(row)) {
    return [];
  }
  const deletes = (row.kind === "task" ? scope.tasks : scope.lines) && acted.length <= 1;
  return [
    ...createdOn(row, scope),
    ...(duplicable(acted, scope) ? ["duplicate" as const] : []),
    ...movesOf(acted, scope),
    ...(deletes ? ["delete" as const] : []),
  ];
}

/** Why a gesture the grid shows is unavailable: it rests on a milestone, which bears nothing. */
export type MilestoneRefusal = "milestoneChild" | "afterMilestone";

/**
 * What a grid gives its gestures (US-3670): the order they are offered in, those it keeps in the
 * submenu « Structure des tâches » after a separator, and what Insert and the main button of its
 * bar insert — a task, or a line. The order is the grid's, never the row's.
 */
export interface GestureLayout {
  readonly order: readonly Gesture[];
  readonly submenu: readonly Gesture[];
  readonly insert: "task" | "line";
}

/** The planning: the structure of the tasks first, and no submenu. */
export const TASKS_FIRST: GestureLayout = {
  order: [
    "first",
    "below",
    "child",
    "line",
    "duplicate",
    "indent",
    "outdent",
    "up",
    "down",
    "delete",
  ],
  submenu: [],
  insert: "task",
};

/**
 * The estimate and the remaining to commit, where the usual gesture is to add lines: a line first,
 * then the moves and the deletion of the row, then the gestures of the tasks, in their submenu.
 */
export const LINES_FIRST: GestureLayout = {
  order: [
    "first",
    "line",
    "duplicate",
    "up",
    "down",
    "delete",
    "below",
    "child",
    "indent",
    "outdent",
  ],
  submenu: ["below", "child", "indent", "outdent"],
  insert: "line",
};

/**
 * The gestures a row would take but for a milestone, which bears no sub-task (WF-PLA-0050): a
 * sub-task of a milestone, an indentation under the task just above that is one. They are shown
 * unavailable, with their condition, and not left out (WF-IHM-0090) — `gesturesOn` leaves them out,
 * as the server refuses them (`MILESTONE_HAS_NO_SUBTASK`). Read from `is_milestone`, as the lecture
 * renders it.
 */
export function refusalsOn(
  row: GridNode | undefined,
  scope: StructureGestures,
  acted: readonly GridNode[] = row === undefined ? [] : [row],
): Readonly<Partial<Record<Gesture, MilestoneRefusal>>> {
  if (row === undefined || isRemoved(row)) {
    return {};
  }
  const child = row.kind === "task" && scope.tasks && row.task?.is_milestone === true;
  return {
    ...(child ? { child: "milestoneChild" as const } : {}),
    ...(indentsUnderMilestone(acted, scope) ? { indent: "afterMilestone" as const } : {}),
  };
}

/**
 * Whether an indentation of the rows acted on would put them under a milestone, shown just above.
 */
function indentsUnderMilestone(acted: readonly GridNode[], scope: StructureGestures): boolean {
  const tops = topsOf(acted, scope.rows);
  const [first] = tops;
  if (first?.kind !== "task" || !movable(tops, scope) || !inRun(tops)) {
    return false;
  }
  const above = siblingAt(first, first.position - 1, scope.rows);
  return above?.kind === "task" && above.task?.is_milestone === true && !isRemoved(above);
}

/**
 * The gestures of a row to show — those it takes and those a milestone makes unavailable
 * (`refusalsOn`) — in the order they are offered.
 */
export function shownOn(
  row: GridNode | undefined,
  scope: StructureGestures,
  acted: readonly GridNode[] = row === undefined ? [] : [row],
): readonly Gesture[] {
  const taken = gesturesOn(row, scope, acted);
  const refused = Object.keys(refusalsOn(row, scope, acted)) as Gesture[];
  return scope.layout.order.filter(
    (gesture) => taken.includes(gesture) || refused.includes(gesture),
  );
}

/**
 * The gestures a menu shows, in two groups: those of its body, and those of the submenu of tasks.
 */
export interface MenuGestures {
  readonly body: readonly Gesture[];
  readonly submenu: readonly Gesture[];
}

/** The gestures to show (`shownOn`), split between the body of the menu and its submenu. */
export function menuOn(
  row: GridNode | undefined,
  scope: StructureGestures,
  acted: readonly GridNode[] = row === undefined ? [] : [row],
): MenuGestures {
  const shown = shownOn(row, scope, acted);
  const { submenu } = scope.layout;
  return {
    body: shown.filter((gesture) => !submenu.includes(gesture)),
    submenu: shown.filter((gesture) => submenu.includes(gesture)),
  };
}

/**
 * The creations a row takes: a task a task below it, a sub-task unless it is a milestone, a line
 * unless it is a summary or a milestone; a line a line below it.
 */
function createdOn(row: GridNode, scope: StructureGestures): readonly Gesture[] {
  const milestone = row.task?.is_milestone === true;
  const task = row.kind === "task";
  const tasks: readonly Gesture[] = milestone ? ["below"] : ["below", "child"];
  const line = linesOffered(scope) && (!task || (!milestone && row.task?.is_summary !== true));
  return [...(task && scope.tasks ? tasks : []), ...(line ? ["line" as const] : [])];
}

/**
 * The entry of the register each gesture is asked by, where Insert inserts a task: the grid that
 * inserts lines swaps those of the task below and of the line (`keysOf`).
 */
const GESTURE_KEYS: Readonly<Record<Gesture, ShortcutId>> = {
  first: "insertFirstTask",
  below: "insertTask",
  child: "insertSubtask",
  line: "insertLine",
  duplicate: "duplicate",
  indent: "indent",
  outdent: "outdent",
  up: "moveUp",
  down: "moveDown",
  delete: "deleteRows",
};

/**
 * The keys a gesture is asked by in a grid, as `aria-keyshortcuts` names them: where Insert inserts
 * a line, the line has Insert and the task below Ctrl+Insert, the other gestures of the tasks
 * keeping theirs (US-3670).
 */
export function keysOf(gesture: Gesture, layout: GestureLayout): string {
  if (layout.insert === "line" && (gesture === "line" || gesture === "below")) {
    return shortcutKeys(gesture === "line" ? "insertLineFirst" : "insertTaskSecond");
  }
  return shortcutKeys(GESTURE_KEYS[gesture]);
}

/** A key pressed. */
interface Pressed {
  readonly key: string;
  readonly ctrlKey: boolean;
  readonly altKey: boolean;
  readonly shiftKey: boolean;
  readonly metaKey?: boolean | undefined;
}

/** The moves Alt and Shift with an arrow ask, as MS Project does, each by its entry's arrow. */
const MOVES: readonly (readonly [Moving, ShortcutId])[] = [
  ["indent", "indent"],
  ["outdent", "outdent"],
  ["up", "moveUp"],
  ["down", "moveDown"],
];

/** The move a key asks, its modifiers aside: the arrow of an entry of the moves. */
function moveAsked(key: string): Moving | undefined {
  return MOVES.find(([, id]) => pressesKey(id, key))?.[0];
}

/** Whether the modifiers of a key ask a move: Alt and Shift, Ctrl and Cmd aside. */
function movesBy(pressed: Pressed): boolean {
  return pressed.altKey && pressed.shiftKey && !pressed.ctrlKey && pressed.metaKey !== true;
}

/**
 * The gesture a key asks of a row, if it asks one. Where the grid lists tasks first (the planning),
 * Insert asks a task below — a line below a line — and Ctrl+Insert a line. Where it inserts lines
 * first (`LINES_FIRST`: the estimate and the remaining to commit), Insert asks a line and
 * Ctrl+Insert the task below. Alt+Insert asks a sub-task in both; Alt+Shift+Right an indentation,
 * Alt+Shift+Left an outdentation, Alt+Shift+Up and Alt+Shift+Down a move by a rank, Ctrl+Delete the
 * deletion, Ctrl+D or Cmd+D the duplication of the rows acted on (US-4000). Insert asks "line" of a
 * summary or a milestone, which takes none (`createdOn`): the key is then taken by no gesture and
 * does nothing, with no fall back on the task below. Shift+Insert pastes, and is the grid's; Shift
 * and an arrow alone extend the selection, and are the grid's too;
 * Ctrl or Cmd with the arrows is not asked — AltGr is Ctrl and Alt together.
 */
export function gestureOfKey(
  row: GridNode | undefined,
  pressed: Pressed,
  layout: GestureLayout,
): Gesture | undefined {
  const move = moveAsked(pressed.key);
  if (move !== undefined) {
    return movesBy(pressed) ? move : undefined;
  }
  if (pressesKey("duplicate", pressed.key)) {
    return (pressed.ctrlKey || pressed.metaKey === true) && !pressed.altKey && !pressed.shiftKey
      ? "duplicate"
      : undefined;
  }
  if (pressed.shiftKey) {
    return undefined;
  }
  if (pressesKey("deleteRows", pressed.key)) {
    return pressed.ctrlKey && !pressed.altKey ? "delete" : undefined;
  }
  return insertAsked(row, pressed, layout);
}

/**
 * The gesture Insert asks, Shift aside: Alt+Insert a sub-task; Insert and Ctrl+Insert by the
 * entries of the layout, which ask the same key (`insertKey`).
 */
function insertAsked(
  row: GridNode | undefined,
  pressed: Pressed,
  layout: GestureLayout,
): Gesture | undefined {
  if (pressed.altKey) {
    return !pressed.ctrlKey && pressesKey("insertSubtask", pressed.key) ? "child" : undefined;
  }
  const lines = layout.insert === "line";
  const inserts = pressed.ctrlKey
    ? pressesKey(lines ? "insertTaskSecond" : "insertLine", pressed.key)
    : pressesKey(lines ? "insertLineFirst" : "insertTask", pressed.key);
  return inserts ? insertKey(row, pressed.ctrlKey, layout) : undefined;
}

/**
 * The gesture Insert asks, with Ctrl or without, Alt aside. Where the grid inserts lines, Insert
 * asks a line and Ctrl+Insert the task below; elsewhere Insert asks the task below — a line below a
 * line — and Ctrl+Insert a line. No row: the first task.
 */
function insertKey(row: GridNode | undefined, ctrl: boolean, layout: GestureLayout): Gesture {
  if (row === undefined) {
    return ctrl && layout.insert === "task" ? "line" : "first";
  }
  if (layout.insert === "line") {
    return ctrl ? "below" : "line";
  }
  if (ctrl) {
    return "line";
  }
  return row.kind === "estimate_line" ? "line" : "below";
}

/** Where a line goes: under a task, or under the parent of a line, after the one it follows. */
function lineSite(
  row: GridNode | undefined,
  after: string | undefined,
): Pick<NodeCreate, "parent_id" | "after_node_id"> {
  const beside = row?.kind === "estimate_line";
  const place = after ?? (beside ? row.node_id : undefined);
  return {
    parent_id: beside ? row.parent_id : (row?.node_id ?? null),
    ...(place === undefined ? {} : { after_node_id: place }),
  };
}

/**
 * The body of the node a gesture creates from a row, with what its dialog gathered: a task below a
 * row after it among its siblings, a sub-task or a line at the end of the row, a line below a line
 * after it, or after the line a dialog has just created (`after`). The place is named by the node
 * to follow (`after_node_id`), never by a rank a filtered grid could not count; without it, the
 * node goes last under its parent (#1183). The server gives the rest: a task created is a leaf,
 * automatic, of one day, without predecessor (WF-DEV-0050).
 */
export function bodyOf(
  gesture: Gesture,
  row: GridNode | undefined,
  entered: Entered,
  after?: string,
): NodeCreate {
  if (entered.line !== undefined) {
    const line = {
      // A label left out is composed by the server (WF-DEV-0020).
      ...(entered.label === "" ? {} : { label: entered.label }),
      // A role makes the line one of labour, whose category the server computes and would refuse
      // another; a category is of expense alone (WF-DEV-0020).
      ...(entered.line.entry.kind === "role"
        ? { resource_role_id: entered.line.entry.id }
        : { cost_category_id: entered.line.entry.id }),
      quantity: entered.line.quantity,
    };
    // A line goes after the line it was asked from, or after `after`, the one just created by the
    // same dialog: « Insérer, puis une autre » adds the lines in the order they are entered.
    return {
      kind: "estimate_line",
      ...lineSite(row, after),
      estimate_line: line,
    };
  }
  const task = { label: entered.label };
  if (gesture === "below" && row !== undefined) {
    return { kind: "task", parent_id: row.parent_id, after_node_id: row.node_id, task };
  }
  return { kind: "task", parent_id: gesture === "child" ? (row?.node_id ?? null) : null, task };
}

/**
 * The body of the task typed in the empty row at the end of the planning (US-4450): the next
 * sibling of the last row shown, under the same parent, as « Insert below » makes it — a summary
 * folded included, which it follows at its level —; no row shown, last at the root. A row a
 * differential removes is no more of the structure, and nothing is created beside it: the task
 * follows the last row shown that is. The place is named by the node it follows, never by a rank
 * (#1183).
 */
export function typedBodyOf(shown: readonly GridNode[], label: string): NodeCreate {
  const last = shown.findLast((row) => !isRemoved(row));
  return bodyOf(last === undefined ? "first" : "below", last, { label, line: undefined });
}

/**
 * The body of the move a gesture asks of the rows acted on — a selection of contiguous rows, or the
 * row alone —: the nodes that bear them (`topsOf`), in the order of the grid, at the place
 * `placeOf` gives — `after_node_id` absent for an indentation, which goes last (#1183). None where
 * they have no such place, or are of a kind the grid does not move. The version is that of the
 * structure, as the last write left it.
 */
export function moveOf(
  gesture: Moving,
  nodes: readonly GridNode[],
  scope: StructureGestures,
): NodeMove | undefined {
  const tops = topsOf(nodes, scope.rows);
  const place = movable(tops, scope) ? placeOf(gesture, tops, scope.rows) : undefined;
  return place === undefined ? undefined : { ...place, lock_version: scope.version };
}

/** Whether a row is one of the nodes, or under one of them, by its ancestors shown. */
function within(row: GridNode, nodes: readonly GridNode[], rows: readonly GridNode[]): boolean {
  const chosen = new Set(nodes.map((each) => each.node_id));
  const parents = new Map(rows.map((each) => [each.node_id, each.parent_id]));
  let at: string | null | undefined = row.node_id;
  while (at !== null && at !== undefined) {
    if (chosen.has(at)) {
      return true;
    }
    at = parents.get(at);
  }
  return false;
}

/**
 * Whether a task bears rows of a kind dropped under it: tasks unless it is a milestone, lines
 * unless it is a summary too.
 */
function bears(target: GridNode, kind: GridNode["kind"]): boolean {
  return (
    target.kind === "task" &&
    target.task?.is_milestone !== true &&
    (kind === "task" || target.task?.is_summary !== true)
  );
}

/**
 * The place rows dropped beside a row take: under it, last of their kind, where it bears them
 * (`bears`); before it, after the sibling just above it, or first where it is the first of its
 * siblings; after it, the last row of the grid. The rows go at the level of the row they are
 * dropped before or after, which is of their kind. None where the grid does not show the sibling
 * the place rests on, nor where the place is among the rows dropped or under them, which would
 * leave them where they are or put them under themselves.
 */
function dropPlace(
  tops: readonly GridNode[],
  target: GridNode,
  place: DropPlace,
  rows: readonly GridNode[],
): Pick<NodeMove, "parent_id" | "after_node_id"> | undefined {
  const [first] = tops;
  if (
    first === undefined ||
    tops.some((each) => each.kind !== first.kind) ||
    isRemoved(target) ||
    within(target, tops, rows)
  ) {
    return undefined;
  }
  if (place === "into") {
    return bears(target, first.kind) ? { parent_id: target.node_id } : undefined;
  }
  if (target.kind !== first.kind) {
    return undefined;
  }
  if (place === "after" || target.position === 1) {
    return {
      parent_id: target.parent_id,
      after_node_id: place === "after" ? target.node_id : null,
    };
  }
  const above = siblingAt(target, target.position - 1, rows);
  return above === undefined || isRemoved(above) || within(above, tops, rows)
    ? undefined
    : { parent_id: target.parent_id, after_node_id: above.node_id };
}

/**
 * The body of the move of rows dropped beside a row (`DropPlace`): the nodes that bear them, in the
 * order of the grid, where `dropPlace` puts them. None where it puts them nowhere, or where they
 * are of a kind the grid does not move.
 */
export function dropOf(
  nodes: readonly GridNode[],
  target: GridNode,
  place: DropPlace,
  scope: StructureGestures,
): NodeMove | undefined {
  const tops = topsOf(nodes, scope.rows);
  const at = movable(tops, scope) ? dropPlace(tops, target, place, scope.rows) : undefined;
  return at === undefined
    ? undefined
    : { node_ids: tops.map((each) => each.node_id), ...at, lock_version: scope.version };
}
