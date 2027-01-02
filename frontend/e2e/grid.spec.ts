// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Locator, type Page, type Request } from "@playwright/test";

import { BANNER_TEXT, filterChips, revisionButton } from "./banner";
import { WORKING } from "./bounds";
import {
  edgesBetween,
  rowAt,
  scrollPageToGrid,
  scroller,
  scrollToFoot,
  scrollToPosition,
  withinBox,
} from "./scroll";
import { closeMenu, menuButton, openMenu as openFilterMenu, pick } from "./check-menu";
import { columnsOf, showColumns } from "./columns";
import { seedEstimate } from "./estimate-seed";
import { holdRoute, openHydrated, openMenu, pause } from "./hydration";
import { inService, test } from "./mode";
import { seedPlanning } from "./planning-seed";

// The fake back serves the first example of `listNodes`, the structure of the witness at the sizes
// of §4.6.2, its core first (#376): a thousand tasks and five thousand lines, six thousand rows, of
// which the grid renders those in view. The journeys read it by marks the generator writes, which
// `test_the_marks_the_journeys_read` (tools/tests/test_mockstructure.py) holds — the summary task
// of row 1, « Études », the task of row 2, the task of row 15 over its line and before its sibling
// of row 17, the first line drawn after the core, row 28, the milestone of row 6000, the totals of
// the answer —, and never count the rows rendered: the row count of the grid says how many there
// are. The second of §4.6.2 is measured in `opening.spec.ts`. Each path opens the grid hydrated
// (`openHydrated`) before it scrolls or clicks: the rows follow the scroll, and the sort answers
// its header, once React does. An address that follows a click which reads the six thousand rows
// anew is awaited with the bound of the screens of grids (`WORKING`, #315, #419).
//
// The paths tagged `@shared` are played against the service too, on the witness it holds (US-1570):
// it serves the same structure, read by the same marks — six thousand rows, the task of row 15, the
// milestone of row 6000, « Total — 1 000 tâches, 5 000 lignes » (#6646). A path of the remaining to
// commit that writes is not: the account of the run is no contributor of PRJ-001 (#2193).
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const GRID = `/projects/${PROJECT}/revisions/${REVISION}/estimate`;
// The remaining to commit, which the session may enter on the project in progress, where the
// estimate is read only (WF-DEV-0050, WF-RAE-0040).
const REMAINING = `/projects/${PROJECT}/revisions/${REVISION}/remaining`;
// The planning, whose Gantt is pinned at the end of its grid (US-0530).
const PLANNING = `/projects/${PROJECT}/revisions/${REVISION}/planning`;

/** The rows of the answer, and the header and totals around them. */
const ROW_COUNT = "6002";

/** The grid of the estimate. */
function grid(page: Page) {
  return page.getByRole("treegrid", { name: "Grille de devis" });
}

/** The grid of the remaining to commit. */
function remainingGrid(page: Page) {
  return page.getByRole("treegrid", { name: "Grille de reste à engager" });
}

/** The cell of the totals under the header of a column. */
async function totalUnder(page: Page, column: string) {
  const headers = grid(page).getByRole("columnheader");
  const names = await headers.allTextContents();
  const index = names.findIndex((name) => name.includes(column));
  expect(index).toBeGreaterThan(0);
  // The caption spans the columns after the first with no figure: a cell of the totals is not
  // one column, so the cell under the header is found by the columns the cells before it span.
  const cells = grid(page).getByRole("row").last().getByRole("gridcell");
  const spans = await cells.evaluateAll((nodes) =>
    nodes.map((node) => (node as HTMLTableCellElement).colSpan),
  );
  let covered = 0;
  const position = spans.findIndex((span) => {
    covered += span;
    return covered > index;
  });
  // No cell covering the column would be -1, which `nth` reads as the last cell (#3287).
  expect(position).toBeGreaterThanOrEqual(0);
  return cells.nth(position);
}

