// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A block of cells pasted from a spreadsheet into a grid, in two steps (WF-IHM-0050). The block
 * is read where the browser hands it, at the event `paste`, heard on the document — the browser
 * aims it at the node the caret was left in — never by `navigator.clipboard`, which asks a
 * permission —, as the tab-separated values a spreadsheet copies (`readBlock`). The cell pasted
 * on is the one that holds the focus in this grid; an entry under way holds it in its field,
 * which takes what is pasted as a field does.
 *
 * The block lands from that cell, named by its column of the contract, and the server fills the
 * columns of the facet of its node in the order of the contract (`NodeColumn`), without knowing
 * which ones the grid shows (#200). The front therefore measures the block on those columns
 * (`GridPaste.span`, #223), and refuses at once, asking nothing, a block wider than them from the
 * cell — as the server would refuse it (`PASTE_TOO_WIDE`) — and a block whose span, from the column
 * of the cell to the last one filled in that order, reaches a column the grid does not show —
 * hidden, or that the grid does not present at all —, which would write what the user cannot see
 * (`hidden`), named; and a block whose rows would fill a row of the plan the grid does not show at
 * the same distance under the cell — folded away, left out by a search or a filter, or moved by a
 * sort —: the server fills the rows of the plan under the cell's, which the grid knows by their
 * numbers in the whole structure (`row_number`), not the rows shown after it (`unshownRows`, L40,
 * #527). A block taller than the rows shown is no longer refused: the lines past the last node of
 * the structure create tasks, which the server says in the plan (`created`, #2559). Otherwise the
 * server says what it would write, create and refuse, with the reason of each refusal, and writes
 * nothing (`GridPaste.preview`), told what the grid shows — its columns in their order with their
 * headers, the rows shown from the cell, whether a sort, a search or a filter makes the reading
 * partial (`pasteShown`, #3339) —;
 * the grid shows that plan, and applies it once confirmed, in one operation (`GridPaste.apply`),
 * what the server wrote taking the place of what was read (`CellWrites.applied`) and the tasks it
 * created entering the grid, which is read anew for them (`GridPaste.apply`), the navigations of
 * the page held until it answers, and dropped when it is refused (`useHeldCommand`, #688) — its
 * valid rows, a plan that refuses some applied all the same, the refused rows left as they were
 * (EP-14/L42q). The confirmation waits for any other write of the grid under way — a cell entered,
 * a gesture —, whose answer moves on the version of the structure it carries (`busy`, #1224). What
 * the confirmation did not write — the refusals of the preview, and those the server adds judging
 * the accepted rows again — is told with the cell the block was pasted from and the number of rows
 * written, the refusals in a region whose height is bounded, until the next paste or until the user
 * dismisses it (`applied`) — a paste that wrote every row tells nothing, the grid showing them, and
 * both are noted in the history of the messages. A paste abandoned asks nothing more, and an answer
 * that arrives after it is dropped. The grid judges nothing of what is pasted: the server reads the
 * cells, and says why.
 *
 * A grid without `paste` in its configuration — read only — takes no paste: the browser does what
 * it does with one, and nothing is asked.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { type RefObject, useEffect, useRef, useState } from "react";

import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { useReadAnew } from "@/components/commands/outcome-notice";
import { rejectedRead } from "@/components/commands/rejection";

import type { CellWrites } from "./cell-writes";
import {
  type ColumnName,
  type GridColumn,
  type GridConfig,
  labelColumn,
  type PastedBlock,
  type PastePlan,
  type PasteRejection,
  type PasteShown,
} from "./columns";
import { type CellPosition, positionOf } from "./grid-keyboard";

/** A cell of a spreadsheet's copy: quoted, its quotes doubled within, or as it is. */
const CELL = /"((?:[^"]|"")*)"(?=[\t\r\n]|$)|[^\t\r\n]*/y;

/**
 * The rows and cells of a spreadsheet's copy: its cells separated by tabs, its rows by line ends,
 * the last one closing the block; a cell that holds a tab, a line end or a quote comes quoted, its
 * quotes doubled. Each cell is kept as copied: the server reads it.
 */
export function readBlock(text: string): PastedBlock {
  const cell = new RegExp(CELL);
  const rows: string[][] = [];
  let row: string[] = [];
  let at = 0;
  for (;;) {
    cell.lastIndex = at;
    const found = cell.exec(text);
    row.push(found?.[1]?.replaceAll('""', '"') ?? found?.[0] ?? "");
    at = found === null ? text.length : cell.lastIndex;
    if (at >= text.length) {
      break;
    }
    const separator = text[at];
    at += text.startsWith("\r\n", at) ? 2 : 1;
    if (separator !== "\t") {
      rows.push(row);
      row = [];
      if (at >= text.length) {
        return rows;
      }
    }
  }
  rows.push(row);
  return rows;
}

/** The width of a block: the widest of its rows — never by a spread, which a tall block blows. */
export function widest(block: PastedBlock): number {
  return block.reduce((width, cells) => Math.max(width, cells.length), 0);
}

/** Where a block is pasted from, as the dialog names it: the number of its row, its column. */
export interface PasteTarget {
  readonly row: number;
  readonly column: ColumnName;
}

/**
 * A paste under way: the block, its width, where it is pasted from; the plan the server answered,
 * none until it does; whether it is being applied.
 */
export interface Pasting {
  readonly block: PastedBlock;
  readonly width: number;
  readonly target: PasteTarget;
  readonly plan: PastePlan | undefined;
  readonly applying: boolean;
}

/**
 * What a paste confirmed wrote and did not write, once it is applied: where the block was pasted
 * from, how many rows the server wrote, the rows it refused — none, it wrote every row —, each with
 * its reason, and the block they are rows of.
 */
export interface PasteReport {
  readonly target: PasteTarget;
  readonly written: number;
  readonly rejected: readonly PasteRejection[];
  readonly block: PastedBlock;
}

/** The refusal of a block wider than the grid from its cell, as the server says it. */
function tooWide(room: number): Outcome<never> {
  return {
    kind: "refused",
    problem: { code: "PASTE_TOO_WIDE", status: 422, params: { max_columns: room } },
    conflictingObjectId: null,
  };
}

/**
 * The column a block pasted from a cell lands on: that of the cell, or the first when the cell is
 * the number of its row.
 */
function landing<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  at: CellPosition,
): GridColumn<Row, Sort, Totals> | undefined {
  return config.columns.find((column) => column.key === at.column) ?? labelColumn(config);
}

/**
 * Where a block landed: the cell, its row, the column it lands on — named as the server names it,
 * by the column of the contract it shows (`NodeColumn`, #200), whether the grid sorts or not.
 */
interface Landed<Row, Sort extends string, Totals> {
  readonly at: CellPosition;
  readonly row: Row;
  readonly column: GridColumn<Row, Sort, Totals>;
  readonly named: Sort;
}

/** The cell a paste landed on, among the rows shown; none when the focus holds no cell. */
function landedAt<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  rows: readonly Row[],
  focused: Element | null,
): Landed<Row, Sort, Totals> | undefined {
  const at = positionOf(focused);
  const row = at === undefined ? undefined : rows[at.row];
  const column = at === undefined ? undefined : landing(config, at);
  // A column the contract does not name — a drawing, a mark — takes no paste.
  const named = column?.contract;
  return at === undefined || row === undefined || column === undefined || named === undefined
    ? undefined
    : { at, row, column, named };
}

/**
 * A column a block would fill that the grid does not show: hidden, named by its heading; or one
 * the grid does not present, named by the contract (`GridPaste.name`).
 */
export type UnshownColumn =
  | { readonly shown: "hidden"; readonly column: ColumnName }
  | { readonly shown: "absent"; readonly name: string };

/**
 * Why the rows of the plan a refused block would fill are not those the grid shows under the cell,
 * by the cause the user may lift first: a row folded away (`folded`), the sort (`sorted`), the
 * search or a filter (`unretained`). A block that reaches past the rows shown is not refused: it
 * creates tasks (#2559).
 */
export type UnshownRows = "folded" | "sorted" | "unretained";

/** What a refused block would fill that the grid does not show: a column, or rows. */
export type Unshown = UnshownColumn | { readonly shown: UnshownRows };

/** The refusal the front opposes itself, before asking anything (#200, #223). */
interface LocalRefusal {
  readonly outcome: Outcome<never> | undefined;
  readonly hidden: UnshownColumn | undefined;
}

/**
 * Whether a block is refused here, before the server is asked: wider than the columns of the
 * facet of its node from the cell, in the order of the contract, or reaching one among them the
 * grid does not show — absent from its configuration, or hidden (WF-IHM-0060). A column the grid
 * does not configure refuses the block only if a cell of it, in the block, is not empty: an empty
 * cell writes nothing, and the server judges the rest (`is_critical`, between the float and the
 * start of the planning, #1699). Nothing when the contract does not range the column of the cell:
 * the server alone judges.
 */
export function localRefusal<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  paste: NonNullable<GridConfig<Row, Sort, Totals>["paste"]>,
  landed: Landed<Row, Sort, Totals>,
  block: PastedBlock,
  shown: readonly string[],
): LocalRefusal | undefined {
  const span = paste.span(landed.row, landed.named);
  if (span === undefined) {
    return undefined;
  }
  const width = widest(block);
  if (width > span.length) {
    return { outcome: tooWide(span.length), hidden: undefined };
  }
  const set = new Set(shown);
  for (const [index, filled] of span.slice(0, width).entries()) {
    const column = config.columns.find((configured) => configured.contract === filled);
    if (column === undefined) {
      if (block.every((cells) => (cells[index] ?? "").trim() === "")) {
        continue;
      }
      return { outcome: undefined, hidden: { shown: "absent", name: paste.name(filled) } };
    }
    if (!set.has(column.key)) {
      return { outcome: undefined, hidden: { shown: "hidden", column } };
    }
  }
  return undefined;
}

/** What a grid reads, as a paste judges the rows a block would fill. */
interface ReadRows<Row> {
  /** The rows shown, in their order. */
  readonly shown: readonly Row[];
  /** The rows of the answer, those folded away among them. */
  readonly answered: readonly Row[];
  readonly narrowed: boolean;
}

/** Where a block pasted lands in the plan, as the server fills it. */
interface PlanWalk {
  /** The numbers of the rows the differential removes, which the server skips. */
  readonly removed: ReadonlySet<number>;
  /** The number of the row of the plan the first row out of place should have shown. */
  readonly expected: number;
  /** The number of the row of the plan the last line of the block lands on. */
  readonly end: number;
}

/**
 * Walk the rows of the plan under a cell, line by line of the block. The server skips the nodes a
 * differential removes and writes the next ones (#1278): they hold no line of the block, nor a rank
 * of it, so a row removed counts for nothing, shown or not. Nothing when each line lands on the row
 * shown below it.
 */
function walkPlan<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  numberOf: (row: Row) => number,
  read: ReadRows<Row>,
  at: number,
  count: number,
  first: number,
): PlanWalk | undefined {
  const removedRow = (each: Row) => config.difference?.(each) === "removed";
  const removed = new Set(read.answered.filter(removedRow).map(numberOf));
  const after = (number: number) => {
    let next = number + 1;
    while (removed.has(next)) {
      next += 1;
    }
    return next;
  };
  const alive = read.shown.slice(at + 1).filter((each) => !removedRow(each));
  let below = 1;
  let expected = after(first);
  while (below < count) {
    const under = alive[below - 1];
    if (under === undefined || numberOf(under) !== expected) {
      break;
    }
    below += 1;
    expected = after(expected);
  }
  if (below >= count) {
    return undefined;
  }
  let end = first;
  for (let line = 1; line < count; line += 1) {
    end = after(end);
  }
  return { removed, expected, end };
}

