// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The keyboard of a dense grid (WF-IHM-0040, the `grid` pattern of ARIA): one cell of the grid is
 * in the order of tabulation, the active one, and the arrows move it — Page Up and Page Down by a
 * screenful, Home and End along the row, Ctrl with them to the first and the last row. The header
 * is a row of the grid, which the up arrow reaches from the first row, and whose buttons and
 * handles are out of the order of tabulation (WF-IHM-0100): Enter or Space on a header sorts its
 * column, Shift and the arrows widen it (`HeaderCell`). The row it lands on is brought into view,
 * clear of the header and of the totals, and the cell takes the focus once rendered: the rows are
 * virtualized, and the row of the active cell stays rendered however far the grid scrolls
 * (`kept`, `useRowWindow`), so that the focus never falls to the page. The cell focused, by the
 * keyboard or the pointer, is the active one; Space scrolls nothing. The keys that move and enter
 * are read from the register of the keys (`shortcuts.ts`, US-4340), which the panel lists.
 *
 * Enter or F2 enters a cell that takes an entry, a character typed starts its entry with it, and
 * a double click enters it. Once validated, the cursor goes on (`CellEditor`): Tab along the row,
 * Enter to the row below, at the cell the row was started from. A value validated is read
 * (`cell-values.ts`) and leaves alone, by the action of its column (`useCellWrites`); a value
 * unchanged writes nothing — unchanged from the value under way of the cell, if one is, which its
 * entry starts from and the cell shows, or from that of its row (US-3890) —, but in a cell refused:
 * typed anew as its row holds it, it writes all the same, and the queue lifts the refusal. A row
 * number the grid did not read is asked of the server before the value is validated
 * (`EntryKind.ask`, the predecessors of a task, US-0650).
 *
 * A computed cell is traversed, never entered: Enter, F2 or a character typed on it — or a click —
 * opens its refusal, which names what its value depends on (WF-IHM-0030). The grid holds it, by the
 * identity of its row: Escape closes it and gives the focus back to the cell; a click elsewhere
 * closes it only, the focus going where the click took it; a click on the cell itself closes it;
 * scrolled out of view, it closes, the focus kept on the active cell where it is.
 *
 * A cell that holds a link and takes no entry — the label of a risk, which leads to its detail —
 * follows it on Enter: the link is out of the order of tabulation, the grid being one stop. So
 * does a cell that holds a command — the reactivation of an object of the reference data, marked
 * `data-cell-command` (`CELL_COMMAND`) — press it; the button that folds a row is no such command.
 *
 * The cell entered and the refusal follow their row by its identity: a reading anew that moves it
 * takes the active cell with it, and one that no longer holds it closes them — a later reading
 * that brings the row back does not open them again by itself.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { useTranslations } from "next-intl";
import {
  type Dispatch,
  type FocusEvent,
  type KeyboardEvent,
  type MouseEvent,
  type RefObject,
  type SetStateAction,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { pressedKeys, pressesKey } from "@/components/commands/shortcuts";
import { noteMessage } from "@/components/notices/message-history";
import { useShownProjectLabel } from "@/components/shell/shown-project";
import { isPadDecimal, padDecimalPoint } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

import { type EntryMove, useProblemText } from "./cell-editor";
import {
  type EntryProblem,
  firstChoice,
  flipsBetween,
  parsedEntry,
  shownEntry,
  startingText,
  takesPadDecimal,
} from "./cell-values";
import type { CellWrites } from "./cell-writes";
import { type CellEntry, type EntryKind, type GridConfig, headingOf, labelColumn } from "./columns";
import { configColumn } from "./grid-table";

/** The row of the header, before the first row of the answer. */
export const HEADER_ROW = -1;

/**
 * A cell of the grid: its row, by its index among the rows of the answer — `HEADER_ROW` for the
 * header —, and its column.
 */
export interface CellPosition {
  readonly row: number;
  readonly column: string;
}

/**
 * A cell being entered: its row, by its identity, and its column; the text its entry starts
 * from, and why what was validated was not, if it was not.
 */
export interface CellDraft {
  readonly key: string;
  readonly column: string;
  readonly text: string;
  /** The character typed that opened the entry, if one did: a list goes on searching from it. */
  readonly typed: string | undefined;
  readonly problem: EntryProblem | undefined;
  /** Whether the entry waits for the server to name what it typed: its field is read only then. */
  readonly asking?: boolean;
}

/** The cell whose refusal shows: its row, by its identity, and its column. */
export interface RefusedCell {
  readonly key: string;
  readonly column: string;
}

/** The refusal shown, if any, and how many times one has opened: a failure is asked again. */
export interface CellRefusal {
  readonly at: RefusedCell | undefined;
  readonly opening: number;
}

/** Whether the refusal shows for the cell of a row, by its identity, in a column. */
export function refusedAt(refusal: CellRefusal, key: string, column: string): boolean {
  return refusal.at?.key === key && refusal.at.column === column;
}

/** Whether two positions are the same cell. */
export function samePosition(a: CellPosition | undefined, b: CellPosition): boolean {
  return a?.row === b.row && a.column === b.column;
}

/**
 * The position a cell of the grid carries, if the element is one — a header or a cell of the body.
 */
export function positionOf(element: EventTarget | null): CellPosition | undefined {
  if (!(element instanceof HTMLElement) || element.dataset.column === undefined) {
    return undefined;
  }
  return { row: Number(element.dataset.row), column: element.dataset.column };
}

/** The row numbers an entry names asked of the server, for an entry that asks any. */
function askedOf(kind: EntryKind, rows: readonly number[]): Promise<void> | undefined {
  return kind.type === "predecessors" ? kind.ask(rows) : undefined;
}

/** A number, within bounds. */
function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(value, high));
}