/** The header of the labels, the caption of the totals, the first and the last rows. */
function edges(page: Page) {
  return {
    header: grid(page).getByRole("columnheader", { name: "Libellé" }),
    totals: grid(page).getByRole("gridcell", { name: /^Total — 1\s000 tâches, 5\s000 lignes$/ }),
    first: grid(page).getByRole("row", { name: /^1 .*Études/ }),
    last: grid(page).getByRole("row", { name: /^6000 .*Fin du lot 9\.3/ }),
  };
}

// #7893: opened below its header, the tooltip of a column covered the first row, and stayed open as
// the pointer went down into it (WCAG 1.4.13): the right click never reached the cell.
test("opens the menu of a cell of the first row to a pointer that rested on the header of its column and went down to it, the tooltip of the column being above the header [US-5410]", async ({
  page,
}) => {
  await openHydrated(page, GRID);
  const at = await columnsOf(grid(page), { label: "Libellé" });
  const first = edges(page).first.getByRole("gridcell").nth(at.label);
  await expect(first).toBeInViewport({ ratio: 1 });
  const header = await edges(page).header.boundingBox();
  const cell = await first.boundingBox();
  expect(header, "the header of the labels").not.toBeNull();
  expect(cell, "the cell of the first row").not.toBeNull();
  const x = (cell?.x ?? 0) + (cell?.width ?? 0) / 2;

  await page.mouse.move(x, (header?.y ?? 0) + (header?.height ?? 0) / 2);
  await expect(page.getByRole("tooltip").filter({ hasText: "Libellé" })).toBeVisible();
  // The pointer itself, not `locator.click`: what a person clicks is what lies under it.
  await page.mouse.move(x, (cell?.y ?? 0) + (cell?.height ?? 0) / 2, { steps: 8 });
  await page.mouse.down({ button: "right" });
  await page.mouse.up({ button: "right" });
  await expect(page.getByRole("menu", { name: "Menu de la cellule" })).toBeVisible();
});

test("the indicators of the estimate break the total down by lot, « Lot 1 » named as the work breakdown names it @shared [WF-DEV-0060-A]", async ({
  page,
}) => {
  await openHydrated(page, GRID);
  const indicators = page.getByRole("main");
  const byLot = indicators.getByRole("region", { name: "Par lot" });
  await expect(byLot).toBeVisible();
  // The card holds a list with the lot of the witness, whose posts it contains, with the total of
  // its tasks: 502 471,60 €, its share of the estimate after it, the first example of
  // `getEstimateIndicators`, which `test_mockdata.py` holds. The 500 000 € are the provision of the
  // risk identified under « Poste de commande » (WF-DEV-0060): the service, whose witness holds
  // the risks since EP-08, reads the same, as `backend/tests/test_witness_lines_reads.py` pins.
  const lot = byLot.getByRole("listitem");
  await expect(lot).toHaveCount(1);
  await expect(lot).toHaveText(/^Lot 1\s*502\s471,60\s€\s\(0,71\s%\)$/);
  await expect(indicators.getByText("Par poste")).toHaveCount(0);
});

test("filters the estimate by the lot « Lot 1 » chosen among the work breakdown, said in the banner to restrict the grid alone @browsers @shared [WF-IHM-0020-A] [WF-CMP-0010-A]", async ({
  page,
}) => {
  // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres.
  // The choices are the work breakdown of the witness read whole, the lot then its post, each named
  // by its kind. The fake back serves the first example of `listNodes` whatever the filter asks —
  // the contract has no reading filtered by a lot or a post —: what the page sends is proven by
  // `estimate/page.test.tsx`. The indicators stay those of the whole project, broken down by lot.
  await openHydrated(page, GRID);
  const filter = menuButton(page, "Lot ou poste");
  await expect((await openFilterMenu(page, "Lot ou poste")).getByRole("radio")).toHaveText([
    "Tous les lots et postes",
    "Lot : Lot 1",
    "Poste : Poste 1.1",
  ]);
  await closeMenu(page);
  await pick(page, "Lot ou poste", "Lot\u00a0: Lot 1", "radio");
  await expect(page).toHaveURL(`${GRID}?work_package_id=01926f3a-7c00-7000-8000-000000000711`, {
    timeout: WORKING,
  });
  const chips = filterChips(page);
  await expect(chips).toHaveText(["Lot : Lot 1, sur la grille seulement"]);
  await expect(filter).toContainText("Lot : Lot 1");
});