/**
 * Why a block of rows pasted on the row shown at an index would fill a row of the plan the grid
 * does not show at the same distance under it (L40, #527); nothing when each row of the block lands
 * on the row shown below. The server fills the rows at the same distance under the row in the order
 * of the plan, which the grid knows by their numbers in the whole structure (`row_number`): a grid
 * that pastes reads every kind of node — the estimate, its tasks and its lines —, so that its
 * numbers follow one another, and the row of the plan `k` rows under the cell is the one numbered
 * `k` more. The cause told is the one the user may lift first, judged by the number of the row of
 * the plan the first row out of place should have shown: a row of the span folded away, sought
 * first over the whole span; that row shown elsewhere, moved by the sort; that row past the last
 * one the answer holds — the end of the plan, or rows the reading left out after it, which the grid
 * cannot tell apart —; that row left out by a search or a filter. Past the last row of the answer,
 * a reading that is not narrowed refuses nothing, the lines past the last node creating tasks, and
 * a narrowed one is refused as left out by the search or the filter, which may hide rows after it.
 * Nothing for a grid that does not number its rows.
 */
function unshownRows<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  read: ReadRows<Row>,
  at: number,
  count: number,
): UnshownRows | undefined {
  const numberOf = config.rowNumber;
  const row = read.shown[at];
  if (numberOf === undefined || row === undefined) {
    return undefined;
  }
  const first = numberOf(row);
  const walk = walkPlan(config, numberOf, read, at, count, first);
  if (walk === undefined) {
    return undefined;
  }
  const { removed, expected, end } = walk;
  const shown = new Set(read.shown.map(numberOf));
  const answered = read.answered.map(numberOf);
  const held = new Set(answered);
  for (let number = first + 1; number <= end; number += 1) {
    if (held.has(number) && !shown.has(number) && !removed.has(number)) {
      return "folded";
    }
  }
  if (shown.has(expected)) {
    return "sorted";
  }
  // Past the last row of the plan the lines create tasks; a search or a filter may hide rows there.
  return read.narrowed ? "unretained" : undefined;
}

