// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The buttons of the header of a screen (US-4320, #5681), measured in a browser, where the query of
 * the container is: on the remaining to commit, whose header links to the four views — the Kanban,
 * the workload, the spending and the imports and exports —, the links bear their short labels where
 * there is room, and are all icons alone where there is not, together, never one in two; named, and
 * with their tooltip. What one render tells — the order, the labels, the tooltip — is held by
 * `page-header.dom.test.tsx`.
 */
import { expect } from "@playwright/test";

import { openHydrated } from "./hydration";
import { test } from "./mode";

// The paths play against the fake back and against the service (`@shared`): the witness the
// service loads holds the remaining to commit of PRJ-001 and its four views, as the fake back does
// (US-4750, surveyed in #6368). The links and their widths do not depend on the figures read.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";

/** The short labels of the links of the header of the remaining to commit, in their order. */
const VIEW_LABELS = ["Kanban", "Charge", "Dépenses", "Importer / Exporter"];

test("shows the links of its header with their labels where there is room, and all as icons alone where there is not, never one in two, named and with their tooltip @shared [US-4320]", async ({
  page,
}) => {
  test.slow();
  const commands = page.locator('[data-slot="screen-commands"]').first();
  const links = commands.getByRole("link");
  // Whether the label of each link is out of sight (`sr-only`): absolute, a point wide.
  const hidden = () =>
    links.evaluateAll((all) =>
      all.map((link) => {
        const label = link.querySelector("span");
        if (label === null) {
          throw new Error(`the link ${link.getAttribute("href") ?? ""} has no label`);
        }
        return getComputedStyle(label).position;
      }),
    );
  // Five views with the button « Exporter »: the labels need more than 1280 points (US-4260).
  const widths = { 1366: "static", 1280: "absolute", 1100: "absolute", 900: "absolute" } as const;
  for (const [width, position] of Object.entries(widths)) {
    await page.setViewportSize({ width: Number(width), height: 800 });
    await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
    await expect(links).toHaveCount(VIEW_LABELS.length);
    // All with their labels, or all icons alone: one query on the header, for every link.
    expect(await hidden(), `the labels at ${width} points`).toEqual(
      VIEW_LABELS.map(() => position),
    );
    for (const label of VIEW_LABELS) {
      await expect(commands.getByRole("link", { name: label, exact: true })).toBeVisible();
    }
  }
  // Icons alone, the tooltip says the full name of the view.
  await commands.getByRole("link", { name: "Charge", exact: true }).hover();
  await expect(page.locator("[data-slot=tooltip-content]")).toContainText("Plan de charge");
});

/**
 * The same, measured whatever the number of links, which the thresholds of `COLLAPSE` are written
 * by: on the estimate, whose header links to three views, and on the remaining to commit, to four,
 * the width of the window goes down by steps. At every step the links are all with their labels or
 * all icons alone, never one in two; with their labels they sit on one line, inside the header,
 * none cut; and once icons alone, never labels again as the window narrows — so that the switch is
 * where there is no room left, neither before (labels cut) nor long after.
 */
test.describe("measures the switch of the links of a header to icons alone at every width @shared [US-4320]", () => {
  const SCREENS = [
    { name: "estimate", path: "estimate", links: 3 },
    { name: "remaining", path: "remaining?subproject_id=" + SUBPROJECT, links: 4 },
  ] as const;
  for (const screen of SCREENS) {
    test(`on the ${screen.name} (${String(screen.links)} links)`, async ({ page }) => {
      test.slow();
      await page.setViewportSize({ width: 1600, height: 800 });
      await openHydrated(page, `${IN_REVISION}/${screen.path}`);
      const commands = page.locator('[data-slot="screen-commands"]').first();
      const links = commands.getByRole("link");
      await expect(links).toHaveCount(screen.links);
      let collapsed = false;
      let widest = 0;
      for (let width = 1600; width >= 600; width -= 20) {
        await page.setViewportSize({ width, height: 800 });
        const read = await links.evaluateAll((all) => {
          const header = all[0]?.closest("[data-slot=screen-commands]")?.parentElement;
          const room = header?.getBoundingClientRect().right ?? 0;
          return all.map((link) => {
            const box = link.getBoundingClientRect();
            const label = link.querySelector("span");
            if (label === null) {
              throw new Error(`the link ${link.getAttribute("href") ?? ""} has no label`);
            }
            return {
              position: getComputedStyle(label).position,
              height: box.height,
              right: box.right,
              cut: link.scrollWidth > link.clientWidth,
              room,
            };
          });
        });
        const positions = new Set(read.map((link) => link.position));
        expect(positions.size, `one state at ${String(width)} points`).toBe(1);
        if (positions.has("absolute")) {
          collapsed = true;
          continue;
        }
        expect(collapsed, `labels again at ${String(width)} points`).toBe(false);
        widest = width;
        for (const link of read) {
          expect(link.cut, `a label cut at ${String(width)} points`).toBe(false);
          expect(link.right, `outside the header at ${String(width)} points`).toBeLessThanOrEqual(
            link.room + 1,
          );
          expect(link.height, `a label on two lines at ${String(width)} points`).toBe(
            read[0]?.height,
          );
        }
      }
      // The labels fit somewhere, and the icons alone take over below.
      expect(widest).toBeGreaterThan(600);
      expect(collapsed).toBe(true);
    });
  }
});

