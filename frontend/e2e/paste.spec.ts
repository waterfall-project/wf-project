// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import {
  type APIRequestContext,
  expect,
  type Locator,
  type Page,
  type Request,
} from "@playwright/test";

import { WORKING } from "./bounds";
import { axeViolations } from "./axe";
import { columnsOf } from "./columns";
import { pickEntry } from "./entry-picker";
import type { Answer } from "./answer";
import { CATEGORY, PHASE, type SeededEstimate, seedEstimate, TASK } from "./estimate-seed";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { createOwnProject, openRevision } from "./own-project";
import { addOwnTask, identifyRisk } from "./risk-seed";
import { rowAt, scrollToPosition } from "./scroll";
import { API } from "./service/realm";
import { isServerAction } from "./server-action";

// The block is pasted on the amendment 2 (US-0500), a differential not merged of the current
// revision, whose estimate is entered whatever the state of the project (WF-DEV-0050): the fake
// back serves its path the nodes `nodes_amendment`, nine rows of the tree, and the `amendment`
// examples of the paste (#1277). A block pasted is asked of `previewPaste`, whose example is the
// three rows accepted, none refused (`paste_plan_amendment`), and applied by `applyPaste`, whose
// example is those three rows written (`paste_applied_amendment`): the line « Assistance à la
// reprise des essais » (row 7, the node 1293) and the two rows under it, the task « Mise en
// service » and its line, which the answer names « Mise en service de l'installation » and
// « Mise en service et réception sur site ». What the front sends is read in the server action the
// browser posts; what the grid does with a plan that refuses a row is proven on its own example by
// the tests of the grid (`paste.dom.test.tsx`).
//
// Two journeys stay on the own estimate of the risk of the rewiring (`structure=`, the structure
// 204 of `structures`), which the fake back serves the first example of `listNodes` at, the
// `risk_estimate` example (`nodes_risk_estimate.json`): the own estimate of the risk 751, read as
// a differential, by its differences, nine rows of the tree. The journeys read three of them by
// their place among the rows served, not the `row_number` of the fixture, which skips the rows
// the differential does not carry: the places 5 to 7 (`first` is 5, counted from 1 like `rowAt`,
// whose `aria-rowindex` has the header first), the line « Raccordement des borniers »
// (row_number 10, the node 2053, where the paste starts), the task « Reprise du câblage des
// armoires » (row_number 12) and the line « Recâblage des armoires » (row_number 13). The
// `data-row` of a cell counts from 0 over the same rows, so `labels` reads 4 to 6.
// The case of an unknown category and the one of a block too wide have no example of their own on
// the amendment, and need none: the front judges neither, and the
// examples of the other differentials, like those of the risks, are EP-16's.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const ESTIMATE = `/projects/${PROJECT}/revisions/${REVISION}/estimate`;

/** Where a journey pastes: the structure it reads, the node and the row of its active cell. */
interface Site {
  readonly structure: string;
  readonly node: string;
  readonly first: number;
  readonly read: readonly string[];
}

/** The amendment 2 « reprise des essais », a differential of the current revision. */
const AMENDMENT: Site = {
  structure: "01926f3a-7c00-7000-8000-000000000203",
  node: "01926f3a-7c00-7000-8000-000000001293",
  first: 7,
  read: ["Assistance à la reprise des essais", "Mise en service", "Mise en service sur site"],
};
/** The own estimate of the risk of the rewiring, a structure of the current revision. */
const OWN: Site = {
  structure: "01926f3a-7c00-7000-8000-000000000204",
  node: "01926f3a-7c00-7000-8000-000000002053",
  first: 5,
  read: ["Raccordement des borniers", "Reprise du câblage des armoires", "Recâblage des armoires"],
};

// The columns the journeys read, by their heading (`columnsOf`).
const COLUMNS = {
  label: "Libellé",
  quantity: "Qté",
  reference: "Montant (année de réf.)",
} as const;