test("opens the estimate of a thousand tasks and five thousand lines, and scrolls down to its last row @browsers @shared [WF-IHM-0060-A] [WF-CMP-0010-A]", async ({
  page,
}) => {
  await openHydrated(page, GRID);
  const { header, totals, first, last } = edges(page);
  await expect(grid(page)).toHaveAttribute("aria-rowcount", ROW_COUNT);
  // The grid holds in the window as it opens, under the header and the indicators of its screen:
  // its header and its totals are in view, the totals those of the answer under their column.
  expect(await withinBox(grid(page), header)).toBe(true);
  expect(await withinBox(grid(page), totals)).toBe(true);
  await expect(await totalUnder(page, "Charge (h)")).toHaveText(/^116\s270$/);
  await expect(first).toBeVisible();
  await expect(last).toHaveCount(0);

  await scrollToFoot(grid(page));
  await expect(last).toBeVisible();
  await expect(last).toHaveAttribute("aria-rowindex", "6001");
  // The rows of the top are gone, but the first, the row of the active cell, kept rendered.
  await expect(grid(page).getByRole("row", { name: /^2 .*Études de détail/ })).toHaveCount(0);
  await expect(first).not.toBeInViewport();
  expect(await withinBox(grid(page), header)).toBe(true);
  expect(await withinBox(grid(page), totals)).toBe(true);
});

/** The rows a step of the scroll goes through, down the six thousand of the answer. */
const STEP = 200;

test("scrolls through the thousand tasks and their lines, its header and its totals in view all the way down @shared [WF-IHM-0060-A]", async ({
  page,
}) => {
  // Thirty steps, each checked by a few round trips to the browser: slow beside the other paths.
  test.slow();
  await openHydrated(page, GRID);
  await expect(grid(page)).toHaveAttribute("aria-rowcount", ROW_COUNT);
  const { header, totals, last } = edges(page);
  // Two hundred rows at a time, as a scroll bar dragged down: each row reached is in view, between
  // the header and the totals, which have not moved from the window.
  for (let position = STEP; position <= 6000; position += STEP) {
    const row = await scrollToPosition(grid(page), position);
    expect(await withinBox(grid(page), row), `row ${position.toString()}`).toBe(true);
    expect(await withinBox(grid(page), header), `header at ${position.toString()}`).toBe(true);
    expect(await withinBox(grid(page), totals), `totals at ${position.toString()}`).toBe(true);
  }
  // Its label, pinned at the start: the row itself, with the category and the role (US-0120), is
  // wider than the grid at this width, which clips it sideways.
  await expect(last.getByRole("gridcell").nth(1)).toBeInViewport({ ratio: 1 });
  await expect(header).toBeInViewport({ ratio: 1 });
  await expect(totals).toBeInViewport({ ratio: 1 });
});

/**
 * [US-3730] The separator spans the whole height of the frame, header and rows, with its cursor.
 */
async function expectFullHeight(handle: Locator, frame: Locator): Promise<void> {
  const [grip, bounds] = await Promise.all([handle.boundingBox(), frame.boundingBox()]);
  expect(grip?.height).toBeGreaterThan(200);
  expect(grip?.y).toBeLessThanOrEqual((bounds?.y ?? 0) + 2);
  await expect(handle).toHaveCSS("cursor", "col-resize");
}

/** [US-3730] A double click on the separator gives the width by default back. */
async function expectResetByDoubleClick(handle: Locator, initial: string | null): Promise<void> {
  await handle.dblclick();
  await expect(handle).toHaveAttribute("aria-valuenow", initial ?? "");
}

