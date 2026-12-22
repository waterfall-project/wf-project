// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Locator } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { abandonOwnTask, identifyRisk } from "./risk-seed";

// The marks of a branch after its writes (US-4920), against the service alone: the fake back keeps
// nothing of what is written, and serves the first example of each answer. The path takes a
// project of the run, never PRJ-001 (#2193), and prepares the own estimate of a risk, a branch.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

/** The cell of the mark of a row: the first of its cells. */
function markOf(row: Locator): Locator {
  return row.getByRole("gridcell").first();
}

test("keeps the mark of a line modified after the entry of another of its cells, marks its task in the estimate and not in the planning, and a task abandoned then brought back by an undo @shared [WF-RIS-0030-A] [WF-REV-0110-A] [US-4920]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { own } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Marques de branche",
      "Reprise du montage",
    );
    await openHydrated(page, own);
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    await expect(grid).toBeVisible({ timeout: WORKING });
    const idle = () => expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
    const at = await columnsOf(grid, { effort: "Charge (h)", quantity: "Qté" });
    const line = grid.getByRole("row", { name: /Mise en service — Monteur câbleur/ });
    await expect(markOf(line)).toHaveText("", { timeout: WORKING });

    // Les heures d'une ligne portées à une autre valeur: the line is marked, its cell gives the
    // hours of the base.
    const effort = line.getByRole("gridcell").nth(at.effort);
    await effort.click();
    await page.keyboard.press("Enter");
    await page.keyboard.type("20");
    await page.keyboard.press("Enter");
    await idle();
    await expect(markOf(line)).toHaveText("MModifié", { timeout: WORKING });
    await expect(effort).toContainText(/Base\s*:/);

    // Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée.
    const quantity = line.getByRole("gridcell").nth(at.quantity);
    await quantity.click();
    await page.keyboard.press("Enter");
    await page.keyboard.type("2");
    await page.keyboard.press("Enter");
    await idle();
    await expect(quantity).toContainText(/Base\s*:/, { timeout: WORKING });
    await expect(markOf(line)).toHaveText("MModifié");
    await expect(effort).toContainText(/Base\s*:/);
    // Its task, whose amounts follow, is marked in the estimate.
    const task = grid
      .getByRole("row")
      .filter({ has: page.getByRole("gridcell", { name: /^(Plier )?Tâche Mise en service$/ }) });
    await expect(markOf(task)).toHaveText("MModifié");

    // Une tâche existante abandonnée est présentée retirée, à sa place; the undo brings it back,
    // and no row of it stays read removed.
    const review = /^(Plier )?Tâche Revue de conception$/;
    await abandonOwnTask(page, grid, "Revue de conception");
    await idle();
    const abandoned = grid
      .getByRole("row")
      .filter({ has: page.getByRole("gridcell", { name: review }) });
    await expect(markOf(abandoned)).toHaveText("-Retiré", { timeout: WORKING });
    await page.getByRole("button", { name: "Annuler", exact: true }).click();
    await idle();
    await expect(abandoned).toHaveCount(1, { timeout: WORKING });
    await expect(markOf(abandoned)).toHaveText("", { timeout: WORKING });

    // The planning of the same branch: the task whose line alone changed bears no mark.
    await openHydrated(page, own.replace("/estimate", "/planning"));
    const planning = page.getByRole("treegrid", { name: "Grille de planning" });
    await expect(planning).toBeVisible({ timeout: WORKING });
    const scheduled = planning
      .getByRole("row")
      .filter({ has: page.getByRole("gridcell", { name: /^(Plier )?Tâche Mise en service$/ }) });
    await expect(markOf(scheduled)).toHaveText("", { timeout: WORKING });
  } finally {
    await calls.dispose();
  }
});