// A block of three rows and four columns — label, category, role, quantity —, as a spreadsheet
// copies it. The one pasted on the amendment is the one its example names (`paste_plan_amendment`):
// the second row is the task, which takes its label and whose empty cells write nothing.
const BLOCK = [
  ["Heures de câblage et repérage", "Ingénierie électrique", "Ingénieur électricien", "1"],
  ["Heures d'essais", "Mise en service", "Technicien de mise en service", "1"],
  ["Matériel de câblage", "Matériel électrique", "", "24"],
];
const AMENDMENT_BLOCK = [
  [
    "Assistance à la reprise des essais de câblage",
    "Mise en service",
    "Technicien de mise en service",
    "2",
  ],
  ["Mise en service de l'installation", "", "", ""],
  [
    "Mise en service et réception sur site",
    "Mise en service",
    "Technicien de mise en service",
    "1",
  ],
];

/** A cell of the row at a position among the rows of the answer, by the position of its column. */
function cellAt(grid: Locator, row: number, column: number): Locator {
  return rowAt(grid, row).getByRole("gridcell").nth(column);
}

/**
 * The labels of the three rows from the first of the site — by the position each cell carries, for
 * the report, a modal dialog, hides the grid from the roles while it is open.
 */
function labels(page: Page, site: Site): Promise<string[]> {
  return Promise.all(
    [site.first - 1, site.first, site.first + 1].map((index) =>
      page.locator(`td[data-row="${index.toString()}"][data-column="label"]`).innerText(),
    ),
  );
}

/** The label of a cell, without the mark of the difference before it nor the base after it. */
function ownLabel(text: string): string {
  return text.replace(/^Δ\n/u, "").replace(/\nBase : [\s\S]*$/u, "");
}

/**
 * Open the estimate of the site hydrated, scrolled to its first row, its label active; the grid,
 * and where its columns are.
 */
async function openOnFirstLine(
  page: Page,
  site: Site,
): Promise<{
  readonly grid: Locator;
  readonly at: Readonly<Record<keyof typeof COLUMNS, number>>;
}> {
  await openHydrated(page, `${ESTIMATE}?structure=${site.structure}`);
  const grid = page.getByRole("treegrid", { name: "Grille de devis" });
  const at = await columnsOf(grid, COLUMNS);
  const label = (await scrollToPosition(grid, site.first)).getByRole("gridcell").nth(at.label);
  await label.click();
  await expect(label).toBeFocused();
  return { grid, at };
}

/**
 * Paste a block on the active cell, as a user does: the block copied into the clipboard of the
 * browser — by the journey, which the page never reads but at the event `paste` —, then Ctrl+V.
 */
async function paste(page: Page, block: readonly (readonly string[])[]): Promise<void> {
  const text = block.map((row) => `${row.join("\t")}\n`).join("");
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.evaluate((copied) => navigator.clipboard.writeText(copied), text);
  await page.keyboard.press("ControlOrMeta+V");
}

/** The server actions the page posts, as they leave: the arguments each carries, in their order. */
function actions(page: Page): Request[] {
  const posted: Request[] = [];
  page.on("request", (request) => {
    if (isServerAction(request)) {
      posted.push(request);
    }
  });
  return posted;
}

/** The arguments of the server action that carried a field, if one did. */
function argumentsWith(posted: readonly Request[], field: string): unknown[] | undefined {
  const request = posted.find((each) => each.postData()?.includes(`"${field}"`) === true);
  const data = request?.postData();
  return data === null || data === undefined ? undefined : (JSON.parse(data) as unknown[]);
}