test.describe("on a low window", () => {
  test.use({ viewport: { width: 700, height: 300 } });

  test("keeps the header and the totals in view as the grid scrolls down to its last row @shared [WF-IHM-0060-A]", async ({
    page,
  }) => {
    await openHydrated(page, GRID);
    await expect(grid(page)).toHaveAttribute("aria-rowcount", ROW_COUNT);
    await scrollPageToGrid(grid(page));
    await scrollToFoot(grid(page));
    const { header, totals, last } = edges(page);
    expect(await withinBox(grid(page), header)).toBe(true);
    expect(await withinBox(grid(page), totals)).toBe(true);
    // The last of the six thousand rows is in view, between the header and the totals.
    expect(await withinBox(grid(page), last)).toBe(true);
    // The three boxes read at one moment (#1522).
    const row = await edgesBetween(last, header, totals);
    expect(row.top).toBeGreaterThanOrEqual(row.headerBottom - 1);
    expect(row.bottom).toBeLessThanOrEqual(row.totalsTop + 1);
  });

  test("sizes its rows by the root font: enlarged, the rows grow with it and the header and totals stay in view @shared", async ({
    page,
  }) => {
    await openHydrated(page, GRID);
    await expect(grid(page)).toBeVisible();
    // The user enlarges the font of the browser: the root font grows, and the window says so.
    await page.addStyleTag({ content: "html { font-size: 24px; }" });
    await page.evaluate(() => window.dispatchEvent(new Event("resize")));
    const first = await edges(page).first.boundingBox();
    const second = await grid(page)
      .getByRole("row", { name: /^2 .*Études de détail/ })
      .boundingBox();
    // 1.75 rem at 24 pixels: 42 pixels from one row to the next.
    expect((second?.y ?? 0) - (first?.y ?? 0)).toBeCloseTo(42, 0);
    await scrollPageToGrid(grid(page));
    await scrollToFoot(grid(page));
    const { header, totals } = edges(page);
    expect(await withinBox(grid(page), header)).toBe(true);
    expect(await withinBox(grid(page), totals)).toBe(true);
  });
});

/** Whether an element shows all its text: nothing of it is cut at the right. */
function isUncut(element: Locator): Promise<boolean> {
  return element.evaluate((node) => node.scrollWidth <= node.clientWidth);
}

/** Whether two boxes share no area. */
function disjoint(
  a: { x: number; y: number; width: number; height: number } | null,
  b: { x: number; y: number; width: number; height: number } | null,
): boolean {
  if (a === null || b === null) {
    return false;
  }
  return (
    a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y
  );
}

