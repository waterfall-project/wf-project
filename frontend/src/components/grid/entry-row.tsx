// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The empty row at the end of the grid of the planning (US-4450, #4328): the labels of a suite of
 * tasks are typed there one under the other, as in MS Project, with no gesture of insertion and no
 * dialog for each. The grid places it under its last row (`DenseGrid.entry`), which its screen
 * gives where the structure offers the creation of a task, the reading whole and compared to
 * nothing (`planning-grid.tsx`).
 *
 * Only its label is entered — the editor of a cell (`CellEditor`), Enter, F2, a character typed or
 * a double click opening it —; its other cells are empty, take no entry, and the Gantt draws
 * nothing there. A label validated is created by the engine of the gestures, with no dialog
 * (`RowEntry.create`): the next sibling of the last row shown, under the same parent — a leaf,
 * automatic, of one day, without predecessor, as by Insert —, counted with the other writes of the
 * structure and waiting for them (#1224): a label validated while one is under way, or while the
 * grid is read anew, takes its turn among the gestures asked (`gesture-queue.tsx`, US-5740), shown
 * in the cell, and leaves once those before it are done, after the row the reading brought. The
 * grid is read anew, and the active cell stays on the empty row, now under the task created
 * (`useCursor`), so that the next label is typed at once. Escape abandons the entry, and a label
 * left blank creates nothing. A creation refused is told above the grid by the alert of the
 * gestures, which names the task tried and describes the label of the empty row, marked; the label
 * is kept in the row, entered again from it — Escape on that entry leaves it kept, a label left
 * blank drops it —, and the labels typed after it wait until it is, the row counting them, the
 * other gestures going on.
 *
 * The row is named, reached by the arrows under the last row (`useGridKeyboard`), and holds no row
 * number: it is out of the rows the grid counts (`aria-rowcount`) and of its totals, out of the
 * menu of the cells, of the selection, of the copy and of the drag. A block pasted on it is pasted
 * in inserting under the last row shown (`useGridPaste`); in a grid with no task, which has no node
 * to paste under, nothing opens, and the row says it waits for a first task.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { useTranslations } from "next-intl";
import {
  type ClipboardEvent,
  type FocusEvent,
  type KeyboardEvent,
  type RefObject,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { pressesKey } from "@/components/commands/shortcuts";
import { TableBody, TableCell, TableRow } from "@/components/ui/table";
import { cn } from "@/components/ui/utils";

import { BODY_ROW, invalidRing, ROW_HOVER } from "./cell-attributes";
import { CellEditor, type EntryMove } from "./cell-editor";
import { type EntryKind, type GridColumn, type GridConfig, labelColumn } from "./columns";
import type { GestureQueue } from "./gesture-queue";
import { type CellPosition, positionOf, samePosition, triesEntry } from "./grid-keyboard";
import type { GridTable } from "./grid-table";
import { type Pinning, pinningOf } from "./pinning";
import { ROW_SHADE } from "./row-selection";

/**
 * The creation of what is typed in the empty row, as the engine of the gestures gives it
 * (`useGestureEngine`): the task created after the rows shown, the queue its labels wait in, and
 * the refusal of the last one typed, while it is told.
 */
export interface RowEntry<Row> {
  /** What the row creates in, as the gestures name it: what a label typed belongs to. */
  readonly target: string;
  /** Create a task of this label beside the rows shown: whether it was created. */
  readonly create: (
    label: string,
    shown: readonly Row[],
    cell: HTMLElement | undefined,
  ) => Promise<boolean>;
  /** The queue of the gestures of the grid, where each label typed takes its turn (US-5740). */
  readonly queue: GestureQueue;
  /** The identifier of the sentence that tells the refusal of the last task typed, while told. */
  readonly refused: string | undefined;
}

/** What the empty row takes of the keyboard of the grid: its keys, and how a cell is focused. */
export interface EntryKeys {
  readonly body: {
    readonly onKeyDown: (event: KeyboardEvent<HTMLElement>) => void;
    readonly onFocus: (event: FocusEvent<HTMLElement>) => void;
  };
  readonly focusAt: (at: CellPosition) => void;
}

/** What the empty row is given by the grid. */
export interface EntryRowProps<Row extends RowData, Sort extends string, Totals> {
  readonly entry: RowEntry<Row>;
  readonly table: GridTable<Row>;
  readonly config: GridConfig<Row, Sort, Totals>;
  /** The rows shown, as the folds and the writes left them: the task follows the last. */
  readonly rows: readonly Row[];
  /** The active cell of the grid. */
  readonly active: CellPosition;
  readonly keys: EntryKeys;
  /** The header of a column as the grid displays it: the name of the field of the label. */
  readonly heading: (column: GridColumn<Row, Sort, Totals>) => string;
}

/** The entry open in the label of the row: the text it starts from, the character typed. */
interface Opened {
  readonly text: string;
  readonly typed: string | undefined;
}

/** The kind of the label typed: that of the column of the label, a text otherwise. */
function labelKind<Row, Sort extends string, Totals>(
  column: GridColumn<Row, Sort, Totals>,
): EntryKind {
  return column.entry?.kind ?? { type: "text", maxLength: undefined };
}

/**
 * What a key opens the entry with: no character for Enter or F2, which open it on the label kept;
 * the character typed; nothing yet for a dead key, which the entry composes with the next key.
 */
function typedBy(key: string): string | undefined {
  if (pressesKey("enterCell", key)) {
    return undefined;
  }
  return /^.$/u.test(key) ? key : "";
}

/** The style of a cell of the empty row, pinned or not, entered or not, marked or not. */
function cellClasses(pinning: string, entered: boolean, refused: string | undefined): string {
  return cn(
    "overflow-hidden text-ellipsis outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
    pinning,
    ROW_HOVER,
    entered ? "py-0" : null,
    invalidRing(refused),
  );
}

/**
 * Render the empty row at the end of a grid whose screen gives it the creation of a typed row;
 * nothing for another.
 */
export function EntryRow<Row extends RowData, Sort extends string, Totals>({
  entry,
  ...props
}: Omit<EntryRowProps<Row, Sort, Totals>, "entry"> & {
  readonly entry: RowEntry<Row> | undefined;
}) {
  // What is typed belongs to the structure it was typed for: another structure starts afresh.
  return entry === undefined ? null : <TypedRow key={entry.target} entry={entry} {...props} />;
}

/** What the label of the empty row shows and says. */
interface LabelState {
  readonly opened: Opened | undefined;
  /** The label refused, kept in the row. */
  readonly kept: string | undefined;
  /** The first label waiting its creation. */
  readonly waiting: string | undefined;
  /** How many labels wait behind the label refused, which they wait to be entered again. */
  readonly behind: number;
  /** The identifier of the sentence of the refusal of the label kept, while it is told. */
  readonly refused: string | undefined;
  /** Whether the row says a paste waits for a first task, and the identifier of what says it. */
  readonly waits: boolean;
  readonly told: string;
}

/**
 * What the status of the label says besides a paste waiting for a first task: how many labels wait
 * behind the label refused, kept in the row (#6117); and what describes the cell: the refusal, and
 * the status when it says something.
 */
function describing(state: LabelState): { counting: boolean; describedBy: string | undefined } {
  const counting = state.kept !== undefined && state.behind > 0 && state.opened === undefined;
  const ids = [state.refused, state.waits || counting ? state.told : undefined];
  const described = ids.filter((id) => id !== undefined).join(" ");
  return { counting, describedBy: described === "" ? undefined : described };
}

/**
 * The cell of the label of the empty row: its entry while open, the label kept or waiting
 * otherwise, and what the row says of a paste in a grid with no task.
 */
function LabelCell<Row extends RowData, Sort extends string, Totals>({
  column,
  position,
  active,
  pinning,
  state,
  queue,
  cell,
  heading,
  onOpen,
  onValidate,
  onAbandon,
}: {
  readonly column: GridColumn<Row, Sort, Totals>;
  readonly position: CellPosition;
  readonly active: boolean;
  readonly pinning: Pinning;
  readonly state: LabelState;
  readonly queue: GestureQueue;
  readonly cell: RefObject<HTMLTableCellElement | null>;
  readonly heading: (column: GridColumn<Row, Sort, Totals>) => string;
  readonly onOpen: () => void;
  readonly onValidate: (text: string, move: EntryMove) => boolean;
  readonly onAbandon: (refocus: boolean) => void;
}) {
  const t = useTranslations("grid.entryRow");
  const { opened, kept, waiting, behind, refused, waits, told } = state;
  // What the status says: that a paste waits for a first task, or how many labels wait behind the
  // label refused, kept in the row (#6117). The cell is described by it, besides the refusal.
  const { counting, describedBy } = describing(state);
  return (
    <TableCell
      ref={cell}
      data-row={position.row}
      data-column={position.column}
      tabIndex={active && opened === undefined ? 0 : -1}
      aria-busy={waiting === undefined ? undefined : true}
      aria-invalid={refused === undefined ? undefined : true}
      aria-describedby={describedBy}
      onDoubleClick={onOpen}
      style={{ left: pinning.left, right: pinning.right }}
      className={cellClasses(pinning.className, opened !== undefined, refused)}
    >
      {opened === undefined ? (
        <span className={kept === undefined ? "text-muted-foreground" : undefined}>
          {kept ?? waiting}
        </span>
      ) : (
        <CellEditor
          kind={labelKind(column)}
          label={heading(column)}
          text={opened.text}
          typed={opened.typed}
          invalid={undefined}
          queue={queue}
          onValidate={onValidate}
          onAbandon={onAbandon}
        />
      )}
      <span
        id={told}
        role="status"
        className={cn("text-muted-foreground empty:sr-only", counting ? "ml-2" : null)}
      >
        {waits ? t("firstTask") : counting ? t("behind", { count: behind }) : null}
      </span>
    </TableCell>
  );
}

/** The labels typed and not yet created, in their order, and the label refused before them. */
interface Typed {
  readonly labels: readonly string[];
  /** The label whose creation was refused, kept until it is entered again or emptied. */
  readonly kept: string | undefined;
}

const NONE_TYPED: Typed = { labels: [], kept: undefined };

/**
 * The labels typed in the empty row, each taking its turn in the queue of the gestures (US-5740):
 * at a turn, the first of them is created by `create`, as last rendered. While a label refused
 * waits to be entered again, a turn creates nothing and lets the gestures behind go on; those turns
 * are asked anew once it is.
 */
function useTyped(
  queue: GestureQueue,
  create: (label: string) => Promise<boolean>,
): Typed & { readonly type: (label: string) => void } {
  // The labels as the turns and the answers leave them at once; the state is a copy to render.
  const live = useRef(NONE_TYPED);
  const [typed, setTyped] = useState(NONE_TYPED);
  const missed = useRef(0);
  const latest = useRef(create);
  useLayoutEffect(() => {
    latest.current = create;
  });
  const change = (next: Partial<Typed>) => {
    live.current = { ...live.current, ...next };
    setTyped(live.current);
  };
  const turn = () => {
    const [next] = live.current.labels;
    if (next === undefined) {
      return;
    }
    if (live.current.kept !== undefined) {
      missed.current += 1;
      queue.wroteNothing();
      return;
    }
    void latest.current(next).then((done) => {
      change({ labels: live.current.labels.slice(1), ...(done ? {} : { kept: next }) });
    });
  };
  return {
    ...typed,
    // A label validated, blank or not: in place of the one kept, before those behind it.
    type: (label) => {
      const { labels, kept } = live.current;
      const added = label === "" ? [] : [label];
      change({
        labels: kept === undefined ? [...labels, ...added] : [...added, ...labels],
        kept: undefined,
      });
      const turns = missed.current + added.length;
      missed.current = 0;
      for (let asked = 0; asked < turns; asked += 1) {
        queue.ask(turn);
      }
    },
  };
}

/** Render the empty row at the end of a grid, and create the task typed in it. */
function TypedRow<Row extends RowData, Sort extends string, Totals>({
  entry,
  table,
  config,
  rows,
  active,
  keys,
  heading,
}: EntryRowProps<Row, Sort, Totals>) {
  const t = useTranslations("grid.entryRow");
  const index = rows.length;
  const label = labelColumn(config);
  const at = (column: string): CellPosition => ({ row: index, column });
  const [opened, setOpened] = useState<Opened>();
  // A paste in a grid with no task, which the row says it waits for a first one.
  const [waits, setWaits] = useState(false);
  const cell = useRef<HTMLTableCellElement>(null);
  const told = useId();
  // Each is created after the last row then shown.
  const { labels, kept, type } = useTyped(entry.queue, (next) =>
    entry.create(next, rows, cell.current ?? undefined),
  );
  const focusLabel = () => {
    if (label !== undefined) {
      keys.focusAt(at(label.key));
    }
  };
  const open = (typed: string | undefined) => {
    setWaits(false);
    setOpened({ text: typed ?? kept ?? "", typed });
  };
  /** Validate the label typed: a label left blank creates nothing, and drops the one kept. */
  const validate = (text: string, move: EntryMove): boolean => {
    setOpened(undefined);
    type(text.trim());
    if (move !== "none") {
      focusLabel();
    }
    return true;
  };
  const abandon = (refocus: boolean) => {
    setOpened(undefined);
    if (refocus) {
      focusLabel();
    }
  };
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const position = positionOf(event.target);
    if (position !== undefined && position.column === label?.key && triesEntry(event)) {
      const typed = typedBy(event.key);
      // A dead key's default is kept: the entry composes the character with the next key.
      if (typed !== "") {
        event.preventDefault();
      }
      open(typed);
      return;
    }
    setWaits(false);
    keys.body.onKeyDown(event);
  };
  // A grid with no task has no node to paste under: nothing opens, and the row says why.
  const onPaste = (event: ClipboardEvent<HTMLElement>) => {
    if (index === 0 && positionOf(event.target) !== undefined) {
      event.preventDefault();
      setWaits(true);
    }
  };
  const state: LabelState = {
    opened,
    kept,
    waiting: kept === undefined ? labels[0] : undefined,
    behind: kept === undefined ? 0 : labels.length,
    refused: kept === undefined ? undefined : entry.refused,
    waits,
    told,
  };
  const activeRow = active.row === index;
  return (
    <TableBody onKeyDown={onKeyDown} onFocus={keys.body.onFocus} onPaste={onPaste}>
      <TableRow
        aria-label={t("name")}
        data-active-row={activeRow ? "true" : undefined}
        className={cn(BODY_ROW, "h-7", activeRow ? ROW_SHADE : null)}
      >
        {table.getVisibleLeafColumns().map((column) => {
          const position = at(column.id);
          const pinning = pinningOf(table, column.id, "z-10");
          const labelled = column.id === label?.key ? label : undefined;
          return labelled !== undefined ? (
            <LabelCell
              key={column.id}
              column={labelled}
              position={position}
              active={samePosition(active, position)}
              pinning={pinning}
              state={state}
              queue={entry.queue}
              cell={cell}
              heading={heading}
              onOpen={() => {
                open(undefined);
              }}
              onValidate={validate}
              onAbandon={abandon}
            />
          ) : (
            <TableCell
              key={column.id}
              data-row={position.row}
              data-column={position.column}
              tabIndex={samePosition(active, position) ? 0 : -1}
              aria-readonly
              style={{ left: pinning.left, right: pinning.right }}
              className={cellClasses(pinning.className, false, undefined)}
            />
          );
        })}
      </TableRow>
    </TableBody>
  );
}