/** What a grid shows, as a paste tells it the server. */
interface ShownGrid<Row extends RowData, Sort extends string, Totals> {
  readonly config: GridConfig<Row, Sort, Totals>;
  /** The keys of the columns shown, in their order on the screen. */
  readonly columns: readonly string[];
  readonly heading: (column: GridColumn<Row, Sort, Totals>) => string;
  /** The rows shown, in their order. */
  readonly rows: readonly Row[];
  /** Whether a sort, a search or a filter shows a part of the structure, or in another order. */
  readonly partial: boolean;
}

/**
 * What the grid shows a block pasted on the row shown at an index is judged against (#3339): the
 * columns shown that the contract names — not a drawing, a mark —, in their order on the screen,
 * each with its header as displayed; the rows shown from that row, it first, as many as the block
 * has rows at most; whether the reading is partial.
 */
function pasteShown<Row extends RowData, Sort extends string, Totals>(
  grid: ShownGrid<Row, Sort, Totals>,
  at: number,
  height: number,
): PasteShown<Row, Sort> {
  const columns = grid.columns.flatMap((key) => {
    const column = grid.config.columns.find((configured) => configured.key === key);
    const named = column?.contract;
    return column === undefined || named === undefined
      ? []
      : [{ column: named, header: grid.heading(column) }];
  });
  return { columns, rows: grid.rows.slice(at, at + height), partial: grid.partial };
}

