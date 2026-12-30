// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { type APIRequestContext, expect, type Page, type Route } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { idle } from "./estimate-seed";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { SEEDED, seedPlanning } from "./planning-seed";
import { API } from "./service/realm";

// Gestures asked one after the other, none waiting for the one before (US-5740): the service judges
// each by the version it carries and by the neighbours it names, and refuses the one that would
// leave from what the grid showed before. The fake back keeps nothing of what is written.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";
const NEW = "Note de calcul";

/** Hold the actions of the server a page calls until they are released, and count them. */
async function holdWrites(page: Page) {
  let release!: () => void;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  let count = 0;
  await page.route("**/projects/**", async (route: Route) => {
    if (route.request().method() === "POST") {
      count += 1;
      await released;
    }
    await route.fallback();
  });
  return { release, count: () => count };
}

/** The labels of the tasks of a planning, from top to bottom, as the service holds them. */
async function heldLabels(
  request: APIRequestContext,
  { ids, headers }: Awaited<ReturnType<typeof seedPlanning>>,
): Promise<string[]> {
  const { project, revision, structure } = ids;
  const answer = await request.get(
    `${API}/projects/${project}/revisions/${revision}/structures/${structure}/nodes`,
    { headers },
  );
  expect(answer.status()).toBe(200);
  const { items } = (await answer.json()) as { items: { task: { label: string } }[] };
  return items.map(({ task }) => task.label);
}

test("does the gestures asked while the first is written, in order, and shows in the end what the service holds @shared [US-5740]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const seeded = await seedPlanning(page, browser, request, manager, "File des gestes");
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const row = (label: string) => grid.getByRole("row", { name: new RegExp(label) });
  const cell = (label: string) => row(label).getByRole("gridcell").nth(at.label);
  /** Ask a gesture by its key on a task, as it is shown now. */
  const press = async (label: string, keys: string) => {
    await cell(label).click();
    await page.keyboard.press(keys);
  };

  // The first write is held until all the gestures are asked: none of them is asked on rows read
  // anew, nor could be sent before its turn.
  const writes = await holdWrites(page);

  // Under « Études »: 2, 3, 4. Up with 3, 3 2 4; up with 4, 3 4 2; up with 4 again, 4 3 2: each
  // from the neighbours the one before leaves.
  await press(SEEDED[3], "Alt+Shift+ArrowUp");
  await expect.poll(writes.count).toBe(1);
  await press(SEEDED[4], "Alt+Shift+ArrowUp");
  await press(SEEDED[4], "Alt+Shift+ArrowUp");
  // « Installation sur site » deleted, then moved, which it no longer can be.
  await press(SEEDED[5], "Control+Delete");
  await press(SEEDED[5], "Alt+Shift+ArrowDown");
  // A task inserted by its dialog, then a move after it, which waits for the dialog.
  await cell(SEEDED[6]).click({ button: "right" });
  await page.getByRole("menuitem", { name: "Insérer au-dessous" }).click();
  await press(SEEDED[6], "Alt+Shift+ArrowUp");
  // Undone in the end: the last move alone.
  await page.keyboard.press("Control+z");
  expect(writes.count()).toBe(1);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  writes.release();

  const dialog = page.getByRole("dialog", { name: "Insérer au-dessous" });
  await dialog.getByRole("textbox", { name: "Libellé" }).fill(NEW, { timeout: WORKING });
  await expect(row(SEEDED[5])).toHaveCount(0);
  await dialog.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText(/^Modification annulée\./).first()).toBeAttached({
    timeout: WORKING,
  });
  await idle(grid);
  await expect(
    page.getByText(
      `« Descendre » n’a pas été fait : la ligne « ${SEEDED[5]} » n’est plus dans la grille.`,
    ),
  ).toBeVisible();

  /** The labels of the tasks, as the grid shows them from top to bottom. */
  const shown = async () => {
    const read: string[] = [];
    for (const each of await grid.getByRole("row").all()) {
      const cells = each.getByRole("gridcell");
      if ((await cells.count()) > at.label) {
        read.push((await cells.nth(at.label).innerText()).trim());
      }
    }
    return read;
  };
  const held = await heldLabels(request, seeded);
  expect(held).toEqual([SEEDED[1], SEEDED[4], SEEDED[3], SEEDED[2], SEEDED[6], NEW]);
  const before = await shown();
  expect(before.slice(0, held.length)).toEqual(held);
  await page.unrouteAll({ behavior: "wait" });
  await openHydrated(page, seeded.planning);
  expect(await shown()).toEqual(before);
});