test.describe("on a narrow window", () => {
  // 760 pixels high: the floor of the grid (US-0560) fits under a banner on two rows, the source
  // of the revision being shown whole; 700 left the page overflowing by 16 pixels, the totals half
  // out of view.
  test.use({ viewport: { width: 700, height: 760 } });

  test("keeps the label of each row, the header and the totals in view as the grid scrolls sideways @shared [WF-IHM-0060-A]", async ({
    page,
  }) => {
    await openHydrated(page, GRID);
    const label = grid(page).getByRole("gridcell", { name: /Études de détail$/ });
    const { totals } = edges(page);
    const box = scroller(grid(page));
    await expect(label).toBeInViewport({ ratio: 1 });
    // The caption spans the columns that have no figure, wider than the window: it is in view by
    // its start, its words cut where the pinned columns end (US-2080, #3072) — and whole in height,
    // in the box of the grid and in the window (#3286).
    await expect(totals).toBeInViewport();
    expect(await withinBox(grid(page), totals)).toBe(true);

    // The grid is wider than the window: it scrolls sideways, to its last column.
    await box.evaluate((element) => {
      element.scrollLeft = element.scrollWidth;
    });
    await expect.poll(() => box.evaluate((element) => element.scrollLeft)).toBeGreaterThan(100);
    const last = grid(page).getByRole("columnheader", { name: "Calculé Montant réestimé" });
    await expect(last).toBeInViewport();

    // The label, its header and the caption of the totals stay at the start, beside the row
    // numbers, whatever is scrolled under them.
    const start = await box.boundingBox();
    for (const pinned of [label, grid(page).getByRole("columnheader", { name: "Libellé" })]) {
      await expect(pinned).toBeInViewport({ ratio: 1 });
      expect((await pinned.boundingBox())?.x).toBeCloseTo((start?.x ?? 0) + 1 + 48, 0);
    }
    const words = totals.locator("span");
    await expect(words).toBeInViewport();
    expect((await words.boundingBox())?.x).toBeCloseTo((start?.x ?? 0) + 1 + 48, 0);
    // Scrolled sideways, the row of the totals is still whole in height (#3286): what proves it
    // fails on the row moved down by half its height, half under the box of the grid.
    expect(await withinBox(grid(page), totals)).toBe(true);
    await totals.evaluate((cell) => {
      cell.style.transform = "translateY(50%)";
    });
    try {
      expect(await withinBox(grid(page), totals)).toBe(false);
    } finally {
      await totals.evaluate((cell) => {
        cell.style.transform = "";
      });
    }
  });

  test("shows on the button of the revision under way the revision it is a copy of whole, beside the chip of an active filter, without overlap @shared [US-4200]", async ({
    page,
  }) => {
    // Pour la révision en cours, le bouton porte en clair sa mention et le nom de version de la
    // révision marquée dont elle est issue.
    await openHydrated(page, GRID);
    const source = revisionButton(page, BANNER_TEXT.underWay).getByText(BANNER_TEXT.underWay, {
      exact: true,
    });
    await expect(source).toBeVisible();
    expect(await isUncut(source)).toBe(true);

    await pick(page, "Lot ou poste", "Lot\u00a0: Lot 1", "radio");
    const chip = filterChips(page);
    await expect(chip).toHaveText(["Lot : Lot 1, sur la grille seulement"], { timeout: WORKING });
    await expect(chip).toBeInViewport({ ratio: 1 });
    await expect(source).toBeInViewport({ ratio: 1 });
    expect(await isUncut(source)).toBe(true);
    expect(disjoint(await chip.boundingBox(), await source.boundingBox())).toBe(true);
  });

  test("pins the Gantt of the planning at the end, its handle widening it over the columns before it, each of which the active cell scrolls out from under it @shared [WF-PLA-0090-A]", async ({
    page,
    browser,
    request,
    manager,
  }) => {
    // Against the service, the planning the path seeds (its first row is « Études », as the fake
    // back's witness has it); the fake back serves the witness.
    const shown = inService
      ? (await seedPlanning(page, browser, request, manager, "Gantt épinglé")).planning
      : PLANNING;
    await openHydrated(page, shown);
    const planning = page.getByRole("treegrid", { name: "Grille de planning" });
    // The columns hidden by default that the Gantt covers when it widens (US-3720).
    await showColumns(page, ["Description", "Rattachement"]);
    const box = scroller(planning);
    const gantt = planning.getByRole("columnheader", { name: "Gantt" });
    const label = planning.getByRole("columnheader", { name: "Libellé" });
    // The separator is beside the frame, over it, not in the grid: a separator is no part of a
    // grid.
    const handle = page.getByRole("separator", { name: "Largeur du Gantt" });
    // The right edge of the rows of the frame, and that of a cell.
    const edge = () =>
      box.evaluate(
        (frame) => frame.getBoundingClientRect().left + frame.clientLeft + frame.clientWidth,
      );
    const rightOf = async (cell: Locator) => {
      const bounds = await cell.boundingBox();
      return (bounds?.x ?? 0) + (bounds?.width ?? 0);
    };
    await expect(gantt).toBeInViewport();
    expect(await rightOf(gantt)).toBeCloseTo(await edge(), 0);

    // Dragged to the left as far as it goes, the Gantt takes its widest, against the right edge of
    // the frame: the row numbers and the label stay uncovered, and the widest column between them.
    const initial = await handle.getAttribute("aria-valuenow");
    const grip = await handle.boundingBox();
    // [US-3730] The separator spans the whole height of the frame, header and rows.
    await expectFullHeight(handle, box);
    const y = (grip?.y ?? 0) + (grip?.height ?? 0) / 2;
    await page.mouse.move((grip?.x ?? 0) + 2, y);
    await page.mouse.down();
    await page.mouse.move(0, y, { steps: 5 });
    await page.mouse.up();
    const widest = await handle.getAttribute("aria-valuemax");
    await expect(handle).toHaveAttribute("aria-valuenow", widest ?? "");
    expect(await rightOf(gantt)).toBeCloseTo(await edge(), 0);
    const left = (await gantt.boundingBox())?.x ?? 0;
    expect(left - (await rightOf(label))).toBeCloseTo(160, -1);

    // From the label of the first row, the arrows reach each column the Gantt covers: the grid
    // scrolls it out from under the Gantt, and nothing covers the active cell, the Gantt last.
    // The pointer left over the header of the mode, whose help opens over the cells: closed.
    await page.keyboard.press("Escape");
    await planning
      .getByRole("row", { name: /^1 .*Études/ })
      .getByRole("gridcell")
      .nth((await columnsOf(planning, { label: "Libellé" })).label)
      .click();
    const active = page.locator(":focus");
    const covered = () =>
      active.evaluate((cell) => {
        const bounds = cell.getBoundingClientRect();
        const hit = document.elementFromPoint(
          bounds.left + bounds.width / 2,
          bounds.top + bounds.height / 2,
        );
        return hit === null || !cell.contains(hit);
      });
    const reached: string[] = [];
    for (let step = 0; step < 20 && !reached.includes("gantt"); step += 1) {
      await page.keyboard.press("ArrowRight");
      await expect(active).toHaveAttribute("data-row", "0");
      const column = (await active.getAttribute("data-column")) ?? "";
      expect(await covered(), `the active cell of ${column}`).toBe(false);
      reached.push(column);
    }
    expect(reached).toContain("description");
    expect(reached.at(-1)).toBe("gantt");

    // [US-3730] A double click on the separator gives the Gantt its width by default back.
    await expectResetByDoubleClick(handle, initial);
  });
});

