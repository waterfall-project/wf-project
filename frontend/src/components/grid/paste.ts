// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A block of cells pasted from a spreadsheet into a grid, in two steps (WF-IHM-0050). The block
 * is read where the browser hands it, at the event `paste`, heard on the document — the browser
 * aims it at the node the caret was left in —, as the tab-separated values a spreadsheet copies
 * (`readBlock`). The cell pasted on is the one that holds the focus in this grid; an entry under
 * way holds it in its field, which takes what is pasted as a field does. The menu of a cell reads
 * the clipboard by `navigator.clipboard` (« Coller en insérant », « Coller en remplaçant »,
 * US-3970; `MenuPaste`), which only a secure context gives and the user may refuse: the block
 * then lands from the cell the menu opened on, in the mode the entry names; without it, or
 * refused once, the entry says so and names Ctrl+V, which pastes all the same.
 *
 * The block lands from that cell, named by its column of the contract. The grid judges nothing of
 * it: it tells the server what it shows — its columns in their order on the screen with their
 * headers, the nodes shown from the cell in their order, whether a sort, a search, a filter or a
 * fold that hides the end of the structure makes the reading partial — a fold above the end leaves
 * it on the screen, and the reading whole (`pasteShown`, #3339, #5633, #5695) —, and the server
 * fills the columns shown from the cell, writes the node shown at the same distance of each row of
 * the block, refuses a block too wide (`PASTE_TOO_WIDE`) and says what it would write, create and
 * refuse, with the reason of each refusal, and which column of the grid each column of the block
 * fills (`GridPaste.preview`); it writes nothing;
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
 * Rows copied from a grid (`copy.ts`) come with their source in the table of HTML of the
 * clipboard (`readSource`): of the same project, the paste opens on inserting and tells the service
 * what was copied, which copies the nodes whole — subordinates, lines and links among them — and
 * says what the copy leaves behind (`PastePlan.dropped`, US-3990); the text they carry is what
 * replacing reads, as a block of a spreadsheet, by their headers. Of another project, they are
 * pasted as a block of a spreadsheet, the preview saying so (`Pasting.foreign`).
 *
 * A grid without `paste` in its configuration — read only — takes no paste: the browser does what
 * it does with one, and nothing is asked.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { type RefObject, useEffect, useLayoutEffect, useRef, useState } from "react";

import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { useReadAnew } from "@/components/commands/outcome-notice";
import { rejectedRead } from "@/components/commands/rejection";
import type { Locale } from "@/i18n/locale";

import type { CellWrites } from "./cell-writes";
import { type CopiedSource, copiedBlock, readSource } from "./copy";
import type { Duplicate } from "./gesture-engine";
import {
  type ColumnName,
  type GridColumn,
  type GridConfig,
  labelColumn,
  type PastedBlock,
  type PasteMode,
  type PastePlan,
  type PasteRejection,
  type PasteShown,
  type PasteSource,
} from "./columns";
import { type GestureQueue, useHold, WROTE_NOTHING } from "./gesture-queue";
import { type CellPosition, positionOf } from "./grid-keyboard";
import type { PasteTurns } from "./undo-commands";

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

/** Whether rows were copied from a grid of the project this grid shows. */
export function fromProject(
  copied: CopiedSource | undefined,
  project: string | undefined,
): boolean {
  return copied !== undefined && copied.project === project;
}

/**
 * The mode a paste opens on. A block of cells that comes from a spreadsheet opens on replacing, as
 * MS Project does; rows copied from a grid of the project open on inserting (US-3990). The user
 * changes it in the preview (`choose`).
 */
export function openingMode(copied: boolean): PasteMode {
  return copied ? "insert" : "replace";
}

/** What the clipboard holds of a paste: its text, and the table of HTML a grid copies. */
interface ClipboardRows {
  readonly text: string;
  readonly html: string;
}

/**
 * A paste under way: the block, its width, the mode it is judged in, where it is pasted from; the
 * columns the grid showed the server, each with its header on the screen, which the preview names
 * the columns of the block by; the plan the server answered, none until it does; whether it is
 * being applied.
 */
export interface Pasting {
  readonly block: PastedBlock;
  readonly mode: PasteMode;
  readonly width: number;
  readonly target: PasteTarget;
  readonly shown: PasteShown<unknown, string>["columns"];
  /** What was copied, for rows copied from a grid of the project; the service copies the nodes. */
  readonly source: PasteSource | undefined;
  /** Rows copied from a grid of another project, pasted as a block of a spreadsheet. */
  readonly foreign: boolean;
  readonly plan: PastePlan | undefined;
  readonly applying: boolean;
  /**
   * Whether the block was pasted from the empty row at the end of the grid, whose active row is
   * not a task: the report names the row it creates after (US-4450b).
   */
  readonly fromEntry?: boolean | undefined;
  /**
   * Whether the paste is a duplication (US-4000): confirmed with no preview where the plan refuses
   * nothing, shown as any paste otherwise.
   */
  readonly duplicating?: boolean | undefined;
  /**
   * Whether the focus goes to the copy once the grid shows it: a duplication's, whether it was
   * confirmed with no preview or went through the preview (held or refused), which `duplicating`
   * does not say, being the preview's display.
   */
  readonly focusCopy?: boolean | undefined;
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

/**
 * Where a block pasted on a cell lands, and whether it is pasted in inserting whatever it comes
 * from: from the empty row at the end of the grid (US-4450), on the label of the last row shown,
 * which the paste in inserting creates its rows under — in a grid with no row, past any, where no
 * node is there to name (`PastePreview.target_node_id`) —; from another cell, on that cell.
 */
export function pastedOn<Row, Sort extends string, Totals>(
  at: CellPosition | undefined,
  rows: number,
  entry: boolean,
  config: GridConfig<Row, Sort, Totals>,
): { readonly at: CellPosition | undefined; readonly inserting: boolean } {
  const label = labelColumn(config)?.key;
  return entry && at?.row === rows && label !== undefined
    ? { at: { row: rows - 1, column: label }, inserting: true }
    : { at, inserting: false };
}

/** The mode a paste opens on: in inserting from the empty row, as it comes otherwise. */
function modeOf(inserting: boolean, copied: CopiedSource | undefined, project: string | undefined) {
  return inserting ? "insert" : openingMode(fromProject(copied, project));
}

/** The cell a paste landed on, among some rows; none when it holds no row or no column. */
function landedAt<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  rows: readonly Row[],
  at: CellPosition | undefined,
): Landed<Row, Sort, Totals> | undefined {
  const row = at === undefined ? undefined : rows[at.row];
  const column = at === undefined ? undefined : landing(config, at);
  // A column the contract does not name — a drawing, a mark — takes no paste.
  const named = column?.contract;
  return at === undefined || row === undefined || column === undefined || named === undefined
    ? undefined
    : { at, row, column, named };
}

/**
 * Where a block lands on a row, found by its key among the rows shown or, folded away since it was
 * asked, among all the grid has (US-5740); none when the grid has it no more.
 */
function landedOn<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  shown: readonly Row[],
  all: readonly Row[],
  row: Row,
  column: string,
): (Landed<Row, Sort, Totals> & { readonly among: readonly Row[] }) | undefined {
  const key = config.rowKey(row);
  const indexIn = (rows: readonly Row[]) => rows.findIndex((each) => config.rowKey(each) === key);
  const among = indexIn(shown) < 0 ? all : shown;
  const landed = landedAt(config, among, { row: indexIn(among), column });
  return landed === undefined ? undefined : { ...landed, among };
}

