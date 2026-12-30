// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Page } from "@playwright/test";

import { contractualise, prepare } from "./amendment-flow";
import { banner, structureButton, structureTab } from "./banner";
import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { seedPlanning } from "./planning-seed";
import { rowAt } from "./scroll";
import { API } from "./service/realm";

// What the fake back cannot replay: it keeps nothing, so the amendment « Préparer un avenant »
// creates (the structure 213 of its example) is never listed, and « Abandonner l’avenant » and «
// Mettre à jour l’avenant » have no state to act on (#1363). The paths play against the service, on
// a project the run creates and writes, and are tagged `@shared`.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

/** The button beside the tabs of the banner that names the amendment read. */
function named(page: Page, structure: string) {
  return structureButton(page, "Avenants", structure);
}

test("opens the amendment « Préparer un avenant » creates, names it in the banner, and abandons it back to the main structure @shared [US-2640] [WF-IHM-0020-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const seeded = await seedPlanning(page, browser, calls, manager, "Avenant ouvert");
    await prepare(page, seeded.own.path, seeded.ids.revision, "Avenant service");
    // The amendment is found by the service, listed, and its grid opens under its name (#1363).
    await expect(named(page, "Avenant service")).toBeVisible({ timeout: WORKING });
    await expect(page.getByRole("treegrid", { name: "Grille de planning" })).toBeVisible();
    // Up to date: it is merged, not updated, and abandoned.
    await expect(page.getByRole("button", { name: "Contractualiser l’avenant" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Mettre à jour l’avenant" })).toHaveCount(0);
    await page.getByRole("button", { name: "Abandonner l’avenant" }).click();
    const form = page.getByRole("form", { name: "Abandonner l’avenant" });
    await form.getByRole("button", { name: /Confirmer l’abandon/ }).click();
    await expect(page).not.toHaveURL(/structure=/, { timeout: WORKING });
    // The grid reads the main structure, the only one left: its tab is the one selected, and the
    // toggle « Avenants » (US-4960b) counts none, the revision having no amendment left. No count
    // of tasks is asserted: it is what `seedPlanning` wrote, not what this proves.
    await expect(page.getByText(/Structure principale/).first()).toBeVisible({ timeout: WORKING });
    await expect(structureTab(page, "Projet")).toHaveAttribute("aria-selected", "true");
    await expect(
      banner(page).getByRole("button", { name: "Avenants 0, 0 avenant" }),
    ).toHaveAttribute("aria-expanded", "false");
    await expect(named(page, "Avenant service")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Abandonner l’avenant" })).toHaveCount(0);
  } finally {
    await calls.dispose();
  }
});

// #7719: the counter of the amendment moves on with each entry of its grid, which the page does not
// read anew. Sent with the counter the page read, the abandon was refused as stale (412).
test("abandons an amendment right after a cell of its grid is entered, from the version the entry reached, not refused as stale @shared [US-5740]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const seeded = await seedPlanning(page, browser, calls, manager, "Avenant saisi");
    await prepare(page, seeded.own.path, seeded.ids.revision, "Avenant saisi");
    const grid = page.getByRole("treegrid", { name: "Grille de planning" });
    await expect(grid).toBeVisible({ timeout: WORKING });
    const at = await columnsOf(grid, { label: "Libellé" });
    await rowAt(grid, 5).getByRole("gridcell").nth(at.label).click();
    await page.keyboard.press("F2");
    await grid.getByRole("textbox", { name: "Libellé" }).fill("Installation et essais");
    await page.keyboard.press("Enter");
    await expect(rowAt(grid, 5)).toContainText("Installation et essais", { timeout: WORKING });
    await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
    await page.getByRole("button", { name: "Abandonner l’avenant" }).click();
    const form = page.getByRole("form", { name: "Abandonner l’avenant" });
    await form.getByRole("button", { name: /Confirmer l’abandon/ }).click();
    // The address left says the amendment gone: refused, the screen stays on it.
    await expect(page).not.toHaveURL(/structure=/, { timeout: WORKING });
    await expect(named(page, "Avenant saisi")).toHaveCount(0, { timeout: WORKING });
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  } finally {
    await calls.dispose();
  }
});

test("updates at its opening, without a question, an amendment in arrears whose update signals nothing, says it, and offers the merge @shared [US-4240] [WF-REV-0110-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const seeded = await seedPlanning(page, browser, calls, manager, "Avenant retard");
    const amendment = await prepare(
      page,
      seeded.own.path,
      seeded.ids.revision,
      "Avenant en retard",
    );
    // The main structure receives a task after the amendment was opened: it is to be updated.
    const written = await calls.post(
      `${API}/projects/${seeded.ids.project}/revisions/${seeded.ids.revision}/structures/${seeded.ids.structure}/nodes`,
      {
        headers: seeded.headers,
        data: {
          kind: "task",
          parent_id: null,
          task: { label: "Tâche reçue depuis", duration: { value: "1", unit: "d" } },
        },
      },
    );
    expect(written.status(), "POST nodes of the main structure").toBe(201);
    // Opened after it: the update only carries the task added, and signals nothing — it is applied
    // without a question, and a notice says so.
    await openHydrated(page, amendment);
    await expect(
      page.getByRole("status").filter({ hasText: "il a été mis à jour d’office" }),
    ).toBeVisible({ timeout: WORKING });
    // Read anew: the amendment is up to date, the grid presents what the project received, and the
    // merge is offered.
    await expect(page.getByRole("note").filter({ hasText: "est à actualiser" })).toHaveCount(0, {
      timeout: WORKING,
    });
    await expect(
      page.getByRole("treegrid", { name: "Grille de planning" }).getByText("Tâche reçue depuis"),
    ).toBeVisible({ timeout: WORKING });
    await expect(page.getByRole("region", { name: "Mise à jour de l’avenant" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Contractualiser l’avenant" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Mettre à jour l’avenant" })).toHaveCount(0);
    // Contractualised at last, against the service, to the end of the worker.
    await contractualise(page, "Avenant contractualisé");
  } finally {
    await calls.dispose();
  }
});
