// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The height the frame of a grid may take where the screen sets it low on the page (US-0710,
 * #1209), or where the page scrolls its rows (US-4720). Its width is no longer measured: the frame
 * takes that of its card, and the bar above it too (US-2080, #3075).
 */
"use client";

import { type RefObject, useLayoutEffect, useRef, useState } from "react";

/**
 * The height a frame may take so that its foot stays in the window while the page is at its top:
 * the height of the window less where the frame starts on the page, scrolled or not. `max-h-svh`
 * bounds a frame to a window's worth from wherever it starts, which is not enough for a grid that
 * a stacked layout sets low on the page; this is the bound that is. Kept as the window and the
 * page change; none while `enabled` is false, before it is measured, and where the browser does
 * not lay out. What the screen opens or closes above the frame without moving the page — the panel
 * of the filters, their chips — tells it by `above`, which measures again when it changes (#2916).
 */
export function useRoomBelow(
  frame: RefObject<HTMLElement | null>,
  enabled: boolean | undefined,
  above?: string,
): number | undefined {
  const [room, setRoom] = useState<number | undefined>(undefined);
  useLayoutEffect(() => {
    const element = frame.current;
    if (enabled !== true || element === null) {
      return undefined;
    }
    const measure = () => {
      if (element.offsetHeight === 0) {
        setRoom(undefined);
        return;
      }
      const top = element.getBoundingClientRect().top + window.scrollY;
      const height = Math.floor(window.innerHeight - top);
      setRoom(height > 0 ? height : undefined);
    };
    measure();
    window.addEventListener("resize", measure);
    // What lies above the frame moves its top: the page is observed, not the frame, whose own
    // height the bound changes.
    const observer =
      typeof ResizeObserver === "undefined" ? undefined : new ResizeObserver(measure);
    observer?.observe(document.body);
    return () => {
      window.removeEventListener("resize", measure);
      observer?.disconnect();
    };
  }, [frame, enabled, above]);
  return enabled === true ? room : undefined;
}

/**
 * How a grid is laid out in height, besides bounded to the window (`max-h-svh`) within the height
 * its screen leaves it, the default.
 *
 * `stacked`, for a screen that may lay the grid low on the page, below what it stacks above it: the
 * frame is then bounded to the window less where it starts, so that its totals stay in view
 * (US-0710, #1209, `useRoomBelow`). The bound is kept at every width, though the stacking exists
 * below the large breakpoint alone: above it the grid starts high and the bound is the window less
 * a little, which `max-h-svh` already gives, so nothing visible changes for the cost of one
 * observer of the page.
 *
 * `free`, for a table that is read, on a screen the document scrolls (US-4720): the frame takes the
 * height of the rows its folds leave, scrolls sideways alone, and the page scrolls the rows, the
 * header and the totals stuck to the window while the table is in view (`usePageFrame`). The grids
 * of entry keep their frame.
 */
export type GridHeight = "stacked" | "free";

/** Keep a number between two bounds. */
function clamp(value: number, least: number, most: number): number {
  return Math.min(Math.max(value, least), most);
}

/**
 * The height of the window, less the horizontal scroll bar of the page, if any; that of the browser
 * where nothing is laid out.
 */
function viewHeight(): number {
  return document.documentElement.clientHeight || window.innerHeight;
}

/**
 * Stick the header and the totals of a table of free height to the window, while the table is in
 * view: the header to its top, the totals to its foot, each moved within the table, never over the
 * other. The frame of the table scrolls sideways, and a box that scrolls on one axis keeps what is
 * sticky in it from sticking to the window on the other: the header and the totals are moved by an
 * offset measured as the page scrolls instead (US-4720).
 */
function stick(table: HTMLTableElement): void {
  const box = table.getBoundingClientRect();
  const head = table.tHead;
  const foot = table.tFoot;
  const span = Math.max(0, box.height - (head?.offsetHeight ?? 0) - (foot?.offsetHeight ?? 0));
  const top = clamp(-box.top, 0, span);
  const bottom = clamp(box.bottom - viewHeight(), 0, span);
  if (head !== null) {
    head.style.transform = top === 0 ? "" : `translateY(${top.toString()}px)`;
  }
  if (foot !== null) {
    foot.style.transform = bottom === 0 ? "" : `translateY(${(-bottom).toString()}px)`;
  }
}

/**
 * Where the first row of a grid of free height starts in the page, in pixels — what the window of
 * its rows counts from (`useRowWindow`, `margin`) —, measured as the window and the page change;
 * none while `enabled` is false, before it is measured, and where the browser does not lay out.
 * The header and the totals are kept stuck to the window as the page scrolls (`stick`). What the
 * screen opens or closes above the frame tells it by `above`, as for `useRoomBelow`.
 */
export function usePageFrame(
  frame: RefObject<HTMLElement | null>,
  enabled: boolean,
  above: string | undefined,
): number | undefined {
  const [margin, setMargin] = useState<number | undefined>(undefined);
  useLayoutEffect(() => {
    const table = frame.current?.querySelector("table");
    if (!enabled || table === null || table === undefined) {
      return undefined;
    }
    const measure = () => {
      if (table.offsetHeight === 0) {
        setMargin(undefined);
        return;
      }
      const top = table.getBoundingClientRect().top + window.scrollY;
      setMargin(Math.round(top + (table.tHead?.offsetHeight ?? 0)));
      stick(table);
    };
    const follow = () => {
      stick(table);
    };
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", follow, { passive: true });
    // What lies above the frame moves it, and the rows folded or unfolded change its height: the
    // page and the table are observed.
    const observer =
      typeof ResizeObserver === "undefined" ? undefined : new ResizeObserver(measure);
    observer?.observe(document.body);
    observer?.observe(table);
    if (frame.current?.parentElement) {
      observer?.observe(frame.current.parentElement);
    }
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", follow);
      observer?.disconnect();
    };
  }, [frame, enabled, above]);
  return enabled ? margin : undefined;
}