test("a block of three rows and four columns pasted from a spreadsheet produces a report before writing, then the three rows expected once confirmed [WF-IHM-0050-A]", async ({
  page,
}) => {
  const posted = actions(page);
  const { grid, at } = await openOnFirstLine(page, AMENDMENT);
  await paste(page, AMENDMENT_BLOCK);

  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("3 lignes seront écrites.");
  await expect(dialog).toContainText("Aucune ligne n’est refusée.");
  // The block as copied, from the node and the column of the active cell (the request also names
  // what the grid shows, US-3950).
  expect(argumentsWith(posted, "target_column")?.[1]).toMatchObject({
    target_node_id: AMENDMENT.node,
    target_column: "label",
    rows: AMENDMENT_BLOCK,
  });
  // Nothing written before the confirmation; the report is accessible, contrast included.
  expect(argumentsWith(posted, "paste_id")).toBeUndefined();
  expect(await labels(page, AMENDMENT)).toEqual(AMENDMENT.read);
  expect(await axeViolations(page, '[role="dialog"]')).toEqual([]);

  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0);
  // One operation: the plan confirmed, with the version of the structure read, the amendment's
  // (5, the `lock_version` of the structure 203 in the `structures` example).
  expect(argumentsWith(posted, "paste_id")?.[1]).toEqual({
    paste_id: "01926f3a-7c00-7000-8000-000000000994",
    confirmed: true,
    lock_version: 5,
  });
  // The three rows the server wrote, in place of those read; the focus back on the cell.
  const first = AMENDMENT.first;
  await expect(cellAt(grid, first, at.label)).toHaveText(
    "Assistance à la reprise des essais de câblage",
  );
  // A row written on the amendment now carries its base (contract 1.8.0): the cell then reads
  // the mark of the difference and the base under the label, which only the label is kept of.
  expect((await labels(page, AMENDMENT)).map(ownLabel)).toEqual([
    "Assistance à la reprise des essais de câblage",
    "Mise en service de l'installation",
    "Mise en service et réception sur site",
  ]);
  await expect(cellAt(grid, first, at.quantity)).toHaveText("2");
  await expect(cellAt(grid, first, at.reference)).toHaveText(/^Δ?7\s200,00/);
  await expect(cellAt(grid, first + 2, at.quantity)).toHaveText("1");
  await expect(cellAt(grid, first + 2, at.reference)).toHaveText(/^Δ?9\s000,00/);
  await expect(cellAt(grid, first, at.label)).toBeFocused();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

// Fake back only, untagged (`@shared` marks what plays the service too): the own estimate of the
// risk of the rewiring is the one the fake back serves (`risk_estimate`), which the account of the
// run does not write (#2193). Its twin plays the service on a project of the run, the path of the
// own estimate of a risk the run identifies, below.
test("a block whose cell names an unknown category is sent as copied for the server to judge, and modifies no row once abandoned [WF-IHM-0050-A]", async ({
  page,
}) => {
  const posted = actions(page);
  const { grid, at } = await openOnFirstLine(page, OWN);
  const unknown = [BLOCK[0] ?? [], ["Heures d'essais", "Essais", "", "1"], BLOCK[2] ?? []];
  await paste(page, unknown);

  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toContainText("lignes seront écrites.");
  // The front judges nothing of the block: the unknown category leaves as it was copied.
  expect(argumentsWith(posted, "target_column")?.[1]).toMatchObject({
    target_node_id: OWN.node,
    target_column: "label",
    rows: unknown,
  });
  // Abandoned, by Escape: nothing more is asked, and no row changes.
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(cellAt(grid, OWN.first, at.label)).toBeFocused();
  expect(argumentsWith(posted, "paste_id")).toBeUndefined();
  expect(await labels(page, OWN)).toEqual(OWN.read);
});

// Fake back only, untagged (`@shared` marks what plays the service too): the own estimate of the
// risk of the rewiring is the one the fake back serves (`risk_estimate`), which the account of the
// run does not write (#2193). Its twin plays the service on a project of the run, the path of the
// own estimate of a risk the run identifies, below.
test("a block of two labels pasted on the planning of a project the run creates is reported before writing, written on its two tasks once confirmed, and undone as one entry @shared [WF-IHM-0050-A] [WF-IHM-0110-A]", async ({
  page,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the tasks it is given");
  test.slow();
  // The paste writes the cells of the nodes that exist: the two tasks are made first, by the grid.
  const own = await createOwnProject(page, "Collage");
  await openRevision(page, own);
  const revision = new URL(page.url()).searchParams.get("revision_id");
  expect(revision, "the revision opened").not.toBeNull();
  await openHydrated(page, `${own.path}/revisions/${revision ?? ""}/planning`);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const idle = () => expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  await page.getByRole("button", { name: "Insérer une tâche" }).click();
  const first = page.getByRole("dialog", { name: "Insérer une tâche" });
  await first.getByRole("textbox", { name: "Libellé" }).fill("Tâche A");
  await first.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText("« Tâche A » créée.")).toBeVisible({ timeout: WORKING });
  await idle();
  const at = await columnsOf(grid, { label: "Libellé" });
  const one = rowAt(grid, 1).getByRole("gridcell").nth(at.label);
  await one.click();
  await one.click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Insérer au-dessous" })
    .click();
  const second = page.getByRole("dialog", { name: "Insérer au-dessous" });
  await second.getByRole("textbox", { name: "Libellé" }).fill("Tâche B");
  await second.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText("« Tâche B » créée.")).toBeVisible({ timeout: WORKING });
  await idle();
  const two = rowAt(grid, 2).getByRole("gridcell").nth(at.label);
  await expect(two).toContainText("Tâche B", { timeout: WORKING });

  // Pasted on the first label: the report first, nothing written yet.
  await one.click();
  await expect(one).toBeFocused();
  await paste(page, [["Étude de câblage"], ["Essais de réception"]]);
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog).toContainText("2 lignes seront écrites.");
  await expect(dialog).toContainText("Aucune ligne n’est refusée.");
  // The dialog is modal: the grid behind it is out of the accessibility tree, read by its markup.
  await expect(
    page.locator('[role="treegrid"] [aria-rowindex="2"] :is(td, [role="gridcell"])').nth(at.label),
  ).toContainText("Tâche A");

  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  await expect(one).toContainText("Étude de câblage", { timeout: WORKING });
  await expect(two).toContainText("Essais de réception");
  await idle();

  // The paste is one entry of the history: one Undo returns both labels.
  await page.getByRole("button", { name: "Annuler", exact: true }).click();
  await expect(one).toContainText("Tâche A", { timeout: WORKING });
  await expect(two).toContainText("Tâche B");
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

test("a block of three labels pasted on the only task of the planning of a project the run creates is reported with the tasks it creates, writes the first and creates the other two once confirmed, and is undone as one entry @shared [WF-IHM-0050-A] [WF-IHM-0110-A]", async ({
  page,
}) => {
  test.skip(!inService, "the fake back creates no task by a paste");
  test.slow();
  const own = await createOwnProject(page, "Collage qui crée");
  await openRevision(page, own);
  const revision = new URL(page.url()).searchParams.get("revision_id");
  expect(revision, "the revision opened").not.toBeNull();
  await openHydrated(page, `${own.path}/revisions/${revision ?? ""}/planning`);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const idle = () => expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  await page.getByRole("button", { name: "Insérer une tâche" }).click();
  const creation = page.getByRole("dialog", { name: "Insérer une tâche" });
  await creation.getByRole("textbox", { name: "Libellé" }).fill("Tâche A");
  await creation.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText("« Tâche A » créée.")).toBeVisible({ timeout: WORKING });
  await idle();
  const at = await columnsOf(grid, { label: "Libellé" });
  const label = (row: number) => rowAt(grid, row).getByRole("gridcell").nth(at.label);
  await expect(label(1)).toContainText("Tâche A", { timeout: WORKING });

  // The block is taller than the one row shown: it is no longer refused, the report counts the
  // tasks it creates and writes nothing yet.
  await label(1).click();
  await expect(label(1)).toBeFocused();
  await paste(page, [["Étude"], ["Essais"], ["Recette"]]);
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog).toContainText("3 lignes seront écrites.");
  await expect(dialog).toContainText("2 tâches seront créées à la suite de la dernière tâche.");
  await expect(dialog).toContainText("Aucune ligne n’est refusée.");

  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  await expect(label(1)).toContainText("Étude", { timeout: WORKING });
  await expect(label(2)).toContainText("Essais", { timeout: WORKING });
  await expect(label(3)).toContainText("Recette", { timeout: WORKING });
  await idle();

  // One entry of the history: one Undo returns the label and removes the two tasks created, one
  // Redo creates them again.
  await page.getByRole("button", { name: "Annuler", exact: true }).click();
  await expect(label(1)).toContainText("Tâche A", { timeout: WORKING });
  await expect(grid.getByRole("gridcell", { name: "Total — 1 tâche" })).toBeVisible({
    timeout: WORKING,
  });
  await expect(grid.getByRole("gridcell", { name: "Essais" })).toHaveCount(0);
  await idle();
  await page.getByRole("button", { name: "Rétablir", exact: true }).click();
  await expect(label(3)).toContainText("Recette", { timeout: WORKING });
  await expect(grid.getByRole("gridcell", { name: "Total — 3 tâches" })).toBeVisible({
    timeout: WORKING,
  });
  await idle();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

test("a block pasted on the last line of the estimate of a project the run creates is reported with the lines it creates and the rows it refuses, writes the valid rows once confirmed, and is undone as one entry @shared [WF-IHM-0050-A] [WF-IHM-0110-A] [WF-DEV-0050-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the fake back creates no line by a paste");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Collage du devis");
  await openHydrated(page, seeded.estimate);
  const grid = page.getByRole("treegrid", { name: "Grille de devis" });
  const idle = () => expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
  const at = await columnsOf(grid, COLUMNS);
  const label = (row: number) => cellAt(grid, row, at.label);
  await expect(label(3)).toContainText("Tâche du devis", { timeout: WORKING });

  // Past the last node: the first row writes the line, the second creates a sibling line under the
  // same task, the third has no label, the fourth an unknown category.
  await label(3).click();
  await expect(label(3)).toBeFocused();
  await paste(page, [
    ["Câbles A", "Matériel électrique", "", "2"],
    ["Câbles B", "Matériel électrique", "", "3"],
    ["", "Matériel électrique", "", "1"],
    ["Câbles D", "Essais", "", "1"],
  ]);
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog).toContainText("2 lignes seront écrites.");
  await expect(dialog).toContainText("2 lignes sont refusées");
  await expect(dialog).toContainText("Catégorie de coût inconnue.");

  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  await idle();
  await expect(label(3)).toContainText("Câbles A", { timeout: WORKING });
  await expect(label(4)).toContainText("Câbles B", { timeout: WORKING });
  await expect(grid.getByRole("gridcell", { name: "Câbles D" })).toHaveCount(0);

  // One entry of the history: one Undo returns the line and removes the one the paste created.
  await page.getByRole("button", { name: "Annuler", exact: true }).click();
  await expect(grid.getByRole("gridcell", { name: "Câbles B" })).toHaveCount(0, {
    timeout: WORKING,
  });
  await expect(label(3)).toContainText("Tâche du devis", { timeout: WORKING });
  await idle();
  await page.getByRole("button", { name: "Rétablir", exact: true }).click();
  await expect(label(4)).toContainText("Câbles B", { timeout: WORKING });
  await idle();
});

