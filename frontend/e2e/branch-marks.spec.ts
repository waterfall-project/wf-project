// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Locator, type Page, test } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";

// The grids of a branch (US-4920), against the fake back, which serves the installation on site of
// the amendment 2 (`nodes_amendment`): each grid marks a task modified only where a value it shows
// differs, and the cell that differs gives the value of the base, at the keyboard as at the
// pointer.
// The marks that hold after an entry are the service's, which keeps what is written
// (`branch-marks.dom.test.tsx` proves them on the answers of the contract).
const IN_REVISION =
  "/projects/01926f3a-7c00-7000-8000-000000000001/revisions/01926f3a-7c00-7000-8000-000000000102";
const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";

/** The cell of the mark of a row of a grid: the first of its cells. */
function markOf(grid: Locator, label: RegExp): Locator {
  return grid.getByRole("row", { name: label }).getByRole("gridcell").first();
}

/** Move the focus from a cell to another on its right, by the arrows. */
async function reachByKeyboard(page: Page, from: Locator, to: Locator): Promise<void> {
  await from.click();
  await expect(async () => {
    if (!(await to.evaluate((cell) => cell === document.activeElement))) {
      await page.keyboard.press("ArrowRight");
    }
    await expect(to).toBeFocused({ timeout: 500 });
  }).toPass({ timeout: WORKING });
}

test("marks a task in the planning by its dates and not by its amounts, and the same task in the estimate by its amounts [WF-REV-0110-A] [WF-IHM-0070-A]", async ({
  page,
}) => {
  // Chaque grille ne présente modifiées que les tâches et les lignes dont une valeur qu'elle
  // montre diffère: « Montage des armoires sur site » differs by its amounts alone.
  await openHydrated(page, `${IN_REVISION}/planning?structure=${AMENDMENT}`);
  const planning = page.getByRole("treegrid", { name: "Grille de planning" });
  await expect(markOf(planning, /Mise en service/)).toHaveText("MModifié", { timeout: WORKING });
  await expect(markOf(planning, /Montage des armoires sur site/)).toHaveText("");
  await expect(markOf(planning, /Reprise des essais de câblage/)).toHaveText("+Ajouté");

  await openHydrated(page, `${IN_REVISION}/estimate?structure=${AMENDMENT}`);
  const estimate = page.getByRole("treegrid", { name: "Grille de devis" });
  await expect(markOf(estimate, /Montage des armoires sur site/)).toHaveText("MModifié", {
    timeout: WORKING,
  });
  await expect(markOf(estimate, /Assistance aux essais de câblage/)).toHaveText("-Retiré");
});

test("gives the value of the base of a cell that differs on a branch, at the keyboard [WF-RIS-0030-A] [WF-IHM-0100-A]", async ({
  page,
}) => {
  // La cellule des heures de la ligne porte la marque d'une valeur modifiée et donne la valeur du
  // projet: the hours of « Mise en service sur site », 80 in the base.
  await openHydrated(page, `${IN_REVISION}/estimate?structure=${AMENDMENT}`);
  const estimate = page.getByRole("treegrid", { name: "Grille de devis" });
  const line = estimate.getByRole("row", { name: /Mise en service sur site/ });
  await expect(line.getByRole("gridcell").first()).toHaveText("MModifié", { timeout: WORKING });
  const at = await columnsOf(estimate, { label: "Libellé", hours: "Charge (h)" });
  const hours = line.getByRole("gridcell").nth(at.hours);
  await expect(hours).toContainText(/Base\s*:\s*80/);
  await reachByKeyboard(page, line.getByRole("gridcell").nth(at.label), hours);
  await expect(page.getByRole("tooltip").filter({ hasText: /^Base\s*:\s*80/ })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("tooltip").filter({ hasText: /^Base\s*:/ })).toHaveCount(0);
});
