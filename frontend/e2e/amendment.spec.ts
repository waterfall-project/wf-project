// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Page, test } from "@playwright/test";

import { WORKING } from "./bounds";
import { openHydrated } from "./hydration";
import { PANEL, TRACKER } from "./names";

// The journey of an amendment (US-0510), against the fake back, which keeps nothing: it serves the
// first example of each operation whatever was sent. The amendment is prepared from the current
// revision (`create_structure`), whose answer — the example `amendment_created`, the structure
// 213 — leads the screen to the grid of the planning on it; the fake back lists the amendment 2 of
// the current revision at the structure 203 (`structures`), which the journeys that follow open at
// its address: a task added in its grid, then the amendment contractualised, its report read
// (`structure_merge_report`), the version name asked and the merge followed in « Tâches de fond »;
// its end and the new reference are read in `amendment.dom.test.tsx`, the fake back reading every
// task by its first example. What the front sends is proven by `amendment.dom.test.tsx`.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";
const CREATED = "01926f3a-7c00-7000-8000-000000000213";

/** Open the planning of the amendment 2, hydrated. */
async function openAmendment(page: Page): Promise<void> {
  await openHydrated(page, `${IN_REVISION}/planning?structure=${AMENDMENT}`);
}

test("prepares an amendment from the current revision: a label asked, the differential created and opened in the planning", async ({
  page,
}) => {
  await openHydrated(page, `/projects/${PROJECT}/revisions?revision_id=${REVISION}`);
  const commands = page.getByRole("main").getByRole("region", { name: "Commandes" });
  await commands.getByRole("button", { name: "Préparer un avenant" }).click();
  const form = commands.getByRole("form", { name: "Préparer un avenant" });
  await form.getByRole("textbox", { name: "Libellé de l’avenant" }).fill("Avenant 3");
  await form.getByRole("button", { name: "Créer l’avenant" }).click();
  await expect(page).toHaveURL(`${IN_REVISION}/planning?structure=${CREATED}`, {
    timeout: WORKING,
  });
});

test("opens an amendment from the tab « Avenants » of the grid, in the same grid, without the screen of the revisions [US-4960]", async ({
  page,
}) => {
  await openHydrated(page, `${IN_REVISION}/estimate`);
  const banner = page.getByRole("region", { name: "Contexte de lecture" });
  await banner.getByRole("button", { name: "Nouvel avenant" }).click();
  const form = banner.getByRole("form", { name: "Nouvel avenant" });
  await form.getByRole("textbox", { name: "Libellé de l’avenant" }).fill("Avenant 3");
  await form.getByRole("button", { name: "Créer l’avenant" }).click();
  await expect(page).toHaveURL(`${IN_REVISION}/estimate?structure=${CREATED}`, {
    timeout: WORKING,
  });
});

test("adds a task in the grid of the amendment, said and read anew", async ({ page }) => {
  test.slow();
  await openAmendment(page);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const task = grid.getByRole("row", { name: /Montage des armoires sur site/ });
  const cell = task.getByRole("gridcell").nth(2);
  await cell.click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Insérer au-dessous" })
    .click();
  const dialog = page.getByRole("dialog", { name: "Insérer au-dessous" });
  await dialog.getByRole("textbox", { name: "Libellé" }).fill("Essais de réception");
  await dialog.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText(/créée\./).first()).toBeVisible({ timeout: WORKING });
});

test("reads the amount of the amendment at the head of its grid, and in the report of its merge, the grid still in view under it [WF-REV-0100-A]", async ({
  page,
}) => {
  test.slow();
  await openAmendment(page);
  const amount = page.getByRole("region", { name: "Montant de l’avenant" });
  await expect(amount).toBeInViewport({ ratio: 1 });
  await expect(amount).toContainText("+3 180,00");
  await expect(amount.getByRole("list", { name: "Par nature de coût" })).toContainText(
    "Main-d'œuvre +3 180,00",
  );
  // The amount to update is read against the project of the last update, not today's: the example
  // lists the amendment up to date, so the mention is not there (`amendment-amount.dom.test.tsx`).
  await expect(amount).not.toContainText("À actualiser");
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  await expect(
    grid
      .getByRole("row", { name: /Montage des armoires sur site/ })
      .getByRole("gridcell")
      .first(),
  ).toBeInViewport({ ratio: 1 });
  await page.getByRole("button", { name: "Contractualiser l’avenant" }).click();
  const form = page.getByRole("form", { name: "Contractualiser l’avenant" });
  await expect(form.getByRole("region", { name: "Montant de l’avenant" })).toContainText(
    "+3 180,00",
    { timeout: WORKING },
  );
});