test("a block pasted in the own estimate of a risk the run identifies is refused when it is too wide, reported with the row it refuses, written once confirmed, and undone as one entry @shared [WF-IHM-0050-A] [WF-IHM-0110-A] [WF-RIS-0010-A] [US-2640]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, "the fake back keeps no risk and creates no line by a paste");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { own } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Collage risque",
      "Fuite du toit",
    );
    await openHydrated(page, own);
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    const idle = () => expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
    // Its own estimate is born whole (US-3070): a task is added below the planning seeded, the
    // paste writes under it. Its rows are counted from that task's.
    const added = await addOwnTask(page, grid, "Bâche");
    await idle();
    const first = Number(await added.getAttribute("aria-rowindex")) - 1;
    const at = await columnsOf(grid, COLUMNS);
    const label = (row: number) => cellAt(grid, first + row - 1, at.label);
    await expect(label(1)).toContainText("Bâche", { timeout: WORKING });
    // Then a line under it, from the menu of its cell: the paste starts from a line.
    await label(1).click();
    await label(1).click({ button: "right" });
    await page
      .getByRole("menu", { name: "Menu de la cellule" })
      .getByRole("menuitem", { name: "Insérer une ligne" })
      .click();
    const line = page.getByRole("dialog", { name: "Insérer une ligne" });
    await pickEntry(page, line, "category", "Matériel électrique");
    await line.getByRole("textbox", { name: "Libellé" }).fill("Câbles");
    await line.getByRole("textbox", { name: "Quantité" }).fill("1");
    await line.getByRole("button", { name: "Insérer", exact: true }).click();
    await expect(page.getByText("« Câbles » créée.")).toBeVisible({ timeout: WORKING });
    await idle();
    await expect(label(2)).toContainText("Câbles", { timeout: WORKING });
    await label(2).click();
    await expect(label(2)).toBeFocused();

    // Wider than the grid: refused, saying so, nothing asked.
    await paste(
      page,
      BLOCK.map((row) => [...row, ...Array.from({ length: 14 }, () => "")]),
    );
    const alert = page.getByRole("main").getByRole("alert");
    await expect(alert).toContainText("Les données collées ont plus de colonnes que la grille.");
    await expect(page.getByRole("dialog")).toHaveCount(0);

    // A block whose second row names an unknown category: the server judges it, in its report.
    await label(2).click();
    await paste(page, [
      ["Câbles B", "Matériel électrique", "", "3"],
      ["Câbles A", "Matériel électrique", "", "2"],
      ["Câbles D", "Essais", "", "1"],
    ]);
    const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
    await expect(dialog).toBeVisible({ timeout: WORKING });
    await expect(dialog).toContainText("Catégorie de coût inconnue.");
    await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
    await expect(dialog).toHaveCount(0, { timeout: WORKING });
    await idle();
    await expect(grid.getByRole("gridcell", { name: "Câbles B" })).toBeVisible({
      timeout: WORKING,
    });
    await expect(grid.getByRole("gridcell", { name: "Câbles D" })).toHaveCount(0);

    // One entry of the history: one Undo removes what the paste wrote.
    await page.getByRole("button", { name: "Annuler", exact: true }).click();
    await expect(grid.getByRole("gridcell", { name: "Câbles B" })).toHaveCount(0, {
      timeout: WORKING,
    });
    await expect(label(2)).toContainText("Câbles", { timeout: WORKING });
  } finally {
    await calls.dispose();
  }
});

