// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures that add, move and remove tasks and lines in a grid of the structure (US-0460,
 * WF-PLA-0070, WF-PLA-0080, WF-PLA-0130, WF-DEV-0050, WF-RAE-0040): « Insert below » a task or a
 * line, « Insert a sub-task », « Insert a line », « Indent », « Outdent », « Move up », « Move
 * down », « Delete », from the menu of a cell — on its row, or on the selection it stands in — and
 * from the keys: Insert, Alt+Insert, Ctrl+Insert, Alt+Shift and the arrows, Ctrl+Delete
 * (`structure-rules.ts`), and by the rows the handles of the grid drag (`RowDrag`); the bar of the
 * grid, kept to one line, offers only the first task of a grid with no row to act on. The same
 * writes from the planning, the estimate and the remaining to commit (`createNode`, `deleteNode`):
 * which grid offers them is the command of the structure it reads, never a phase the front
 * deduces — the screen hands the gestures what the structure lists available (`tasks`, `lines`).
 * This is the adapter of the nodes of a structure for the engine of the gestures
 * (`gesture-engine.tsx`, US-3700), which offers them, sends their writes and tells their answers as
 * it does for every grid.
 *
 * An indentation moves the tasks under the one that precedes the first, in the last place, an
 * outdentation after their parent, under the parent of that one, as MS Project does; up and down
 * move them by a rank among their siblings; rows dropped go before, after or under the row they are
 * dropped on (`moveNodes`): a task takes its subordinates with it, and no dialog asks anything. The
 * grid is read anew, the ancestors recalculated and the tasks redated taking the place of the rows
 * read; a refusal — a link a summary would hold to its subordinate, a loop, a node that is no
 * sibling — is told at the row, and the last, which comes from a reading gone stale, reads the grid
 * anew, the focus kept in the grid. A move, or a drop, is offered only where the rows shown hold
 * the neighbour it rests on (`structure-rules.ts`).
 *
 * A node is created from a dialog that names it — the label of a task; the label, the category and
 * the quantity of a line, which the contract requires —, and the row it acts on; the task inserted
 * below the row at the place after it among its siblings, a sub-task or a line at the end of the
 * row. The deletion of a summary, which carries its subordinates away, is confirmed first; that of
 * a task without subordinates or of a line is not, and the focus goes back to the active cell once
 * the grid is read anew. The grid is read anew once a write is answered, a creation or a deletion
 * renumbering the rows and moving their levels — the server's reading prevails (decision of the
 * author of 2026-10-19, #1160); the version the structure moved on to is told to the grid, which a
 * paste carries.
 *
 * A refusal — a task completed, for one — is told above the grid as any outcome, in the alert,
 * naming the row it was asked from, and that row is marked and described by it; that of a task
 * created from the bar, with no row, names the task tried; that of the deletion of a task started
 * links to its line in the grid of the remaining to commit. The rest — the writes under way that
 * hold the commands, the answer that closes only its dialog and belongs to its structure, the row
 * a move was asked from that the active cell follows — is the engine's. Where the screen asks it
 * (`typed`, the planning), a label typed in the empty row at the end of the grid is created as
 * « Insert below » creates a task under the last row shown, with no dialog (US-4450).
 */
"use client";

