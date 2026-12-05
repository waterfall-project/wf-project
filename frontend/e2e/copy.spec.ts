// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { test } from "./mode";
import { rowAt } from "./scroll";

// Rows copied from the estimate of the current revision of the witness project, which the fake
// back serves (`nodes`): the rows 2 to 4 selected by their handles, then Ctrl+C on a cell, as a
// user does before pasting them in a spreadsheet. What the clipboard of the browser holds is read
// back by the journey, the page never reading it (US-3980).
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const ESTIMATE = `/projects/${PROJECT}/revisions/${REVISION}/estimate`;

test("rows copied from a grid carry, for a spreadsheet, the columns shown under their headers [WF-IHM-0180-A]", async ({
  page,
}) => {
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await openHydrated(page, ESTIMATE);
  const grid = page.getByRole("treegrid", { name: "Grille de devis" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const handle = (number: number) =>
    grid.getByRole("gridcell", { name: `${String(number)} — poignée de la ligne`, exact: true });
  await expect(handle(2)).toBeVisible({ timeout: WORKING });
  await handle(2).click();
  await handle(4).click({ modifiers: ["Shift"] });
  await expect(page.getByRole("status").filter({ hasText: "3 lignes sélectionnées" })).toHaveCount(
    1,
  );
  const labelAt = (index: number) => rowAt(grid, index).getByRole("gridcell").nth(at.label);

  const cell = labelAt(1);
  await cell.click();
  await expect(cell).toBeFocused();
  await page.keyboard.press("ControlOrMeta+C");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  const rows = copied.split("\n").filter((row) => row !== "");
  // The headers of the columns shown, then the three rows selected in the order shown.
  const headers = rows[0]?.split("\t") ?? [];
  expect(headers).toEqual(expect.arrayContaining(["Libellé", "Catégorie", "Qté"]));
  expect(rows).toHaveLength(4);
  const label = headers.indexOf("Libellé");
  const copiedLabels = rows.slice(1).map((row) => row.split("\t")[label] ?? "");
  for (const [index, copiedLabel] of copiedLabels.entries()) {
    expect(copiedLabel).not.toBe("");
    await expect(labelAt(index + 1)).toContainText(copiedLabel);
  }
  // A cell copied alone, without a row selected: its value, without its header.
  await handle(2).click();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("status").filter({ hasText: "sélectionnée" })).toHaveCount(0);
  await cell.click();
  await page.keyboard.press("ControlOrMeta+C");
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(copiedLabels[0]);
});