/**
 * A block that landed, before any question: where it landed and the block. What a paste asks the
 * plan of, in any mode.
 */
type Landing<Row extends RowData, Sort extends string, Totals> = Landed<Row, Sort, Totals> & {
  readonly block: PastedBlock;
  /** The source the clipboard carries, if rows were copied from a grid. */
  readonly copied?: CopiedSource | undefined;
  /** Whether the block was pasted from the empty row at the end of the grid (US-4450b). */
  readonly fromEntry?: boolean | undefined;
  /** The rows it landed among: those shown when none, all the grid has on a row folded away. */
  readonly among?: readonly Row[] | undefined;
};

/**
 * A block that landed and was asked once: what the grid showed when it was pasted, kept to ask the
 * plan again in another mode — the rows shown at that moment, not those of a later reading: a grid
 * read anew meanwhile may have reordered or inserted rows, and an index kept would name another row
 * than the one pasted on. `row`, like `shown`, is the row of that moment, not of a later reading:
 * the row pasted on does not change its meaning, and the target is worked out on it again.
 */
type Questioned<Row extends RowData, Sort extends string, Totals> = Landing<Row, Sort, Totals> & {
  readonly shown: PasteShown<Row, Sort>;
};

/** What a grid shows, as a paste tells it the server. */
interface ShownGrid<Row extends RowData, Sort extends string, Totals> {
  readonly config: GridConfig<Row, Sort, Totals>;
  /** The keys of the columns shown, in their order on the screen. */
  readonly columns: readonly string[];
  readonly heading: (column: GridColumn<Row, Sort, Totals>) => string;
  /** The rows shown, in their order. */
  readonly rows: readonly Row[];
  /** Whether a sort, a search, a filter or a fold shows a part of the structure, or reorders it. */
  readonly partial: boolean;
}