/** What a paste works on. */
export interface GridPasteOptions<Row extends RowData, Sort extends string, Totals> {
  readonly config: GridConfig<Row, Sort, Totals>;
  /** The rows of the answer, as the cells written left them. */
  readonly rows: readonly Row[];
  /** The keys of the columns shown, in their order. */
  readonly columns: readonly string[];
  readonly writes: CellWrites<Row, Totals>;
  /** The element the grid scrolls in: a paste is taken only when the focus is within it. */
  readonly scroller: RefObject<HTMLElement | null>;
  /** The rows of the answer, those the tree folds away among them; the rows shown when none. */
  readonly answered?: readonly Row[] | undefined;
  /**
   * Whether the reading is narrowed by a search or a filter, which may leave rows of the plan out.
   */
  readonly narrowed?: boolean | undefined;
  /** Whether the reading is sorted, its rows in another order than the plan's. */
  readonly sorted?: boolean | undefined;
  /** The header of a column as the grid displays it, which the server is told (#3339). */
  readonly heading: (column: GridColumn<Row, Sort, Totals>) => string;
  /** Tell the screen a paste applied is under way, whose gestures wait for it (#1224). */
  readonly writing?: ((write: Promise<unknown>) => void) | undefined;
  /**
   * Whether another write of the grid is under way — a cell entered, a gesture — or the reading
   * anew that follows a gesture: the confirmation waits for it, since it carries the version of the
   * structure that write's answer is about to move on, and would be refused (412, #1224).
   */
  readonly busy?: boolean | undefined;
}