/** The nodes of a structure as the service holds them, whole. */
async function nodesOf(calls: APIRequestContext, seeded: SeededEstimate) {
  const { project, revision, structure } = seeded.ids;
  const read = await calls.get(
    `${API}/projects/${project}/revisions/${revision}/structures/${structure}/nodes`,
    { headers: seeded.headers },
  );
  expect(read.status(), "GET nodes").toBe(200);
  return ((await read.json()) as Answer<"listNodes">).items;
}

/** The lines of the estimate of a structure as the service holds them: what a paste leaves. */
async function linesOf(
  calls: APIRequestContext,
  seeded: SeededEstimate,
): Promise<readonly { readonly node_id: string; readonly lock_version: number }[]> {
  return (await nodesOf(calls, seeded))
    .filter((node) => node.kind === "estimate_line")
    .map(({ node_id, lock_version }) => ({ node_id, lock_version }));
}

test("a column of two labels pasted on the label of a task of a priced project renames it and the next task, and writes no line of the estimate @shared [WF-IHM-0050-A] [US-3950] [#3339]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the tasks it is given");
  test.slow();
  // The first task bears three lines of the estimate and precedes the second: the planning shows
  // the two tasks, one row under the other, and the server used to fill the lines between them.
  const seeded = await seedEstimate(page, browser, request, manager, "Collage chiffré", {
    lines: ["1000.00", "2000.00", "3000.00"],
  });
  const { project, revision, structure } = seeded.ids;
  const created = await request.post(
    `${API}/projects/${project}/revisions/${revision}/structures/${structure}/nodes`,
    {
      headers: seeded.headers,
      data: {
        kind: "task",
        parent_id: seeded.nodes.phase,
        task: { label: "Tâche suivante", duration: { value: "5", unit: "d" } },
      },
    },
  );
  expect(created.status(), "POST second task").toBe(201);
  const before = await linesOf(request, seeded);
  expect(before).toHaveLength(3);

  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const label = (row: number) => rowAt(grid, row).getByRole("gridcell").nth(at.label);
  await expect(label(1)).toContainText(PHASE, { timeout: WORKING });
  await expect(label(2)).toContainText(TASK);
  await expect(label(3)).toContainText("Tâche suivante");
  await label(2).click();
  await expect(label(2)).toBeFocused();
  await paste(page, [["Étude de câblage"], ["Essais de réception"]]);

  // The report says which column of the grid the column of the block fills, before any write.
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog).toContainText("2 lignes seront écrites.");
  await expect(dialog).toContainText("Aucune ligne n’est refusée.");
  await expect(dialog).toContainText("Colonne 1 du bloc → colonne « Libellé »");
  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  await expect(label(2)).toContainText("Étude de câblage", { timeout: WORKING });
  await expect(label(3)).toContainText("Essais de réception");
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);

  // No line of the estimate was written: each keeps its counter.
  expect(await linesOf(request, seeded)).toEqual(before);
});

