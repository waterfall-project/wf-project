// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, type Locator, type Page, type Request } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { pickEntry } from "./entry-picker";
import { openHydrated } from "./hydration";
import { test } from "./mode";
import { isServerAction } from "./server-action";

// The dialog « Insérer une ligne » (US-3650), on the remaining to commit of the witness project, in
// progress, against the fake back. Its reference is the examples of the contract: two hundred
// categories of cost — forty-nine of expense — and the roles of the witness under three nodes of the
// organisation, which the dialog finds by what is typed or by the node. The fake back keeps nothing
// and answers the first example of `createNode` whatever was sent: the node created is always the
// same, and what the dialog sends — the place of each line, after the one just created — is read in
// the writes it asks, the server actions of Next. The order of the lines under their task, in a
// service that keeps them, is proven against the service by the twin of `remaining.spec.ts` (three
// lines by « Insérer, puis une autre », read in the grid, the focus on the last), and on the bodies
// by `structure-lines.dom.test.tsx`.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const REMAINING = `/projects/${PROJECT}/revisions/${REVISION}/remaining`;

/** The task « Câblage des armoires » of the examples of the contract. */
const WIRING = "01926f3a-7c00-7000-8000-000000000552";

/**
 * Whether the first example of `createNode` (`node_created.json`) holds a line under the task
 * « Câblage des armoires »: the fake back answers it whatever was sent.
 */
function answersLineUnderWiring(): boolean {
  const example = JSON.parse(
    readFileSync(join(import.meta.dirname, "../../fixtures/api/node_created.json"), "utf-8"),
  ) as { value: { nodes: { kind: string; parent_id: string | null }[] } };
  return example.value.nodes.some(
    (node) => node.kind === "estimate_line" && node.parent_id === WIRING,
  );
}

/** The cell of the label of a row of the grid, found by the name the row reads. */
async function labelOf(grid: Locator, name: RegExp): Promise<Locator> {
  const at = await columnsOf(grid, { label: "Libellé" });
  return grid.getByRole("row", { name }).getByRole("gridcell").nth(at.label);
}

/** Open the grid, and the dialog « Insérer une ligne » from the menu of the task « Câblage ». */
async function openDialog(page: Page): Promise<{ dialog: Locator; cell: Locator }> {
  await openHydrated(page, REMAINING);
  const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
  const cell = await labelOf(grid, /^9 .*Câblage des armoires/);
  await cell.click();
  await expect(cell).toBeFocused();
  await cell.click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Insérer une ligne" })
    .click();
  return { dialog: page.getByRole("dialog", { name: "Insérer une ligne" }), cell };
}

/** The bodies of the nodes created the page sends, in order, as the server actions carry them. */
function writes(page: Page): readonly string[] {
  const sent: string[] = [];
  const listen = (request: Request) => {
    const body = request.postData();
    if (isServerAction(request) && body?.includes('"estimate_line"') === true) {
      sent.push(body);
    }
  };
  page.on("request", listen);
  return sent;
}