/** Paste a block into a grid: read it, show its plan, apply it once confirmed, or abandon it. */
export function useGridPaste<Row extends RowData, Sort extends string, Totals>({
  config,
  rows,
  columns,
  writes,
  scroller,
  answered,
  narrowed,
  sorted,
  heading,
  writing,
  busy = false,
}: GridPasteOptions<Row, Sort, Totals>) {
  const [pasting, setPasting] = useState<Pasting>();
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // A paste lost once sent: the grid is read anew, and takes no other until it is back (US-2240).
  const reading = useReadAnew(outcome);
  // The column the grid does not show a refused block would reach, named to the user (#200).
  const [hidden, setHidden] = useState<Unshown>();
  // What the last paste applied wrote and did not write, kept until the next one.
  const [applied, setApplied] = useState<PasteReport>();
  // The paste an answer belongs to: one abandoned, or another started, drops the answer.
  const current = useRef(0);
  const held = useHeldCommand();
  // The cell the block was pasted on, which has the focus back once the report closes.
  const origin = useRef<HTMLElement>(undefined);
  const { paste } = config;

  /** Refuse a block here, asking nothing: too wide, or reaching a column the grid does not show. */
  const refuse = (told: Outcome<never> | undefined, masked: Unshown | undefined) => {
    setOutcome(told);
    setHidden(masked);
    setApplied(undefined);
  };
  /** Ask the server the plan of a block, from a row and the first column it fills. */
  const ask = (
    asking: NonNullable<typeof paste>,
    row: Row,
    at: CellPosition,
    column: GridColumn<Row, Sort, Totals>,
    named: Sort,
    block: PastedBlock,
  ) => {
    current.current += 1;
    const asked = current.current;
    const target = { row: config.rowNumber?.(row) ?? at.row + 1, column };
    refuse(undefined, undefined);
    setPasting({ block, width: widest(block), target, plan: undefined, applying: false });
    const partial = narrowed === true || sorted === true;
    const shown = pasteShown({ config, columns, heading, rows, partial }, at.row, block.length);
    void asking
      .preview(row, named, block, shown)
      .catch(rejectedRead)
      .then((answer) => {
        if (current.current !== asked) {
          return;
        }
        if (answer.kind === "done") {
          setPasting((before) => before && { ...before, plan: answer.data });
        } else {
          setPasting(undefined);
          setOutcome(answer);
        }
      });
  };
  // The cell pasted on is the one that holds the focus in this grid; an entry under way holds
  // it in its field, which has no position, and keeps what is pasted for itself.
  const onPaste = (event: ClipboardEvent) => {
    const focused = scroller.current?.ownerDocument.activeElement ?? null;
    const within = scroller.current?.contains(focused) === true;
    const landed = within ? landedAt(config, rows, focused) : undefined;
    if (paste === undefined || landed === undefined) {
      return;
    }
    event.preventDefault();
    const text = event.clipboardData?.getData("text/plain") ?? "";
    if (text === "") {
      return;
    }
    const block = readBlock(text);
    const refused = localRefusal(config, paste, landed, block, columns);
    if (refused !== undefined) {
      refuse(refused.outcome, refused.hidden);
      return;
    }
    const read = {
      shown: rows,
      answered: answered ?? rows,
      narrowed: narrowed === true,
    };
    const unshown = unshownRows(config, read, landed.at.row, block.length);
    if (unshown !== undefined) {
      refuse(undefined, { shown: unshown });
      return;
    }
    origin.current = focused instanceof HTMLElement ? focused : undefined;
    ask(paste, landed.row, landed.at, landed.column, landed.named, block);
  };

  // The event is heard on the document, where the browser lets it bubble whatever node the
  // caret was left in; the handler of the render is the one that runs, through a ref.
  const handler = useRef<(event: ClipboardEvent) => void>(undefined);
  useEffect(() => {
    // A paste lost once sent: the grid takes no other until it is read anew (US-2240).
    handler.current = reading ? undefined : onPaste;
  });
  useEffect(() => {
    if (paste === undefined) {
      return undefined;
    }
    const listen = (event: ClipboardEvent) => handler.current?.(event);
    document.addEventListener("paste", listen);
    return () => {
      document.removeEventListener("paste", listen);
    };
  }, [paste]);

  /**
   * Apply the plan shown, once: what the server wrote takes the place of what was read, the rows it
   * did not write are told, and a refusal is told. The dialog stays until the server answers, and
   * cannot be abandoned meanwhile: what is under way is written whatever happens to it. Confirmed
   * while another write of the grid is under way, it does nothing: it is offered again once that
   * one answered, with the version it moved the structure on to (#1224).
   */
  const apply = () => {
    const plan = pasting?.plan;
    if (
      paste === undefined ||
      pasting === undefined ||
      plan === undefined ||
      pasting.applying ||
      reading ||
      busy
    ) {
      return;
    }
    setPasting({ ...pasting, applying: true });
    const applying = paste.apply(plan);
    writing?.(applying);
    void held(applying).then((answer) => {
      if (answer.kind === "done") {
        const { written, rejected: refused } = answer.data;
        writes.applied(written);
        // Told on the grid when rows were refused; noted in the history of the messages either way.
        setApplied({
          target: pasting.target,
          written: written.rows.length,
          rejected: refused,
          block: pasting.block,
        });
      }
      current.current += 1;
      setPasting(undefined);
      setOutcome(answer);
    });
  };

  return {
    pasting,
    /** Whether the paste shown waits for another write of the grid before it may be applied. */
    waiting: (busy || reading) && pasting?.applying !== true,
    outcome,
    /** Whether the grid is read anew after a paste lost once sent (US-2240). */
    reading,
    /** The column the grid does not show a refused block would reach, if one was refused for it. */
    hidden,
    /** What the last paste applied wrote and did not write. */
    applied,
    apply,
    /** Abandon the paste shown, before it is applied: nothing more is asked, nothing written. */
    abandon: () => {
      if (pasting?.applying !== true) {
        current.current += 1;
        setPasting(undefined);
      }
    },
    /** Give the focus back to the cell the block was pasted on, once the report closed. */
    refocus: () => {
      origin.current?.focus({ preventScroll: true });
    },
    /** Forget what was told: the refusal of a paste, or the rows one applied did not write. */
    clear: () => {
      refuse(undefined, undefined);
    },
  };
}