/**
 * The keys that move the cursor, as `event.key` names them, from the register: by a cell, by a
 * screenful, to the ends of the row, to the first and the last row (`shortcuts.ts`).
 */
const MOVING_KEYS: ReadonlySet<string> = new Set([
  ...pressedKeys("moveCell"),
  ...pressedKeys("movePage"),
  ...pressedKeys("moveRowEnds"),
  ...pressedKeys("moveGridEnds"),
]);

/** The keys that move the cursor by a step, and how far: rows, columns. */
function stepOf(key: string, page: number): { readonly rows: number; readonly columns: number } {
  const steps: Readonly<Record<string, { readonly rows: number; readonly columns: number }>> = {
    ArrowUp: { rows: -1, columns: 0 },
    ArrowDown: { rows: 1, columns: 0 },
    ArrowLeft: { rows: 0, columns: -1 },
    ArrowRight: { rows: 0, columns: 1 },
    PageUp: { rows: -page, columns: 0 },
    PageDown: { rows: page, columns: 0 },
  };
  return steps[key] ?? { rows: 0, columns: 0 };
}

/**
 * Where a key moves the cursor, among the header, `rows` rows and the columns shown; `undefined`
 * for a key that moves nothing. The header is reached by the up arrow from the first row, and kept
 * along by the keys that move within a row or up — Ctrl with an arrow or Page Up among them, which
 * move within the row elsewhere too (#243) —; Ctrl with Home or End, Page Down and the down arrow
 * go to the rows.
 */
export function moved(
  key: string,
  ctrl: boolean,
  at: CellPosition,
  bounds: GridBounds,
): CellPosition | undefined {
  return MOVING_KEYS.has(key) ? movedBy(key, ctrl, at, bounds) : undefined;
}

/**
 * The rows, the columns shown and the rows of a screenful of a grid the cursor moves in, and
 * whether the grid ends with its empty row, one position more under the last row (US-4450).
 */
interface GridBounds {
  readonly rows: number;
  readonly columns: readonly string[];
  readonly page: number;
  readonly entry?: boolean | undefined;
}

/**
 * The last row a key moves the cursor to: the empty row of a grid that ends with one (US-4450) by
 * the down arrow alone, and from it by the keys that move within it; Page Down and Ctrl+End stop at
 * the last row of the answer, as Page Up and Ctrl+Home at the first.
 */
function lastRow(key: string, at: CellPosition, bounds: GridBounds): number {
  const entered = bounds.entry === true && (key === "ArrowDown" || at.row >= bounds.rows);
  return entered ? bounds.rows : bounds.rows - 1;
}

/** Where a key of those that move takes the cursor (`moved`). */
function movedBy(
  key: string,
  ctrl: boolean,
  at: CellPosition,
  bounds: GridBounds,
): CellPosition | undefined {
  const last = bounds.columns.length - 1;
  // Ctrl+Home and Page Up stop at the first row, as in a spreadsheet: only the up arrow reaches the
  // header — a choice, short of the pattern of ARIA, where Ctrl+Home goes to the first cell of
  // the grid, the header's.
  const toRows = key === "PageDown" || (ctrl && (key === "Home" || key === "End"));
  const header = key === "ArrowUp" || bounds.rows === 0 || (at.row === HEADER_ROW && !toRows);
  const bottom = lastRow(key, at, bounds);
  const to = (row: number, column: number): CellPosition => ({
    row: clamp(row, header ? HEADER_ROW : 0, bottom),
    column: bounds.columns[clamp(column, 0, last)] ?? at.column,
  });
  if (key === "Home" || key === "End") {
    const end = key === "End";
    return to(ctrl ? (end ? bounds.rows : 0) : at.row, end ? last : 0);
  }
  const step = stepOf(key, bounds.page);
  return step.rows === 0 && step.columns === 0
    ? undefined
    : to(at.row + step.rows, bounds.columns.indexOf(at.column) + step.columns);
}

