// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { type APIRequestContext, type Browser, expect, type Page } from "@playwright/test";

import type { components } from "../src/api/generated/schema";
import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { bringInProgress } from "./in-progress";
import { inService, test } from "./mode";
import { employRole, openRevision, wiringService } from "./own-project";
import { seedPlanning } from "./planning-seed";
import { API, type LocalPerson } from "./service/realm";

// US-4010 against the service (the fake back keeps nothing of what is written): three remainings
// gathered in a spreadsheet are pasted in the grid of the remaining to commit of a project in
// progress the run creates, then the same lines are copied back out with the columns shown, and a
// block headed by the headers of the export « Reste à engager » is read as that export reads it.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

type Schemas = components["schemas"];

/** The three lines of « Mise en service » of the revision in progress, in the order of the grid. */
async function lines(calls: APIRequestContext, base: string, headers: Headers) {
  const read = await calls.get(`${base}/nodes`, { headers });
  expect(read.status(), "GET nodes").toBe(200);
  const { items } = (await read.json()) as { items: Schemas["Node"][] };
  const task = items.find((item) => item.task?.label === "Mise en service");
  return items
    .filter((item) => item.kind === "estimate_line" && item.parent_id === task?.node_id)
    .sort((a, b) => a.row_number - b.row_number);
}

type Headers = Readonly<Record<string, string>>;

/**
 * Take a project the run creates to In progress, give the task « Mise en service » three lines of
 * labour, and open the grid of its remaining to commit with the tasks not started shown.
 */
async function openThreeLines(
  page: Page,
  browser: Browser,
  calls: APIRequestContext,
  manager: LocalPerson | undefined,
  name: string,
) {
  const seeded = await seedPlanning(page, browser, calls, manager, name, { pastStart: true });
  await bringInProgress(page, calls, seeded);
  await openRevision(page, seeded.own);
  const open = new URL(page.url()).searchParams.get("revision_id") ?? "";
  const revision = `${seeded.own.path}/revisions/${open}`;
  const at = `${API}/projects/${seeded.ids.project}/revisions/${open}`;
  const structures = await calls.get(`${at}/structures`, { headers: seeded.headers });
  expect(structures.status(), "GET structures").toBe(200);
  const main = ((await structures.json()) as Schemas["CostStructure"][]).find(
    ({ kind }) => kind === "main",
  );
  const base = `${at}/structures/${main?.structure_id ?? ""}`;
  const nodes = await calls.get(`${base}/nodes`, { headers: seeded.headers });
  const task = ((await nodes.json()) as { items: Schemas["Node"][] }).items.find(
    (item) => item.task?.label === "Mise en service",
  );
  // Two lines more, beside the one the revision brought: three restes to recollect.
  for (let more = 0; more < 2; more += 1) {
    await employRole(
      calls,
      seeded.headers,
      { project: seeded.ids.project, revision: open, structure: main?.structure_id ?? "" },
      task?.node_id ?? "",
      wiringService(),
    );
  }
  await openHydrated(page, `${revision}/remaining?progress=not_started%2Cstarted`);
  const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
  const found = await lines(calls, base, seeded.headers);
  expect(found).toHaveLength(3);
  return { seeded, grid, base, found };
}

/** Paste a block on the active cell, as a user does: the clipboard of the browser, then Ctrl+V. */
async function paste(page: Page, block: readonly (readonly string[])[]): Promise<void> {
  const text = block.map((row) => `${row.join("\t")}\n`).join("");
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.evaluate((copied) => navigator.clipboard.writeText(copied), text);
  await page.keyboard.press("ControlOrMeta+V");
}