/** The width of the title block the commands leave beside them: 24 rem (`page-header.tsx`). */
const TITLE_FLOOR = 384;

/**
 * Count the rows a flex row that wraps lays items of these widths out on, in a room so wide, with
 * this gap between two of them: each goes on the row under way while it fits, as the browser does.
 */
function rowsOf(widths: readonly number[], room: number, gap: number): number {
  let rows = 0;
  let line = 0;
  for (const width of widths) {
    if (rows === 0 || line + gap + width > room + 0.5) {
      rows += 1;
      line = width;
    } else {
      line += gap + width;
    }
  }
  return rows;
}

// #3997: the commands of the remaining to commit (`commandsKeepWidth`) keep their natural width and
// go under the title, whole, when they do not fit beside it with the title at 24 rem. A command
// cannot be proven whole by its own `scrollWidth`: a label that wraps, or that cannot, overflows
// nothing. Each is compared with its width measured with no constraint — the bar of the commands
// taken out of the flow, at its widest, its links as the query of the header left them —; beside
// the title they sit on one row and the title keeps its 24 rem, under it they take the rows their
// widths need in the width of the header, no more, and the title its 24 rem, or the whole header
// when the window is narrower (`min(100%,24rem)`).
for (const width of [360, 480, 600, 840, 900, 1000, 1100, 1280]) {
  test(`lays the commands of the remaining to commit out at their natural width, beside the title on one row with 24 rem left to it, or under it on the rows their widths need, in a window of ${String(width)} points @shared [US-3410]`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
    const commands = page.locator('[data-slot="screen-commands"]').first();
    await expect(commands.locator(":scope > *").first()).toBeVisible();
    const read = await commands.evaluate((slot: HTMLElement) => {
      const header = slot.parentElement;
      const block = slot.previousElementSibling;
      if (header === null || block === null) {
        throw new Error("the commands are not beside a title block in a header");
      }
      const items = [...slot.children];
      const laid = items.map((item) => item.getBoundingClientRect());
      const bar = slot.getBoundingClientRect();
      const title = block.getBoundingClientRect();
      // Measured in the same render as the layout, then given back: the container of the header
      // is sized by its parent, so its links keep their state while the bar is out of the flow.
      const kept = slot.getAttribute("style");
      let natural: number[];
      try {
        slot.style.setProperty("position", "absolute", "important");
        slot.style.setProperty("width", "max-content", "important");
        slot.style.setProperty("max-width", "none", "important");
        slot.style.setProperty("flex-wrap", "nowrap", "important");
        natural = items.map((item) => item.getBoundingClientRect().width);
      } finally {
        if (kept === null) {
          slot.removeAttribute("style");
        } else {
          slot.setAttribute("style", kept);
        }
      }
      return {
        widths: laid.map((box) => box.width),
        tops: laid.map((box) => Math.round(box.top)),
        natural,
        gap: Number.parseFloat(getComputedStyle(slot).columnGap) || 0,
        room: header.getBoundingClientRect().width,
        right: bar.right,
        under: bar.top >= title.bottom - 1,
        block: title.width,
      };
    });
    expect(read.widths.length).toBeGreaterThanOrEqual(1);
    expect(read.right).toBeLessThanOrEqual(width);
    for (const [index, natural] of read.natural.entries()) {
      expect(
        read.widths[index],
        `command ${String(index + 1)} at its natural width`,
      ).toBeGreaterThanOrEqual(natural - 0.5);
    }
    const rows = new Set(read.tops).size;
    if (read.under) {
      expect(rows, "the rows of the commands under the title").toBe(
        rowsOf(read.natural, read.room, read.gap),
      );
    } else {
      // Beside the title: on one row, not a column of buttons squeezed by it.
      expect(rows, "the rows of the commands beside the title").toBe(1);
    }
    expect(read.block, "the title block").toBeGreaterThanOrEqual(
      Math.min(TITLE_FLOOR, read.room) - 0.5,
    );
  });
}
