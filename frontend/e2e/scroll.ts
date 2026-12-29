// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Scrolling a dense grid in a journey, as a user would with the wheel or the scroll bar: the
 * fake back serves a structure of a thousand tasks and five thousand lines (§4.6.2), of which
 * the grid renders only the rows in view — a row further down is reached by scrolling to it.
 */
import { expect, type Locator } from "@playwright/test";

/** The element a grid scrolls in. */
export function scroller(grid: Locator): Locator {
  return grid.locator("xpath=..");
}

/**
 * Scroll the page until the whole box of a grid is in the window. Only a window too low for the
 * grid at its least — its floor, and the header and indicators of its screen above it — needs
 * it: the page overflows it and scrolls; on any other, the grid holds in the window as it opens.
 */
export async function scrollPageToGrid(grid: Locator): Promise<void> {
  await scroller(grid).scrollIntoViewIfNeeded();
}

/**
 * Scroll a grid to its foot, until it stays there: the grid may still be taking its first
 * measures when the page shows.
 */
export async function scrollToFoot(grid: Locator): Promise<void> {
  await expect
    .poll(() =>
      scroller(grid).evaluate((element) => {
        element.scrollTop = element.scrollHeight;
        return (
          element.scrollTop > 0 &&
          element.scrollTop + element.clientHeight >= element.scrollHeight - 1
        );
      }),
    )
    .toBe(true);
}

/**
 * The row at a position among the rows of the answer, counted from 1 — its `aria-rowindex`, the
 * header being the first —, whatever number the service gave it.
 */
export function rowAt(grid: Locator, position: number): Locator {
  return grid.getByRole("row").and(grid.locator(`[aria-rowindex="${(position + 1).toString()}"]`));
}

/**
 * Scroll a grid until the row at a position among the rows of the answer is rendered, by steps
 * from the rows it renders, and give that row.
 *
 * The rows are not read for the pitch they are scrolled by: the grid lays the rows it does not
 * render out by their height in its model, and renders its own a pixel taller (their border), so
 * that the pitch between two rows rendered is taller than the one the grid scrolls by, and a
 * scroll computed from it passes the row the further down it lies (#5529). Each step goes from the
 * row in the middle of the rendered window — not the first, which may be the row the grid keeps
 * for its active cell, apart from the others — towards the position, and the error shrinks with
 * each: the window comes to hold the row within a few steps. The row is given once it lies within
 * the box of the grid (`withinBox`), not merely rendered in the margin around the window. It is
 * waited for within `timeout` milliseconds, that of an assertion by default.
 */
export async function scrollToPosition(
  grid: Locator,
  position: number,
  timeout?: number,
): Promise<Locator> {
  const row = rowAt(grid, position);
  await expect
    .poll(
      async () => {
        await scroller(grid).evaluate((element, target) => {
          const rendered = [...element.querySelectorAll("tbody tr[aria-rowindex]")];
          const middle = rendered[Math.floor(rendered.length / 2)];
          if (middle === undefined) {
            return;
          }
          const height = middle.getBoundingClientRect().height;
          const at = Number(middle.getAttribute("aria-rowindex")) - 1;
          // An absolute position, from where the middle row really lies: a window not yet drawn
          // again at the next poll gives the same one, and the step is not played twice.
          const middleTop =
            middle.getBoundingClientRect().top -
            element.getBoundingClientRect().top +
            element.scrollTop;
          element.scrollTop = middleTop + (target - at) * height - element.clientHeight / 2;
        }, position);
        // The row is rendered and in view: not only in the margin the grid renders around it.
        return (await row.count()) === 1 && (await withinBox(grid, row));
      },
      timeout === undefined ? {} : { timeout },
    )
    .toBe(true);
  return row;
}

/**
 * Scroll the page until the row at a position among the rows of a grid of free height is rendered
 * and in the window (US-4720), as `scrollToPosition` scrolls a grid: by steps from the row in the
 * middle of those rendered, towards the position, the page scrolling the rows of such a grid.
 */
export async function scrollPageToPosition(grid: Locator, position: number): Promise<Locator> {
  const row = rowAt(grid, position);
  await expect
    .poll(async () => {
      await grid.evaluate((element, target) => {
        const rendered = [...element.querySelectorAll("tbody tr[aria-rowindex]")];
        const middle = rendered[Math.floor(rendered.length / 2)];
        if (middle === undefined) {
          return;
        }
        const box = middle.getBoundingClientRect();
        const at = Number(middle.getAttribute("aria-rowindex")) - 1;
        // An absolute position in the page, from where the middle row really lies.
        const middleTop = box.top + window.scrollY;
        window.scrollTo({
          top: middleTop + (target - at) * box.height - window.innerHeight / 2,
          behavior: "instant",
        });
      }, position);
      return (await row.count()) === 1 && (await withinBox(grid, row));
    })
    .toBe(true);
  return row;
}

/**
 * Whether an element lies wholly within the box of the element the grid scrolls in, and within
 * the window: the cells of the header and of the totals are what sticks to that box, their rows
 * keeping their place in the table — and a box whose edge is below the window hides them all
 * the same.
 *
 * The box, the element and the window are read at one moment, in one task of the page: read one
 * after the other, each could come from another layout. The grid of the planning lays out anew as
 * it hydrates — the legend of its Gantt, held until the Gantt measures its column, goes, and the
 * grid grows into its place —: under load, its box was read before and its totals after, each in
 * place in its own layout, out of place against each other (#1522).
 */
export async function withinBox(grid: Locator, element: Locator): Promise<boolean> {
  const frame = await scroller(grid).elementHandle();
  try {
    return await element.evaluate((target, box) => {
      const outer = box.getBoundingClientRect();
      const bounds = target.getBoundingClientRect();
      if (!box.isConnected || (bounds.width === 0 && bounds.height === 0)) {
        return false;
      }
      const top = Math.max(outer.top, 0);
      const bottom = Math.min(outer.bottom, window.innerHeight);
      return bounds.top >= top - 1 && bounds.bottom <= bottom + 1;
    }, frame);
  } finally {
    await frame.dispose();
  }
}

/** The top and bottom of an element, against the bottom of a header and the top of the totals. */
export interface EdgesBetween {
  readonly top: number;
  readonly bottom: number;
  readonly headerBottom: number;
  readonly totalsTop: number;
}

/**
 * The top and bottom of an element of a grid — a row, a cell —, against the bottom of a cell of its
 * header and the top of a cell of its totals, read at one moment, in one task of the page, as
 * `withinBox` reads its own: read one after the other, each could come from another layout, the
 * grid laying out anew in between (#1522).
 */
export async function edgesBetween(
  element: Locator,
  header: Locator,
  totals: Locator,
): Promise<EdgesBetween> {
  const [over, under] = await Promise.all([header.elementHandle(), totals.elementHandle()]);
  try {
    return await element.evaluate(
      (target, [above, below]) => {
        const bounds = target.getBoundingClientRect();
        return {
          top: bounds.top,
          bottom: bounds.bottom,
          headerBottom: above.getBoundingClientRect().bottom,
          totalsTop: below.getBoundingClientRect().top,
        };
      },
      [over, under] as const,
    );
  } finally {
    await Promise.all([over.dispose(), under.dispose()]);
  }
}