/**
 * What the grid shows a block pasted on the row shown at an index is judged against (#3339): the
 * columns shown that the contract names — not a drawing, a mark —, in their order on the screen,
 * each with its header as displayed; the rows shown from that row, it first, in the order shown,
 * until they are as many as the block has rows, the rows a differential removes — shown read only,
 * which the server skips — listed but not counted (#5633); whether the reading is partial.
 */
export function pasteShown<Row extends RowData, Sort extends string, Totals>(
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
  const removed = (row: Row) => grid.config.difference?.(row) === "removed";
  const rows: Row[] = [];
  let counted = 0;
  for (let index = at; index < grid.rows.length && counted < height; index += 1) {
    const row = grid.rows[index];
    if (row !== undefined) {
      rows.push(row);
      counted += removed(row) ? 0 : 1;
    }
  }
  return { columns, rows, partial: grid.partial };
}

/**
 * How many block rows a confirmation wrote: those the plan accepted, less the rows the confirmation
 * refused in turn by judging them again (`PasteApplied.rejected`, `PasteRejection`). The nodes of
 * the answer are not counted: an insertion returns, with the nodes it creates, the neighbours it
 * shifts by a rank (`NodesWritten.nodes`), which it did not write.
 */
function rowsWritten(plan: PastePlan, refused: readonly PasteRejection[]): number {
  const rowsOf = (rejections: readonly PasteRejection[]) =>
    new Set(rejections.map((rejection) => rejection.row));
  const before = rowsOf(plan.rejected);
  const added = [...rowsOf(refused)].filter((row) => !before.has(row)).length;
  return Math.max(0, plan.accepted - added);
}

/**
 * Whether a fold hides the end of the structure: the last row of the answer is not among the rows
 * shown. A fold above it leaves the end on screen, and the reading whole (US-3950, decision 5).
 */
function endHidden<Row>(answered: readonly Row[] | undefined, rows: readonly Row[]): boolean {
  const last = answered?.at(-1);
  return last !== undefined && !rows.includes(last);
}

/** Whether the browser gives the clipboard to a script to read: in a secure context alone. */
function clipboardReadable(): boolean {
  const { clipboard } = navigator as { readonly clipboard?: Clipboard };
  return typeof clipboard?.readText === "function";
}

/**
 * What the clipboard holds, read from the browser: its text and its table of HTML where the
 * browser gives both, its text alone where it does not.
 */
async function readClipboard(): Promise<ClipboardRows> {
  const { clipboard } = navigator;
  if (typeof (clipboard as { read?: unknown }).read === "function") {
    try {
      for (const item of await clipboard.read()) {
        if (item.types.includes("text/html") && item.types.includes("text/plain")) {
          const [text, html] = await Promise.all([
            item.getType("text/plain").then((blob) => blob.text()),
            item.getType("text/html").then((blob) => blob.text()),
          ]);
          return { text, html };
        }
      }
    } catch {
      // Refused, or unreadable: the text alone may still be given, or the refusal is told by it.
    }
  }
  return { text: await clipboard.readText(), html: "" };
}

