// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The tables of free height (US-4720): the detail of the workload and the grid of the spending
 * projection take the height of their rows, and the page scrolls them — no scroll bar of their own
 * —, the header of the months stuck to the top of the window and the totals to its foot while the
 * table is in view, the label pinned as the table scrolls sideways.
 *
 * The fake back serves the first example of `getProjectWorkload`, the witness: three roles and
 * their tasks, 1 703 tasks in all, every one unfolded — more than a thousand rows.
 */
import { expect, type Locator, type Page } from "@playwright/test";

import { WORKING } from "./bounds";
import { openHydrated, openMenu } from "./hydration";
import { test } from "./mode";
import { edgesBetween, rowAt, scrollPageToPosition, scroller, withinBox } from "./scroll";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const WORKLOAD = `/projects/${PROJECT}/revisions/${REVISION}/workload`;
const SPENDING = `/projects/${PROJECT}/revisions/${REVISION}/spending`;

/** The rows a step of the page goes through, down the rows of the detail. */
const STEP = 250;

test.use({ colorScheme: "light" });

/** The detail of the workload. */
function detail(page: Page): Locator {
  return page
    .getByRole("region", { name: "Détail par rôle et par tâche" })
    .getByRole("treegrid", { name: "Détail du plan de charge par rôle et par tâche" });
}

/** The cell of the header of the labels, and the cell of the totals, of a grid. */
function edges(grid: Locator, totals: string) {
  return {
    header: grid.getByRole("columnheader", { name: "Libellé" }),
    totals: grid.getByRole("gridcell", { name: new RegExp(`^${totals}`) }),
  };
}

/** Whether the frame of a grid scrolls its rows: a scroll bar of its own, up and down. */
async function scrollsItsRows(grid: Locator): Promise<boolean> {
  return scroller(grid).evaluate((frame) => frame.scrollHeight > frame.clientHeight + 1);
}

/** The number of rows of a grid, header and totals included, as it tells it. */
async function rowCount(grid: Locator): Promise<number> {
  return Number(await grid.getAttribute("aria-rowcount"));
}

/**
 * Whether an element lies within the height of the window: the caption of the totals spans columns
 * that the table may have scrolled sideways out of view, its words sticking at its start.
 */
async function withinHeight(element: Locator): Promise<boolean> {
  return element.evaluate((target) => {
    const box = target.getBoundingClientRect();
    return box.height > 0 && box.top >= -1 && box.bottom <= window.innerHeight + 1;
  });
}

/** Expect an element of a grid in the window, between its header and its totals stuck to it. */
async function expectBetween(element: Locator, header: Locator, totals: Locator, what: string) {
  expect(await withinHeight(header), `the header at ${what}`).toBe(true);
  expect(await withinHeight(totals), `the totals at ${what}`).toBe(true);
  const at = await edgesBetween(element, header, totals);
  expect(at.top, `${what} under the header`).toBeGreaterThanOrEqual(at.headerBottom - 1);
  expect(at.bottom, `${what} above the totals`).toBeLessThanOrEqual(at.totalsTop + 1);
}

test("scrolls the page down the thousand rows of the detail of the workload, its header and its totals in view all the way, its labels as it scrolls sideways @browsers [WF-IHM-0060-A]", async ({
  page,
}) => {
  // Seven steps down the page, each checked by a few round trips to the browser.
  test.slow();
  await openHydrated(page, WORKLOAD);
  const grid = detail(page);
  await expect(grid).toBeVisible({ timeout: WORKING });
  const rows = (await rowCount(grid)) - 2;
  expect(rows).toBeGreaterThan(1000);
  // Propre à l'US : aucune barre de défilement verticale propre ; seule la page défile.
  expect(await scrollsItsRows(grid)).toBe(false);
  const { header, totals } = edges(grid, "Total du plan");
  for (let position = STEP; position < rows; position += STEP) {
    const row = await scrollPageToPosition(grid, position);
    await expectBetween(row, header, totals, `row ${position.toString()}`);
  }
  const last = await scrollPageToPosition(grid, rows);
  await expectBetween(last, header, totals, "the last row");
  // The page scrolled down to the last row: the rows still scroll with it, not in their frame.
  expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(1000 * 28);
  expect(await scrollsItsRows(grid)).toBe(false);
  // The table scrolled sideways to its last month: its label, pinned at the start, stays in view.
  await scroller(grid).evaluate((frame) => {
    frame.scrollLeft = frame.scrollWidth;
  });
  await expect.poll(() => scroller(grid).evaluate((frame) => frame.scrollLeft)).toBeGreaterThan(0);
  await expect(last.getByRole("gridcell").first()).toBeInViewport({ ratio: 1 });
  await expect(header).toBeInViewport({ ratio: 1 });
  // The totals of the last month, in view at the foot of the window.
  await expect(grid.getByRole("row").last().getByRole("gridcell").last()).toBeInViewport({
    ratio: 1,
  });
});