/** The keys that enter a cell, as `event.key` names them: Enter, F2 (`SHORTCUTS.enterCell`). */
const ENTRY_KEYS = pressedKeys("enterCell");

/** What `event.key` is for a dead key, which waits for the next key to compose a character. */
const DEAD_KEY = "Dead";

/**
 * Whether a key tries to enter a cell: Enter, F2, or a character typed — a shortcut aside.
 */
export function triesEntry(event: {
  readonly key: string;
  readonly ctrlKey: boolean;
  readonly metaKey: boolean;
  readonly altKey: boolean;
  readonly getModifierState: (key: "AltGraph") => boolean;
}): boolean {
  if (ENTRY_KEYS.includes(event.key)) {
    return true;
  }
  // The key of the panel of the shortcuts is the panel's, not a character typed: it opens the panel
  // over the cell, and no entry.
  if (
    pressesKey("shortcutsPanel", event.key) &&
    !event.ctrlKey &&
    !event.metaKey &&
    !event.altKey
  ) {
    return false;
  }
  // A dead key (« ^ », « ¨ ») types nothing yet: it opens the entry, which the character composed
  // with the next key then fills.
  if (event.key === DEAD_KEY) {
    return true;
  }
  // AltGr, which Windows reports as Ctrl and Alt together, types a character: « € », « @ ».
  const altGraph = event.getModifierState("AltGraph");
  const shortcut = event.metaKey || (!altGraph && (event.ctrlKey || event.altKey));
  // A key that types a character is named by that character, one code point.
  return /^.$/u.test(event.key) && !shortcut;
}

/** The cell at a position — a header or a cell of the body —, once rendered. */
function renderedCell(scroller: HTMLElement | null, at: CellPosition): HTMLElement | null {
  const attributes = `[data-row="${at.row.toString()}"][data-column="${at.column}"]`;
  return scroller?.querySelector<HTMLElement>(`td${attributes}, th${attributes}`) ?? null;
}

/** The body cell a click landed in, if any — never one of a popover over it. */
function clickedCell(event: MouseEvent<HTMLElement>): CellPosition | undefined {
  const { target } = event;
  return positionOf(target instanceof Element ? target.closest("td[data-column]") : null);
}

/** The active cell of a grid: as it was set, and as it stands among the rows and columns shown. */
export interface Cursor {
  readonly active: CellPosition;
  readonly set: Dispatch<SetStateAction<CellPosition>>;
}

/** Where the cursor set on the empty row is kept: past any row, which its bounds bring back. */
const ENTRY_ROW = Number.MAX_SAFE_INTEGER;

/**
 * The active cell of a grid, first on the first row, at its first column; it stays within the
 * answer — in the header when the answer has no row — and among the columns shown, whatever they
 * became.
 */
export function useCursor<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  rows: number,
  columns: readonly { readonly id: string }[],
  entry = false,
): Cursor {
  const [cursor, set] = useState<CellPosition>(() => ({
    row: 0,
    column: labelColumn(config)?.key ?? "",
  }));
  const shown = columns.some((column) => column.id === cursor.column);
  // The empty row of a grid that ends with one (US-4450) is one position more, under the last row;
  // set on it, the cursor stays on it whatever rows a reading anew adds or removes above it.
  const positions = rows + (entry ? 1 : 0);
  return {
    active: {
      row: positions === 0 ? HEADER_ROW : clamp(cursor.row, HEADER_ROW, positions - 1),
      column: shown ? cursor.column : (columns[0]?.id ?? cursor.column),
    },
    set: (action) => {
      set((before) => {
        const next = typeof action === "function" ? action(before) : action;
        return entry && next.row === rows ? { ...next, row: ENTRY_ROW } : next;
      });
    },
  };
}

/** What the keyboard of a grid works on. */
export interface GridKeyboardOptions<Row extends RowData, Sort extends string, Totals> {
  readonly config: GridConfig<Row, Sort, Totals>;
  readonly cursor: Cursor;
  /** The rows of the answer, in its order. */
  readonly rows: readonly Row[];
  /** The keys of the columns shown, in their order. */
  readonly columns: readonly string[];
  readonly scroller: RefObject<HTMLElement | null>;
  readonly scrollToIndex: (index: number) => void;
  /** How many rows a screenful holds. */
  readonly page: () => number;
  /** Whether the row at an index is in view, clear of the header and the totals. */
  readonly inView: (index: number) => boolean;
  readonly writes: CellWrites<Row, Totals>;
  /**
   * Whether the grid is read anew after a write of a cell lost once sent (US-2240): no entry
   * starts, and one under way is kept, not sent, until the reading is back — one left by a click
   * closes, its value sent then.
   */
  readonly reading?: boolean | undefined;
  readonly locale: Locale;
  /** The currency of the amounts it shows, when it is known. */
  readonly currency: string | undefined;
  /** Whether the grid ends with its empty row, which the arrows reach under the last (US-4450). */
  readonly entry?: boolean | undefined;
}