/** What the menu of a cell pastes: the block of the clipboard, from the cell it opened on. */
export interface MenuPaste {
  /** Whether the browser does not give the clipboard to the menu, which then names Ctrl+V. */
  readonly unavailable: boolean;
  /**
   * Read the clipboard and ask the plan of its block, in a mode, from the cell the menu opened on,
   * which has the focus back once the report closes; nothing is written.
   */
  readonly paste: (at: CellPosition, mode: PasteMode, cell: HTMLElement | undefined) => void;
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
  /**
   * The rows of the answer, those the tree folds away among them; the rows shown when none: a
   * fold that hides the last of them makes the reading partial, one above it does not.
   */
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
  /**
   * How a paste takes its turn among the gestures of the grid (US-5740): asked while the grid is
   * busy, its plan is judged once those before it are done, on the row it was pasted on as it is
   * then — judged before, it would be refused at its confirmation (412) —, and those after it wait
   * until it is over. None, and its plan is judged at once.
   */
  readonly turns?: PasteTurns<Row> | undefined;
  /** The language of the user, which the rows duplicated are told in (`copiedBlock`). */
  readonly locale: Locale;
  /**
   * The keyboard of the grid: the cell entered, if any; and how a cell is made the active one and
   * focused, the copy a duplication wrote once shown.
   */
  readonly keyboard: {
    readonly draft: object | undefined;
    readonly moveTo: (at: CellPosition) => void;
  };
  /**
   * Whether the grid ends with its empty row (US-4450): a block pasted from it is pasted in
   * inserting under the last row shown, whatever it comes from.
   */
  readonly entry?: boolean | undefined;
}

/** The row a duplication wrote, by its key, and the column its cell is focused in. */
export interface CopyAt {
  readonly key: string;
  readonly column: string;
  /** The page shown when the answer was first seen, by its keys: another page is a new reading. */
  shown?: string;
}

/**
 * Whether an entry is open, which nothing a paste opens or focuses may take (US-5740): the cell
 * entered is the grid's own, the only one a grid with no queue has; the empty row and the
 * description hold the queue.
 */
function entryOpen(draft: object | undefined, queue: GestureQueue | undefined): boolean {
  return draft !== undefined || queue?.entering === true;
}

/**
 * The paste whose preview shows: none for a duplication, confirmed with no preview; one refused in
 * part, its preview waits for the entry opened meanwhile, whose focus it would take (US-5740).
 */