/**
 * How long a path holds the server actions it proves the sort does not wait for: longer than the
 * wait of the address, so that a sort which waited for them would fail.
 */
const HELD = WORKING + 5_000;

test("asks the server for the sort of a column clicked, both ways, by the parameters of the contract @shared", async ({
  page,
}) => {
  // Three bounds of a screen of grid (`WORKING`): more than the thirty seconds of a test.
  test.slow();
  await openHydrated(page, GRID);
  const header = grid(page).getByRole("columnheader", { name: "Calculé Montant (année de réf.)" });
  await expect(header).not.toHaveAttribute("aria-sort");
  await header.getByRole("button").click();
  await expect(page).toHaveURL(`${GRID}?sort_by=base_amount&sort_order=asc`, { timeout: WORKING });
  await expect(header).toHaveAttribute("aria-sort", "ascending");
  await header.getByRole("button").click();
  await expect(page).toHaveURL(`${GRID}?sort_by=base_amount&sort_order=desc`, {
    timeout: WORKING,
  });
  await expect(header).toHaveAttribute("aria-sort", "descending");
  await expect(grid(page)).toHaveAttribute("aria-busy", "false");
  // The rows are those of the answer, in its order: the fake back serves the same example
  // whatever the sort (US-0110, gap on WF-IHM-0060-A), and the grid reorders nothing. The service
  // sorts the lines under their task (`sorts the lines under each task…`, below): it is the order
  // of its answer, not the fake back's, that the grid then shows.
  if (!inService) {
    await expect(grid(page)).toHaveAttribute("aria-rowcount", ROW_COUNT);
    await expect(grid(page).getByRole("row").nth(1)).toHaveAccessibleName(/^1 .*Études/);
  } else {
    // The grid still holds lines of the witness: a first row of data after the header rows.
    await expect(grid(page).getByRole("row").nth(2)).toBeVisible();
    expect(Number(await grid(page).getAttribute("aria-rowcount"))).toBeGreaterThan(2);
  }
});

