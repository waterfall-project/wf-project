// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The small parts of a dense grid (`dense-grid.tsx`): the spacer of the rows not rendered, what the
 * cells of the body are doing, whether the grid is busy, the name of a grid among several on its
 * screen, what a paste tells above the grid, and what holds the grid.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { useRouter } from "next/navigation";
import { type ReactNode, useMemo } from "react";

import { OutcomeNotice } from "@/components/commands/outcome-notice";

import type { RowSelection } from "./row-selection";
import {
  type GridColumn,
  type GridConfig,
  type GridName,
  labelColumn,
  type RowDifference,
  shownDifference,
} from "./columns";
import { type RunEnd } from "./folded-runs";
import { configColumn, type GridTable } from "./grid-table";
import { refreshPage } from "./page-reading";
import { pinningOf } from "./pinning";
import type { ComparedTotals } from "./totals-row";
import type { ComputedColumn } from "./computed-cell";
import type { CellDraft, CellPosition, CellRefusal } from "./grid-keyboard";
import type { useGridPaste } from "./paste";
import { PasteAppliedNotice, PasteDialog } from "./paste-dialog";
import type { CellWrites } from "./cell-writes";
import type { MenuRows, UndoControl } from "./undo-commands";

/** A spacer for the rows not rendered, before or after those in view. */
export function Spacer({ height, span }: { readonly height: number; readonly span: number }) {
  return height > 0 ? (
    <tr aria-hidden="true">
      <td colSpan={span} style={{ height }} className="p-0" />
    </tr>
  ) : null;
}

/**
 * Whether the grid is busy: reading a sort or a search anew, or a command of its screen waiting.
 */
export function gridBusy(
  reading: boolean,
  commands: { readonly busy: boolean },
  undo: UndoControl | undefined,
  lost = false,
): boolean {
  return reading || lost || commands.busy || undo?.busy === true;
}

/**
 * The name of a grid among several on its screen — one that writes the address under its own
 * names —, which names its search and its menu of the columns; none for a grid alone.
 */
export function sharedName(
  config: { readonly address?: unknown; readonly name: GridName },
  named: (name: GridName) => string,
): string | undefined {
  return config.address === undefined ? undefined : named(config.name);
}

/**
 * What a screen puts around a grid: given the rows it shows, the grid, the row of its active cell,
 * and the difference the grid marks on a row, of the columns it shows (`shownDifference`).
 */
export type GridAround<Row> = (
  rows: readonly Row[],
  grid: ReactNode,
  active: Row | undefined,
  difference: (row: Row) => RowDifference | null | undefined,
) => ReactNode;

/**
 * The difference a grid marks on a row, of the columns it shows: the same function while its
 * configuration and its columns shown are the same, so that what is laid out by it is not laid out
 * again at each render.
 */
export function useShownDifference<Row extends RowData, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  table: GridTable<Row>,
): (row: Row) => RowDifference | null | undefined {
  const shown = table
    .getVisibleLeafColumns()
    .map(({ id }) => id)
    .join("\n");
  return useMemo(() => {
    const columns = shown.split("\n").map((id) => ({ id }));
    return (row: Row) => shownDifference(config, row, columns);
  }, [config, shown]);
}

/**
 * The grid, held by what its screen puts around it, if anything: given the rows it shows and the
 * row of its active cell.
 */
export function held<Row>(
  grid: ReactNode,
  rows: readonly Row[],
  around: GridAround<Row> | undefined,
  active: Row | undefined,
  difference: (row: Row) => RowDifference | null | undefined,
): ReactNode {
  return around === undefined ? grid : around(rows, grid, active, difference);
}

/** Whether the server computes the cell of a column in a row. */
export function computedIn<Row extends RowData, Sort extends string, Totals>(
  column: GridColumn<Row, Sort, Totals> | undefined,
  row: Row,
): column is ComputedColumn<Row, Sort, Totals> {
  return column?.computed?.in(row) === true;
}

/** What the cells of the body are doing: the active one, the one entered, the refusal shown. */
export interface CellStates<Row extends RowData, Sort extends string, Totals> {
  readonly cursor: CellPosition;
  readonly draft: CellDraft | undefined;
  readonly refusal: CellRefusal;
  /** What a cell under way shows, by the key of its row and its column, if it is. */
  readonly pending: (row: string, column: string) => string | undefined;
  /** The identifier of the refusal told of the write of a cell, by its row and column, if any. */
  readonly writeRefusal: (row: string, column: string) => string | undefined;
  /** The entry of the cell entered. */
  readonly editor: (draft: CellDraft, column: GridColumn<Row, Sort, Totals>) => ReactNode;
  /** Close the refusal from the keyboard, the focus back on its cell. */
  readonly closeRefusal: () => void;
  /** Close the refusal, the focus gone elsewhere. */
  readonly dismissRefusal: () => void;
  /** Whether the cells have a menu, which they announce. */
  readonly menu: boolean;
  /** The keys of the folding a row that folds tells, as far as they reach; none, none told. */
  readonly foldKeys: string | undefined;
  /** The selection of the rows, whose handles are the cells of the row numbers. */
  readonly selection: RowSelection<unknown>;
  /** The name of the handle of the row of a number, and the identifier of what describes it. */
  readonly handle: {
    readonly name: (number: number) => string;
    readonly hint: string;
  };
}

