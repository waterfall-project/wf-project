// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { SEEDED, seedPlanning } from "./planning-seed";

// The pane « Détails » under the planning (US-3740, WF-PLA-0130-A). The keys and the bar play on
// the fake back, on the witness; what is written plays against the service on a planning the run
// creates, the fake back keeping nothing of what is written (`planning-service.spec.ts`).
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const PLANNING = `/projects/${PROJECT}/revisions/${REVISION}/planning`;
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";
const FAKE_ONLY = "the account of the run is no contributor of the witness in the service (#2193)";

test("opens and closes the pane by the bar, takes the focus by Shift+F2 and gives it back by Escape [US-3740]", async ({
  page,
}) => {
  test.skip(inService, FAKE_ONLY);
  await openHydrated(page, PLANNING);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const cell = grid.getByRole("row").nth(1).getByRole("gridcell").nth(at.label);
  await cell.click();

  // Closed by default; the button opens it under the grid, 260 points high, its handle on its edge.
  const button = page.getByRole("button", { name: "Détails", exact: true });
  await expect(page.getByRole("region", { name: "Détails" })).toHaveCount(0);
  await button.click();
  const pane = page.getByRole("region", { name: "Détails" });
  await expect(pane).toBeVisible();
  await expect(
    pane.getByText("Décrivez le contexte de cette tâche : objectif, hypothèses, interlocuteurs…"),
  ).toBeVisible();
  const handle = page.getByRole("separator", { name: "Hauteur du volet « Détails »" });
  await expect(handle).toHaveAttribute("aria-valuenow", "260");
  await expect(handle).toHaveAttribute("aria-orientation", "horizontal");
  const text = pane.getByRole("textbox", { name: "Description de la tâche" });
  await expect(text).toBeVisible({ timeout: WORKING });

  // The pane lies under the frame of the grid, on its whole width.
  const frame = await grid.locator("xpath=..").boundingBox();
  const under = await pane.boundingBox();
  expect(frame && under && under.y >= frame.y + frame.height - 1).toBe(true);
  expect(frame && under && Math.abs(under.width - frame.width) <= 3).toBe(true);

  // Escape gives the focus back to the grid, Shift+F2 takes it to the text again.
  await cell.click();
  await page.keyboard.press("Shift+F2");
  await expect(text).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(grid.locator(":focus")).toHaveCount(1);
  await page.keyboard.press("Shift+F2");
  await expect(text).toBeFocused();

  // The arrows of its handle size it; the button closes it.
  await handle.focus();
  await page.keyboard.press("ArrowUp");
  await expect(handle).not.toHaveAttribute("aria-valuenow", "260");
  await button.click();
  await expect(pane).toHaveCount(0);
});

test("keeps the text selectable and the focus in the editor on a press on what takes no typing [US-5740]", async ({
  page,
}) => {
  test.skip(inService, FAKE_ONLY);
  await openHydrated(page, PLANNING);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  await grid.getByRole("row").nth(1).getByRole("gridcell").nth(at.label).click();
  await page.getByRole("button", { name: "Détails", exact: true }).click();
  const pane = page.getByRole("region", { name: "Détails" });
  const text = pane.getByRole("textbox", { name: "Description de la tâche" });
  await text.click({ timeout: WORKING });
  await page.keyboard.type("Dossier");
  await text.getByText("Dossier").dblclick();
  expect(await page.evaluate(() => window.getSelection()?.toString())).toBe("Dossier");

  // The label of the address gives its field the focus; a button of the form takes none.
  await pane.getByRole("button", { name: "Lien" }).click();
  const form = pane.getByRole("group", { name: "Adresse du lien" });
  const address = form.getByRole("textbox");
  await form.getByText("Adresse du lien").click();
  await expect(address).toBeFocused();
  await form.getByRole("button", { name: "Annuler" }).click();
  await expect(text).toBeFocused();
});

test("writes a description formatted in the pane, saved as the row changes, and marks the task with a note @shared [US-3740] [WF-PLA-0130-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const seeded = await seedPlanning(page, browser, request, manager, "Planning décrit");
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const named = (number: number, label: string) =>
    grid.getByRole("row", { name: new RegExp(`^${String(number)} .*${label}`) });
  const label = (number: number, name: string) =>
    named(number, name).getByRole("gridcell").nth(at.label);

  await expect(
    named(2, SEEDED[2]).getByRole("button", { name: "Description de la tâche" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Détails", exact: true }).click();
  const pane = page.getByRole("region", { name: "Détails" });
  await label(2, SEEDED[2]).click();
  await expect(pane).toContainText(`Détails — ${SEEDED[2]}`, { timeout: WORKING });

  // A title and a list, then a link, written in the editor.
  const text = pane.getByRole("textbox", { name: "Description de la tâche" });
  await expect(text).toBeVisible({ timeout: WORKING });
  await text.click();
  await page.keyboard.type("# Objectif\n- livrer les plans\nhypothèse");
  await expect(text.getByRole("heading", { name: "Objectif" })).toBeVisible();

  // The row changes: the description is saved, and the task is marked by a note.
  await label(3, SEEDED[3]).click();
  await expect(pane).toContainText(`Détails — ${SEEDED[3]}`);
  const note = named(2, SEEDED[2]).getByRole("button", { name: "Description de la tâche" });
  await expect(note).toBeVisible({ timeout: WORKING });
  await expect(
    named(3, SEEDED[3]).getByRole("button", { name: "Description de la tâche" }),
  ).toHaveCount(0);

  // Back on the task: the description is there, formatted.
  await label(2, SEEDED[2]).click();
  await expect(pane).toContainText(`Détails — ${SEEDED[2]}`);
  await expect(text.getByRole("heading", { name: "Objectif" })).toBeVisible({ timeout: WORKING });
  await expect(text.getByRole("listitem")).toHaveCount(2);

  // The icon previews the description, and a click on it opens the pane on its task.
  await note.hover();
  await expect(page.getByRole("tooltip")).toContainText("livrer les plans");
  await label(3, SEEDED[3]).click();
  await page.getByRole("button", { name: "Détails", exact: true }).click();
  await expect(pane).toHaveCount(0);
  await note.click();
  await expect(pane).toContainText(`Détails — ${SEEDED[2]}`);

  // The service kept it: read anew, the task is still marked.
  await page.reload();
  await expect(
    named(2, SEEDED[2]).getByRole("button", { name: "Description de la tâche" }),
  ).toBeVisible({ timeout: WORKING });
});
