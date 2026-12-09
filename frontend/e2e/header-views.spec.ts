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

// The fake back alone holds the witness's remaining to commit (EP-13), which every link offers.
const NO_VOLUME_IN_SERVICE =
  "the remaining to commit of the witness, with its four views, exists only in the fake back (EP-13)";
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";

/** The short labels of the links of the header of the remaining to commit, in their order. */
const VIEW_LABELS = ["Kanban", "Charge", "Dépenses", "Importer / Exporter"];

test("shows the links of its header with their labels where there is room, and all as icons alone where there is not, never one in two, named and with their tooltip @shared [US-4320]", async ({
  page,
}) => {
  test.skip(inService, NO_VOLUME_IN_SERVICE);
  test.slow();
  const commands = page.locator('[data-slot="screen-commands"]').first();
  const links = commands.getByRole("link");
  // Whether the label of each link is out of sight (`sr-only`): absolute, a point wide.
  const hidden = () =>
    links.evaluateAll((all) =>
      all.map((link) => getComputedStyle(link.querySelector("span") as Element).position),
    );
  const widths = { 1366: "static", 1280: "static", 1100: "absolute", 900: "absolute" } as const;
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