test("lists the amount of the amendment on the screen of the revisions [WF-REV-0100-A]", async ({
  page,
}) => {
  await openHydrated(page, `/projects/${PROJECT}/revisions?revision_id=${REVISION}`);
  const panel = page.getByRole("table", { name: "Avenants et chiffrages des risques" });
  const row = panel.getByRole("row", { name: /Avenant 2/ });
  await expect(row).toContainText("+3 180,00");
});

test("contractualises the amendment: the report read with its marks, the version name asked, the merge followed in the shell [WF-REV-0050-A]", async ({
  page,
}) => {
  test.slow();
  await openAmendment(page);
  await page.getByRole("button", { name: "Contractualiser l’avenant" }).click();
  const form = page.getByRole("form", { name: "Contractualiser l’avenant" });
  const counts = form.getByRole("list", { name: "Écarts par objet" });
  await expect(counts).toBeVisible({ timeout: WORKING });
  await expect(counts).toContainText("2 ajoutées");
  await expect(form.getByRole("table", { name: /écarts/i })).toContainText("Essais sur site");

  // The version name is asked before the confirmation can be given.
  const confirm = form.getByRole("button", { name: "Confirmer la fusion" });
  await expect(confirm).toHaveAttribute("aria-disabled", "true");
  await form.getByRole("textbox", { name: "Nom de version" }).fill("Avenant 2");
  await confirm.click();
  await expect(form).toHaveCount(0);

  // The merge is followed in « Tâches de fond ». The fake back reads any task by its first example,
  // under another identifier than the queued merge's: the end of the merge, and the reference it
  // tells, are proven by `amendment.dom.test.tsx`, which reads the examples of the merge.
  await page.getByRole("button", { name: TRACKER }).click();
  const tasks = page.getByRole("dialog", { name: PANEL });
  await expect(tasks.getByRole("region", { name: "Tâches de fond" })).toBeVisible({
    timeout: WORKING,
  });
  await expect(
    tasks.getByText("Fusion d’une structure « Avenant 2 »", { exact: true }),
  ).toBeVisible();
});

test("abandons at the report: nothing is merged and the command stays offered [WF-REV-0050-A]", async ({
  page,
}) => {
  await openAmendment(page);
  await page.getByRole("button", { name: "Contractualiser l’avenant" }).click();
  const form = page.getByRole("form", { name: "Contractualiser l’avenant" });
  await expect(form.getByRole("list", { name: "Écarts par objet" })).toBeVisible({
    timeout: WORKING,
  });
  await form.getByRole("button", { name: "Annuler" }).click();
  await expect(form).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Contractualiser l’avenant" })).toBeFocused();
});

// « Écarts seulement » (US-0700): written in the address, said in the banner, the grid read anew.
// The fake back keeps no filter — it serves the same example whatever the address names — so what
// the server retains is proven by `planning/page.test.tsx` and `estimate/page.test.tsx`, on the
// example `nodes_amendment_differences`; this journey proves the gesture, the address, the chip and
// the lift.
const DIFFERENCES = "added%2Cremoved%2Cmodified";

for (const [segment, name] of [
  ["planning", "Grille de planning"],
  ["estimate", "Grille de devis"],
] as const) {
  test(`retains the differences alone in the ${segment} grid of the amendment: pressed, in the address and the banner, lifted by its chip [WF-REV-0100-A]`, async ({
    page,
  }) => {
    await openHydrated(page, `${IN_REVISION}/${segment}?structure=${AMENDMENT}`);
    const only = page.getByRole("button", { name: "Écarts seulement" });
    await expect(only).toHaveAttribute("aria-pressed", "false");
    await only.click();
    await expect(page).toHaveURL(new RegExp(`difference=${DIFFERENCES}`), { timeout: WORKING });
    await expect(only).toHaveAttribute("aria-pressed", "true");
    const filters = page.getByRole("list", { name: "Filtres actifs" });
    await expect(filters).toContainText("Écarts seulement");
    await expect(page.getByRole("treegrid", { name })).toBeVisible();
    // The structure the address names is kept, and the chip lifts the filter alone.
    await filters.getByRole("link", { name: /Lever le filtre/ }).click();
    await expect(page).not.toHaveURL(/difference=/, { timeout: WORKING });
    await expect(page).toHaveURL(new RegExp(`structure=${AMENDMENT}`));
    await expect(only).toHaveAttribute("aria-pressed", "false");
  });
}

test("offers « Écarts seulement » on no grid of the main structure [WF-REV-0100-A]", async ({
  page,
}) => {
  await openHydrated(page, `${IN_REVISION}/planning?difference=${DIFFERENCES}`);
  await expect(page.getByRole("treegrid", { name: "Grille de planning" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Écarts seulement" })).toHaveCount(0);
  await expect(page.getByRole("list", { name: "Filtres actifs" })).toHaveCount(0);
});