/** The writes of a grid, keeping shown the rows they write (`keepShown`, by their keys). */
export function keepingWrites<Row, Totals>(
  writes: CellWrites<Row, Totals>,
  rowKey: (row: Row) => string,
  keepShown: (keys: readonly string[]) => void,
): CellWrites<Row, Totals> {
  return {
    ...writes,
    write: (write) => {
      keepShown([rowKey(write.row)]);
      writes.write(write);
    },
    applied: (written) => {
      keepShown(written.rows.map(rowKey));
      writes.applied(written);
    },
  };
}

/** The control of undo and redo, keeping shown the rows `keys` says before it asks the server. */
export function keepingUndo(
  control: UndoControl | undefined,
  keys: () => readonly string[],
  keepShown: (keys: readonly string[]) => void,
): UndoControl | undefined {
  return control === undefined
    ? undefined
    : {
        ...control,
        press: (command) => {
          keepShown(keys());
          control.press(command);
        },
      };
}

/**
 * How a grid reads anew once its writes answered (`CellRules.reread`): compared to a base, whose
 * marks no write answers (US-2340), its comparison alone where its screen carries that reading
 * (`readWritten`, US-5430), its page whole by `router.refresh` elsewhere — the remaining to
 * commit —; out of a comparison, never — the answers alone, as EP-02 has it.
 */
export function useComparedReread(
  comparing: boolean | undefined,
  readWritten: (() => void) | undefined,
): (() => void) | undefined {
  const router = useRouter();
  return comparing === true
    ? (readWritten ??
        (() => {
          refreshPage(router, "otherScreen");
        }))
    : undefined;
}

/**
 * The totals of the base and their difference, as the totals row says them: none out of a
 * comparison, and none once a write answered the totals — those the base and the difference were
 * read with are no longer the totals shown, and the page read anew, which takes the place of the
 * totals written (`askedAnew`, `reread`), brings the three together; until it does, the row says
 * the figures of the answer alone.
 */
export function comparedTotals<Totals>(
  comparison: { readonly base: Totals; readonly delta: Totals } | undefined,
  written: Totals | undefined,
  caption: (totals: Totals) => string,
): ComparedTotals<Totals> | undefined {
  return comparison === undefined || written !== undefined ? undefined : { ...comparison, caption };
}

/**
 * The columns pinned at the end that the row of a run folded away leaves a cell, and what each
 * draws.
 */
export function runEnds<Row extends RowData, Sort extends string, Totals>(
  table: GridTable<Row>,
  config: GridConfig<Row, Sort, Totals>,
  before: number,
): RunEnd[] {
  return table.getEndVisibleLeafColumns().map((column) => ({
    id: column.id,
    pinning: pinningOf(table, column.id, "z-10"),
    content: configColumn(config, column.id)?.runCell?.(before) ?? null,
  }));
}

/**
 * The description of the cell of a row, by its key, in a column, where a command was refused at
 * that row: its label is marked, and described by the refusal.
 */
export function commandRefusal<Row, Sort extends string, Totals>(
  refused: { readonly row: Row; readonly described: string } | undefined,
  config: GridConfig<Row, Sort, Totals>,
  row: string,
  column: string,
): string | undefined {
  return refused !== undefined &&
    column === labelColumn(config)?.key &&
    row === config.rowKey(refused.row)
    ? refused.described
    : undefined;
}

/** How the menu of a cell finds its row again among the rows rendered, by its key (`MenuRows`). */
export function menuRowsOf<Row>(
  model: readonly { readonly original: Row }[],
  rowKey: (row: Row) => string,
): MenuRows {
  return {
    keyOf: (index) => {
      const row = model[index]?.original;
      return row === undefined ? undefined : rowKey(row);
    },
    indexOf: (key) => {
      const found = model.findIndex((each) => rowKey(each.original) === key);
      return found < 0 ? undefined : found;
    },
  };
}

/** What a paste of the grid tells above it, as `useGridPaste` holds it. */
type PasteTold = Pick<
  ReturnType<typeof useGridPaste>,
  | "outcome"
  | "reading"
  | "clear"
  | "applied"
  | "pasting"
  | "waiting"
  | "apply"
  | "abandon"
  | "choose"
  | "refocus"
>;

/**
 * What a paste tells above the grid: its refusal, what the commands of the screen put around the
 * grid, what the last paste applied did not write, and the preview of the paste under way; the
 * focus back on the active cell once a notice is dismissed.
 */
export function PasteNotices({
  paste,
  around,
  lines,
  refocus,
}: {
  readonly paste: PasteTold;
  readonly around: ReactNode;
  /** Whether the paste creates lines rather than tasks (`GridConfig.creates`). */
  readonly lines: boolean;
  readonly refocus: () => void;
}) {
  return (
    <>
      <OutcomeNotice
        outcome={paste.outcome}
        reading={paste.reading}
        onClear={paste.clear}
        onDismissed={refocus}
        dismissible
      />
      {around}
      <PasteAppliedNotice applied={paste.applied} onClear={paste.clear} onDismissed={refocus} />
      {paste.pasting === undefined ? null : (
        <PasteDialog
          pasting={paste.pasting}
          waiting={paste.waiting}
          lines={lines}
          onApply={paste.apply}
          onAbandon={paste.abandon}
          onMode={paste.choose}
          onClosed={paste.refocus}
        />
      )}
    </>
  );
}

/**
 * The main button of the bar for the active row: none on the empty row at the end of a grid with
 * rows (US-4450), which is no row and acts on none; the first task, in a grid with none.
 */
export function barOf(
  commands: { readonly bar: (index: number) => ReactNode },
  entry: boolean,
  rows: number,
  active: number,
): ReactNode {
  return entry && rows > 0 && active === rows ? null : commands.bar(active);
}
