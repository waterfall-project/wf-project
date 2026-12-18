// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { createOwnProject } from "./own-project";

// The gestures that reorganise the work breakdown in its grid (US-3700/L2, WF-PLA-0170-A), against
// the fake back and, tagged `@shared`, against the service. The fake back keeps nothing and answers
// a write with the work breakdown saved whatever was sent: its path proves that the gestures are
// offered at the menu, at the keys and at the handle, and said done; what is written — the
// identifiers carried, the counter read, the refusal told at the row — is proven by
// `breakdown-gestures.dom.test.tsx`. The service keeps what is written: its path moves an order
// item and reads the work breakdown anew, and has a refusal of the service — a counter gone stale
// by a write of another tab — told at the row.
const PROJECT = "/projects/01926f3a-7c00-7000-8000-000000000001";
const FAKE_BACK_ONLY =
  "the service keeps what is written: its twin plays the moves on a project of its own";
const SERVICE_ONLY = "the fake back keeps nothing of what is written";

test("the work breakdown of the settings moves an order item by the menu of a cell, the keys and the handle of its row, each said @shared [WF-PLA-0170-A]", async ({
  page,
}) => {
  test.skip(inService, FAKE_BACK_ONLY);
  test.slow();
  await openHydrated(page, `${PROJECT}/settings`);
  const section = page.getByRole("main").getByRole("region", { name: "Lotissement" });
  const tree = section.getByRole("treegrid", { name: "Lotissement" });
  const said = (text: string) => section.getByRole("status").filter({ hasText: text });
  // A gesture waits while the grid is busy — the write of the one before, then the reading anew
  // that follows it, which comes after what the gesture said — and a key pressed then is taken and
  // does nothing. The grid says it busy; it is ready for the next gesture once it no longer does.
  const settled = () => expect(tree).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  // A second order item, which the fake back answers: the work breakdown saved, two of them.
  await tree.getByText("Lot 1", { exact: true }).click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Ajouter un poste au lot «\u00a0Lot 1\u00a0»" })
    .click();
  const form = page.getByRole("dialog", { name: /^Nouveau poste du lot/ });
  await form.getByRole("textbox", { name: "Libellé" }).fill("Mise en service sur site");
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(form).toHaveCount(0);
  await expect(tree.getByText("Poste 1.2", { exact: true })).toBeVisible();

  // By the menu of the cell: the first of its siblings cannot go up, and says why.
  await tree.getByText("Poste 1.1", { exact: true }).click({ button: "right" });
  const menu = page.getByRole("menu", { name: "Menu de la cellule" });
  await expect(menu.getByRole("menuitem", { name: "Monter" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  await menu.getByRole("menuitem", { name: "Descendre" }).click();
  await expect(said("Poste « Poste 1.1 » descendu d’un rang.")).toBeVisible({ timeout: WORKING });

  // By the keys, on the row of the active cell.
  await settled();
  await tree.getByText("Poste 1.2", { exact: true }).click();
  await expect(tree.getByRole("gridcell", { name: "Plier Poste 1.2" })).toBeFocused();
  await page.keyboard.press("Alt+Shift+ArrowUp");
  await expect(said("Poste « Poste 1.2 » monté d’un rang.")).toBeVisible({ timeout: WORKING });

  // By the handle, dropped on the upper quarter of the row of the first order item: before it.
  const handle = (number: number) =>
    tree.getByRole("gridcell", { name: `${String(number)} — poignée de la ligne`, exact: true });
  const first = tree.getByRole("row", { name: /^2 .*Poste 1\.1/ });
  await settled();
  await handle(4).dragTo(first, { targetPosition: { x: 20, y: 3 } });
  await expect(said("Poste « Poste 1.2 » déplacé.")).toBeVisible({ timeout: WORKING });
});

test("the order items of a project created are moved by the keys and under another work package from a handle, once confirmed, and the service keeps them, identifiers carried (FBS-4.2) @shared [WF-INTF-0010-A] [WF-PLA-0170-A]", async ({
  page,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const own = await createOwnProject(page, "Gestes");
  await openHydrated(page, `${own.path}/settings`);
  const main = page.getByRole("main");
  const section = main.getByRole("region", { name: "Lotissement" });
  const tree = section.getByRole("treegrid", { name: "Lotissement" });
  const said = (text: RegExp | string) => section.getByRole("status").filter({ hasText: text });

  // A second work package, with an order item of its own: the service gives a project a work
  // package and an order item at its creation (WF-PRJ-0020).
  await section.getByRole("button", { name: "Nouveau lot" }).click();
  let form = page.getByRole("dialog", { name: "Nouveau lot" });
  await form.getByRole("textbox", { name: "Libellé" }).fill("Armoires");
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(form).toHaveCount(0);
  await tree.getByText("Armoires", { exact: true }).click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Ajouter un poste au lot «\u00a0Armoires\u00a0»" })
    .click();
  form = page.getByRole("dialog", { name: /^Nouveau poste du lot/ });
  await form.getByRole("textbox", { name: "Libellé" }).fill("Mise en service sur site");
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(form).toHaveCount(0);
  await expect(tree.getByText("Mise en service sur site", { exact: true })).toBeVisible({
    timeout: WORKING,
  });

  // Under the first work package, by the handle: confirmed first, saying what becomes of the
  // attachment of its task.
  const handle = (number: number) =>
    tree.getByRole("gridcell", { name: `${String(number)} — poignée de la ligne`, exact: true });
  await handle(4).dragTo(tree.getByRole("row").nth(1), { targetPosition: { x: 20, y: 14 } });
  const confirmation = page.getByRole("dialog", {
    name: /^Placer le poste \s*«\s*Mise en service sur site\s*»\s+sous/,
  });
  await expect(confirmation).toContainText("rattachement est retiré");
  await confirmation.getByRole("button", { name: "Placer sous" }).click();
  await expect(confirmation).toHaveCount(0);
  await expect(said(/placé sous/)).toBeVisible({ timeout: WORKING });

  // What the service kept, read anew: the order item under the first work package, last of them.
  await openHydrated(page, `${own.path}/settings`);
  const moved = tree.getByRole("row", { name: /Mise en service sur site/ });
  await expect(moved).toHaveAttribute("aria-level", "2");
  await expect(tree.getByRole("row").nth(3)).toContainText("Mise en service sur site");

  // Up by a rank, from the keys: before the order item the service gave the project.
  await tree.getByText("Mise en service sur site", { exact: true }).click();
  await page.keyboard.press("Alt+Shift+ArrowUp");
  await expect(said("monté d’un rang")).toBeVisible({ timeout: WORKING });
  await openHydrated(page, `${own.path}/settings`);
  await expect(tree.getByRole("row").nth(2)).toContainText("Mise en service sur site");

  // A refusal of the service, told at the row: another tab writes the work breakdown, moving its
  // counter on, and the gesture of this one, made on the counter it read, is refused as stale.
  const other = await page.context().newPage();
  await openHydrated(other, `${own.path}/settings`);
  const otherSection = other.getByRole("main").getByRole("region", { name: "Lotissement" });
  await otherSection.getByRole("button", { name: "Nouveau lot" }).click();
  const concurrent = other.getByRole("dialog", { name: "Nouveau lot" });
  await concurrent.getByRole("textbox", { name: "Libellé" }).fill("Écriture concurrente");
  await concurrent.getByRole("button", { name: "Créer" }).click();
  await expect(concurrent).toHaveCount(0);
  await expect(
    otherSection.getByRole("treegrid", { name: "Lotissement" }).getByText("Écriture concurrente"),
  ).toBeVisible({ timeout: WORKING });
  await other.close();
  await tree.getByText("Mise en service sur site", { exact: true }).click();
  await page.keyboard.press("Alt+Shift+ArrowDown");
  await expect(
    page.getByRole("alert").filter({ hasText: "Refus pour le poste « Mise en service sur site »" }),
  ).toBeVisible({ timeout: WORKING });
});
