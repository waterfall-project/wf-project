// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Rows copied from a grid, for a spreadsheet and for a grid (US-3980, WF-IHM-0180, EP-31 decision
 * 7). The clipboard receives two forms: a text of tab-separated values, which every spreadsheet
 * reads, and a table of HTML, which the spreadsheets prefer and which carries in an attribute the
 * source of the rows — the project, the revision, the structure, the nodes copied in their order —
 * (`SOURCE_ATTRIBUTE`): a paste in a grid reads it back (`readSource`, US-3990), a spreadsheet
 * ignores it. Both hold the rows selected the grid shows, in the order shown — the subordinates
 * folded under a summary are not in them, being shown nowhere, but the source names the summary,
 * whose copy in a grid carries them —, and the columns shown that the contract names, in their
 * order on the screen, under their headers as displayed, in the language of the user: what a paste
 * in the grid recognises (`pasteShown`, US-3970). The handles, the marks and the Gantt, which the
 * contract does not name, are left out.
 *
 * A value is written as the cell shows it, as one types it in the language of the user: a number
 * with the decimal separator of the language and no separator of thousands, an amount without the
 * symbol of its currency, a percentage with its sign, a date in its short form, a mode by its name,
 * a duration with the suffix of its unit (`GridColumn.text`) — a spreadsheet set to that language
 * reads the numbers as numbers and the dates as dates, and a paste in the grid reads each cell as
 * the same text typed (US-3960).
 *
 * Ctrl+C, or Cmd+C, writes them at the event `copy`, heard on the document — the browser hands it
 * the clipboard without any permission, and sends it with no text selected once `beforecopy` is
 * prevented —, when the focus is on a cell of the grid: the rows
 * selected, or, none selected, the value of the cell alone, without its header, as MS Project does.
 * An entry under way holds the focus in its field, which has no position, and keeps Ctrl+C for
 * itself. « Copier » in the menu of a cell writes the rows it acts on — the selection its row
 * stands in, or the row alone — by `navigator.clipboard`, which only a secure context gives:
 * without it, or refused once, the entry says so and names the shortcut. A grid without `copied`
 * in its configuration copies nothing: Ctrl+C is the browser's.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { type RefObject, useEffect, useRef, useState } from "react";

import { shortcutKeys } from "@/components/commands/shortcuts";
import type { components } from "@/api/generated/schema";
import { editableDecimal, editablePercent, formatPlanningDate } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";
import { isUuid } from "@/navigation/context";

import {
  type CellFormat,
  type CellValue,
  type GridColumn,
  type GridConfig,
  type PastedBlock,
  ROW_NUMBER_KEY,
} from "./columns";
import { positionOf } from "./grid-keyboard";

/** The rows copied from a grid, as the contract names them for a paste (`PastePreview.source`). */
type PasteSource = components["schemas"]["PasteSource"];

/** The keys that copy, as `aria-keyshortcuts` names them: Ctrl, or Cmd on a Mac. */
export const COPY_KEYS = shortcutKeys("copy");

/** The attribute of the table copied that holds its source: a grid reads it, a spreadsheet not. */
export const SOURCE_ATTRIBUTE = "data-waterfall-source";

/** A source read back from a clipboard: the project of the rows, and what the contract names. */
export interface CopiedSource {
  readonly project: string;
  readonly source: PasteSource;
}

/** The two forms of the rows copied: the text of a spreadsheet, and the table that names them. */
export interface CopiedRows {
  readonly text: string;
  readonly html: string;
}

/** The text of a value, as the cell shows it and one types it, by the format of its column. */
function formatted(format: CellFormat, value: string, locale: Locale): string {
  switch (format) {
    case "money":
    case "decimal":
      return editableDecimal(value, locale);
    case "percent":
      return `${editablePercent(value, locale)}%`;
    case "date":
      return formatPlanningDate(value, locale, "short");
    case "text":
      return value;
  }
}

/**
 * The text a copy writes of the cell of a row in a column: its own (`GridColumn.text`), or its
 * value formatted as one types it; nothing for no value.
 */
export function cellText<Row, Sort extends string, Totals>(
  column: GridColumn<Row, Sort, Totals>,
  row: Row,
  locale: Locale,
): string {
  if (column.text !== undefined) {
    return column.text(row);
  }
  const value: CellValue = column.value(row);
  return value === null || value === undefined ? "" : formatted(column.format, value, locale);
}

