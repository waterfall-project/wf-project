// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A header of a dense grid: the heading of its column, from the catalogue — or, in a narrow
 * column, the icon that stands for it, named by it —; the Σ that marks a column the server
 * computes whole (WF-IHM-0030), as each of its cells bears it; the sort, when the server sorts
 * it — a button; `aria-sort` on the column sorted, and on it alone —; and the handle that widens
 * it, by the pointer or by the arrows of the keyboard, a separator whose value is the width. The
 * column pinned at the end, the Gantt, has none: the separator of the panes sets its width, over
 * the whole height of the grid (US-3730); Shift and the arrows on its header still move it, up to
 * the room of the frame less the columns pinned at the start (US-0530) and the widest column
 * between, where an active cell shows (`endMaxOf`). Each changes a display preference alone,
 * never a task (WF-PLA-0090).
 *
 * The column that takes the rest of the card (`table-width.ts`, #3075) shows wider than its width
 * chosen when the others leave it more: its handle announces the width it shows, drags or steps
 * from its visible edge, and goes no narrower than what the others leave it — its least there —, so
 * that its edge follows the pointer and the width written is the one seen; a step that would change
 * nothing seen writes nothing.
 *
 * The header is a row of the grid, which its arrows move along (`useGridKeyboard`): the active one
 * is the one stop of the grid in the order of tabulation, its button and handle out of it
 * (WF-IHM-0100, #182). Enter or Space on it sorts its column, as its button does; Shift and the
 * left or right arrow narrow or widen it, as its handle does.
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  type KeyboardEvent,
  type PointerEvent,
  type ReactElement,
  type ReactNode,
  useId,
  useRef,
} from "react";

import { pressedKeys, pressesKey, shortcutKeys } from "@/components/commands/shortcuts";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { ComputedMark } from "@/components/computed-mark";
import { Checkbox } from "@/components/ui/checkbox";
import { TableHead } from "@/components/ui/table";
import { cn } from "@/components/ui/utils";

import {
  alignment,
  boundedWidth,
  DIFF_MARK_KEY,
  type GridColumn,
  headingOf,
  MIN_WIDTH,
  RESIZE_STEP,
  widestOf,
} from "./columns";
import type { CellPosition } from "./grid-keyboard";
import type { GridHeader, GridTable } from "./grid-table";
import type { Pinning } from "./pinning";

/** The value of `aria-sort` for each state of the sort of a column. */
const ARIA_SORT = { asc: "ascending", desc: "descending" } as const;

/** What a header reads of its column: whether the server computes it whole, not its rows. */
type HeaderColumn = Pick<
  GridColumn<unknown, string, unknown>,
  "label" | "format" | "align" | "icon" | "axis" | "corner" | "help" | "helpValues" | "titled"
> & {
  readonly computed?: { readonly whole: boolean };
};

/** What a header shows, and where. */
export interface HeaderCellProps<Row extends RowData> {
  readonly table: GridTable<Row>;
  readonly header: GridHeader<Row>;
  /** The column of the configuration; none for the row numbers. */
  readonly column: HeaderColumn | undefined;
  /** The classes that pin it, and its offset from the start or from the end. */
  readonly pinning: Pinning;
  /** Its place in the grid, in the row of the header. */
  readonly position: CellPosition;
  /** Whether it is the active cell of the grid, the one stop of the tabulation. */
  readonly active: boolean;
  /**
   * For the header of the handles of a grid whose rows are picked one by one: whether all the rows
   * shown are selected, some, or none, and the box that selects all of them or lifts the selection.
   */
  readonly selectAll?: SelectAll | undefined;
  /**
   * For the column that takes the rest of the card: what the other columns leave it, once the room
   * of the frame is known (`restOf`); none for the others.
   */
  readonly rest?: number | undefined;
}

/** The box of the header of the handles: all the rows shown, some, or none, selected. */
export interface SelectAll {
  readonly state: "all" | "some" | "none";
  readonly toggle: () => void;
  /** Whether there is no row to select: the box is unavailable. */
  readonly disabled: boolean;
}

/** The box that selects all the rows shown, mixed when only some are. */
function SelectAllBox({ all, described }: { readonly all: SelectAll; readonly described: string }) {
  const t = useTranslations("grid.selection");
  const checked = { all: true, some: "indeterminate", none: false } as const;
  return (
    <Checkbox
      aria-label={t("all")}
      aria-describedby={described}
      checked={checked[all.state]}
      disabled={all.disabled}
      tabIndex={-1}
      onCheckedChange={all.toggle}
      className="size-3.5 align-middle"
    />
  );
}

/** The icon of the state of the sort of a column. */
function SortIcon({ state }: { readonly state: false | "asc" | "desc" }) {
  if (state === "asc") {
    return <ArrowUp aria-hidden="true" className="size-3 shrink-0" />;
  }
  if (state === "desc") {
    return <ArrowDown aria-hidden="true" className="size-3 shrink-0" />;
  }
  return <ArrowUpDown aria-hidden="true" className="size-3 shrink-0 opacity-50" />;
}

/** Whether a column is pinned at the end, its handle on its left edge. */
function endPinned<Row extends RowData>(header: GridHeader<Row>): boolean {
  return header.column.getIsPinned() === "end";
}

/** Whether a column has a handle of its own in its header: not the one pinned at the end. */
function hasHandle<Row extends RowData>(header: GridHeader<Row>): boolean {
  return header.column.getCanResize() && !endPinned(header);
}

/** The width chosen for a column, the width it shows, and the narrowest its handle takes it to. */
interface Span {
  readonly chosen: number;
  readonly shown: number;
  readonly least: number;
}

/**
 * The span of a column: its width chosen, at least `MIN_WIDTH`; for the column that takes the rest
 * of the card, at least what the others leave it, which it shows when that is wider.
 */
function spanOf<Row extends RowData>(header: GridHeader<Row>, rest: number | undefined): Span {
  const least = Math.max(MIN_WIDTH, rest ?? MIN_WIDTH);
  const chosen = Math.max(header.getSize(), MIN_WIDTH);
  return { chosen, shown: Math.max(chosen, least), least };
}

/**
 * Give a column a width, within its bounds: never under its least, never over its widest; nothing
 * when the width it would show is the one it shows.
 */
function sizeTo<Row extends RowData>(
  table: GridTable<Row>,
  header: GridHeader<Row>,
  span: Span,
  width: number,
): void {
  const bounded = boundedWidth(width, span.least, widestOf(header.column));
  if (Math.max(bounded, span.least) === span.shown) {
    return;
  }
  table.setColumnSizing((sizing) => ({ ...sizing, [header.column.id]: bounded }));
}

/**
 * Narrow or widen a column by a step of the keyboard, within its bounds, for the left or the
 * right arrow — the left one widening the column pinned at the end, whose handle is on its left
 * edge: whether the key was one of them.
 */
function resizeBy<Row extends RowData>(
  table: GridTable<Row>,
  header: GridHeader<Row>,
  span: Span,
  key: string,
): boolean {
  if (!pressesKey("resizeColumn", key)) {
    return false;
  }
  // The register's first arrow narrows, its second widens: Shift+ArrowLeft, Shift+ArrowRight.
  const step = key === pressedKeys("resizeColumn")[0] ? -RESIZE_STEP : RESIZE_STEP;
  sizeTo(table, header, span, span.shown + (endPinned(header) ? -step : step));
  return true;
}

/**
 * The drag of the handle of the column that takes the rest, from the width it shows: it widens by
 * as much as the pointer goes right of where it was pressed. The pointer is captured, so that the
 * drag goes on over the rows.
 */
function useHandleDrag<Row extends RowData>(
  table: GridTable<Row>,
  header: GridHeader<Row>,
  span: Span,
) {
  const from = useRef<{ readonly x: number; readonly width: number } | undefined>(undefined);
  return {
    onPointerDown: (event: PointerEvent<HTMLElement>) => {
      if (event.button !== 0) {
        return;
      }
      event.currentTarget.setPointerCapture(event.pointerId);
      event.currentTarget.focus({ preventScroll: true });
      from.current = { x: event.clientX, width: span.shown };
      event.preventDefault();
    },
    onPointerMove: (event: PointerEvent<HTMLElement>) => {
      const start = from.current;
      if (start !== undefined) {
        sizeTo(table, header, span, start.width + (event.clientX - start.x));
      }
    },
    onPointerUp: () => {
      from.current = undefined;
    },
    onPointerCancel: () => {
      from.current = undefined;
    },
  };
}

/**
 * The handle that widens a column: dragged, or moved by the arrows once it has the focus — which
 * the pointer gives it; out of the order of tabulation, the header widening its column itself. The
 * column pinned at the end has none: the separator of the panes (`pane-separator.tsx`) is its own.
 */
function ResizeHandle<Row extends RowData>({
  table,
  header,
  label,
  span,
  stretched,
}: {
  readonly table: GridTable<Row>;
  readonly header: GridHeader<Row>;
  readonly label: string;
  readonly span: Span;
  /** Whether its column takes the rest of the card. */
  readonly stretched: boolean;
}) {
  const t = useTranslations("grid");
  const start = header.getResizeHandler();
  const drag = useHandleDrag(table, header, span);
  const resize = (event: KeyboardEvent) => {
    if (resizeBy(table, header, span, event.key)) {
      event.preventDefault();
    }
  };
  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label={t("resize", { column: label })}
      aria-valuenow={span.shown}
      aria-valuemin={span.least}
      aria-valuemax={Math.max(widestOf(header.column), span.shown)}
      tabIndex={-1}
      {...(stretched ? drag : { onMouseDown: start, onTouchStart: start })}
      onKeyDown={resize}
      className={cn(
        "absolute top-0 right-0 h-full w-1.5 cursor-col-resize touch-none select-none",
        "hover:bg-border focus-visible:bg-ring focus-visible:outline-none",
        header.column.getIsResizing() ? "bg-ring" : null,
      )}
    />
  );
}

