// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The row of the active cell of a grid is marked outside of the focus (US-3690, #4943): on the work
 * breakdown of the witness, a click on a cell of a row, the pointer moved elsewhere on the page and
 * the focus given to a button of the bar — which `:focus-visible`, that the browser decides, would
 * not follow — leave the row marked, by `data-active-row` and by the background of the rows
 * selected, and the command of the bar acts on that row. Colours are read as computed, never
 * compared as images. Against the fake back alone: it keeps nothing, and the command only opens
 * its form.
 */
import { expect, type Locator, test } from "@playwright/test";

import { WORKING } from "./bounds";
import { openHydrated } from "./hydration";

const PROJECT = "/projects/01926f3a-7c00-7000-8000-000000000001";
const ITEM = "Poste 1.1";

/** The background a row draws on its first cell, as the browser computes it. */
function background(row: Locator): Promise<string> {
  return row
    .locator("td")
    .first()
    .evaluate((cell) => getComputedStyle(cell).backgroundColor);
}

test("marks the row of the active cell once the pointer has left and the focus is on the bar, whose command acts on it [US-3690]", async ({
  page,
}) => {
  await openHydrated(page, `${PROJECT}/settings`);
  const tree = page.getByRole("main").getByRole("treegrid", { name: "Lotissement" });
  const row = tree.getByRole("row", { name: new RegExp(ITEM) });
  const other = tree.getByRole("row", { name: /Lot 1/ }).first();
  await expect(row).toBeVisible({ timeout: WORKING });
  const unmarked = await background(row);
  await row.locator('[data-column="label"]').click();
  // The real pointer goes elsewhere on the page, the focus to a button of the bar.
  await page.mouse.move(2, 2);
  const rename = page.getByRole("button", { name: /^Renommer le poste/ });
  await rename.focus();
  await expect(rename).toBeFocused();
  await expect(row).toHaveAttribute("data-active-row", "true");
  await expect(other).not.toHaveAttribute("data-active-row", "true");
  expect(await background(row)).not.toBe(unmarked);
  expect(await background(other)).toBe(unmarked);
  // The command acts on the row marked.
  await rename.press("Enter");
  await expect(page.getByRole("textbox", { name: "Libellé" })).toHaveValue(ITEM, {
    timeout: WORKING,
  });
});