import {
  ArrowDown,
  ArrowUp,
  CornerDownRight,
  CopyPlus,
  ListIndentDecrease,
  ListIndentIncrease,
  ListPlus,
  ListTree,
  Plus,
  Trash2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { type ReactNode, useState } from "react";

import { createNode, deleteNode, moveNodes } from "@/api/actions/nodes";
import { createTimeline } from "@/api/actions/projects";
import type { Outcome } from "@/api/problem";
import type { CommandHelp } from "@/components/commands/command-tooltip";
import { taskRemainingHref } from "@/components/remaining/address";
import {
  counterOf,
  type Entry,
  type EntryGuard,
  type Fresh,
  toldByScreen,
  useEntryGuard,
} from "@/components/revisions/entry-guard";
import { AppLink } from "@/components/ui/app-link";
import { Dialog, DialogContent } from "@/components/ui/dialog";

import type { GridNode, NodesWritten } from "./nodes";
import { GestureDialog, refocus } from "./gesture-dialog";
import {
  type Asked,
  type GestureAdapter,
  type GestureTools,
  type GestureWrite,
  type Opened,
  type Refusal,
  useGestureEngine,
} from "./gesture-engine";
import type { RowChange, RowChoices, RowsApplied } from "./row-choices";
import { ChoiceMenuItems, targetsOf, TimelineForm, writeChange } from "./choice-menu";
import { type LineChain, stepOf, type Written } from "./structure-chain";
import type { NodesReading } from "./grid-reading";
import { rememberEntry } from "./structure-entry";
import {
  bodyOf,
  dropOf,
  type Entered,
  type Gesture,
  gestureOfKey,
  gesturesOn,
  keysOf,
  labelOf,
  menuOn,
  moveOf,
  type Moving,
  moves,
  refusalsOn,
  type StructureGestures,
  topsOf,
  typedBodyOf,
} from "./structure-rules";
import type { StructureAccount } from "./structure-version";
import type { RowCommands } from "./undo-commands";

/** The icon of each gesture. */
const ICONS: Readonly<Record<Gesture, ReactNode>> = {
  first: <Plus aria-hidden="true" />,
  below: <Plus aria-hidden="true" />,
  child: <CornerDownRight aria-hidden="true" />,
  line: <ListPlus aria-hidden="true" />,
  duplicate: <CopyPlus aria-hidden="true" />,
  indent: <ListIndentIncrease aria-hidden="true" />,
  outdent: <ListIndentDecrease aria-hidden="true" />,
  up: <ArrowUp aria-hidden="true" />,
  down: <ArrowDown aria-hidden="true" />,
  delete: <Trash2 aria-hidden="true" />,
};

/** The help of each gesture, in the catalogue of the commands. */
const HELPS: Readonly<Record<Gesture, CommandHelp>> = {
  first: "insertFirst",
  below: "insertBelow",
  child: "insertChild",
  line: "insertLine",
  duplicate: "duplicate",
  indent: "indent",
  outdent: "outdent",
  up: "up",
  down: "down",
  delete: "delete",
};

/** What a move says it did, by the gesture that asked it — or rows dropped. */
const DONE = { indent: "indented", outdent: "outdented", up: "up", down: "down" } as const;
type Done = (typeof DONE)[Moving] | "dropped";

/** The timeline being named, and the rows it is inscribed to once it exists. */
interface Naming<Row extends GridNode> {
  readonly rows: readonly Row[];
  readonly applied: (written: RowsApplied<Row>) => void;
  readonly trigger: HTMLElement | undefined;
  readonly opening: number;
}

/** The version of the structure an answer moved it on to. */
function reached(written: NodesWritten): number {
  return written.structure_lock_version;
}

/**
 * The scope with the duplication offered only where the grid can write it: its paste and the
 * structure it copies from exist (US-4000), which the engine tells by what it was lent.
 */
function gated(scope: StructureGestures, duplicates: boolean): StructureGestures {
  return scope.duplicates === true && !duplicates ? { ...scope, duplicates: false } : scope;
}

/**
 * Whether an answer says the node to follow is no sibling: a reading gone stale, to read anew, the
 * focus given back to the grid should the reading remove the cell that had it.
 */
function readsStale(outcome: Outcome<unknown>): boolean {
  return (
    outcome.kind !== "done" &&
    outcome.kind !== "unreachable" &&
    outcome.problem.code === "NODE_NOT_SIBLING"
  );
}

/** Whether an outcome is the refusal of the deletion of a task that is not not started. */
function refusesStarted(outcome: Outcome<unknown> | undefined): boolean {
  return (
    outcome !== undefined &&
    "problem" in outcome &&
    outcome.problem.code === "STATE_FORBIDS_OPERATION" &&
    outcome.problem.params?.missing_condition === "task_not_started"
  );
}

/**
 * The link a refusal to delete a task started carries: to its line in the grid of the remaining to
 * commit, where its remaining is brought to zero (`task_not_started`, WF-PLA-0070); none for
 * another refusal, nor for a task completed, which the grid of the started tasks does not show and
 * which is not re-estimated. For a summary task, whose refusal does not name the subordinate, the
 * grid shows the tasks started and completed, none searched (#2819). The grids of the planning, of
 * the estimate and of the remaining to commit all tell it.
 */
function startedRefusal<Row extends GridNode>(
  refusal: Refusal<Row>,
  structure: { readonly project_id: string; readonly revision_id: string },
  label: string,
): ReactNode {
  const { subject } = refusal;
  if (subject === undefined || !refusesStarted(refusal.outcome)) {
    return undefined;
  }
  const task = refusal.row?.task;
  const summary = task?.is_summary === true;
  if (!summary && task != null && "progress" in task && task.progress === "completed") {
    return undefined;
  }
  return (
    <AppLink
      href={taskRemainingHref(
        structure.project_id,
        structure.revision_id,
        summary ? undefined : subject,
      )}
      className="inline-flex items-center gap-1.5 font-medium underline"
    >
      {label}
    </AppLink>
  );
}

/**
 * The gesture the main button of the bar asks: what Insert inserts — a line where the grid leads
 * with lines — on the row to act on if it takes it, the first task where there is no row.
 */
function barGesture(row: GridNode | undefined, scope: StructureGestures): Gesture | undefined {
  if (row === undefined) {
    return gesturesOn(undefined, scope).includes("first") ? "first" : undefined;
  }
  return scope.layout.insert === "line" && gesturesOn(row, scope).includes("line")
    ? "line"
    : undefined;
}

/** What the adapter of the nodes is made of: the structure, its account, its texts, its state. */
interface NodesContext<Row extends GridNode> {
  readonly scope: StructureGestures;
  readonly account: StructureAccount;
  readonly written: (written: NodesWritten) => RowsApplied<Row>;
  readonly choices: RowChoices<Row> | undefined;
  readonly t: ReturnType<typeof useTranslations<"grid.structure">>;
  readonly helps: ReturnType<typeof useTranslations<"commands">>;
  readonly naming: Naming<Row> | undefined;
  readonly setNaming: (naming: Naming<Row> | undefined) => void;
  /**
   * What a write goes through: the own estimate of a risk in arrears is updated first (US-3140).
   */
  readonly guard: EntryGuard;
  /** How the grid reads its nodes alone; none, and its gestures read the page anew (US-5740). */
  readonly nodes: NodesReading | undefined;
}

/**
 * The adapter of the nodes of a structure: the gestures `structure-rules.ts` gives a row, written
 * by `moveNodes`, `createNode` and `deleteNode`, and the submenus of the timelines of a task and of
 * the sub-project of a line (US-0480), written by `choices`.
 */
function nodesAdapter<Row extends GridNode>(
  at: NodesContext<Row>,
): GestureAdapter<Row, Gesture, Written> {
  const { scope, account, written: rowsOf, choices, t, helps, naming, setNaming, guard } = at;
  const names: Readonly<Record<Gesture, string>> = {
    first: t("insertFirst"),
    below: t("insertBelow"),
    child: t("insertChild"),
    line: t("insertLine"),
    // « Dupliquer la ligne » in the grids that lead with lines, which say lines.
    duplicate: scope.layout.insert === "line" ? t("duplicateLine") : t("duplicate"),
    indent: t("indent"),
    outdent: t("outdent"),
    up: t("up"),
    down: t("down"),
    delete: t("delete"),
  };
  /** The creation of a node as the body places it, through the guard: its anchors must exist. */
  const creating = (body: Parameters<typeof createNode>[1]) =>
    guard({
      // The nodes it rests on, which the update may have removed.
      nodes: [body.parent_id, body.after_node_id].filter((id) => typeof id === "string"),
      fields: [],
      send: () => createNode(scope.structure, body),
    });
  const remove = (
    tools: GestureTools<Row, Written>,
    row: Row,
    opening: number | undefined,
    cell?: HTMLElement,
  ) => {
    const label = labelOf(row);
    tools.send(
      {
        call: () =>
          guard({
            nodes: [row.node_id],
            fields: [],
            send: (fresh) =>
              deleteNode(
                scope.structure,
                row.node_id,
                counterOf(fresh, row.node_id, row.lock_version),
              ),
          }),
        row: () => row,
        label,
        done: t("deleted", { label }),
        reached,
        rereads: "nodes",
      },
      opening,
      cell,
    );
  };
  /**
   * Move the rows acted on — the selection, or the row alone —, the subordinates they bear with
   * them, and read the grid anew: told by the first of the nodes that bear them, and how many
   * others.
   */
  const move = (
    tools: GestureTools<Row, Written>,
    body: ReturnType<typeof moveOf>,
    from: Row | undefined,
    acted: readonly Row[],
    done: Done,
    cell: HTMLElement | undefined,
  ): Asked<Row, Gesture> => {
    const tops = topsOf(acted, scope.rows);
    const [first] = tops;
    if (body === undefined || first === undefined) {
      return undefined;
    }
    const label = labelOf(first);
    tools.send(
      {
        call: () =>
          guard({
            // The nodes moved, and those they rest on, which the update may have removed: only
            // their existence is checked, nothing is written on the anchors.
            nodes: [
              ...body.node_ids,
              ...[body.parent_id, body.after_node_id].filter((id) => typeof id === "string"),
            ],
            fields: [],
            // The version of the structure the update moved on to, not the one the grid read.
            send: (fresh) =>
              moveNodes(scope.structure, {
                ...body,
                lock_version: fresh?.structureLockVersion ?? body.lock_version,
              }),
          }),
        row: () => first,
        label,
        done: t(`moved.${done}`, { label, others: tops.length - 1 }),
        moves: from ?? first,
        reached,
        rereads: "nodes",
        // The nodes moved, the siblings shifted and the ancestors, at the versions the answer moved
        // them on to, until the reading anew brings their order and the former ancestors.
        applies: rowsOf,
      },
      undefined,
      cell,
    );
    return "sent";
  };
  const create = (
    tools: GestureTools<Row, Written>,
    current: Opened<Row, Gesture, Written>,
    entered: Entered,
    another: boolean,
  ) => {
    // A line created without a label is named by the server, after a task or a role the front does
    // not compose: told without a name, and sent with none — the history of the messages and the
    // subject of a refusal never name the line it was created beside (#1701).
    const unnamed = entered.label === "" && current.row !== undefined;
    const named = unnamed ? undefined : entered.label;
    const body = bodyOf(current.gesture, current.row, entered, current.after?.node_id);
    const { entry } = scope;
    const made = entered.line?.entry;
    // The last line the chain wrote is a node an answer wrote, kept as the row the grid follows.
    const line: LineChain | undefined =
      made === undefined
        ? undefined
        : {
            another,
            after: current.after,
            parent: body.parent_id,
            remember: () => {
              if (entry !== undefined) {
                rememberEntry(entry, made);
              }
            },
          };
    const write: GestureWrite<Row, NodesWritten, Written> = {
      call: () => creating(body),
      row: () => current.row,
      label: named,
      done: unnamed ? t("createdUnnamed") : t("created", { label: entered.label }),
      reached,
      rereads: "nodes",
      // The session remembers the line written, never one refused: only a line the answer holds.
      ...(line === undefined
        ? {}
        : {
            chain: (outcome: Outcome<NodesWritten>) => {
              const step = stepOf(outcome, line);
              if (step.created !== undefined) {
                line.remember();
              }
              // A node an answer wrote is the row the grid follows, found by its key alone in the
              // rows read anew.
              return {
                stays: step.stays ? step.created : undefined,
                follows: step.follows as GridNode as Row | undefined,
              };
            },
          }),
    };
    tools.send(write, current.opening);
  };
  /**
   * Write a change of the submenus on the rows it applies to, one write per row with its version,
   * each answer taking the place of the row read, and the grid read anew: told by the first of the
   * rows, and how many others. A refusal is told for the row it was made at; the rows before it
   * stay written. With `timeline`, the timeline is created first, named, and the rows are inscribed
   * to it.
   */
  const choose = (
    tools: GestureTools<Row, Written>,
    change: RowChange,
    acted: readonly Row[],
    applied: (written: RowsApplied<Row>) => void,
    timeline?: { readonly label: string; readonly opening: number },
  ) => {
    const [first, ...others] = choices === undefined ? [] : targetsOf(change, acted, choices);
    if (choices === undefined || first === undefined || tools.busy) {
      return;
    }
    let refused: Row = first;
    const label = labelOf(first);
    const wrote = (written: NodesWritten) => {
      account.reach(written.structure_lock_version);
      applied(rowsOf(written));
    };
    const write = async (made: RowChange, fresh?: Fresh): Promise<Outcome<NodesWritten>> => {
      const { outcome, at: where } = await writeChange(
        scope.structure,
        choices,
        made,
        [first, ...others],
        wrote,
        fresh,
      );
      refused = where ?? first;
      return outcome;
    };
    // The sub-project of lines is written again once the own estimate is updated, from the counter
    // of each line read again; the timelines are not (#4818): one may be created before the write,
    // and the guard withholds it instead.
    const entry: (() => Promise<Outcome<NodesWritten>>) | Entry<NodesWritten> =
      timeline === undefined && change.kind === "subproject"
        ? {
            nodes: [first, ...others].map((row) => row.node_id),
            fields: ["estimate_line.subproject_id"],
            send: (fresh) => write(change, fresh),
          }
        : async () => {
            if (timeline === undefined) {
              return write(change);
            }
            const created = await createTimeline(choices.tracking?.project ?? "", timeline.label);
            if (created.kind !== "done") {
              return created;
            }
            return write({ kind: "timeline", id: created.data.timeline_id, on: true });
          };
    // The answers were told the account one by one, as they came (`wrote`): none is reached here.
    tools.send(
      {
        call: () => guard(entry),
        row: () => refused,
        label,
        done: t(change.kind === "subproject" ? "subprojectSet" : "tracked", {
          label,
          others: others.length,
        }),
        rereads: "submenu",
      },
      timeline?.opening,
    );
  };
  return {
    target: scope.structure.structure_id,
    nodes: at.nodes,
    // The rows are the nodes of the structure, and the node the chain wrote is found among them by
    // its key.
    rowOf: (written) => written as GridNode as Row,
    look: (gesture) => ({
      name: names[gesture],
      help: helps(`${HELPS[gesture]}.help`),
      icon: ICONS[gesture],
      keys: keysOf(gesture, scope.layout),
      // A creation asks its form, a deletion may ask a confirmation; a move and a duplication,
      // which opens the preview of a paste only for a refusal, ask nothing.
      opens: !moves(gesture) && gesture !== "duplicate",
    }),
    labelOf,
    asking: naming !== undefined,
    menu: (row, acted, duplicates) => {
      const { body, submenu } = menuOn(row, gated(scope, duplicates), acted);
      const refused = refusalsOn(row, scope, acted);
      return {
        body,
        submenu: {
          label: t("taskStructure"),
          icon: <ListTree aria-hidden="true" />,
          gestures: submenu,
        },
        refused: Object.fromEntries(
          Object.entries(refused).map(([gesture, why]) => [gesture, t(why)]),
        ),
      };
    },
    // The bar keeps to one line: its main button inserts what Insert inserts — a line, in the grids
    // that lead with lines, on the row to act on —, and a first task where there is no row, which a
    // line needs; the other gestures are offered by the menu of a cell and by the keys.
    bar: (row) => barGesture(row, scope),
    key: (row, event, rows, duplicates) => {
      const gesture = gestureOfKey(row, event, scope.layout);
      if (gesture === undefined) {
        return undefined;
      }
      // A move not offered on a row — the first of its siblings asked up — is taken, and does
      // nothing: Alt, Shift and an arrow would otherwise move the active cell as the arrow alone
      // does. A gesture a milestone makes unavailable is taken likewise, as the menu shows it so.
      return gesturesOn(row, gated(scope, duplicates), rows).includes(gesture)
        ? { offered: true, gesture }
        : {
            offered: false,
            // Ctrl+D is the grid's where it duplicates, never the browser's bookmark.
            taken:
              row !== undefined &&
              (moves(gesture) ||
                gesture in refusalsOn(row, scope, rows) ||
                (gesture === "duplicate" && gated(scope, duplicates).duplicates === true)),
          };
    },
    // A dialog asks only a creation and the deletion of a summary, which carries others away: a
    // leaf is deleted at once, and a move asks nothing.
    act: (gesture, row, acted, trigger, tools) => {
      if (gesture === "duplicate") {
        // Written by the paste of the grid, which owns the plan and its preview (`useGridPaste`).
        if (tools.duplicate === undefined) {
          return undefined;
        }
        tools.duplicate(acted, trigger);
        return "sent";
      }
      if (moves(gesture)) {
        return move(tools, moveOf(gesture, acted, scope), row, acted, DONE[gesture], trigger);
      }
      if (gesture === "delete" && row !== undefined && row.task?.is_summary !== true) {
        remove(tools, row, undefined, trigger);
        return "sent";
      }
      return { dialog: undefined };
    },
    drag: {
      accepts: (rows, target, place) => dropOf(rows, target, place, scope) !== undefined,
      drop: (rows, target, place, cell, tools) => {
        move(tools, dropOf(rows, target, place, scope), undefined, rows, "dropped", cell);
      },
    },
    lead: (refusal) => {
      if (refusal.row === undefined) {
        // A creation beside no row is always named (`create`): the `?? ""` only satisfies the type.
        return t("refusedCreating", { label: refusal.subject ?? "" });
      }
      // A line created without a label has no subject: the row is only the place the line was
      // asked at, told by its number and never by its label, which is not the line's (#1701).
      return refusal.subject === undefined
        ? t("refusedAtRow", { number: refusal.row.row_number })
        : t("refusedAt", { number: refusal.row.row_number, label: labelOf(refusal.row) });
    },
    follow: (refusal) => startedRefusal(refusal, scope.structure, t("toRemaining")),
    stale: readsStale,
    toldAbove: toldByScreen,
    more: (row, { cell, took, rows, applied, separated }, tools) =>
      row === undefined || choices === undefined ? null : (
        <ChoiceMenuItems
          choices={choices}
          row={row}
          busy={tools.busy}
          separated={separated}
          change={(change) => {
            choose(tools, change, rows, applied);
          }}
          create={() => {
            took();
            setNaming({ rows, applied, trigger: cell, opening: tools.opening() });
          }}
        />
      ),
    around: (tools) =>
      naming === undefined ? null : (
        <Dialog
          key={naming.opening}
          open
          onOpenChange={(next) => {
            if (!next && !tools.writing) {
              setNaming(undefined);
            }
          }}
        >
          <DialogContent
            aria-busy={tools.writing}
            onCloseAutoFocus={(event) => {
              event.preventDefault();
              refocus(naming.trigger);
            }}
          >
            <TimelineForm
              pending={tools.writing}
              onCreate={(label) => {
                choose(tools, { kind: "timeline", id: "", on: true }, naming.rows, naming.applied, {
                  label,
                  opening: naming.opening,
                });
              }}
              onCancel={() => {
                setNaming(undefined);
              }}
            />
          </DialogContent>
        </Dialog>
      ),
    dismiss: () => {
      setNaming(undefined);
    },
    // A task typed in the empty row at the end of the planning (US-4450): created with no dialog,
    // after the last row shown — as « Insert below » makes it —, counted with the other writes and
    // waiting for them as a creation by Insert does; its refusal names the task tried.
    ...(scope.typed === true && scope.tasks
      ? {
          typed: (
            label: string,
            shown: readonly Row[],
            tools: GestureTools<Row, Written>,
            cell: HTMLElement | undefined,
          ) => {
            const body = typedBodyOf(shown, label);
            tools.send(
              {
                call: () => creating(body),
                row: () => undefined,
                label,
                done: t("created", { label }),
                reached,
                rereads: "nodes",
              },
              undefined,
              cell,
            );
          },
        }
      : {}),
    dialog: (opened, tools) => (
      <GestureDialog
        gesture={opened.gesture}
        row={opened.row}
        trigger={opened.trigger}
        chained={opened.after?.node_id}
        scope={scope}
        title={names[opened.gesture]}
        under={
          opened.row === undefined || opened.gesture === "delete"
            ? undefined
            : t("onRow", { number: opened.row.row_number, label: labelOf(opened.row) })
        }
        writing={tools.writing}
        onCreate={(entered, another) => {
          create(tools, opened, entered, another);
        }}
        onDelete={() => {
          if (opened.row !== undefined) {
            remove(tools, opened.row, opened.opening, opened.trigger);
          }
        }}
        onClose={tools.close}
      />
    ),
  };
}

/**
 * The gestures of structure a grid gives its rows, as the structure it reads lists its commands:
 * none for a grid that offers none. `written` reads an answer as the grid reads its rows: a move
 * answered shows its nodes at their new versions before the reading anew (US-3910). `account` keeps
 * the writes of the structure
 * (`useStructureVersion`): it is told the version each write answered, which it brings back in
 * `scope.version` for the next move, and counts the writes under way — the gestures', and those of
 * the grid itself, a cell entered or a block pasted (`RowCommands.writing`) —, the gestures waiting
 * for all of them (#1224). `choices` gives the menu of the cells the submenus of the timelines of a
 * task and of the sub-project of a line (US-0480): the same writes, the same reading anew, the same
 * refusals told at the row. `nodes` reads the nodes of the grid alone (`useGridReading`): what a
 * creation, a move and a deletion are followed by where the grid gives it, the submenus reading the
 * page whole all the same — a timeline created is one the page lists.
 */
export function useStructureGestures<Row extends GridNode>(
  scope: StructureGestures | undefined,
  account: StructureAccount,
  written: (written: NodesWritten) => RowsApplied<Row>,
  choices?: RowChoices<Row>,
  nodes?: NodesReading,
): RowCommands<Row> | undefined {
  const t = useTranslations("grid.structure");
  const helps = useTranslations("commands");
  // The own estimate of a risk in arrears is updated before a gesture writes (US-3140).
  const guard = useEntryGuard();
  const [naming, setNaming] = useState<Naming<Row>>();
  const adapter =
    scope === undefined
      ? undefined
      : nodesAdapter({
          scope,
          account,
          written,
          choices,
          t,
          helps,
          naming,
          setNaming,
          guard,
          nodes,
        });
  return useGestureEngine(adapter, account);
}
