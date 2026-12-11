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
import { inService, test } from "./mode";

// These paths do not carry the tag of the project `shared`: against the service they are skipped,
// and a skipped test has no seconds, so the durations of the service could never know the file.
// Whoever lifts the guard below gives them the tag back and refreshes the durations
// (`make e2e-durations`).
// The fake back alone holds the remaining to commit of the witness (EP-36), which each link offers:
const NO_VOLUME_IN_SERVICE =
  "the remaining to commit of the witness, with its four views, exists only in the fake back (EP-36)";
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";

/** The short labels of the links of the header of the remaining to commit, in their order. */
const VIEW_LABELS = ["Kanban", "Charge", "Dépenses", "Importer / Exporter"];

test("shows the links of its header with their labels where there is room, and all as icons alone where there is not, never one in two, named and with their tooltip [US-4320]", async ({
  page,
}) => {
  test.skip(inService, NO_VOLUME_IN_SERVICE);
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
test.describe("measures the switch of the links of a header to icons alone at every width [US-4320]", () => {
  const SCREENS = [
    { name: "estimate", path: "estimate", links: 3 },
    { name: "remaining", path: "remaining?subproject_id=" + SUBPROJECT, links: 4 },
  ] as const;
  for (const screen of SCREENS) {
    test(`on the ${screen.name} (${String(screen.links)} links)`, async ({ page }) => {
      test.skip(inService, NO_VOLUME_IN_SERVICE);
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