test("a block wider than the columns shown from the cell is refused by the service, saying so, and writes nothing @shared [WF-IHM-0050-A] [US-3950]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the fake back judges no block");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Collage trop large");
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const label = rowAt(grid, 2).getByRole("gridcell").nth(at.label);
  await expect(label).toContainText(TASK, { timeout: WORKING });
  await label.click();
  await expect(label).toBeFocused();
  await paste(page, [Array.from({ length: 60 }, () => "x")]);

  const alert = page.getByRole("main").getByRole("alert");
  await expect(alert).toContainText("Les données collées ont plus de colonnes que la grille.", {
    timeout: WORKING,
  });
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(label).toContainText(TASK);
});

test("a block from a spreadsheet whose columns are in another order than the grid's, with its headers, is pasted in inserting in the estimate and creates the lines expected, the column unknown named and set aside @shared [WF-IHM-0050-A] [US-3970]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the fake back creates no line by a paste");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Collage en insérant");
  await openHydrated(page, seeded.estimate);
  const grid = page.getByRole("treegrid", { name: "Grille de devis" });
  const at = await columnsOf(grid, COLUMNS);
  const cell = (row: number, column: number) => cellAt(grid, row, column);
  await expect(cell(3, at.label)).toContainText(TASK, { timeout: WORKING });
  const before = await linesOf(request, seeded);

  // The quantity first, a column the grid does not show, the label, the category: not the order of
  // the grid. « Quantité » and « Désignation » are headers of the export, « Catégorie » the grid's.
  await cell(3, at.label).click();
  await expect(cell(3, at.label)).toBeFocused();
  await paste(page, [
    ["Quantité", "Couleur", "Désignation", "Catégorie"],
    ["2", "bleu", "Câbles A", CATEGORY],
    ["3", "rouge", "Câbles B", CATEGORY],
  ]);
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  // Ctrl+V opens on replacing, as MS Project does; the user chooses to insert, and the block is
  // judged again, nothing written.
  await expect(dialog.getByRole("radio", { name: /Remplacer/ })).toBeChecked();
  // The choice is made once the report of the first judgement is shown (#6098). What the trace of
  // the failed runs establishes: the click was received while the report still read « Lecture du
  // compte rendu… », and the radio stayed focused, not checked, for the 10 s of the check. The
  // screen is not at fault on reading: the choice is accepted during the reading (it is disabled
  // only while applying), choosing asks again and drops the judgement in progress, and nothing
  // recomputed overwrites the mode. Why the click did not take is a hypothesis: the report that
  // comes in moving the 16 px radios of the centred dialog, or an opening animation of the Radix
  // dialog. So the click is made after the reading and made again until the radio is checked. The
  // check waited once, for the default delay of `expect` (10 s on the chain); it now waits 2 s at
  // each try, the tries bounded together by `WORKING`, 15 s. With and without this fix (the wait
  // for the report and the click made again), 20 runs out of 20 passed: the cause is not proved.
  await expect(dialog.getByRole("status")).not.toContainText("Lecture du compte rendu", {
    timeout: WORKING,
  });
  const insert = dialog.getByRole("radio", { name: /Insérer/ });
  await expect(async () => {
    await insert.click();
    await expect(insert).toBeChecked({ timeout: 2_000 });
  }).toPass({ timeout: WORKING });
  await expect(dialog).toContainText("2 lignes seront créées après la ligne active.", {
    timeout: WORKING,
  });
  await expect(dialog).toContainText("La première ligne est lue comme des en-têtes");
  await expect(dialog).toContainText("Colonne 1 du bloc → colonne « Qté »");
  await expect(dialog).toContainText("Colonne 2 du bloc, « Couleur » : ignorée — Colonne inconnue");
  await expect(dialog).toContainText("Colonne 3 du bloc → colonne « Libellé »");
  await expect(dialog).toContainText("Colonne 4 du bloc → colonne « Catégorie »");
  await expect(dialog).toContainText("Aucune ligne n’est refusée.");
  expect(await linesOf(request, seeded)).toEqual(before);

  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  // The two lines are created under the active task, the header row written nowhere; the task kept.
  await expect(cell(4, at.label)).toContainText("Câbles A", { timeout: WORKING });
  await expect(cell(5, at.label)).toContainText("Câbles B");
  await expect(cell(4, at.quantity)).toHaveText("2");
  await expect(cell(5, at.quantity)).toHaveText("3");
  await expect(cell(3, at.label)).toContainText(TASK);
  const after = await linesOf(request, seeded);
  expect(after).toHaveLength(before.length + 2);

  // The category of the fourth column is the one the lines created carry, as the service holds
  // it; the colours of the column unknown are written nowhere.
  const known = new Set(before.map((line) => line.node_id));
  const items = await nodesOf(request, seeded);
  const lines = items.filter((node) => node.kind === "estimate_line");
  const seededCategory = lines.find((node) => known.has(node.node_id))?.estimate_line
    ?.cost_category_id;
  expect(seededCategory, "the category of the line seeded").toBeTruthy();
  const created = lines.filter((node) => !known.has(node.node_id));
  expect(created.map((node) => node.estimate_line?.label)).toEqual(["Câbles A", "Câbles B"]);
  expect(created.map((node) => node.estimate_line?.cost_category_id)).toEqual([
    seededCategory,
    seededCategory,
  ]);
  expect(JSON.stringify(items)).not.toMatch(/bleu|rouge/);
});
