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
 * which grid offers them is the command of the structure it reads, never a phase the front deduces
 * — the screen hands the gestures what the structure lists available (`tasks`, `lines`).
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
 * created from the bar, with no row, names the task tried. What was done is said in a status of its
 * own (`useSaid`). A write under way — a gesture's, a cell entered, a block pasted (#1224) —, and the
 * reading anew that follows a gesture, hold the commands, inactive and saying so, and accept no drop:
 * the next move starts from the neighbours that reading shows, never from those before it with a
 * version already moved on. An answer closes only the dialog it was sent from (défaut n° 24), and
 * belongs to the structure it was written in (défaut n° 1): its version, the row it moved and the
 * reading anew are that structure's, and nothing is read anew, nor a row followed, once the grid
 * shows another. The row a
 * move was asked from — the first of the rows dropped — is told the grid
 * (`moved`), whose active cell follows it through the reading; the grid says it is busy as long as
 * the gestures wait (`busy`).
 */
"use client";

import {
  ArrowDown,
  ArrowUp,
  CornerDownRight,
  ListIndentDecrease,
  ListIndentIncrease,
  ListPlus,
  Plus,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  type MouseEvent,
  type ReactNode,
  useEffect,
  useId,
  useRef,
  useState,
  useTransition,
} from "react";

import { createNode, deleteNode, moveNodes } from "@/api/actions/nodes";
import { createTimeline } from "@/api/actions/projects";
import type { Outcome } from "@/api/problem";
import { type CommandHelp, CommandTooltip } from "@/components/commands/command-tooltip";
import { MenuCommand } from "@/components/commands/menu-command";
import { useHeldCommand } from "@/components/commands/held";
import { UNAVAILABLE } from "@/components/commands/offer";
import {
  OutcomeNotice,
  refusalDescription,
  useReadAnew,
} from "@/components/commands/outcome-notice";
import { taskRemainingHref } from "@/components/remaining/address";
import { type Said, useSaid } from "@/components/notices/said";
import { Button } from "@/components/ui/button";
import { ContextMenuItem } from "@/components/ui/context-menu";
import { Dialog, DialogContent } from "@/components/ui/dialog";

import type { GridNode, NodesWritten } from "./nodes";
import { byField } from "./cell-writes";
import type { RowChange, RowChoices, RowsApplied } from "./row-choices";
import { ChoiceMenuItems, targetsOf, TimelineForm, writeChange } from "./choice-menu";
import type { DropPlace } from "./row-selection";
import { CreateForm, DeleteConfirmation, LineForm } from "./structure-dialogs";
import {
  bodyOf,
  dropOf,
  type Entered,
  GESTURE_KEYS,
  type Gesture,
  gestureOfKey,
  gesturesOn,
  labelOf,
  type MilestoneRefusal,
  moveOf,
  type Moving,
  moves,
  refusalsOn,
  shownOn,
  type StructureGestures,
  topsOf,
} from "./structure-rules";
import type { StructureAccount } from "./structure-version";
import type { RowCommands, RowMoved } from "./undo-commands";

/** The icon of each gesture. */
const ICONS: Readonly<Record<Gesture, ReactNode>> = {
  first: <Plus aria-hidden="true" />,
  below: <Plus aria-hidden="true" />,
  child: <CornerDownRight aria-hidden="true" />,
  line: <ListPlus aria-hidden="true" />,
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
  indent: "indent",
  outdent: "outdent",
  up: "up",
  down: "down",
  delete: "delete",
};

/** What a move says it did, by the gesture that asked it — or rows dropped. */
const DONE = { indent: "indented", outdent: "outdented", up: "up", down: "down" } as const;
type Done = (typeof DONE)[Moving] | "dropped";

/** The cell a tree grid keeps active, the one stop of its tabulation. */
const ACTIVE_CELL = '[role="treegrid"] [tabindex="0"]';