/** What a grid shows rows copied by: its columns shown, in their order, and their headers. */
export interface CopiedGrid<Row, Sort extends string, Totals> {
  readonly config: GridConfig<Row, Sort, Totals>;
  /** The keys of the columns shown, in their order on the screen. */
  readonly columns: readonly string[];
  /** The header of a column as the grid displays it. */
  readonly heading: (column: GridColumn<Row, Sort, Totals>) => string;
  readonly locale: Locale;
}

/**
 * The block of rows copied: the headers of the columns shown that the contract names, then a row of
 * their cells for each row, in the order given.
 */
export function copiedBlock<Row, Sort extends string, Totals>(
  grid: CopiedGrid<Row, Sort, Totals>,
  rows: readonly Row[],
): PastedBlock {
  const columns = grid.columns.flatMap((key) => {
    const column = grid.config.columns.find((configured) => configured.key === key);
    return column?.contract === undefined ? [] : [column];
  });
  return [
    columns.map(grid.heading),
    ...rows.map((row) => columns.map((column) => cellText(column, row, grid.locale))),
  ];
}

/**
 * A cell as a spreadsheet writes it: quoted, its quotes doubled, when it holds a tab, a line end or
 * a quote.
 */
function quoted(cell: string): string {
  return /[\t\r\n"]/.test(cell) ? `"${cell.replaceAll('"', '""')}"` : cell;
}

/**
 * A block as tab-separated values, each row ended, as a spreadsheet copies it and `readBlock` reads
 * it back.
 */
export function tabbed(block: PastedBlock): string {
  return block.map((row) => `${row.map(quoted).join("\t")}\n`).join("");
}

/** A text escaped for the content of an element of HTML, or the value of an attribute. */
function escaped(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

/**
 * A block as a table of HTML, its first row the headers, carrying the source of its rows in an
 * attribute.
 */
export function tableOf(block: PastedBlock, source: CopiedSource): string {
  const [headers = [], ...rows] = block;
  const named = JSON.stringify({ project_id: source.project, ...source.source });
  const line = (cells: readonly string[], tag: "th" | "td") =>
    `<tr>${cells.map((cell) => `<${tag}>${escaped(cell)}</${tag}>`).join("")}</tr>`;
  return [
    `<table ${SOURCE_ATTRIBUTE}="${escaped(named)}">`,
    `<thead>${line(headers, "th")}</thead>`,
    `<tbody>${rows.map((row) => line(row, "td")).join("")}</tbody>`,
    "</table>",
  ].join("");
}

/** Whether a value is an identifier the API takes. */
function uuid(value: unknown): value is string {
  return typeof value === "string" && isUuid(value);
}

/**
 * The source the table of a clipboard carries, if it is one a grid copied: its project, its
 * revision, its structure and its nodes, each an identifier, one node at least; none for any other
 * HTML — a spreadsheet's —, or a source altered.
 */
export function readSource(html: string): CopiedSource | undefined {
  const named = new DOMParser()
    .parseFromString(html, "text/html")
    .querySelector(`[${SOURCE_ATTRIBUTE}]`)
    ?.getAttribute(SOURCE_ATTRIBUTE);
  let read: unknown;
  try {
    read = JSON.parse(named ?? "");
  } catch {
    return undefined;
  }
  if (typeof read !== "object" || read === null) {
    return undefined;
  }
  const { project_id, revision_id, structure_id, node_ids } = read as Record<string, unknown>;
  const nodes = Array.isArray(node_ids) ? (node_ids as unknown[]) : [];
  return uuid(project_id) &&
    uuid(revision_id) &&
    uuid(structure_id) &&
    nodes.length > 0 &&
    nodes.every(uuid)
    ? { project: project_id, source: { revision_id, structure_id, node_ids: nodes } }
    : undefined;
}

/** Whether the browser gives the clipboard to a script: in a secure context alone (HTTPS). */
function clipboardWritable(): boolean {
  const { clipboard } = navigator as { readonly clipboard?: Clipboard };
  return "ClipboardItem" in globalThis && typeof clipboard?.write === "function";
}

/** What the menu of a cell copies: the rows acted on from a row, and whether it can. */
export interface MenuCopy {
  /** Whether the browser does not give the clipboard to the menu, which then names Ctrl+C. */
  readonly unavailable: boolean;
  /** Copy the rows acted on from the row at an index — its selection, or the row alone. */
  readonly copy: (index: number) => void;
}

/** What rows copied from a grid are taken from. */
export interface GridCopyOptions<
  Row extends RowData,
  Sort extends string,
  Totals,
> extends CopiedGrid<Row, Sort, Totals> {
  /** The rows shown, in their order. */
  readonly rows: readonly Row[];
  /** The rows selected, in the order shown; none, and Ctrl+C copies the value of the cell. */
  readonly selected: readonly Row[];
  /** The rows acted on from the row at an index: the selection it stands in, or the row alone. */
  readonly acted: (index: number) => readonly Row[];
  /** The element the grid scrolls in: Ctrl+C is taken only when a cell within it has the focus. */
  readonly scroller: RefObject<HTMLElement | null>;
}

/**
 * Copy the rows of a grid at Ctrl+C and from the menu of a cell; none for a grid without `copied`.
 */
export function useGridCopy<Row extends RowData, Sort extends string, Totals>(
  options: GridCopyOptions<Row, Sort, Totals>,
): MenuCopy | undefined {
  const { config, rows, selected, acted, scroller, locale } = options;
  const from = config.copied;
  // The menu found the clipboard refused once: it says so from then on, and names the shortcut.
  const [refused, setRefused] = useState(false);
  /** The two forms of rows copied, their source named. */
  const copiedRows = (copied: readonly Row[]): CopiedRows | undefined => {
    const [first] = copied;
    if (from === undefined || first === undefined) {
      return undefined;
    }
    const block = copiedBlock(options, copied);
    const source = {
      project: from.project_id,
      source: {
        revision_id: from.revision_id,
        structure_id: from.structure_id,
        node_ids: copied.map(config.rowKey),
      },
    };
    return { text: tabbed(block), html: tableOf(block, source) };
  };
  /** The value of a cell alone, without its header: its number, for the cell of a row number. */
  const valueAt = (index: number, key: string): string | undefined => {
    const row = rows[index];
    const column = config.columns.find((each) => each.key === key);
    if (row === undefined) {
      return undefined;
    }
    if (column === undefined) {
      return key === ROW_NUMBER_KEY ? String(config.rowNumber?.(row) ?? index + 1) : undefined;
    }
    return quoted(cellText(column, row, locale));
  };
  /**
   * What Ctrl+C copies now: the rows selected, or the value of the cell that has the focus in the
   * grid; nothing when the focus is elsewhere — in the field of an entry, out of the grid.
   */
  const copiedNow = (): Partial<CopiedRows> | undefined => {
    const focused = scroller.current?.ownerDocument.activeElement ?? null;
    const at = scroller.current?.contains(focused) === true ? positionOf(focused) : undefined;
    if (at === undefined) {
      return undefined;
    }
    const value = valueAt(at.row, at.column);
    return copiedRows(selected) ?? (value === undefined ? undefined : { text: value });
  };
  const onCopy = (event: ClipboardEvent) => {
    const copied = copiedNow();
    const data = event.clipboardData;
    if (copied === undefined || data === null) {
      return;
    }
    data.setData("text/plain", copied.text ?? "");
    if (copied.html !== undefined) {
      data.setData("text/html", copied.html);
    }
    event.preventDefault();
  };
  // Heard on the document, as the paste is; the handler of the render runs, through a ref.
  const handler = useRef<(event: ClipboardEvent) => void>(undefined);
  const taken = useRef<() => boolean>(() => false);
  useEffect(() => {
    handler.current = onCopy;
    taken.current = () => copiedNow() !== undefined;
  });
  useEffect(() => {
    if (from === undefined) {
      return undefined;
    }
    const listen = (event: ClipboardEvent) => handler.current?.(event);
    // Chromium and WebKit send `copy` only where something is selected in the page, or where
    // `beforecopy` was prevented: the grid prevents it when it takes the copy, a cell having the
    // focus and no text selected.
    const before = (event: Event) => {
      if (taken.current()) {
        event.preventDefault();
      }
    };
    document.addEventListener("beforecopy", before);
    document.addEventListener("copy", listen);
    return () => {
      document.removeEventListener("beforecopy", before);
      document.removeEventListener("copy", listen);
    };
  }, [from]);
  if (from === undefined) {
    return undefined;
  }
  return {
    unavailable: refused || !clipboardWritable(),
    copy: (index) => {
      const copied = copiedRows(acted(index));
      if (copied === undefined || !clipboardWritable()) {
        return;
      }
      const item = new ClipboardItem({
        "text/plain": new Blob([copied.text], { type: "text/plain" }),
        "text/html": new Blob([copied.html], { type: "text/html" }),
      });
      void navigator.clipboard.write([item]).catch(() => {
        setRefused(true);
      });
    },
  };
}