/** What a cell of the body is: its row, whether the server computes it, how it is entered. */
interface CellNature<Row, Totals> {
  readonly row: Row;
  readonly computed: boolean;
  readonly entry: CellEntry<Row, Totals> | undefined;
}

/** The attribute that marks the command a cell holds, which Enter on the cell presses. */
export const CELL_COMMAND = "data-cell-command";

/**
 * Follow the link a cell holds, or press its command, on Enter, as a click would: whether it held
 * one. The cell is the target of the key, the grid giving the focus to its cells, never to what
 * they hold.
 */
function followLink(event: KeyboardEvent<HTMLElement>): boolean {
  const link =
    event.key === "Enter" && event.target instanceof Element
      ? event.target.querySelector(`a[href], button[${CELL_COMMAND}]`)
      : null;
  if (!(link instanceof HTMLElement)) {
    return false;
  }
  link.click();
  return true;
}

/** Move the active cell of a grid, enter and validate cells, and refuse a computed cell tried. */
export function useGridKeyboard<Row extends RowData, Sort extends string, Totals>({
  config,
  cursor,
  rows,
  columns,
  scroller,
  scrollToIndex,
  page,
  inView,
  writes,
  reading = false,
  locale,
  currency,
  entry,
}: GridKeyboardOptions<Row, Sort, Totals>) {
  const grid = useTranslations("grid");
  const problemText = useProblemText();
  const project = useShownProjectLabel();
  const [draft, setDraft] = useState<CellDraft>();
  const [refusal, setRefusal] = useState<CellRefusal>({ at: undefined, opening: 0 });
  // The cell to focus once rendered; and the cell a row was started from, which Tab went along
  // and Enter comes back to, on the row below.
  const follow = useRef<CellPosition>(undefined);
  const origin = useRef<CellPosition>(undefined);
  const { active } = cursor;
  // The rows the cell entered and the refusal were last found among, which a reading anew changes
  // in the very render that brings it: the cell entered, or the refusal open, goes with its row,
  // the active cell with it — the row of a refusal kept rendered, its notice beside it (#243) —,
  // and neither the entry nor the refusal outlives its row — an entry closed so gives the focus
  // it held to the active cell.
  const [seen, setSeen] = useState(rows);
  const [orphaned, setOrphaned] = useState(0);
  if (seen !== rows) {
    setSeen(rows);
    const indexOf = (key: string) => rows.findIndex((row) => config.rowKey(row) === key);
    const entered = draft === undefined ? -1 : indexOf(draft.key);
    if (draft !== undefined && entered < 0) {
      setDraft(undefined);
      setOrphaned((before) => before + 1);
    } else if (draft !== undefined && entered !== active.row) {
      cursor.set({ row: entered, column: draft.column });
    }
    const refused = refusal.at === undefined ? -1 : indexOf(refusal.at.key);
    if (refusal.at !== undefined && refused < 0) {
      setRefusal((before) => ({ ...before, at: undefined }));
    } else if (refusal.at !== undefined && draft === undefined && refused !== active.row) {
      cursor.set({ row: refused, column: refusal.at.column });
    }
  }

  // The focus of an entry closed by a reading anew, fallen to the page with its field: once for
  // each entry closed so.
  const refocused = useRef(0);
  useLayoutEffect(() => {
    const element = scroller.current;
    if (orphaned === refocused.current || element === null) {
      return;
    }
    refocused.current = orphaned;
    if (element.ownerDocument.activeElement === element.ownerDocument.body) {
      renderedCell(element, active)?.focus({ preventScroll: true });
    }
  });

  useLayoutEffect(() => {
    const target = follow.current;
    const cell = target === undefined ? null : renderedCell(scroller.current, target);
    if (cell !== null) {
      follow.current = undefined;
      focusRendered(cell, scroller.current);
    }
  });

  /** Focus a cell: now if it is rendered, once it is otherwise, brought into view. */
  const focusCell = (at: CellPosition) => {
    follow.current = at;
    if (at.row !== HEADER_ROW) {
      scrollToIndex(at.row);
    }
    const cell = renderedCell(scroller.current, at);
    if (cell !== null) {
      follow.current = undefined;
      focusRendered(cell, scroller.current);
    }
  };
  const moveTo = (at: CellPosition) => {
    cursor.set(at);
    focusCell(at);
  };
  /** The cell at a position, if the server computes it: the identity of its row, its column. */
  const computedAt = (at: CellPosition): RefusedCell | undefined => {
    const row = rows[at.row];
    return row !== undefined && configColumn(config, at.column)?.computed?.in(row) === true
      ? { key: config.rowKey(row), column: at.column }
      : undefined;
  };
  /** Open the refusal of a computed cell tried, the cell made the active one: whether it opened. */
  const refuse = (at: CellPosition): boolean => {
    const cell = computedAt(at);
    if (cell !== undefined) {
      cursor.set(at);
      setRefusal((before) => ({ at: cell, opening: before.opening + 1 }));
    }
    return cell !== undefined;
  };
  const cellAt = (at: CellPosition): CellNature<Row, Totals> | undefined => {
    const row = rows[at.row];
    const column = configColumn(config, at.column);
    if (row === undefined || column === undefined) {
      return undefined;
    }
    const entry = column.entry?.in(row) === true ? column.entry : undefined;
    return { row, computed: column.computed?.in(row) === true, entry };
  };
  /** The next cell along the row, forth or back, that takes an entry. */
  const along = (at: CellPosition, step: 1 | -1): CellPosition | undefined => {
    for (let index = columns.indexOf(at.column) + step; index >= 0; index += step) {
      const column = columns[index];
      if (column === undefined) {
        return undefined;
      }
      if (cellAt({ row: at.row, column })?.entry !== undefined) {
        return { row: at.row, column };
      }
    }
    return undefined;
  };
  const moveAfter = (at: CellPosition, move: EntryMove) => {
    if (move === "none") {
      return;
    }
    const next = move === "down" ? undefined : along(at, move === "next" ? 1 : -1);
    if (next !== undefined) {
      if (origin.current?.row !== at.row) {
        origin.current = at;
      }
      moveTo(next);
    } else if (move === "previous") {
      focusCell(at);
    } else {
      const from = origin.current?.row === at.row ? origin.current.column : at.column;
      origin.current = undefined;
      moveTo({ row: Math.min(at.row + 1, rows.length - 1), column: from });
    }
  };
  /**
   * What a key types to open an entry: its character, but for the decimal key of the pad on a
   * duration or a number, which types the separator of the language (#4941). In a cell of
   * predecessors it is no start of a link, the separator opens nothing valid: the key types what
   * it gives, its native character. Once the entry is open it is otherwise (`takesPadDecimal`, in
   * the editor): there the separator is the lag of a link, and the key types it (#5250).
   */
  const typedOn = (event: KeyboardEvent<HTMLElement>, at: CellPosition): string => {
    // A dead key opens the entry without a character: the browser composes it with the next key.
    if (event.key === DEAD_KEY) {
      return "";
    }
    const kind = cellAt(at)?.entry?.kind;
    return isPadDecimal(event) &&
      kind !== undefined &&
      kind.type !== "predecessors" &&
      takesPadDecimal(kind)
      ? padDecimalPoint(locale)
      : event.key;
  };
  /**
   * Whether a value validated in a cell leaves for the server: unless the cell carries it already,
   * judged against the value under way included (#4430) — 100 under way over a row of 10, 10 typed
   * anew leaves, the queue judging it against the row it leaves from (#819.8) —; a cell refused,
   * typed anew as its row holds it, leaves all the same, and the queue lifts the refusal.
   */
  const writesAnew = (
    row: Row,
    column: string,
    entry: CellEntry<Row, Totals>,
    value: string | null,
  ): boolean => {
    const key = config.rowKey(row);
    const underWay = writes.latest(key, column);
    const carried = underWay === undefined ? (entry.value(row) ?? null) : underWay.value;
    return value !== carried || writes.refused(key, column);
  };
  /**
   * Flip a cell of two choices (US-4290): Enter, F2, Space or a double click pass to the other, a
   * character typed picks the choice whose name it starts, none if it starts none. The value goes
   * as an entry validated does, so that its undo and its refusal are those of a cell entered.
   */
  const flip = (
    at: CellPosition,
    row: Row,
    entry: CellEntry<Row, Totals>,
    kind: Extract<EntryKind, { readonly type: "choice" }>,
    typed: string | undefined,
  ) => {
    const underWay = writes.latest(config.rowKey(row), at.column);
    const current = underWay === undefined ? entry.value(row) : underWay.value;
    // A dead key types nothing yet: it picks no choice, and the key is the cell's all the same.
    if (typed === "") {
      return;
    }
    const choices = kind.choices().filter((choice) => choice.active);
    const target =
      typed === undefined || typed === " "
        ? choices.find((choice) => choice.id !== current)
        : firstChoice(choices, typed, locale);
    if (target !== undefined && writesAnew(row, at.column, entry, target.id)) {
      const shown = shownEntry(kind, target.id, locale, currency);
      writes.write({ row, column: at.column, entry, value: target.id, shown });
    }
  };
  /** Enter a cell, or open its refusal if the server computes it: whether anything opened. */
  const start = (at: CellPosition, typed: string | undefined): boolean => {
    if (refuse(at)) {
      return true;
    }
    const cell = cellAt(at);
    if (cell?.entry === undefined || reading) {
      return false;
    }
    const { kind, value } = cell.entry;
    const key = config.rowKey(cell.row);
    // Only a list of two choices is flipped; any other opens its list, as before US-4290.
    if (kind.type === "choice" && flipsBetween(kind)) {
      flip(at, cell.row, cell.entry, kind, typed);
      return true;
    }
    // A cell under way is entered from the value its last write carries, the one it shows.
    const underWay = writes.latest(key, at.column);
    const text = startingText(
      kind,
      underWay === undefined ? value(cell.row) : underWay.value,
      typed,
      locale,
    );
    setDraft({ key, column: at.column, text, typed, problem: undefined });
    return true;
  };
  /** Where the cell entered is among the rows, found by the identity of its row. */
  const draftAt = (entered: CellDraft): CellPosition | undefined => {
    const row = rows.findIndex((each) => config.rowKey(each) === entered.key);
    return row < 0 ? undefined : { row, column: entered.column };
  };
  // The entry validated last, which nothing validates again.
  const closed = useRef<CellDraft>(undefined);
  // The value of an entry left by a click while the grid was read anew, sent once it is back.
  const deferred = useRef<{
    readonly key: string;
    readonly column: string;
    readonly entry: CellEntry<Row, Totals>;
    readonly value: string | null;
    readonly text: string;
  }>(undefined);
  // Why the entry last settled was not validated, with its text and its column: what the abandon
  // of that entry notes in the history of the messages (#4438). Set by `unvalidate`, cleared by
  // every `settle` and by `abandon`, which consumes it.
  const unvalidated = useRef<{ column: string; text: string; problem: EntryProblem }>(undefined);
  const unvalidate = (entered: CellDraft, text: string, problem: EntryProblem) => {
    unvalidated.current = { column: entered.column, text, problem };
  };
  /**
   * Wait for the rows an entry names to be asked of the server (`asking`), then validate it anew;
   * none asked — asked already, and still unnamed —, say they could not be. Whether the entry is
   * done: a blur leaves it to the answer.
   */
  const askFirst = (
    entered: CellDraft,
    text: string,
    move: EntryMove,
    asking: Promise<void> | undefined,
  ): boolean => {
    if (asking === undefined) {
      unvalidate(entered, text, "unresolvedRow");
      setDraft({ ...entered, text, problem: "unresolvedRow", asking: false });
      return false;
    }
    const waiting: CellDraft = { ...entered, text, problem: undefined, asking: true };
    setDraft(waiting);
    void asking.then(() => {
      const now = latest.current;
      // The render bearing the waiting entry may not be committed yet: the entry is still the one
      // it was made from. Any other entry is a new one, left or entered anew meanwhile.
      if (
        (now.draft === waiting || now.draft === entered) &&
        !now.settle(text, move, true) &&
        move === "none"
      ) {
        now.abandon(false);
      }
    });
    return move === "none";
  };
  /**
   * Keep a value validated while the grid is read anew after a write lost once sent. Entered by
   * the keyboard, the entry stays open and the value is sent once the reading is back. Left by a
   * click, the field cannot stay open (WF-IHM-0040): it closes, and the value is kept to be sent
   * when the reading is back, as Enter would have done (#5607). Whether the entry is done.
   */
  const keptWhileReading = (
    entered: CellDraft,
    value: {
      readonly column: string;
      readonly entry: CellEntry<Row, Totals>;
      readonly value: string | null;
    },
    text: string,
    move: EntryMove,
  ): boolean => {
    if (move === "none") {
      deferred.current = { key: entered.key, text, ...value };
      closed.current = entered;
      setDraft(undefined);
      return true;
    }
    setDraft({ ...entered, text, problem: undefined, asking: false });
    return false;
  };
  /**
   * Validate the text of the entry, once its rows were asked of the server if `asked`: whether the
   * entry is done. Row numbers the grid did not read are asked first (`EntryKind.ask`), the entry
   * waiting, its text read only; then it is validated anew — by the latest render, on the rows of
   * then —, unless it was left or entered anew meanwhile. Left by a blur, it is validated where it
   * is once they answer, or abandoned; still unnamed once asked — the server out of reach —, it is
   * not validated.
   */
  const settle = (text: string, move: EntryMove, asked: boolean): boolean => {
    unvalidated.current = undefined;
    const at = draft === undefined ? undefined : draftAt(draft);
    const cell = at === undefined ? undefined : cellAt(at);
    if (draft === undefined || at === undefined || cell?.entry === undefined) {
      setDraft(undefined);
      return true;
    }
    const { entry } = cell;
    const parsed = parsedEntry(entry.kind, text, locale);
    if ("unresolved" in parsed) {
      const asking = asked ? undefined : askedOf(entry.kind, parsed.unresolved);
      return askFirst(draft, text, move, asking);
    }
    if ("problem" in parsed) {
      unvalidate(draft, text, parsed.problem);
      setDraft({ ...draft, text, problem: parsed.problem, asking: false });
      return false;
    }
    const changed = writesAnew(cell.row, at.column, entry, parsed.value);
    if (reading && changed) {
      return keptWhileReading(draft, { column: at.column, entry, value: parsed.value }, text, move);
    }
    closed.current = draft;
    setDraft(undefined);
    if (changed) {
      const shown = shownEntry(entry.kind, parsed.value, locale, currency);
      writes.write({ row: cell.row, column: at.column, entry, value: parsed.value, shown });
    }
    moveAfter(at, move);
    return true;
  };
  /** Note in the history of the messages that an entry was abandoned, and why. */
  const noteAbandon = (column: string, text: string, problem: EntryProblem) => {
    const named = configColumn(config, column);
    if (named?.entry === undefined) {
      return;
    }
    const label = headingOf(named, (key) => grid(`columns.${key}`));
    noteMessage(
      {},
      {
        tone: "refusal",
        sentence: grid("entry.abandoned", { label, text }),
        detail: problemText(problem, named.entry.kind),
        object: label,
      },
      project(),
    );
  };
  // The reading back, the value kept is sent from the row read — unless the cell carries it
  // already; the row gone, the abandon is noted (#4438). No dependencies, on purpose: it runs after
  // every render and reads `rows`, `writes` and `locale` of this render's closure, the reading
  // back being only a change of `reading` among the others.
  useLayoutEffect(() => {
    const kept = deferred.current;
    if (reading || kept === undefined) {
      return;
    }
    deferred.current = undefined;
    const row = rows.find((each) => config.rowKey(each) === kept.key);
    if (row === undefined) {
      noteAbandon(kept.column, kept.text, "rowGone");
    } else if (writesAnew(row, kept.column, kept.entry, kept.value)) {
      const shown = shownEntry(kept.entry.kind, kept.value, locale, currency);
      writes.write({ row, column: kept.column, entry: kept.entry, value: kept.value, shown });
    }
  });
  // An entry its rows' answer validated is done: the blur of its field, which the cursor moved on
  // leaves before the render, validates nothing more.
  const validate = (text: string, move: EntryMove): boolean =>
    (draft !== undefined && draft === closed.current) || settle(text, move, false);
  /**
   * Abandon the entry: from the keyboard, the focus back on its cell; on a blur, where it went —
   * and, there, the history of the messages notes the text typed and why it was not validated,
   * however that was found out: the text misread, the rows unnamed, the server out of reach.
   */
  const abandon = (refocus: boolean) => {
    const said = unvalidated.current;
    unvalidated.current = undefined;
    if (!refocus && said !== undefined) {
      noteAbandon(said.column, said.text, said.problem);
    }
    const at = draft === undefined ? undefined : draftAt(draft);
    setDraft(undefined);
    if (refocus && at !== undefined) {
      focusCell(at);
    }
  };
  // A value kept for the reading back, the grid unmounted before it: it is lost, and noted.
  const lost = useRef(noteAbandon);
  useLayoutEffect(() => {
    lost.current = noteAbandon;
  });
  useEffect(
    () => () => {
      const kept = deferred.current;
      deferred.current = undefined;
      if (kept !== undefined) {
        lost.current(kept.column, kept.text, "gridClosed");
      }
    },
    [],
  );
  // The entry as the latest render holds it, which the rows asked of the server go back to.
  const latest = useRef({ draft, settle, abandon });
  useLayoutEffect(() => {
    latest.current = { draft, settle, abandon };
  });
  /** Close the refusal, the focus left where it is. */
  const dismiss = () => {
    setRefusal((before) => ({ ...before, at: undefined }));
  };
  // The keys of the header and of the body, but those a header took for itself — the sort, the
  // width of its column.
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const at = positionOf(event.target);
    if (at === undefined || event.defaultPrevented) {
      return;
    }
    const bounds = { rows: rows.length, columns, page: page(), entry };
    const target = moved(event.key, event.ctrlKey || event.metaKey, at, bounds);
    const typed = ENTRY_KEYS.includes(event.key) ? undefined : typedOn(event, at);
    if (target !== undefined) {
      origin.current = undefined;
      moveTo(target);
    } else if (
      !(triesEntry(event) && start(at, typed)) &&
      !followLink(event) &&
      event.key !== " "
    ) {
      return;
    }
    // A key the grid took: its default — the page scrolled by Space — is not done; but a dead
    // key's, which the entry composes with the next key.
    if (event.key !== DEAD_KEY) {
      event.preventDefault();
    }
  };
  const onFocus = (event: FocusEvent<HTMLElement>) => {
    const at = positionOf(event.target);
    if (at !== undefined && !samePosition(at, active)) {
      cursor.set(at);
    }
  };
  const body = {
    onKeyDown,
    onFocus,
    // A click starts a row afresh, and tries a computed cell or closes the refusal it has open;
    // a double click enters a cell.
    onClick: (event: MouseEvent<HTMLElement>) => {
      const at = clickedCell(event);
      const cell = at === undefined ? undefined : computedAt(at);
      origin.current = undefined;
      if (at === undefined || cell === undefined) {
        return;
      }
      if (refusedAt(refusal, cell.key, cell.column)) {
        dismiss();
      } else {
        refuse(at);
      }
    },
    onDoubleClick: (event: MouseEvent<HTMLElement>) => {
      const at = clickedCell(event);
      if (at !== undefined) {
        start(at, undefined);
      }
    },
  };
  return {
    draft,
    refusal,
    body,
    /** The keyboard of the header: its cells moved along and left by the arrows. */
    header: { onKeyDown, onFocus },
    validate,
    abandon,
    /** Close the refusal from the keyboard, the focus back on its cell. */
    closeRefusal: () => {
      const { at } = refusal;
      dismiss();
      const row = at === undefined ? -1 : rows.findIndex((each) => config.rowKey(each) === at.key);
      if (at !== undefined && row >= 0) {
        moveTo({ row, column: at.column });
      }
    },
    /** Close the refusal, a click having taken the focus elsewhere. */
    dismissRefusal: dismiss,
    /** Focus a cell — the active one, once the rows it is among changed —, brought into view. */
    focusAt: focusCell,
    /** Make a cell the active one and focus it. */
    moveTo,
    /**
     * Give the focus back to the active cell — a notice dismissed took it with it —, brought into
     * view: the grid may have been scrolled away from it meanwhile (#241).
     */
    refocus: () => {
      const cell = renderedCell(scroller.current, active);
      if (cell !== null) {
        focusRendered(cell, scroller.current);
      }
    },
    /**
     * Close the refusal once its row is scrolled out of view — it would stand beside nothing —, the
     * focus kept on the active cell, where it is.
     */
    followScroll: () => {
      const { at } = refusal;
      if (at === undefined) {
        return;
      }
      const index = rows.findIndex((row) => config.rowKey(row) === at.key);
      if (index < 0 || !inView(index)) {
        dismiss();
        renderedCell(scroller.current, active)?.focus({ preventScroll: true });
      }
    },
  };
}