test("inserts a line of expense by typing three letters of its category, the dialog led by the keyboard [WF-IHM-0040-A]", async ({
  page,
}) => {
  test.slow();
  const sent = writes(page);
  const { dialog, cell } = await openDialog(page);
  // The search has the focus as the dialog opens; the nature proposed is the first by code.
  const search = dialog.getByRole("combobox", { name: "Catégorie" });
  await expect(search).toBeFocused();
  await expect(dialog.getByRole("button", { name: "Débours", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  // The arrows lead the choice: with one letter, many options match; the first is active,
  // ArrowDown moves to the next, ArrowUp back to it. Typing on narrows to the one, Enter picks it.
  await page.keyboard.type("s");
  await expect(page.getByRole("option").nth(1)).toBeVisible();
  const first = await search.getAttribute("aria-activedescendant");
  expect(first).not.toBeNull();
  await page.keyboard.press("ArrowDown");
  await expect(search).not.toHaveAttribute("aria-activedescendant", first ?? "");
  await page.keyboard.press("ArrowUp");
  await expect(search).toHaveAttribute("aria-activedescendant", first ?? "");
  await page.keyboard.type("ou");
  await expect(page.getByRole("option", { name: /Sous-traitance/ }).first()).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(search).toHaveValue(/Sous-traitance/);
  await page.keyboard.press("Tab");
  await page.keyboard.press("Control+A");
  await page.keyboard.type("3");
  await page.keyboard.press("Tab");
  await page.keyboard.type("Fournitures d’essais");
  await page.keyboard.press("Enter");
  await expect(page.getByText("« Fournitures d’essais » créée.")).toBeVisible({
    timeout: WORKING,
  });
  await expect(dialog).toHaveCount(0);
  await expect(cell).toBeFocused();
  expect(sent).toHaveLength(1);
  expect(sent[0]).toContain('"cost_category_id"');
  expect(sent[0]).not.toContain('"after_node_id"');
});

test("inserts a line of labour found by the node it is filtered on, its sub-nodes kept by default [US-3650]", async ({
  page,
}) => {
  test.slow();
  const sent = writes(page);
  const { dialog } = await openDialog(page);
  await dialog.getByRole("button", { name: "Main-d'œuvre", exact: true }).click();
  // The filter of node opens on the tree of the organisation; the sub-nodes are kept.
  await expect(dialog.getByRole("checkbox", { name: "Sous-nœuds" })).toBeChecked();
  const nodes = dialog.getByRole("combobox", { name: "Nœud" });
  const workshop = await nodes
    .locator("option", { hasText: "Atelier de câblage" })
    .getAttribute("value");
  expect(workshop).not.toBeNull();
  await nodes.selectOption(workshop ?? "");
  const search = dialog.getByRole("combobox", { name: "Rôle" });
  // The search narrows the roles of the tree kept — and the node each says; what the revision
  // already employs comes first, as the search alone narrows it.
  await search.fill("mont");
  const option = page.getByRole("option", { name: /MONT-CAB · Monteur câbleur/ });
  await expect(option).toHaveCount(1);
  await expect(option).toContainText("Atelier de câblage");
  await page.keyboard.press("Enter");
  await expect(search).toHaveValue(/Monteur câbleur/);
  await expect(nodes).toHaveValue(workshop ?? "");
  await dialog.getByRole("textbox", { name: "Quantité" }).fill("8");
  await dialog.getByRole("textbox", { name: "Libellé" }).fill("Montage");
  await dialog.getByRole("button", { name: "Insérer", exact: true }).click();
  await expect(page.getByText("« Montage » créée.")).toBeVisible({ timeout: WORKING });
  expect(sent).toHaveLength(1);
  expect(sent[0]).toContain('"resource_role_id"');
  expect(sent[0]).not.toContain('"cost_category_id"');
});

test("sends the first line of « Insérer, puis une autre » under its task, and closes where the answer holds no line under that task, chaining nothing [US-3650]", async ({
  page,
}) => {
  test.slow();
  // The premise of the test: the answer the fake back gives holds no line under the task.
  expect(answersLineUnderWiring()).toBe(false);
  const sent = writes(page);
  const { dialog, cell } = await openDialog(page);
  await pickEntry(page, dialog, "category", "Matériel électrique");
  await dialog.getByRole("textbox", { name: "Quantité" }).fill("2");
  await dialog.getByRole("textbox", { name: "Libellé" }).fill("Première");
  await dialog.getByRole("button", { name: "Insérer, puis une autre" }).click();
  await expect(page.getByText("« Première » créée.")).toBeVisible({ timeout: WORKING });
  // The fake back answers a line under another task whatever was asked: no line of the answer is
  // under « Câblage des armoires », so the dialog does not go on from it — a next line would go
  // after a line that is not there — and closes. The chain proper, which needs a service that keeps
  // the lines, is played by the twin of `remaining.spec.ts`, and its bodies by
  // `structure-lines.dom.test.tsx`.
  await expect(dialog).toHaveCount(0);
  await expect(cell).toBeFocused();
  expect(sent).toHaveLength(1);
  expect(sent[0]).not.toContain('"after_node_id"');
  expect(sent[0]).toContain('"label":"Première"');
});

test("scrolls the list of the search by the wheel inside the dialog, which is modal [US-3650]", async ({
  page,
}) => {
  test.slow();
  const { dialog } = await openDialog(page);
  const search = dialog.getByRole("combobox", { name: "Catégorie" });
  await search.click();
  const list = page.getByRole("listbox", { name: "Catégorie" });
  await expect(list).toBeVisible();
  // The list is the scrolled element: the popover that holds it, forty-nine categories long.
  const box = list.locator("xpath=..");
  const scrollable = await box.evaluate((element) => element.scrollHeight > element.clientHeight);
  expect(scrollable).toBe(true);
  expect(await box.evaluate((element) => element.scrollTop)).toBe(0);
  const at = await box.boundingBox();
  expect(at).not.toBeNull();
  await page.mouse.move((at?.x ?? 0) + (at?.width ?? 0) / 2, (at?.y ?? 0) + (at?.height ?? 0) / 2);
  await page.mouse.wheel(0, 400);
  await expect
    .poll(() => box.evaluate((element) => element.scrollTop), { timeout: 5_000 })
    .toBeGreaterThan(0);
  // The dialog under it did not move, and the focus stayed in the search.
  await expect(search).toBeFocused();
});
