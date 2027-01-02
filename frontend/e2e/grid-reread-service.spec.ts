// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { idle } from "./estimate-seed";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { EARLY, SEEDED, seedPlanning } from "./planning-seed";
import { rowAt } from "./scroll";

// What the page shows out of the rows of its grid once a gesture reads the nodes alone (US-5740):
// the page itself is not read anew, so all that a gesture changes must come with the nodes. The
// fake back keeps nothing of what is written: the path plays against the service.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";
const NEW = "Note de calcul";
const PASTED = "Dossier de recette";

test("keeps the count of the header, the milestone, the Gantt, Undo and Redo right after a deletion, its undo, its redo, an insertion and a paste that creates, the page not read anew @shared [US-5740]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  // 2 → 3 → 4 → 5, finish to start: 4 is a milestone, which the deletion of 3 leaves without a
  // predecessor and brings back to the start of the planning.
  const seeded = await seedPlanning(page, browser, request, manager, "Relecture", { links: true });
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé", gantt: "Gantt" });
  const header = page.getByText(/· \d+ tâches$/);
  const row = (label: string) => grid.getByRole("row", { name: new RegExp(label) });
  const bar = (label: string) =>
    row(label)
      .getByRole("gridcell")
      .nth(at.gantt)
      .getByRole("img", { name: /^(Du|Jalon) / });
  const undo = page.getByRole("button", { name: "Annuler", exact: true });
  const redo = page.getByRole("button", { name: "Rétablir", exact: true });
  await expect(header).toContainText("· 7 tâches", { timeout: WORKING });
  await expect(bar(SEEDED[4])).toHaveAccessibleName(/^Jalon le /);
  const milestone = (await bar(SEEDED[4]).getAttribute("aria-label")) ?? "";
  expect(milestone).toMatch(/^Jalon le /);

  // The readings of the page from here on: `router.refresh()` asks its address again.
  const readings: string[] = [];
  page.on("request", (sent) => {
    const headers = sent.headers();
    if (headers.rsc !== undefined && headers["next-router-prefetch"] === undefined) {
      readings.push(sent.url());
    }
  });

  /** What the page shows without the task deleted. */
  const without = async () => {
    await expect(header).toContainText("· 6 tâches", { timeout: WORKING });
    await expect(row(SEEDED[3])).toHaveCount(0);
    await expect(bar(SEEDED[4])).toHaveAccessibleName(/^Jalon le /);
    await expect(bar(SEEDED[4])).not.toHaveAccessibleName(milestone);
    await idle(grid);
  };
  /** What it shows with it, as the page first read it. */
  const withIt = async () => {
    await expect(header).toContainText("· 7 tâches", { timeout: WORKING });
    await expect(bar(SEEDED[3])).toHaveAccessibleName(/^Du /);
    await expect(bar(SEEDED[4])).toHaveAccessibleName(milestone);
    await idle(grid);
  };

  await rowAt(grid, 3).getByRole("gridcell").nth(at.label).click();
  await page.keyboard.press("Control+Delete");
  await without();
  await expect(undo).not.toHaveAttribute("aria-disabled");
  await undo.click();
  await withIt();
  await expect(redo).not.toHaveAttribute("aria-disabled");
  await redo.click();
  await without();
  await undo.click();
  await withIt();

  // The gesture after them leaves from the version the last of them reached: it is not refused.
  await row(SEEDED[6]).getByRole("gridcell").nth(at.label).click({ button: "right" });
  await page.getByRole("menuitem", { name: "Insérer au-dessous" }).click();
  const dialog = page.getByRole("dialog", { name: "Insérer au-dessous" });
  await dialog.getByRole("textbox", { name: "Libellé" }).fill(NEW);
  await dialog.getByRole("button", { name: "Créer" }).click();
  await expect(header).toContainText("· 8 tâches", { timeout: WORKING });
  await expect(bar(NEW)).toHaveAccessibleName(/^Du /);
  await idle(grid);

  // A block of two lines on the last task: the first writes it as it is, the second is past the
  // last node, and the paste creates it (#2559).
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.evaluate((text) => navigator.clipboard.writeText(text), `${EARLY}\n${PASTED}\n`);
  await row(EARLY).getByRole("gridcell").nth(at.label).click();
  await page.keyboard.press("Control+v");
  await page
    .getByRole("dialog", { name: "Coller depuis un tableur" })
    .getByRole("button", { name: "Appliquer le collage" })
    .click();
  await expect(header).toContainText("· 9 tâches", { timeout: WORKING });
  await expect(bar(PASTED)).toHaveAccessibleName(/^Du /);
  await idle(grid);
  await expect(undo).not.toHaveAttribute("aria-disabled");
  await undo.click();
  await expect(header).toContainText("· 8 tâches", { timeout: WORKING });
  await expect(row(PASTED)).toHaveCount(0);
  await expect(redo).not.toHaveAttribute("aria-disabled");
  await idle(grid);

  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  expect(readings).toEqual([]);
});