test("three remainings gathered in a spreadsheet are pasted on the three lines of a task of the remaining to commit of a project in progress, reported before writing and written once confirmed, the lines copied back out under their headers @shared [WF-IHM-0050-A] [WF-IHM-0180-A] [US-4010]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { seeded, grid, base, found } = await openThreeLines(
      page,
      browser,
      calls,
      manager,
      "Reste collé",
    );
    const at = await columnsOf(grid, { hours: /^Charge \(h\)$/, quantity: /^Qté$/ });
    const rowOf = (index: number) =>
      grid.getByRole("row").filter({
        has: page.getByRole("gridcell", {
          name: `${String(found[index]?.row_number)} — poignée de la ligne`,
          exact: true,
        }),
      });
    const hoursOf = (index: number) => rowOf(index).getByRole("gridcell").nth(at.hours);
    await expect(hoursOf(0)).toBeVisible({ timeout: WORKING });

    // The quantity and the effort of three lines, from the first: a report before any write.
    const quantity = rowOf(0).getByRole("gridcell").nth(at.quantity);
    await quantity.click();
    await expect(quantity).toBeFocused();
    await paste(page, [
      ["1", "12"],
      ["1", "14"],
      ["1", "16"],
    ]);
    const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
    await expect(dialog).toBeVisible({ timeout: WORKING });
    await expect(dialog).toContainText("3 lignes seront écrites.");
    expect(
      (await lines(calls, base, seeded.headers)).map((line) => line.estimate_line?.hours),
    ).toEqual(found.map((line) => line.estimate_line?.hours));
    await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
    await expect(dialog).toHaveCount(0, { timeout: WORKING });
    await expect
      .poll(async () =>
        (await lines(calls, base, seeded.headers)).map((line) => line.estimate_line?.hours),
      )
      .toEqual(["12", "14", "16"]);

    // The lines copied out carry the columns shown, under their headers (WF-IHM-0180-A).
    await rowOf(0).getByRole("gridcell").first().click();
    await rowOf(2)
      .getByRole("gridcell")
      .first()
      .click({ modifiers: ["Shift"] });
    await page.keyboard.press("ControlOrMeta+C");
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    const [header, ...rows] = copied.trim().split("\n");
    expect(header?.split("\t")).toEqual(expect.arrayContaining(["Qté", "Charge (h)"]));
    expect(rows).toHaveLength(3);
    const column = header?.split("\t").indexOf("Charge (h)") ?? -1;
    expect(rows.map((row) => row.split("\t")[column])).toEqual(["12", "14", "16"]);

    // The headers of the export are read: the budget, computed, is named and set aside, and the
    // days restant are read in days, three days at eight hours a day being twenty-four hours.
    await quantity.click();
    await expect(quantity).toBeFocused();
    await paste(page, [
      ["Budget", "Jours restants"],
      ["100", "1"],
      ["100", "2"],
      ["100", "3"],
    ]);
    await expect(dialog).toBeVisible({ timeout: WORKING });
    await expect(dialog).toContainText("La première ligne est lue comme des en-têtes");
    await expect(dialog).toContainText("« Budget » : ignorée");
    await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
    await expect(dialog).toHaveCount(0, { timeout: WORKING });
    await expect
      .poll(async () =>
        (await lines(calls, base, seeded.headers)).map((line) => line.estimate_line?.hours),
      )
      .toEqual(["8", "16", "24"]);
  } finally {
    await calls.dispose();
  }
});

test("a line of the remaining to commit duplicated by Ctrl+D is a line not anticipated, of nought budget, right after the original @shared [WF-IHM-0050-A] [US-4010]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { seeded, grid, base, found } = await openThreeLines(
      page,
      browser,
      calls,
      manager,
      "Reste dupliqué",
    );
    const at = await columnsOf(grid, { hours: /^Charge \(h\)$/ });
    const first = grid
      .getByRole("row")
      .filter({
        has: page.getByRole("gridcell", {
          name: `${String(found[0]?.row_number)} — poignée de la ligne`,
          exact: true,
        }),
      })
      .getByRole("gridcell")
      .nth(at.hours);
    await expect(first).toBeVisible({ timeout: WORKING });
    await first.click();
    await expect(first).toBeFocused();
    await page.keyboard.press("ControlOrMeta+D");
    await expect
      .poll(async () => (await lines(calls, base, seeded.headers)).length, { timeout: WORKING })
      .toBe(4);
    const [original, copy] = await lines(calls, base, seeded.headers);
    expect(copy?.node_id).not.toBe(original?.node_id);
    expect(copy?.estimate_line?.budgeted_amount).toBe("0.00");
    expect(copy?.estimate_line?.hours).toBe(original?.estimate_line?.hours);
  } finally {
    await calls.dispose();
  }
});