/**
 * Whether the heading of a column bears the label in a tooltip of the browser: an icon, a column
 * that asks for it, and a label written that no definition (`Defined`) already shows whole in its
 * own tooltip. The label is written on two lines at most; what is cut after them reads there.
 */
function titledHeading(column: HeaderColumn | undefined, written: boolean): boolean {
  return (
    column?.icon !== undefined || column?.titled === true || (written && column?.help === undefined)
  );
}

/**
 * The heading of a column: the Σ of a column the server computes whole, then its label — or the
 * icon that stands for it, named by it and shown on hover to whoever does not read its name.
 */
function Heading({
  id,
  column,
  label,
  width,
  named,
}: {
  readonly id: string;
  readonly column: HeaderColumn | undefined;
  readonly label: string;
  /** Whether the label names the column to the readers of the screen alone: too narrow to write. */
  readonly named: boolean;
  /**
   * The width chosen for the column, at which an axis draws: never the width it shows, known only
   * once the frame is measured, which would draw the axis anew after the loading (#3282).
   */
  readonly width: number;
}) {
  const Icon = column?.icon;
  const written = column?.axis === undefined && !named;
  return (
    <span
      id={id}
      title={titledHeading(column, written) ? label : undefined}
      className="inline-flex min-w-0 items-center gap-1"
    >
      {column?.computed?.whole === true ? <ComputedMark /> : null}
      {Icon === undefined ? (
        <span
          className={written ? "line-clamp-2 min-w-0 break-words whitespace-normal" : "sr-only"}
        >
          {label}
        </span>
      ) : (
        <Icon role="img" aria-label={label} className="size-3.5 shrink-0" />
      )}
      {column?.axis?.(width)}
    </span>
  );
}