/** A gesture open in a dialog: which, on what row, what opened it, and the how-many-th opening. */
interface Opened<Row extends GridNode> {
  readonly gesture: Gesture;
  readonly row: Row | undefined;
  readonly trigger: HTMLElement | undefined;
  readonly opening: number;
  /**
   * The last line « Insérer, puis une autre » created from this dialog: the next goes after it, and
   * the focus goes to it when the dialog closes.
   */
  readonly after?: NodesWritten["nodes"][number];
}

/** The timeline being named, and the rows it is inscribed to once it exists. */
interface Naming<Row extends GridNode> {
  readonly rows: readonly Row[];
  readonly applied: (written: RowsApplied<Row>) => void;
  readonly trigger: HTMLElement | undefined;
  readonly opening: number;
}

/** What the last write answered, for the structure it was written in. */
interface Told<Row extends GridNode> {
  readonly structure: string;
  readonly refusal: Refusal<Row>;
}

/** The row the last move was asked from, the how-many-th, for the structure it was written in. */
interface Moved<Row extends GridNode> {
  readonly structure: string;
  readonly row: Row;
  readonly count: number;
}

/**
 * The row the grid's active cell follows through the reading anew: the one the last move was asked
 * from, if it was asked in the structure shown; whether that reading is over.
 */
function followed<Row extends GridNode>(
  moved: Moved<Row> | undefined,
  structure: string,
  reading: boolean,
): RowMoved<Row> | undefined {
  return moved?.structure === structure
    ? { row: moved.row, count: moved.count, settled: !reading }
    : undefined;
}

/**
 * A write refused: the outcome, the row it was asked from — none for the first task of a grid with
 * no row —, and the node it was about, by its label.
 */
interface Refusal<Row extends GridNode> {
  readonly outcome: Outcome<unknown>;
  readonly row: Row | undefined;
  /** The name of what was written; none for a line created without one, the server naming it. */
  readonly subject: string | undefined;
}

/** Give the focus back to what opened a dialog, or to the active cell of the grid. */
function refocus(trigger: HTMLElement | undefined): void {
  const target = trigger?.isConnected === true ? trigger : document.querySelector(ACTIVE_CELL);
  if (target instanceof HTMLElement) {
    target.focus();
  }
}

/** Whether a key was pressed in a field being entered, whose keys are its own. */
function entering(target: EventTarget): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
  );
}

/** Whether a dialog stays open after a line it sent: « Insérer, puis une autre », answered. */
function keepsOpen(line: { readonly another: boolean } | undefined, created: unknown): boolean {
  return line?.another === true && created !== undefined;
}

/** The node an answer to a creation wrote, if it did: the first of the nodes written. */
function lineWritten(outcome: Outcome<NodesWritten>): NodesWritten["nodes"][number] | undefined {
  return outcome.kind === "done" ? outcome.data.nodes[0] : undefined;
}

