// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The separator between two panes of a screen: a band the pointer drags, or the arrows of the
 * keyboard move once it has the focus, whose value is the size of one of the panes (US-3730,
 * #4958). It shows at rest — a band of a grey of its own, a grip at the middle of its length —,
 * stronger under the pointer and while it is dragged, over a zone to grasp it that is wider than
 * what it draws; a double click gives the pane its default size back. It is vertical, between
 * the table and the Gantt of a grid, or horizontal, the handle of a pane below a grid; it sizes
 * the pane after it (`inverted`: the pointer moving toward the start widens it) or before it.
 *
 * `EndPaneSeparator` places the vertical one for a grid: on the whole height of the frame, header
 * and rows, at the left edge of the column pinned at the end — the Gantt —, whose width it keeps in
 * the display preferences of the grid, as the handle of any column does (WF-PLA-0090).
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { useTranslations } from "next-intl";
import {
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type RefObject,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { cn } from "@/components/ui/utils";

import { MAX_WIDTH, MIN_WIDTH } from "./columns";
import type { GridTable } from "./grid-table";
import { endPinnedWidth } from "./pinning";

/** How far an arrow of the keyboard moves a separator, in pixels. */
export const SEPARATOR_STEP = 16;

/** The width of the zone that grasps a separator, in pixels: wider than the band it draws. */
const GRASP = 10;

/** What a separator shows, and does. */
export interface PaneSeparatorProps {
  readonly orientation: "vertical" | "horizontal";
  /** The name of the pane it sizes. */
  readonly label: string;
  /** The size of the pane, and the bounds it keeps to. */
  readonly value: number;
  readonly min: number;
  readonly max: number;
  /** Whether the pane it sizes is after it, so that the pointer going toward the start widens it. */
  readonly inverted: boolean;
  /** Give the pane a size, which the owner bounds. */
  readonly onSize: (size: number) => void;
  /** Give the pane its default size back. */
  readonly onReset: () => void;
  /** Where it lies: set by what frames it. */
  readonly style?: CSSProperties | undefined;
}

/** The grip at the middle of a separator: two strokes across its length. */
function Grip({ vertical }: { readonly vertical: boolean }) {
  return (
    <span
      aria-hidden="true"
      data-slot="grip"
      className={cn(
        "absolute flex gap-px",
        vertical
          ? "top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 flex-row"
          : "top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 flex-col",
      )}
    >
      {[0, 1].map((stroke) => (
        <span key={stroke} className={cn("bg-foreground/70", vertical ? "h-6 w-px" : "h-px w-6")} />
      ))}
    </span>
  );
}

/** A separator of two panes. */
export function PaneSeparator({
  orientation,
  label,
  value,
  min,
  max,
  inverted,
  onSize,
  onReset,
  style,
}: PaneSeparatorProps) {
  const vertical = orientation === "vertical";
  const [dragging, setDragging] = useState(false);
  const from = useRef<{ readonly at: number; readonly size: number } | undefined>(undefined);
  const sign = inverted ? -1 : 1;
  const along = (event: { readonly clientX: number; readonly clientY: number }) =>
    vertical ? event.clientX : event.clientY;
  const arrows: Record<string, number | undefined> = vertical
    ? { ArrowLeft: -1, ArrowRight: 1 }
    : { ArrowUp: -1, ArrowDown: 1 };
  const release = () => {
    from.current = undefined;
    setDragging(false);
  };
  return (
    <div
      role="separator"
      aria-orientation={orientation}
      aria-label={label}
      aria-valuenow={value}
      aria-valuemin={min}
      aria-valuemax={Math.max(max, value)}
      tabIndex={-1}
      data-dragging={dragging ? "" : undefined}
      style={style}
      onPointerDown={(event: PointerEvent<HTMLElement>) => {
        if (event.button !== 0) {
          return;
        }
        event.currentTarget.setPointerCapture(event.pointerId);
        event.currentTarget.focus({ preventScroll: true });
        from.current = { at: along(event), size: value };
        setDragging(true);
        event.preventDefault();
      }}
      onPointerMove={(event: PointerEvent<HTMLElement>) => {
        const start = from.current;
        if (start !== undefined) {
          onSize(start.size + sign * (along(event) - start.at));
        }
      }}
      onPointerUp={release}
      onPointerCancel={release}
      onDoubleClick={onReset}
      onKeyDown={(event: KeyboardEvent) => {
        const toward = arrows[event.key];
        if (toward !== undefined) {
          onSize(value + sign * toward * SEPARATOR_STEP);
          event.preventDefault();
        }
      }}
      className={cn(
        "group absolute z-40 touch-none select-none focus-visible:outline-none",
        vertical ? "cursor-col-resize" : "cursor-row-resize",
      )}
    >
      <span
        aria-hidden="true"
        data-slot="band"
        className={cn(
          "pointer-events-none absolute bg-muted-foreground/35",
          "group-hover:bg-muted-foreground/70 group-focus-visible:bg-ring group-data-dragging:bg-ring",
          vertical
            ? "inset-y-0 left-1/2 w-1.5 -translate-x-1/2"
            : "inset-x-0 top-1/2 h-1.5 -translate-y-1/2",
        )}
      >
        <Grip vertical={vertical} />
      </span>
    </div>
  );
}

/** Where the frame of a grid lies in what holds it. */
interface FrameBox {
  readonly top: number;
  readonly height: number;
  /** The right edge of what the frame shows, its scroll bar left out. */
  readonly right: number;
}

/**
 * The frame of a grid, as it lies in the box that holds it, kept as it changes — its own size and
 * that of the box, which anything above it moves; none before it is measured.
 */
function useFrameBox(frame: RefObject<HTMLElement | null>): FrameBox | undefined {
  const [box, setBox] = useState<FrameBox | undefined>(undefined);
  useLayoutEffect(() => {
    const element = frame.current;
    if (element === null) {
      return undefined;
    }
    const measure = () => {
      const next = {
        top: element.offsetTop + element.clientTop,
        height: element.clientHeight,
        right: element.offsetLeft + element.clientLeft + element.clientWidth,
      };
      setBox((kept) =>
        kept?.top === next.top && kept.height === next.height && kept.right === next.right
          ? kept
          : next,
      );
    };
    measure();
    if (typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    if (element.parentElement !== null) {
      observer.observe(element.parentElement);
    }
    return () => {
      observer.disconnect();
    };
  }, [frame]);
  return box;
}

/**
 * The separator of the table and of the column pinned at the end of a grid, the Gantt: over the
 * whole height of the frame, which its owner holds — it is placed in it, relative to it —, on the
 * left edge of the column. The width it sets goes through the table, which keeps it in the display
 * preferences of the grid; a double click takes it out of them, the width of the column's
 * configuration showing again. Nothing where no column is pinned at the end.
 */
export function EndPaneSeparator<Row extends RowData>({
  table,
  frame,
}: {
  readonly table: GridTable<Row>;
  /** The frame of the grid, the element that scrolls. */
  readonly frame: RefObject<HTMLElement | null>;
}) {
  const t = useTranslations("grid");
  const box = useFrameBox(frame);
  const column = table.getEndVisibleLeafColumns().at(0);
  if (column === undefined || box === undefined) {
    return null;
  }
  const max = column.columnDef.maxSize ?? MAX_WIDTH;
  const value = column.getSize();
  const edge = box.right - endPinnedWidth(table);
  return (
    <PaneSeparator
      orientation="vertical"
      label={t("resizeGantt")}
      value={value}
      min={MIN_WIDTH}
      max={max}
      inverted
      style={{ top: box.top, height: box.height, left: edge - GRASP / 2, width: GRASP }}
      onSize={(size) => {
        const bounded = Math.min(max, Math.max(MIN_WIDTH, Math.round(size)));
        if (bounded !== value) {
          table.setColumnSizing((sizing) => ({ ...sizing, [column.id]: bounded }));
        }
      }}
      onReset={() => {
        if (value !== column.columnDef.size) {
          table.setColumnSizing((sizing) =>
            Object.fromEntries(Object.entries(sizing).filter(([key]) => key !== column.id)),
          );
        }
      }}
    />
  );
}