/** What a header holds in its corner besides its heading: the zoom of the Gantt; mostly nothing. */
function cornerOf(column: HeaderColumn | undefined): ReactNode {
  return column?.corner?.();
}

/**
 * A header with the definition of its column in a tooltip, which opens on the header as on its
 * focus; the header itself when the column has none. The tooltip opens above the header: below, it
 * covered the first row, and the pointer going down to a cell entered it, which keeps it open
 * (WCAG 1.4.13), so that the click never reached the cell (#7893). With no room above, Radix flips
 * it below.
 */
function Defined({
  column,
  label,
  children,
}: {
  readonly column: HeaderColumn | undefined;
  readonly label: string;
  readonly children: ReactElement;
}) {
  const definitions = useTranslations("columns");
  if (column?.help === undefined) {
    return children;
  }
  return (
    <CommandTooltip
      label={label}
      help={definitions(`${column.help}.help`, column.helpValues)}
      side="top"
    >
      {children}
    </CommandTooltip>
  );
}

/**
 * What a header holds in place of its heading alone: the button that sorts, or the box of all the
 * rows.
 */
function HeadContent({
  heading,
  sort,
  end,
  selectAll,
  stateId,
}: {
  /** The identifier of what tells the state of the box of all the rows. */
  readonly stateId: string;
  readonly heading: ReactNode;
  readonly sort:
    | {
        readonly state: false | "asc" | "desc";
        readonly onClick: ((event: unknown) => void) | undefined;
      }
    | undefined;
  readonly end: boolean;
  readonly selectAll: SelectAll | undefined;
}) {
  const t = useTranslations("grid.selection");
  if (sort !== undefined) {
    return (
      <button
        type="button"
        tabIndex={-1}
        onClick={sort.onClick}
        className={cn(
          "inline-flex max-w-full items-center gap-1 rounded-sm font-medium outline-none",
          "hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring",
          end ? "flex-row-reverse" : null,
        )}
      >
        {heading}
        <SortIcon state={sort.state} />
      </button>
    );
  }
  if (selectAll === undefined) {
    return heading;
  }
  return (
    <>
      <SelectAllBox all={selectAll} described={stateId} />
      <span id={stateId} className="sr-only">
        {t(`state.${selectAll.state}`)}
      </span>
      <span className="sr-only">{heading}</span>
    </>
  );
}