/** The dialog a gesture opens: the confirmation of a deletion, or the form of a creation. */
function GestureDialog<Row extends GridNode>({
  opened,
  scope,
  title,
  under,
  writing,
  onCreate,
  onDelete,
  onClose,
}: {
  readonly opened: Opened<Row>;
  readonly scope: StructureGestures;
  readonly title: string;
  readonly under: string | undefined;
  readonly writing: boolean;
  readonly onCreate: (entered: Entered, another: boolean) => void;
  readonly onDelete: () => void;
  readonly onClose: () => void;
}) {
  const { gesture, row, trigger } = opened;
  return (
    <Dialog
      open
      onOpenChange={(next) => {
        if (!next) {
          onClose();
        }
      }}
    >
      <DialogContent
        aria-busy={writing}
        onOpenAutoFocus={(event) => {
          // The search of a line takes the focus, ahead of the first button the dialog would reach.
          const search =
            gesture === "line" && event.target instanceof HTMLElement
              ? event.target.querySelector<HTMLElement>('input[role="combobox"]')
              : null;
          if (search !== null) {
            event.preventDefault();
            search.focus();
          }
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          refocus(trigger);
        }}
      >
        {gesture === "delete" ? (
          <DeleteConfirmation
            label={row === undefined ? "" : labelOf(row)}
            pending={writing}
            onConfirm={onDelete}
            onCancel={onClose}
          />
        ) : gesture === "line" && scope.entry !== undefined ? (
          <LineForm
            title={title}
            under={under}
            row={row}
            entry={scope.entry}
            employed={scope.employed}
            pending={writing}
            onCreate={onCreate}
            onCancel={onClose}
          />
        ) : (
          <CreateForm
            title={title}
            under={under}
            pending={writing}
            onCreate={(entered) => {
              onCreate(entered, false);
            }}
            onCancel={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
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
 * commit, where its remaining is brought to zero (`task_not_started`, WF-PLA-0070); none for another
 * refusal, nor for a task completed, which the grid of the started tasks does not show and which is
 * not re-estimated. For a summary task, whose refusal does not name the subordinate, the grid shows
 * the tasks started and completed, none searched (#2819). The grids of the planning, of the
 * estimate and of the remaining to commit all tell it.
 */
function startedRefusal<Row extends GridNode>(
  refusal: Refusal<Row> | undefined,
  structure: { readonly project_id: string; readonly revision_id: string },
  label: string,
): ReactNode {
  const subject = refusal?.subject;
  if (subject === undefined || !refusesStarted(refusal?.outcome)) {
    return undefined;
  }
  const task = refusal?.row?.task;
  const summary = task?.is_summary === true;
  if (!summary && task != null && "progress" in task && task.progress === "completed") {
    return undefined;
  }
  return (
    <Link
      href={taskRemainingHref(
        structure.project_id,
        structure.revision_id,
        summary ? undefined : subject,
      )}
      className="inline-flex items-center gap-1.5 font-medium underline"
    >
      {label}
    </Link>
  );
}

/**
 * What the gestures put around the grid: the refusal as any outcome says it, in an alert that names
 * the row it was asked from — or the task tried, for a first task —; what the last write did, said
 * in a status.
 */
function GestureNotice<Row extends GridNode>({
  told,
  said,
  id,
  structure,
  reading,
  onClear,
}: {
  readonly told: Told<Row> | undefined;
  /** Whether the grid is read anew after a gesture lost once sent (US-2240). */
  readonly reading: boolean;
  readonly structure: { readonly project_id: string; readonly revision_id: string };
  readonly said: Said | undefined;
  readonly id: string;
  readonly onClear: () => void;
}) {
  const t = useTranslations("grid.structure");
  const refusal = told?.refusal;
  const lead = (): string | undefined => {
    if (refusal === undefined) {
      return undefined;
    }
    if (refusal.row === undefined) {
      // A creation beside no row is always named (`create`): the `?? ""` only satisfies the type.
      return t("refusedCreating", { label: refusal.subject ?? "" });
    }
    // A line created without a label has no subject: the row is only the place the line was asked
    // at, told by its number and never by its label, which is not the line's (#1701).
    return refusal.subject === undefined
      ? t("refusedAtRow", { number: refusal.row.row_number })
      : t("refusedAt", { number: refusal.row.row_number, label: labelOf(refusal.row) });
  };
  return (
    <>
      <OutcomeNotice
        id={id}
        follow={startedRefusal(refusal, structure, t("toRemaining"))}
        outcome={refusal?.outcome}
        subject={refusal?.subject}
        reading={reading}
        lead={lead()}
        onClear={onClear}
        onDismissed={() => {
          refocus(undefined);
        }}
        dismissible
      />
      <p role="status" aria-live="polite" className="text-sm empty:sr-only">
        {said === undefined ? null : <span key={said.count}>{said.text}</span>}
      </p>
    </>
  );
}

/**
 * The gestures of structure a grid gives its rows, as the structure it reads lists its commands:
 * none for a grid that offers none. `account` keeps the writes of the structure
 * (`useStructureVersion`): it is told the version each write answered, which it brings back in
 * `scope.version` for the next move, and counts the writes under way — the gestures', and those of
 * the grid itself, a cell entered or a block pasted (`RowCommands.writing`) —, the gestures waiting
 * for all of them (#1224). What an answer does — the version told, the row followed, the reading
 * anew — is done for the structure it was sent in, the reading only while the grid still shows it.
 * `choices` gives the menu of the cells the submenus of the timelines of a task and of the sub-project
 * of a line (US-0480): the same writes, the same reading anew, the same refusals told at the row.
 */
export function useStructureGestures<Row extends GridNode>(
  scope: StructureGestures | undefined,
  account: StructureAccount,
  choices?: RowChoices<Row>,
): RowCommands<Row> | undefined {
  const t = useTranslations("grid.structure");
  const helps = useTranslations("commands");
  const router = useRouter();
  const held = useHeldCommand();
  const [reading, refresh] = useTransition();
  const [said, say] = useSaid();
  const noticeId = useId();
  const [opened, setOpened] = useState<Opened<Row>>();
  const [writing, setWriting] = useState(false);
  const [told, setTold] = useState<Told<Row>>();
  // A gesture lost once sent: the gestures wait until the screen has been read anew (US-2240).
  const lostReading = useReadAnew(told?.refusal.outcome);
  const [moved, setMoved] = useState<Moved<Row>>();
  const [naming, setNaming] = useState<Naming<Row>>();
  const openings = useRef(0);
  // The cell that had the focus when a row was deleted with no dialog: once the grid is read anew
  // without it, the focus goes back to the active cell, not to the page. It is forgotten as soon as
  // that reading is over, whether the cell was removed or not, and the focus is only given back
  // when it is on the page, never taken from a field the user went to.
  const lost = useRef<HTMLElement>(undefined);
  useEffect(() => {
    const cell = lost.current;
    if (cell === undefined) {
      return;
    }
    if (!cell.isConnected) {
      lost.current = undefined;
      if (document.activeElement === null || document.activeElement === document.body) {
        refocus(undefined);
      }
    } else if (!reading) {
      // The reading that follows a write shows as pending from the first render after it: a render
      // that finds it not pending is one the transition was not seen in, and the cell is
      // forgotten, not kept for a removal that has nothing to do with the write.
      lost.current = undefined;
    }
  });
  if (scope === undefined) {
    return undefined;
  }
  const structure = scope.structure.structure_id;
  // A gesture waits for any write of the structure shown — its own counted with the others' —, and
  // for the reading anew that follows a gesture's.
  const busy = account.busy || reading || lostReading;
  const shown = told?.structure === structure ? told : undefined;
  const names: Readonly<Record<Gesture, string>> = {
    first: t("insertFirst"),
    below: t("insertBelow"),
    child: t("insertChild"),
    line: t("insertLine"),
    indent: t("indent"),
    outdent: t("outdent"),
    up: t("up"),
    down: t("down"),
    delete: t("delete"),
  };
  /** The condition a gesture lacks, said where it is shown unavailable. */
  const refusal = (why: MilestoneRefusal | undefined) => (why === undefined ? undefined : t(why));
  /** Send a write, and take its answer: the grid read anew when done, the refusal told otherwise. */
  const send = (
    call: () => Promise<Outcome<NodesWritten>>,
    row: () => Row | undefined,
    node: {
      /** What the write is about, by name; none for a line created without one. */
      readonly label: string | undefined;
      readonly done: string;
      readonly moves?: Row;
      /** The answers were told to `onWritten` one by one, as they came. */
      readonly reported?: true;
      /** A line created from a dialog: it stays open for the next, or closes a chain. */
      readonly line?: { readonly another: boolean; readonly chained: boolean };
    },
    opening: number | undefined,
    cell?: HTMLElement,
  ) => {
    setWriting(true);
    // A refusal by field is told by the reason of its field — a node to follow that is no sibling —,
    // the envelope saying only that the entry is invalid.
    const sent = call().then(byField);
    account.writing(sent);
    void held(sent).then((outcome) => {
      setWriting(false);
      // « Insérer, puis une autre » answered keeps its dialog open, the line it made the one the
      // next follows; any refusal closes it, told above the grid.
      const created = lineWritten(outcome);
      const stays = keepsOpen(node.line, created);
      // A dialog is closed by the answer to what it sent, never by one it did not send.
      if (!stays && (opening === undefined || opening === openings.current)) {
        setOpened(undefined);
        setNaming(undefined);
      }
      const readAnew = () => {
        readAnewFor(cell);
      };
      if (created !== undefined && node.line !== undefined) {
        lineMade(created, node.line, opening);
      }
      if (outcome.kind === "done") {
        if (node.reported !== true) {
          account.reach(outcome.data.structure_lock_version);
        }
        setTold(undefined);
        say(node.done, node.label === undefined ? undefined : { object: node.label });
        // The row followed is one of the structure shown: an answer of a structure left since would
        // keep its row, which the grid would follow anew on coming back to that structure.
        const { moves: bore } = node;
        if (bore !== undefined && account.shows(structure)) {
          setMoved((before) => ({
            structure,
            row: bore,
            count: (before?.count ?? 0) + 1,
          }));
        }
        readAnew();
      } else {
        setTold({ structure, refusal: { outcome, row: row(), subject: node.label } });
        // A node to follow that is no sibling comes from a reading gone stale: read it anew, the
        // focus given back to the grid should the reading remove the cell that had it.
        if (outcome.kind !== "unreachable" && outcome.problem.code === "NODE_NOT_SIBLING") {
          readAnew();
        }
      }
    });
  };
  /**
   * Read the grid anew, unless it shows another structure since: the reading would be that one's,
   * and the cell to give the focus back to went with the structure it was in.
   */
  const readAnewFor = (cell: HTMLElement | undefined) => {
    if (account.shows(structure)) {
      lost.current = cell;
      refresh(() => {
        router.refresh();
      });
    }
  };
  /**
   * Have the active cell follow a row the reading anew brings, as for the row of a move: a node an
   * answer wrote is found by its key alone, in the rows read.
   */
  const follow = (written: NodesWritten["nodes"][number]) => {
    if (account.shows(structure)) {
      const row = written as GridNode as Row;
      setMoved((before) => ({ structure, row, count: (before?.count ?? 0) + 1 }));
    }
  };
  /**
   * A line a dialog created: the next goes after it if the dialog stays open; closed after others,
   * the focus goes to it.
   */
  const lineMade = (
    written: NodesWritten["nodes"][number],
    line: { readonly another: boolean; readonly chained: boolean },
    opening: number | undefined,
  ) => {
    if (line.another) {
      setOpened((now) =>
        now !== undefined && now.opening === opening ? { ...now, after: written } : now,
      );
    } else if (line.chained) {
      follow(written);
    }
  };
  const remove = (row: Row, opening: number | undefined, cell?: HTMLElement) => {
    const label = labelOf(row);
    send(
      () => deleteNode(scope.structure, row.node_id, row.lock_version),
      () => row,
      { label, done: t("deleted", { label }) },
      opening,
      cell,
    );
  };
  /**
   * Move the rows acted on — the selection, or the row alone —, the subordinates they bear with
   * them, and read the grid anew: told by the first of the nodes that bear them, and how many others.
   */
  const move = (
    body: ReturnType<typeof moveOf>,
    from: Row | undefined,
    acted: readonly Row[],
    done: Done,
    cell: HTMLElement | undefined,
  ) => {
    const tops = topsOf(acted, scope.rows);
    const [first] = tops;
    if (body === undefined || first === undefined) {
      return;
    }
    const label = labelOf(first);
    send(
      () => moveNodes(scope.structure, body),
      () => first,
      { label, done: t(`moved.${done}`, { label, others: tops.length - 1 }), moves: from ?? first },
      undefined,
      cell,
    );
  };
  const open = (
    gesture: Gesture,
    row: Row | undefined,
    acted: readonly Row[],
    trigger: HTMLElement | undefined,
  ) => {
    if (busy) {
      return;
    }
    if (moves(gesture)) {
      move(moveOf(gesture, acted, scope), row, acted, DONE[gesture], trigger);
      return;
    }
    if (gesture === "delete" && row !== undefined && row.task?.is_summary !== true) {
      remove(row, undefined, trigger);
      return;
    }
    openings.current += 1;
    setOpened({ gesture, row, trigger, opening: openings.current });
  };
  const close = () => {
    if (writing) {
      return;
    }
    // The dialog of a chain closed: the focus goes to the last line it created, once the grid has
    // been read anew with it.
    if (opened?.after !== undefined) {
      follow(opened.after);
      readAnewFor(undefined);
    }
    setOpened(undefined);
  };
  const create = (current: Opened<Row>, entered: Entered, another: boolean) => {
    // A line created without a label is named by the server, after a task or a role the front does
    // not compose: told without a name, and sent with none — the history of the messages and the
    // subject of a refusal never name the line it was created beside (#1701).
    const unnamed = entered.label === "" && current.row !== undefined;
    const named = unnamed ? undefined : entered.label;
    send(
      () =>
        createNode(
          scope.structure,
          bodyOf(current.gesture, current.row, entered, current.after?.node_id),
        ),
      () => current.row,
      {
        label: named,
        done: unnamed ? t("createdUnnamed") : t("created", { label: entered.label }),
        ...(entered.line === undefined
          ? {}
          : { line: { another, chained: current.after !== undefined } }),
      },
      current.opening,
    );
  };
  /**
   * Write a change of the submenus on the rows it applies to, one write per row with its version,
   * each answer taking the place of the row read, and the grid read anew: told by the first of the
   * rows, and how many others. A refusal is told for the row it was made at; the rows before it stay
   * written. With `timeline`, the timeline is created first, named, and the rows are inscribed to it.
   */
  const choose = (
    change: RowChange,
    acted: readonly Row[],
    applied: (written: RowsApplied<Row>) => void,
    timeline?: { readonly label: string; readonly opening: number },
  ) => {
    const [first, ...others] = choices === undefined ? [] : targetsOf(change, acted, choices);
    if (choices === undefined || first === undefined || busy) {
      return;
    }
    let refused: Row = first;
    const label = labelOf(first);
    const wrote = (written: NodesWritten) => {
      account.reach(written.structure_lock_version);
      applied(choices.written(written));
    };
    const call = async (): Promise<Outcome<NodesWritten>> => {
      let made = change;
      if (timeline !== undefined) {
        const created = await createTimeline(choices.tracking?.project ?? "", timeline.label);
        if (created.kind !== "done") {
          return created;
        }
        made = { kind: "timeline", id: created.data.timeline_id, on: true };
      }
      const { outcome, at } = await writeChange(
        scope.structure,
        choices,
        made,
        [first, ...others],
        wrote,
      );
      refused = at ?? first;
      return outcome;
    };
    send(
      call,
      () => refused,
      {
        label,
        done: t(change.kind === "subproject" ? "subprojectSet" : "tracked", {
          label,
          others: others.length,
        }),
        reported: true,
      },
      timeline?.opening,
    );
  };
  // A dialog asks only a creation and the deletion of a summary, which carries others away: a leaf
  // is deleted at once, and a move asks nothing.
  const confirms = (gesture: Gesture, row: Row | undefined) =>
    gesture === "delete" ? row?.task?.is_summary === true : !moves(gesture);
  return {
    // The bar offers the first task of a grid with no row to act on — empty, or on its header —;
    // the others are offered by the menu of a cell and by the keys, which keep the bar to one line.
    bar: (row) =>
      row !== undefined || !gesturesOn(undefined, scope).includes("first") ? null : (
        <CommandTooltip
          label={names.first}
          help={helps(`${HELPS.first}.help`)}
          keys={GESTURE_KEYS.first}
          unavailable={busy ? t("busy") : undefined}
        >
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label={names.first}
            aria-busy={busy}
            className={`size-7 shrink-0 ${UNAVAILABLE}`}
            onClick={(event: MouseEvent<HTMLElement>) => {
              open("first", undefined, [], event.currentTarget);
            }}
          >
            {ICONS.first}
          </Button>
        </CommandTooltip>
      ),
    menu: (row, { cell, took, rows, applied }) => {
      const gestures = shownOn(row, scope, rows);
      const refused = refusalsOn(row, scope, rows);
      return (
        <>
          {gestures.map((gesture) => (
            <MenuCommand
              key={gesture}
              item={ContextMenuItem}
              label={names[gesture]}
              help={helps(`${HELPS[gesture]}.help`)}
              keys={GESTURE_KEYS[gesture]}
              unavailable={refusal(refused[gesture]) ?? (busy ? t("busy") : undefined)}
              icon={ICONS[gesture]}
              className={UNAVAILABLE}
              onSelect={(event) => {
                // Pressed while a write or its reading is under way, or unavailable by its
                // condition, it does nothing, and the menu stays open.
                if (busy || refused[gesture] !== undefined) {
                  event.preventDefault();
                  return;
                }
                // A dialog takes the focus; a deletion with nothing to confirm leaves it to the
                // cell.
                if (confirms(gesture, row)) {
                  took();
                }
                open(gesture, row, rows, cell);
              }}
            />
          ))}
          {row === undefined || choices === undefined ? null : (
            <ChoiceMenuItems
              choices={choices}
              row={row}
              busy={busy}
              separated={gestures.length > 0}
              change={(change) => {
                choose(change, rows, applied);
              }}
              create={() => {
                took();
                openings.current += 1;
                setNaming({ rows, applied, trigger: cell, opening: openings.current });
              }}
            />
          )}
        </>
      );
    },
    keys: (row, event, rows) => {
      const gesture = gestureOfKey(row, event);
      if (gesture === undefined || opened !== undefined || entering(event.target)) {
        return false;
      }
      // A move not offered on a row — the first of its siblings asked up — is taken, and does
      // nothing: Alt, Shift and an arrow would otherwise move the active cell as the arrow alone does.
      if (!gesturesOn(row, scope, rows).includes(gesture)) {
        // A gesture a milestone makes unavailable is taken likewise, as the menu shows it so.
        return row !== undefined && (moves(gesture) || gesture in refusalsOn(row, scope, rows));
      }
      open(gesture, row, rows, event.target instanceof HTMLElement ? event.target : undefined);
      return true;
    },
    // The grid drops nothing while the gestures wait (`busy`). The cell that has the focus — the
    // handle the drag started from — is given back its focus, should the reading anew no longer
    // show the rows dropped, under a summary folded for one.
    drag: {
      accepts: (rows, target, place: DropPlace) => dropOf(rows, target, place, scope) !== undefined,
      drop: (rows, target, place) => {
        const cell = document.activeElement?.closest("td[data-row]");
        move(
          dropOf(rows, target, place, scope),
          undefined,
          rows,
          "dropped",
          cell instanceof HTMLElement ? cell : undefined,
        );
      },
    },
    moved: followed(moved, structure, reading),
    busy,
    writing: account.writing,
    around: (
      <>
        <GestureNotice
          told={shown}
          reading={lostReading}
          said={said}
          id={noticeId}
          structure={scope.structure}
          onClear={() => {
            setTold(undefined);
          }}
        />
        {naming === undefined ? null : (
          <Dialog
            key={naming.opening}
            open
            onOpenChange={(next) => {
              if (!next && !writing) {
                setNaming(undefined);
              }
            }}
          >
            <DialogContent
              aria-busy={writing}
              onCloseAutoFocus={(event) => {
                event.preventDefault();
                refocus(naming.trigger);
              }}
            >
              <TimelineForm
                pending={writing}
                onCreate={(label) => {
                  choose({ kind: "timeline", id: "", on: true }, naming.rows, naming.applied, {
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
        )}
        {opened === undefined ? null : (
          <GestureDialog
            opened={opened}
            scope={scope}
            title={names[opened.gesture]}
            under={
              opened.row === undefined || opened.gesture === "delete"
                ? undefined
                : t("onRow", { number: opened.row.row_number, label: labelOf(opened.row) })
            }
            writing={writing}
            onCreate={(entered, another) => {
              create(opened, entered, another);
            }}
            onDelete={() => {
              if (opened.row !== undefined) {
                remove(opened.row, opened.opening, opened.trigger);
              }
            }}
            onClose={close}
          />
        )}
      </>
    ),
    refused:
      shown?.refusal.row === undefined
        ? undefined
        : {
            row: shown.refusal.row,
            described: refusalDescription(shown.refusal.outcome, noticeId),
          },
  };
}