/**
 * Tell `scrolled` of each scroll of the page, while `enabled`: a grid of free height scrolls with
 * it, and a refusal whose row leaves the window closes.
 */
export function usePageScroll(enabled: boolean, scrolled: () => void): void {
  // The last function the grid gives, which the listener of the page calls: written after each
  // render, the listener staying the same.
  const told = useRef(scrolled);
  useLayoutEffect(() => {
    told.current = scrolled;
  });
  useLayoutEffect(() => {
    if (!enabled) {
      return undefined;
    }
    const follow = () => {
      told.current();
    };
    window.addEventListener("scroll", follow, { passive: true });
    return () => {
      window.removeEventListener("scroll", follow);
    };
  }, [enabled]);
}

/** How many rows a page of the keyboard moves by, and whether a row is in view. */
export interface RowView {
  readonly page: () => number;
  readonly inView: (place: number) => boolean;
}

/**
 * The rows in view of a grid, at a place among those it lays out: in its frame, between the header
 * and the totals stuck to it; in the window for a grid of free height, between the header and the
 * totals stuck to the window. A hook by its name alone, so that the frame is given as a reference,
 * read only once a key asks.
 */
export function useRowView(
  frame: RefObject<HTMLElement | null>,
  free: boolean,
  edge: number,
  rowHeight: number,
): RowView {
  const height = () => (free ? viewHeight() : (frame.current?.offsetHeight ?? 0));
  // Where the rows start, from the top of what shows them.
  const start = () => {
    const element = frame.current;
    if (!free) {
      return -(element?.scrollTop ?? 0);
    }
    return element?.querySelector("table")?.getBoundingClientRect().top ?? 0;
  };
  return {
    page: () => Math.max(1, Math.floor((height() - 2 * edge) / rowHeight)),
    inView: (place) => {
      const top = start() + edge + place * rowHeight;
      return top + rowHeight > edge && top < height() - edge;
    },
  };
}

/**
 * The classes of the frame of a grid, of its table and of its header and totals, by its height. A
 * grid of free height (US-4720) is not bounded, and scrolls sideways alone; a cell brought into
 * view by the page comes out from under the header and the totals stuck to the window — two rem
 * each, `EDGE_REM` —, whose sections lie above the rows they are moved over. A class cannot be
 * built from `EDGE_REM` (the stylesheet reads it whole), and a custom property is not allowed in
 * a style: `scroll-my-8` is `EDGE_REM` times four, which `dense-grid-free.dom.test.tsx` holds.
 */
export function frameClasses(height: GridHeight | undefined): {
  readonly frame: string;
  readonly table: string;
  readonly edges: string | undefined;
} {
  return height === "free"
    ? {
        frame: "w-full overflow-y-hidden rounded-md border",
        table: "[&_tbody_*]:scroll-my-8",
        edges: "relative z-40",
      }
    : { frame: "w-full max-h-svh rounded-md border", table: "", edges: undefined };
}