function previewed(pasting: Pasting | undefined, entering: boolean): Pasting | undefined {
  return pasting?.duplicating === true || entering ? undefined : pasting;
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
  turns,
  locale,
  keyboard: { draft, moveTo },
  entry = false,
}: GridPasteOptions<Row, Sort, Totals>) {
  const [pasting, setPasting] = useState<Pasting>();
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // A paste lost once sent: the grid is read anew, and takes no other until it is back (US-2240).
  const reading = useReadAnew(outcome);
  const queue = turns?.queue;
  const entering = entryOpen(draft, queue);
  // The rows the grid has, those folded away among them.
  const all = answered ?? rows;
  useHold(queue, pasting !== undefined || reading);
  // What the last paste applied wrote and did not write, kept until the next one.
  const [applied, setApplied] = useState<PasteReport>();
  // The menu found the clipboard refused once: it says so from then on, and names the shortcut.
  const [refused, setRefused] = useState(false);
  // The paste an answer belongs to: one abandoned, or another started, drops the answer.
  const current = useRef(0);
  const held = useHeldCommand();
  // The cell the block was pasted on, which has the focus back once the report closes.
  const origin = useRef<HTMLElement>(undefined);
  // The copy a duplication wrote, which the active cell goes to once the grid shows it.
  const copied = useRef<CopyAt>(undefined);
  const { paste } = config;
  // What the callbacks of an answer read: the state of the grid when it arrives, not when asked.
  const live = useRef({ busy, reading });
  useEffect(() => {
    live.current = { busy, reading };
  });
  // The copy a duplication wrote is the active cell, once the rows shown hold it. A copy the grid
  // does not show — a task folded, a filter — is dropped at the first page read anew that lacks it,
  // so that it does not take the focus later. So is one shown while an entry is open: the focus
  // moved, what is half typed would be written (US-5740).
  useEffect(() => {
    const copy = copied.current;
    if (copy === undefined) {
      return;
    }
    const row = rows.findIndex((each) => config.rowKey(each) === copy.key);
    const page = rows.map(config.rowKey).join();
    if (row >= 0) {
      copied.current = undefined;
      if (!entering) {
        moveTo({ row, column: copy.column });
      }
    } else if (copy.shown === undefined) {
      copy.shown = page;
    } else if (copy.shown !== page && !busy && !reading) {
      copied.current = undefined;
    }
  });
  /** Forget what was told, before a paste is asked or the report closed. */
  const forget = () => {
    copied.current = undefined;
    setOutcome(undefined);
    setApplied(undefined);
  };
  /**
   * Confirm the plan of a paste under way — the one the dialog shows, or a duplication's, which
   * shows none —: what the server wrote takes the place of what was read, the rows it did not
   * write are told, and a refusal is told.
   */
  const confirm = (under: Pasting, plan: PastePlan) => {
    if (paste === undefined) {
      return;
    }
    setPasting({ ...under, applying: true });
    const applying = paste.apply(plan);
    // A plan none of whose rows was written changed nothing: an undo asked after it is given up.
    writing?.(
      applying.then((answer) =>
        answer.kind === "done" && rowsWritten(plan, answer.data.rejected) === 0
          ? WROTE_NOTHING
          : answer,
      ),
    );
    void held(applying).then((answer) => {
      if (answer.kind === "done") {
        const { written, rejected: refused } = answer.data;
        writes.applied(written);
        if (under.focusCopy) {
          // The copy, once the grid shows it: the first row the answer wrote that was not shown.
          const shown = new Set(rows.map(config.rowKey));
          const made = written.rows.map(config.rowKey).find((key) => !shown.has(key));
          const quantity = columns.includes("quantity") ? "quantity" : labelColumn(config)?.key;
          copied.current =
            made === undefined || quantity === undefined
              ? undefined
              : { key: made, column: quantity };
        }
        // Told on the grid when rows were refused; noted in the history of the messages either way.
        setApplied({
          target: under.target,
          written: rowsWritten(plan, refused),
          rejected: refused,
          block: under.block,
        });
      }
      current.current += 1;
      setPasting(undefined);
      setOutcome(answer);
    });
  };
  // What the paste under way was asked from, kept to ask it again in another mode.
  const landing = useRef<Questioned<Row, Sort, Totals>>(undefined);
  /** Ask the server the plan of a block in a mode, from a row and the first column it fills. */
  const ask = (
    asking: NonNullable<typeof paste>,
    from: Landing<Row, Sort, Totals> | Questioned<Row, Sort, Totals>,
    mode: PasteMode,
    duplicating = false,
    focusCopy = duplicating,
  ) => {
    const { row, at, column, named, block, copied, fromEntry, among = rows } = from;
    // Rows copied from a grid of this project are copied by the service; those of another project
    // are a block of a spreadsheet, and the preview says so.
    const own = fromProject(copied, config.copied?.project_id);
    const source = copied !== undefined && own ? copied.source : undefined;
    const foreign = copied !== undefined && !own;
    current.current += 1;
    const asked = current.current;
    const target = { row: config.rowNumber?.(row) ?? at.row + 1, column };
    forget();
    const partial = narrowed === true || sorted === true || endHidden(answered, among);
    const shown =
      "shown" in from
        ? from.shown
        : pasteShown({ config, columns, heading, rows: among, partial }, at.row, block.length);
    landing.current = { ...from, shown };
    setPasting({
      block,
      mode,
      width: widest(block),
      target,
      shown: shown.columns,
      source,
      foreign,
      plan: undefined,
      applying: false,
      fromEntry,
      duplicating,
      focusCopy,
    });
    void asking
      .preview(row, named, block, shown, mode, source)
      .catch(rejectedRead)
      .then((answer) => {
        if (current.current !== asked) {
          return;
        }
        // A write of the grid begun since, or a reading anew, holds the confirmation: the preview
        // then shows, and waits as any paste does (`waiting`).
        const unsettled = live.current.busy || live.current.reading;
        if (
          answer.kind === "done" &&
          duplicating &&
          answer.data.rejected.length === 0 &&
          !unsettled
        ) {
          // Nothing is refused: the duplication is confirmed with no preview.
          confirm(
            {
              block,
              mode,
              width: widest(block),
              target,
              shown: shown.columns,
              source,
              foreign,
              plan: answer.data,
              applying: false,
              duplicating,
              focusCopy,
            },
            answer.data,
          );
        } else if (answer.kind === "done") {
          // A refusal opens the preview of the paste, as any paste shows it.
          setPasting((before) => before && { ...before, plan: answer.data, duplicating: false });
        } else {
          queue?.wroteNothing();
          setPasting(undefined);
          setOutcome(answer);
        }
      });
  };
  /**
   * Ask the plan of a block on the row it landed on, among the rows the grid has now — on the last
   * of those shown, pasted from the empty row —: whether that row is still there.
   */
  const askOn = (
    from: Landing<Row, Sort, Totals>,
    mode: PasteMode,
    cell: HTMLElement | undefined,
  ): boolean => {
    const landed =
      from.fromEntry === true
        ? landedAt(config, rows, { ...from.at, row: rows.length - 1 })
        : landedOn(config, rows, all, from.row, from.at.column);
    if (paste === undefined || landed === undefined) {
      return false;
    }
    origin.current = cell;
    ask(paste, { ...from, ...landed }, mode);
    return true;
  };
  // As last rendered: what a paste that waited its turn is asked by, and how it takes it, the
  // clipboard having been read since the menu asked for it.
  const latest = useRef({ askOn, turns });
  useLayoutEffect(() => {
    latest.current = { askOn, turns };
  });
  /** Ask the plan of a block, in its turn where the grid has a queue. */
  const land = (
    from: Landing<Row, Sort, Totals>,
    mode: PasteMode,
    cell: HTMLElement | undefined,
  ) => {
    const now = latest.current;
    if (now.turns === undefined) {
      now.askOn(from, mode, cell);
    } else {
      now.turns.land(from.row, () => latest.current.askOn(from, mode, cell));
    }
  };
  // The cell pasted on is the one that holds the focus in this grid; an entry under way holds
  // it in its field, which has no position, and keeps what is pasted for itself. Pasted from the
  // empty row, it lands on the last row shown, in inserting; in a grid with no row it lands
  // nowhere, and the empty row says it waits for a first task (`EntryRow`).
  const onPaste = (event: ClipboardEvent) => {
    const focused = scroller.current?.ownerDocument.activeElement ?? null;
    const within = scroller.current?.contains(focused) === true;
    const pasted = pastedOn(within ? positionOf(focused) : undefined, rows.length, entry, config);
    const landed = landedAt(config, rows, pasted.at);
    if (paste === undefined || landed === undefined) {
      return;
    }
    event.preventDefault();
    const text = event.clipboardData?.getData("text/plain") ?? "";
    if (text === "") {
      return;
    }
    const block = readBlock(text);
    const copied = readSource(event.clipboardData?.getData("text/html") ?? "");
    land(
      { ...landed, block, copied, fromEntry: pasted.inserting },
      modeOf(pasted.inserting, copied, config.copied?.project_id),
      focused instanceof HTMLElement ? focused : undefined,
    );
  };

  /** « Coller en insérant » and « Coller en remplaçant »: the clipboard read, the mode named. */
  const fromMenu = (at: CellPosition, mode: PasteMode, cell: HTMLElement | undefined) => {
    const landed = landedAt(config, rows, at);
    if (paste === undefined || landed === undefined || (reading && turns === undefined)) {
      return;
    }
    // A paste started while the clipboard is read — another preview opened, applied or closed —
    // makes the lines captured above old: the answer is dropped, as those of the server are.
    const asked = current.current;
    readClipboard().then(
      ({ text, html }) => {
        // An empty clipboard has nothing to preview: nothing opens, nothing is written, and the
        // menu, closed by the choice, says nothing (the criterion asks for no message).
        if (text !== "" && current.current === asked) {
          land({ ...landed, block: readBlock(text), copied: readSource(html) }, mode, cell);
        }
      },
      () => {
        // Whatever the reason of the rejection — permission denied, no focus, no secure context —
        // the entries are greyed for the life of the grid, as « Copier » is (`useGridCopy`): the
        // menu then names Ctrl+V, which the browser never refuses.
        setRefused(true);
      },
    );
  };

  // The event is heard on the document, where the browser lets it bubble whatever node the
  // caret was left in; the handler of the render is the one that runs, through a ref.
  const handler = useRef<(event: ClipboardEvent) => void>(undefined);
  useEffect(() => {
    // A paste lost once sent: the grid takes no other until it is read anew (US-2240), unless that
    // one waits its turn.
    handler.current = reading && turns === undefined ? undefined : onPaste;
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
    if (pasting === undefined || plan === undefined || pasting.applying || reading || busy) {
      return;
    }
    confirm(pasting, plan);
  };

  /**
   * Duplicate rows (US-4000): they are the source of a paste in inserting, its target the last of
   * them, and the clipboard is not touched. The plan is confirmed with no preview where it refuses
   * nothing; otherwise the preview of the paste opens. The copy takes the active cell, in the
   * quantity where the grid shows it.
   */
  const duplicate: Duplicate<Row> = (acted, cell) => {
    // Another paste, a write of the grid or a reading anew under way: the gesture is told busy —
    // unless the gestures take their turn, this one having taken its own.
    if (reading || pasting !== undefined || (busy && turns === undefined)) {
      return "busy";
    }
    const last = acted.at(-1);
    const from = config.copied;
    const label = labelColumn(config);
    const landed =
      label === undefined || last === undefined
        ? undefined
        : landedOn(config, rows, all, last, label.key);
    if (paste === undefined || landed === undefined || from === undefined) {
      return undefined;
    }
    const copied: CopiedSource = {
      project: from.project_id,
      source: {
        revision_id: from.revision_id,
        structure_id: from.structure_id,
        node_ids: acted.map(config.rowKey),
      },
    };
    origin.current = cell;
    ask(
      paste,
      { ...landed, block: copiedBlock({ config, columns, heading, locale }, acted), copied },
      "insert",
      true,
    );
    return undefined;
  };

  return {
    /** Duplicate rows by a paste in inserting; none for a grid that cannot paste or copy. */
    duplicate: paste === undefined || config.copied === undefined ? undefined : duplicate,
    /** The paste of the menu of a cell; none for a grid that takes no paste. */
    menu:
      paste === undefined
        ? undefined
        : ({ unavailable: refused || !clipboardReadable(), paste: fromMenu } satisfies MenuPaste),
    pasting: previewed(pasting, entering),
    /** Whether the paste shown waits for another write of the grid before it may be applied. */
    waiting: (busy || reading) && pasting?.applying !== true,
    outcome,
    /** Whether the grid is read anew after a paste lost once sent (US-2240). */
    reading,
    /** What the last paste applied wrote and did not write. */
    applied,
    apply,
    /**
     * Judge the block anew in another mode: the preview is asked again, from the same cell, and
     * nothing is written. Not while the plan is being applied.
     */
    choose: (mode: PasteMode) => {
      const from = landing.current;
      if (paste !== undefined && from !== undefined && pasting?.applying === false) {
        ask(paste, from, mode, false, pasting.focusCopy);
      }
    },
    /** Abandon the paste shown, before it is applied: nothing more is asked, nothing written. */
    abandon: () => {
      if (pasting?.applying !== true) {
        current.current += 1;
        setPasting(undefined);
        queue?.wroteNothing();
      }
    },
    /** Give the focus back to the cell the block was pasted on, once the report closed. */
    refocus: () => {
      origin.current?.focus({ preventScroll: true });
    },
    /** Forget what was told: the refusal of a paste, or the rows one applied did not write. */
    clear: () => {
      forget();
    },
  };
}