test("does what is typed after an undo that waits after it, the cell on the row it brings back, and keeps a field open over a dialog that waits @shared [US-5740]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const seeded = await seedPlanning(page, browser, request, manager, "File et saisie");
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const cell = (label: string) =>
    grid
      .getByRole("row", { name: new RegExp(label) })
      .getByRole("gridcell")
      .nth(at.label);
  const writes = await holdWrites(page);

  // Moved up, then brought back by the undo: the cell of that very task, validated behind it,
  // leaves with the version the undo gives it, where the service would refuse the one before.
  await cell(SEEDED[3]).click();
  await page.keyboard.press("Alt+Shift+ArrowUp");
  await expect.poll(writes.count).toBe(1);
  await page.keyboard.press("Control+z");
  await cell(SEEDED[3]).click();
  await page.keyboard.type("Pupitres repris");
  await page.keyboard.press("Enter");
  // A task typed in the empty row, undone; then an insertion, whose dialog waits for the field.
  const empty = grid.getByRole("row", { name: "Nouvelle tâche" }).getByRole("gridcell");
  await empty.nth(at.label).click();
  await page.keyboard.type(NEW);
  await page.keyboard.press("Enter");
  await page.keyboard.press("Control+z");
  await cell(SEEDED[6]).click({ button: "right" });
  await page.getByRole("menuitem", { name: "Insérer au-dessous" }).click();
  await cell(SEEDED[5]).click();
  await page.keyboard.type("Instal");
  expect(writes.count()).toBe(1);
  writes.release();
  const field = grid.getByRole("textbox", { name: "Libellé" });
  // The queue waits for the entry: nothing it holds is sent, nothing half typed either.
  await expect(page.getByText(`« ${SEEDED[3]} » montée d’un rang.`).first()).toBeAttached({
    timeout: WORKING,
  });
  await expect.poll(writes.count).toBe(2);
  await expect(field).toBeFocused();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  // The move and the nodes read anew after it, both sent by actions of the server.
  expect(writes.count()).toBe(2);
  await page.keyboard.type("lation reprise");
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Insérer au-dessous" });
  await dialog.getByRole("button", { name: "Annuler" }).click({ timeout: WORKING });
  await idle(grid);
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  expect(await heldLabels(request, seeded)).toEqual([
    SEEDED[1],
    SEEDED[2],
    "Pupitres repris",
    SEEDED[4],
    "Installation reprise",
    SEEDED[6],
  ]);
});

test("has a cell validated while a move waits leave after it, and be what the undo asked next undoes @shared [US-5740]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const seeded = await seedPlanning(page, browser, request, manager, "File et cellule");
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const cell = (label: string) =>
    grid
      .getByRole("row", { name: new RegExp(label) })
      .getByRole("gridcell")
      .nth(at.label);
  const writes = await holdWrites(page);

  // Under « Études »: 2, 3, 4. Up with 3, 3 2 4; up with 4, which waits, 3 4 2.
  await cell(SEEDED[3]).click();
  await page.keyboard.press("Alt+Shift+ArrowUp");
  await expect.poll(writes.count).toBe(1);
  await cell(SEEDED[4]).click();
  await page.keyboard.press("Alt+Shift+ArrowUp");
  await cell(SEEDED[6]).click();
  await page.keyboard.type("Reprise");
  await page.keyboard.press("Enter");
  await expect(cell("Reprise")).toBeVisible();
  await page.keyboard.press("Control+z");
  expect(writes.count()).toBe(1);
  writes.release();
  await expect(page.getByText(/^Modification annulée\./).first()).toBeAttached({
    timeout: WORKING,
  });
  await idle(grid);
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  // Both moves stay, and the cell alone is undone.
  expect(await heldLabels(request, seeded)).toEqual([
    SEEDED[1],
    SEEDED[3],
    SEEDED[4],
    SEEDED[2],
    SEEDED[5],
    SEEDED[6],
  ]);
});