test("shows the sort asked without waiting for the server actions of the page, its preference among them @shared", async ({
  page,
}) => {
  // The opening and the sort, each in the bound of a grid, beside actions held longer than one
  // (`HELD`): more than the thirty seconds of a test.
  test.slow();
  // Every server action of the page held longer than the wait of an address (`HELD`) — the
  // preference of the sort among them. Next shows a navigation only once the server actions
  // dispatched after it have answered: the preference is written once the sort is shown, and the
  // page opens without any — an action goes to the address the page shows as it is dispatched.
  const dispatched: string[] = [];
  // The actions held are let go before the test ends, whatever it ends in (#1720).
  const held = await holdRoute(page, `**${GRID}*`, async (route, released) => {
    if (route.request().headers()["next-action"] !== undefined) {
      dispatched.push(route.request().url());
      await pause(HELD, released);
    }
  });
  try {
    await openHydrated(page, GRID);
    const header = grid(page).getByRole("columnheader", {
      name: "Calculé Montant (année de réf.)",
    });
    await header.getByRole("button").click();
    await expect(page).toHaveURL(`${GRID}?sort_by=base_amount&sort_order=asc`, {
      timeout: WORKING,
    });
    await expect(header).toHaveAttribute("aria-sort", "ascending");
    expect(dispatched.filter((url) => !url.includes("?sort_by="))).toEqual([]);
  } finally {
    await held.release();
  }
});

test("shows the sort asked without waiting for the totals a searched grid reads anew after a write", async ({
  page,
}) => {
  // The opening and the sort, each in the bound of a grid, beside actions held longer than one
  // (`HELD`): more than the thirty seconds of a test.
  test.slow();
  // A grid read with a search reads its totals anew once its writes answered, by a server action
  // of its own, held here longer than the wait of an address (`HELD`): it leaves before the sort is
  // clicked, and Next shows a navigation without waiting for the actions dispatched before it.
  const isRetotal = (request: Request) =>
    request.headers()["next-action"] !== undefined &&
    (request.postData() ?? "").includes("revue") &&
    !(request.postData() ?? "").includes("lock_version");
  // The action held is let go before the test ends, whatever it ends in (#1720).
  const held = await holdRoute(page, `**${REMAINING}*`, async (route, released) => {
    if (isRetotal(route.request())) {
      await pause(HELD, released);
    }
  });
  try {
    await openHydrated(page, `${REMAINING}?search=revue`);
    // The effort of row 10, a line of labour, re-estimated: the main structure of the project in
    // progress lists the remaining to commit available, where it lists the estimate unavailable,
    // and the fake back answers the write whatever is sent.
    const remaining = remainingGrid(page);
    const effort = await remaining
      .getByRole("columnheader", { name: "Charge (h)", exact: true })
      .evaluate((th) => (th instanceof HTMLTableCellElement ? th.cellIndex : -1));
    const hours = rowAt(remaining, 10).getByRole("gridcell").nth(effort);
    await hours.click();
    await page.keyboard.type("9");
    const retotal = page.waitForRequest(isRetotal);
    await page.keyboard.press("Enter");
    await retotal;
    await expect(hours.getByRole("textbox")).toHaveCount(0);
    const header = remaining.getByRole("columnheader", { name: "Calculé Montant budgété" });
    await header.getByRole("button").click();
    await expect(page).toHaveURL(
      `${REMAINING}?search=revue&sort_by=budgeted_amount&sort_order=asc`,
      { timeout: WORKING },
    );
    await expect(header).toHaveAttribute("aria-sort", "ascending");
  } finally {
    await held.release();
  }
});

test("hides a column chosen in the menu of the columns, and searches the labels on the server, the field keeping the focus @shared", async ({
  page,
}) => {
  await openHydrated(page, GRID);
  await page.getByRole("button", { name: "Colonnes" }).click();
  await page.getByRole("menuitemcheckbox", { name: "Qté" }).click();
  await page.keyboard.press("Escape");
  await expect(grid(page).getByRole("columnheader", { name: "Qté" })).toHaveCount(0);
  await expect(grid(page).getByRole("columnheader", { name: "Charge (h)" })).toBeVisible();

  const search = page.getByRole("searchbox", { name: "Rechercher un libellé" });
  await search.fill("revue");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(`${GRID}?search=revue`, { timeout: WORKING });
  // The address shown is the one the grid was read under: the field stayed, with the focus and the
  // search, never remounted for it (#553).
  await expect(search).toBeFocused();
  await expect(search).toHaveValue("revue");
});