test("moves the active cell through the page at the keyboard, never under the header nor under the totals stuck to the window [US-4720]", async ({
  page,
}) => {
  // Propre à l'US : le parcours au clavier et l'amenée en vue de la cellule qui reçoit le focus
  // tiennent dans la page.
  await openHydrated(page, WORKLOAD);
  const grid = detail(page);
  await expect(grid).toBeVisible({ timeout: WORKING });
  const { header, totals } = edges(grid, "Total du plan");
  // A cell of the row, past its label, which a task makes a link.
  const first = rowAt(grid, 1).getByRole("gridcell").nth(1);
  await first.scrollIntoViewIfNeeded();
  await first.click();
  await expect(first).toBeFocused();
  const focused = grid.locator(":focus");
  // The row of the cell that has the focus, by its index among the rows of the grid.
  const focusedRow = focused.locator("xpath=ancestor::tr");
  // A page down, three times: the active cell goes down a window's worth of rows, brought into view
  // by the page.
  let before = 2;
  for (const step of [1, 2, 3]) {
    await page.keyboard.press("PageDown");
    await expect
      .poll(async () => Number(await focusedRow.getAttribute("aria-rowindex")))
      .toBeGreaterThan(before + 10);
    before = Number(await focusedRow.getAttribute("aria-rowindex"));
    await expect(focused).toBeInViewport({ ratio: 1 });
    await expectBetween(focused, header, totals, `page down ${step.toString()}`);
  }
  // To the last row, and back to the first: each brought into view clear of the header and totals.
  await page.keyboard.press("Control+End");
  await expect(focusedRow).toHaveAttribute("aria-rowindex", String((await rowCount(grid)) - 1));
  await expect(focused).toBeInViewport({ ratio: 1 });
  await expectBetween(focused, header, totals, "the last row");
  await page.keyboard.press("Control+Home");
  await expect(focusedRow).toHaveAttribute("aria-rowindex", "2");
  await expect(focused).toBeInViewport({ ratio: 1 });
  await expectBetween(focused, header, totals, "the first row");
  // A row up from the middle of the window, near its top: it comes out from under the header.
  const middle = await scrollPageToPosition(grid, 600);
  await middle.getByRole("gridcell").nth(1).click();
  for (let up = 0; up < 20; up += 1) {
    await page.keyboard.press("ArrowUp");
  }
  await expect(focusedRow).toHaveAttribute("aria-rowindex", "581");
  await expect(focused).toBeInViewport({ ratio: 1 });
  await expectBetween(focused, header, totals, "twenty rows up");
});

test("holds its roles alone, folded whole, and all its rows unfolded, the folds kept for the revision [US-4720]", async ({
  page,
}) => {
  // Propre à l'US : c'est le pliage qui décide de ce qui s'affiche ; une table toute repliée ne
  // tient que ses lignes de premier niveau, une table dépliée toutes ses lignes ; le pliage reste
  // gardé par révision.
  await openHydrated(page, WORKLOAD);
  const grid = detail(page);
  await expect(grid).toBeVisible({ timeout: WORKING });
  const unfolded = await rowCount(grid);
  const unfoldedHeight = (await scroller(grid).boundingBox())?.height ?? 0;
  const menu = page.getByRole("menu");
  const tree = page
    .getByRole("region", { name: "Détail par rôle et par tâche" })
    .getByRole("button", { name: "Arbre" });
  await openMenu(tree, menu);
  await menu.getByRole("menuitem", { name: "Tout plier" }).click();
  // The three roles, between the header and the totals: the frame holds them, no more.
  await expect(grid).toHaveAttribute("aria-rowcount", "5");
  const folded = await scroller(grid).evaluate((frame) => ({
    frame: frame.getBoundingClientRect().height,
    table: frame.querySelector("table")?.getBoundingClientRect().height ?? 0,
  }));
  expect(folded.frame).toBeLessThanOrEqual(folded.table + 2);
  expect(folded.frame).toBeLessThan(unfoldedHeight);
  // Read again: the folds kept for the revision.
  await page.reload();
  await expect(detail(page)).toHaveAttribute("aria-rowcount", "5", { timeout: WORKING });
  await openMenu(tree, menu);
  await menu.getByRole("menuitem", { name: "Tout déplier" }).click();
  await expect(grid).toHaveAttribute("aria-rowcount", unfolded.toString());
  expect(await scrollsItsRows(grid)).toBe(false);
});

test("lays the grid of the spending projection out at the height of its rows, the page scrolling it [US-4720]", async ({
  page,
}) => {
  // Propre à l'US : la table de la projection de dépenses, par nature de coût et par catégorie,
  // prend la hauteur de ses lignes : aucune barre de défilement verticale propre.
  await openHydrated(page, SPENDING);
  const grid = page.getByRole("treegrid", {
    name: "Projection de dépenses par nature de coût et par catégorie",
  });
  await expect(grid).toBeVisible({ timeout: WORKING });
  expect(await scrollsItsRows(grid)).toBe(false);
  // Every row is in its frame, the last one above the totals.
  const rows = (await rowCount(grid)) - 2;
  const last = rowAt(grid, rows);
  await last.scrollIntoViewIfNeeded();
  expect(await withinBox(grid, last)).toBe(true);
  const { header, totals } = edges(grid, "Total de la projection");
  await expect(totals).toBeInViewport({ ratio: 1 });
  // A window lower than the table, so that the page scrolls it: the header sticks to the top of
  // the window and the totals to its foot all the way.
  await page.setViewportSize({ width: 1280, height: 200 });
  const tall = await scroller(grid).evaluate(
    (frame) =>
      (frame.querySelector("table")?.getBoundingClientRect().height ?? 0) > window.innerHeight,
  );
  expect(tall, "the table is taller than the window").toBe(true);
  // Down the table, from its top to its foot: the page scrolled by a share of what it overflows.
  for (const at of [0.25, 0.5, 0.75]) {
    await scroller(grid).evaluate((element, share) => {
      const box = element.querySelector("table")?.getBoundingClientRect();
      if (box === undefined) {
        return;
      }
      window.scrollTo({
        top: box.top + window.scrollY + share * (box.height - window.innerHeight),
        behavior: "instant",
      });
    }, at);
    await expect(header).toBeInViewport({ ratio: 1 });
    await expect(totals).toBeInViewport({ ratio: 1 });
    expect(await withinHeight(header), `the header at ${at.toString()}`).toBe(true);
    expect(await withinHeight(totals), `the totals at ${at.toString()}`).toBe(true);
  }
});