/**
 * Space on the header of the handles selects all the rows shown, or lifts the selection: whether it
 * was pressed.
 */
function selectAllKey(
  selectAll: SelectAll | undefined,
  event: KeyboardEvent<HTMLElement>,
): boolean {
  if (selectAll === undefined || selectAll.disabled || !pressesKey("selectShown", event.key)) {
    return false;
  }
  selectAll.toggle();
  event.preventDefault();
  return true;
}

/** Render a header of a grid. */
export function HeaderCell<Row extends RowData>({
  table,
  header,
  column,
  pinning,
  position,
  active,
  selectAll,
  rest,
}: HeaderCellProps<Row>) {
  const t = useTranslations("grid");
  const numbers =
    header.column.id === DIFF_MARK_KEY ? t("columns.diffMark") : t("columns.rowNumber");
  const label = column === undefined ? numbers : headingOf(column, (key) => t(`columns.${key}`));
  const sorted = header.column.getIsSorted();
  const align = column === undefined ? "end" : alignment(column);
  const end = align === "end";
  // The header is named by its heading alone — the Σ and the label —, not by the name of the
  // handle it holds, which would be read with every cell of the column.
  const id = useId();
  const stateId = useId();
  const span = spanOf(header, rest);
  const heading = (
    <Heading
      id={id}
      column={column}
      label={label}
      width={span.chosen}
      named={header.column.id === DIFF_MARK_KEY}
    />
  );
  const sorts = header.column.getCanSort();
  const resizes = header.column.getCanResize();
  // The keys the header itself takes, not those of its button or handle, which take their own.
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.target !== event.currentTarget || selectAllKey(selectAll, event)) {
      return;
    }
    if (sorts && pressesKey("sortColumn", event.key)) {
      header.column.getToggleSortingHandler()?.(event);
      event.preventDefault();
    } else if (resizes && event.shiftKey && resizeBy(table, header, span, event.key)) {
      event.preventDefault();
    }
  };
  const shortcuts = [
    sorts ? shortcutKeys("sortColumn") : undefined,
    selectAll === undefined ? undefined : shortcutKeys("selectShown"),
    resizes ? shortcutKeys("resizeColumn") : undefined,
  ].filter((each) => each !== undefined);
  const head = (
    <TableHead
      scope="col"
      aria-labelledby={id}
      aria-sort={sorted ? ARIA_SORT[sorted] : undefined}
      aria-keyshortcuts={shortcuts.length === 0 ? undefined : shortcuts.join(" ")}
      data-row={position.row}
      data-column={position.column}
      tabIndex={active ? 0 : -1}
      onKeyDown={onKeyDown}
      style={{ left: pinning.left, right: pinning.right }}
      className={cn(
        "relative h-8 outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
        pinning.className,
        end ? "text-right" : null,
        align === "center" ? "text-center" : null,
      )}
    >
      <HeadContent
        heading={heading}
        sort={
          sorts ? { state: sorted, onClick: header.column.getToggleSortingHandler() } : undefined
        }
        end={end}
        selectAll={selectAll}
        stateId={stateId}
      />
      {cornerOf(column)}
      {hasHandle(header) ? (
        <ResizeHandle
          table={table}
          header={header}
          label={label}
          span={span}
          stretched={rest !== undefined}
        />
      ) : null}
    </TableHead>
  );
  return (
    <Defined column={column} label={label}>
      {head}
    </Defined>
  );
}