/**
 * Focus a cell, and bring it into view as little as it takes. A cell of a column pinned at the
 * start or at the end is where it sticks, and no scroll brings it into view sideways: its row is
 * brought into the window, which the grid may overflow (#183). The others come out from under the
 * pinned columns — the Gantt at the end included, however wide (US-0530) —, the header and the
 * totals (`scroll-padding` of the element that scrolls), which the scroll of a focus does not
 * always heed. A header sticks to the top of the grid, within the padding its rows come out of: it
 * is brought into view sideways alone, the rows left where they are.
 */
function focusRendered(cell: HTMLElement, scroller: HTMLElement | null): void {
  cell.focus({ preventScroll: true });
  const pinned = cell.style.left !== "" || cell.style.right !== "";
  if (positionOf(cell)?.row === HEADER_ROW) {
    if (!pinned && scroller !== null) {
      revealSideways(cell, scroller);
    }
  } else if (pinned) {
    cell.closest("tr")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  } else {
    cell.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
}

/**
 * Scroll the grid sideways as little as it takes for a cell to come out from under the pinned, at
 * the start and at the end.
 */
function revealSideways(cell: HTMLElement, scroller: HTMLElement): void {
  const box = cell.getBoundingClientRect();
  const view = scroller.getBoundingClientRect();
  const style = getComputedStyle(scroller);
  const padding = (side: string) => {
    const value = Number.parseFloat(side);
    return Number.isNaN(value) ? 0 : value;
  };
  const start = view.left + scroller.clientLeft + padding(style.scrollPaddingInlineStart);
  const end =
    view.left + scroller.clientLeft + scroller.clientWidth - padding(style.scrollPaddingInlineEnd);
  if (box.left < start) {
    scroller.scrollLeft -= start - box.left;
  } else if (box.right > end) {
    scroller.scrollLeft += Math.min(box.right - end, box.left - start);
  }
}