test("folds a task over its lines and the tree down to a level, the keyboard going through the rows that stay @shared", async ({
  page,
}) => {
  await openHydrated(page, GRID);
  await expect(grid(page)).toHaveAttribute("aria-rowcount", ROW_COUNT);
  // A task of the core at the third level, over its line, before its next sibling, row 17.
  const task = grid(page).getByRole("row", { name: /^15 .*Relance du fournisseur/ });
  const line = grid(page).getByRole("row", { name: /^16 .*Frais de relance/ });
  await expect(task).toHaveAttribute("aria-expanded", "true");
  await expect(line).toBeVisible();

  // Alt and minus on a cell of the task folds its lines; the down arrow goes to the next task.
  const label = task.getByRole("gridcell").nth(1);
  await label.click();
  await page.keyboard.press("Alt+Minus");
  await expect(task).toHaveAttribute("aria-expanded", "false");
  await expect(line).toHaveCount(0);
  await expect(label).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await expect(rowAt(grid(page), 16).getByRole("gridcell").nth(1)).toBeFocused();
  await expect(rowAt(grid(page), 16)).toHaveAccessibleName(/^17 .*Transport exceptionnel/);
  await expect(rowAt(grid(page), 16)).toHaveAttribute("aria-level", "3");

  // The bar folds the tree whole, down to a level, and unfolds it whole.
  const tree = page.getByRole("button", { name: "Arbre" });
  const menu = page.getByRole("menu");
  await openMenu(tree, menu);
  await menu.getByRole("menuitem", { name: "Tout plier" }).click();
  const first = edges(page).first;
  await expect(first).toHaveAttribute("aria-expanded", "false");
  await expect(task).toHaveCount(0);
  await expect(rowAt(grid(page), 2)).toHaveAttribute("aria-level", "1");
  await openMenu(tree, menu);
  await menu.getByRole("menuitem", { name: "Jusqu’au niveau 3" }).click();
  await expect(task).toHaveAttribute("aria-expanded", "false");
  await expect(line).toHaveCount(0);
  await openMenu(tree, menu);
  await menu.getByRole("menuitem", { name: "Tout déplier" }).click();
  await expect(grid(page)).toHaveAttribute("aria-rowcount", ROW_COUNT);
  await expect(line).toBeVisible();
});

test("sorts the lines under each task of the estimate by their amount, in both ways, by the service, without moving the tasks @shared [WF-IHM-0060-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the service sorts the lines it keeps, which the fake back does not");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Tri", {
    lines: ["3000.00", "1000.00", "2000.00"],
  });
  await openHydrated(page, seeded.estimate);
  const table = grid(page);
  const header = table.getByRole("columnheader", { name: "Calculé Montant (année de réf.)" });
  await expect(header).not.toHaveAttribute("aria-sort");
  const at = await columnsOf(table, { reference: "Montant (année de réf.)", label: "Libellé" });
  const amounts = () =>
    Promise.all(
      [3, 4, 5].map((row) => rowAt(table, row).getByRole("gridcell").nth(at.reference).innerText()),
    );
  const plain = (text: string) => text.replace(/\s/g, " ");
  await expect(async () => {
    expect((await amounts()).map(plain)).toEqual(["3 000,00 €", "1 000,00 €", "2 000,00 €"]);
  }).toPass({ timeout: WORKING });

  // Ascending: the lines are reordered under their task, the two tasks stay where the plan puts
  // them.
  await header.getByRole("button").click();
  await expect(header).toHaveAttribute("aria-sort", "ascending", { timeout: WORKING });
  await expect(async () => {
    expect((await amounts()).map(plain)).toEqual(["1 000,00 €", "2 000,00 €", "3 000,00 €"]);
  }).toPass({ timeout: WORKING });
  await expect(rowAt(table, 1)).toContainText("Phase");
  await expect(rowAt(table, 2)).toContainText("Tâche du devis");

  // Descending.
  await header.getByRole("button").click();
  await expect(header).toHaveAttribute("aria-sort", "descending", { timeout: WORKING });
  await expect(async () => {
    expect((await amounts()).map(plain)).toEqual(["3 000,00 €", "2 000,00 €", "1 000,00 €"]);
  }).toPass({ timeout: WORKING });
  await expect(rowAt(table, 1)).toContainText("Phase");
  await expect(rowAt(table, 2)).toContainText("Tâche du devis");
});
