// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { seedEstimate } from "./estimate-seed";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { rowAt } from "./scroll";
import { API } from "./service/realm";

// US-4000 against the service (the fake back keeps nothing of what is written): a line of the
// estimate is duplicated by its menu, then by Ctrl+D, in one gesture each: no dialog, the
// clipboard untouched, the copy on the same task right after the original with the same quantity,
// the focus on the quantity of the copy; and an undo takes a copy back in one step.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

interface Item {
  node_id: string;
  kind: string;
  parent_id: string | null;
  estimate_line?: { quantity: string; resource_role_id?: string | null } | null;
}

test("a line of the estimate is duplicated by its menu and by Ctrl+D, on the same task right after the original, with its quantity, the focus on the copy and the clipboard untouched @shared [US-4000]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  const seeded = await seedEstimate(page, browser, request, manager, "Duplication du devis", {
    lines: ["1000.00"],
  });
  const base = `${API}/projects/${seeded.ids.project}/revisions/${seeded.ids.revision}/structures/${seeded.ids.structure}`;
  const lines = async (): Promise<Item[]> => {
    const answer = await request.get(`${base}/nodes`, { headers: seeded.headers });
    expect(answer.status(), "GET nodes").toBe(200);
    const items = ((await answer.json()) as { items: Item[] }).items;
    return items.filter((item) => item.kind === "estimate_line");
  };
  const before = await lines();
  expect(before.map((item) => item.node_id)).toEqual([seeded.nodes.line]);

  await openHydrated(page, seeded.estimate);
  const grid = page.getByRole("treegrid", { name: "Grille de devis" });
  const at = await columnsOf(grid, { label: "Libellé", quantity: "Qté" });
  const cellAt = (row: number, column: number) =>
    rowAt(grid, row).getByRole("gridcell").nth(column);
  await expect(cellAt(3, at.label)).toContainText("Tâche du devis", { timeout: WORKING });

  // What the clipboard holds is not touched by a duplication.
  await page.evaluate(() => navigator.clipboard.writeText("rien à voir"));

  // By the menu: « Dupliquer la ligne » follows « Insérer une ligne ».
  await cellAt(3, at.label).click({ button: "right" });
  const menu = page.getByRole("menu", { name: "Menu de la cellule" });
  const names = await menu.getByRole("menuitem").allInnerTexts();
  const insert = names.findIndex((name) => name.startsWith("Insérer une ligne"));
  expect(insert).toBeGreaterThanOrEqual(0);
  expect(names[insert + 1]).toMatch(/^Dupliquer la ligne/);
  await menu.getByRole("menuitem", { name: /^Dupliquer la ligne/ }).click();

  // No dialog opens; the copy takes the focus, in the cell of its quantity.
  await expect(cellAt(4, at.quantity)).toBeFocused({ timeout: WORKING });
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const once = await lines();
  expect(once).toHaveLength(2);
  const [original, copy] = once;
  expect(original?.node_id).toBe(seeded.nodes.line);
  expect(copy?.node_id).not.toBe(seeded.nodes.line);
  expect(copy?.parent_id).toBe(original?.parent_id);
  expect(copy?.estimate_line?.quantity).toBe(original?.estimate_line?.quantity);

  // By Ctrl+D, from the cell of the copy: a third line, right after the active row.
  await cellAt(4, at.label).click();
  await page.keyboard.press("ControlOrMeta+D");
  await expect(cellAt(5, at.quantity)).toBeFocused({ timeout: WORKING });
  const twice = await lines();
  expect(twice).toHaveLength(3);
  expect(twice[1]?.node_id).toBe(copy?.node_id);

  // One write, undone in one step.
  await page.keyboard.press("ControlOrMeta+Z");
  await expect.poll(async () => (await lines()).length, { timeout: WORKING }).toBe(2);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("rien à voir");
});
