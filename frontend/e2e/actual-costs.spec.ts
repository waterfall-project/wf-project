// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { closeMenu, menuButton, openFilters, openMenu, pick } from "./check-menu";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { bringInProgress, importActualCosts } from "./in-progress";
import { createOwnProject, openRevision } from "./own-project";
import { seedPlanning } from "./planning-seed";
import { API } from "./service/realm";
import { scrollToFoot, scrollToPosition, withinBox } from "./scroll";

// The fake back serves the first example of each read: the actual costs of the project at 3 June
// 2026 — twenty-seven lines, the six entered by hand, five charged to the project alone, one of
// them excluded, one to its sub-project, and the invoices of the twenty-one tasks drawn around
// the core and completed (EP-14/L45a) — and the journal of its five imports, whatever the
// filters, the sort or the page asked: the component and page tests prove what the screen asks
// of each. Tagged `@shared`, the paths play against the service too (EP-09, US-1620). The lines
// above are the witness's, whose costs the service loads (US-1650): the paths play them there too.
// The paths that write play there on a project the run creates and takes In progress
// (`in-progress.ts`), whose extraction they import by the API.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const COSTS = `/projects/${PROJECT}/revisions/${REVISION}/actual-costs`;
// The address that names a page of a hundred lines, which holds the twenty-seven at once.
const WHOLE = `${COSTS}?limit=100`;

test("reads the actual costs of a project: the lines and their three totals, the last import, its journal, the sort and the filter asked of the server @shared [WF-CRE-0040-A] [WF-CRE-0050-A] [US-4670]", async ({
  page,
}) => {
  // The opening and the dense grid read anew by each click, each in the bound of a grid
  // (`WORKING`): more than the thirty seconds of a test.
  test.slow();
  await openHydrated(page, WHOLE);
  await expect(page).toHaveTitle("Coûts réels · Modernisation du poste de commande — Waterfall");
  const grid = page.getByRole("grid", { name: "Coûts réels" });
  // The journal of the imports stands above the grid: the page is scrolled down to the lines.
  await grid.scrollIntoViewIfNeeded();
  for (const name of [
    "N° de pièce",
    "Poste",
    "Date de pièce",
    "Montant",
    "Sous-projet",
    "Périmètre suivi",
  ]) {
    await expect(grid.getByRole("columnheader", { name })).toBeVisible();
  }
  // The lines entered by hand are the oldest, sorted by date: at the foot of the grid, past the
  // rows it renders as it opens, reached by scrolling as a user would — on a page that holds all
  // the lines (the address names its size: a page of ten, the default, would leave them on the
  // last one).
  await scrollToFoot(grid);
  await expect(grid.getByRole("row", { name: /FA-2026-0295/ })).toContainText("Exclue");
  await expect(grid.getByRole("row", { name: /AV-2026-0388/ })).toContainText("-200,00");
  // The grid holds in the window: its totals, the general total the server gives, are in view —
  // once the grid has taken its first measures.
  const total = grid.getByRole("row").last();
  await expect(total).toHaveText(/^Total général des lignes retenues\s*1\s447\s158,58\s€$/);
  await expect.poll(() => withinBox(grid, total)).toBe(true);
  const totals = page.getByRole("region", { name: "Totaux des lignes retenues" });
  await expect(totals).toHaveText(
    /^Totaux des lignes retenues\s*Périmètre suivi\s*1\s446\s508,58\s€\s*Exclu du périmètre suivi\s*650,00\s€\s*Total général\s*1\s447\s158,58\s€\s*Dernier import\s*3 juin 2026/,
  );
  await expect(page.getByRole("region", { name: "Journal des imports" })).toHaveCount(1);
  // The journal is a card in the whole width, above the grid of the lines, beside no panel
  // (WF-CRE-0050-A, US-4670).
  const card = await page.getByRole("region", { name: "Journal des imports" }).boundingBox();
  const lines = await page.locator("[data-slot=grid-card]").boundingBox();
  expect(card).not.toBeNull();
  expect(lines).not.toBeNull();
  expect((card?.y ?? 0) + (card?.height ?? 0)).toBeLessThanOrEqual((lines?.y ?? 0) + 1);
  expect(card?.width ?? 0).toBeGreaterThanOrEqual((lines?.width ?? 1) - 2);
  // The header, the five imports and the line of the total of the grid of the journal.
  await expect(
    page.getByRole("grid", { name: "Journal des imports" }).getByRole("row"),
  ).toHaveCount(7);

  // The sort by amount, and the filter on the excluded lines, asked of the server by the address.
  await grid.getByRole("columnheader", { name: "Montant" }).getByRole("button").click();
  await expect(page).toHaveURL(`${WHOLE}&sort_by=amount&sort_order=asc`, { timeout: WORKING });
  // The filters are folded into a panel, closed until the bar opens it (#2916).
  await openFilters(page, page.locator("[data-slot=grid-card]"));
  // The arrows only move the focus in a menu of one choice: nothing is chosen, the menu stays open
  // (#2916).
  const scopeList = await openMenu(page, "Périmètre");
  await scopeList.getByRole("radio", { name: "Toutes les lignes" }).focus();
  await page.keyboard.press("ArrowDown");
  await expect(scopeList.getByRole("radio", { name: "Suivies" })).toBeFocused();
  await expect(scopeList).toBeVisible();
  await expect(page).toHaveURL(`${WHOLE}&sort_by=amount&sort_order=asc`);
  await closeMenu(page);
  await pick(page, "Périmètre", "Exclues", "radio");
  await expect(page).toHaveURL(`${WHOLE}&sort_by=amount&sort_order=asc&in_tracked_scope=false`, {
    timeout: WORKING,
  });
  // A menu of one choice closes on the choice, and says it.
  await expect(menuButton(page, "Périmètre")).toContainText("Exclues");
  // A period applied on Enter: the form stays once the address arrives, and the focus on its field
  // (#537).
  const period = page.getByRole("form", { name: "Période des pièces" });
  const apply = period.getByLabel("Pièces du");
  await apply.fill("2026-04-01");
  await apply.press("Enter");
  await expect(page).toHaveURL(
    `${WHOLE}&sort_by=amount&sort_order=asc&in_tracked_scope=false&from=2026-04-01`,
    { timeout: WORKING },
  );
  await expect(apply).toBeFocused();
});

test("chooses the number of rows per page of the actual costs, carried by the address and back to the first page, the rest of the query kept @shared [WF-IHM-0060-A]", async ({
  page,
}) => {
  test.slow();
  await openHydrated(page, `${COSTS}?sort_by=amount&sort_order=asc&offset=10`);
  // Two journals, two sizes: the one of the lines of costs is the one of the card of the grid.
  const size = page
    .locator("[data-slot=grid-card]")
    .getByRole("combobox", { name: "Lignes par page", exact: true });
  await size.scrollIntoViewIfNeeded();
  await expect(size).toBeInViewport();
  // No size chosen for the table: it asks ten rows per page, not the fifty of `limit`, and the
  // choice shows the size the server read. The service answers ten; the fake back answers its
  // example, whose `meta.limit` is fifty whatever is asked (the default itself is tested in
  // `grid/query.test.ts`).
  await expect(size).toHaveValue(inService ? "10" : "50");
  await expect(size.getByRole("option")).toHaveText(["10", "25", "50", "100"]);
  await size.selectOption("25");
  await expect(page).toHaveURL(`${COSTS}?sort_by=amount&sort_order=asc&limit=25`, {
    timeout: WORKING,
  });
  // A larger one is chosen as easily, from the address of the one before.
  await size.selectOption("100");
  await expect(page).toHaveURL(`${COSTS}?sort_by=amount&sort_order=asc&limit=100`, {
    timeout: WORKING,
  });
});

test("shows a line from the list to exclude it from the tracked scope with a reason, the page read anew once the server has written it (#291) @shared [WF-CRE-0040-A]", async ({
  page,
}) => {
  test.skip(
    inService,
    "the account of the run is no project manager of PRJ-001 and the exclusion would write the witness (#2193): the path of the run below excludes a line it imports",
  );
  test.slow();
  await openHydrated(page, COSTS);
  const grid = page.getByRole("grid", { name: "Coûts réels" });
  await grid.scrollIntoViewIfNeeded();
  // The twenty-third line is past the rows the grid renders as it opens, above the bar of its
  // pages.
  await scrollToPosition(grid, 23);
  await grid.getByRole("link", { name: "FA-2026-0412" }).click();
  await expect(page).toHaveURL(`${COSTS}?line=01926f3a-7c00-7000-8000-000000000c01`, {
    timeout: WORKING,
  });
  const line = page.getByRole("region", { name: "Ligne FA-2026-0412" });
  await expect(line).toContainText("Suivie");
  await line.getByLabel("Motif de l’exclusion").fill("Câbles d'un autre projet, à réimputer");
  // The server action leaves before the click returns: its answer, and the page read anew, follow.
  const written = page.waitForResponse(
    (response) => response.request().method() === "POST" && response.url().includes(COSTS),
    { timeout: WORKING },
  );
  const command = line.getByRole("button", { name: "Exclure du périmètre suivi" });
  await command.click();
  expect((await written).ok()).toBe(true);
  await expect(command).toHaveAttribute("aria-busy", "false", { timeout: WORKING });
  await expect(line.getByRole("alert")).toHaveCount(0);
  // The excluded line offers its reinstatement, its reason said.
  await grid.getByRole("link", { name: "FA-2026-0295" }).click();
  const reception = page.getByRole("region", { name: "Ligne FA-2026-0295" });
  await expect(reception).toContainText(
    "Exclue du périmètre suivi : Réception du client, non budgétée",
    {
      timeout: WORKING,
    },
  );
  await expect(
    reception.getByRole("button", { name: "Réintégrer dans le périmètre suivi" }),
  ).toBeVisible();
});

test("reads the actual costs of a project the run creates, none imported yet: no line, three totals at zero, no last import, an empty journal, no note of the mock-up, as the service answers @shared [WF-CRE-0040-A] [WF-CRE-0050-A]", async ({
  page,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the project it is asked to create");
  test.slow();
  const own = await createOwnProject(page, "Coûts réels");
  await openRevision(page, own);
  await page.goto(own.path);
  await expect(page).toHaveURL(new RegExp(`${own.path}/revisions/[^/]+/planning$`), {
    timeout: WORKING,
  });
  const revision = new URL(page.url()).pathname.replace(/\/planning$/, "");
  await openHydrated(page, `${revision}/actual-costs`);
  const totals = page.getByRole("region", { name: "Totaux des lignes retenues" });
  await expect(totals).toContainText("Aucun import", { timeout: WORKING });
  await expect(totals).toHaveText(
    /^Totaux des lignes retenues\s*Périmètre suivi\s*0,00\s€\s*Exclu du périmètre suivi\s*0,00\s€\s*Total général\s*0,00\s€\s*Dernier import\s*Aucun import/,
  );
  const grid = page.getByRole("grid", { name: "Coûts réels" });
  // No line: the number of each document is a link, and the foot of the grid says the total zero.
  await expect(grid.getByRole("link")).toHaveCount(0);
  await expect(grid.getByRole("row").last()).toHaveText(
    /^Total général des lignes retenues\s*0,00\s€$/,
  );
  await expect(page.getByRole("region", { name: "Journal des imports" })).toContainText(
    "Aucun coût réel n’a encore été importé.",
  );
  await expect(page.getByRole("note")).toHaveCount(0);
});

test("imports the actual costs of a project the run creates, then excludes a line from the tracked scope: the totals move from the tracked scope to the excluded, the sort and the filter asked of the service (FBS-4.7) @shared [WF-INTF-0010-A] [WF-CRE-0040-A] [WF-CRE-0030-A] [WF-CRE-0020-A] [WF-CRE-0050-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the extraction it is asked to import");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const seeded = await seedPlanning(page, browser, calls, manager, "Coûts importés");
    const code = await bringInProgress(page, calls, seeded);
    // A subproject of the project, so that one line is charged to it and the others to the project
    // alone (WF-CRE-0020). Its code is the whole WBS element of its lines: the service compares the
    // element to the code of the project and to those of its subprojects, whole.
    const made = await calls.post(`${API}/projects/${seeded.ids.project}/subprojects`, {
      headers: seeded.headers,
      data: { code: `${code}/10001`, label: "Lot câblage" },
    });
    expect(made.status(), "POST subprojects").toBe(201);
    // The same four lines are imported again, over the same period, once one is excluded.
    const extracted = [
      [code, "FA-0001", "2026-03-02", 1000],
      [code, "FA-0002", "2026-03-09", 250.5],
      [code, "FA-0003", "2026-03-16", 100],
      [`${code}/10001`, "FA-0004", "2026-03-23", 10],
    ] as const;
    await importActualCosts(calls, seeded, extracted);

    const address = `${seeded.revision}/actual-costs`;
    await openHydrated(page, address);
    const grid = page.getByRole("grid", { name: "Coûts réels" });
    const lines = grid.getByRole("row", { name: /FA-000\d/ });
    await expect(lines).toHaveCount(4, { timeout: WORKING });
    // The line of the element `<code>/10001` is charged to the sub-project of that code, shown
    // whole (US-3270); the others, whose element is the code of the project, to no sub-project.
    await expect(grid.getByRole("row", { name: /FA-0004/ })).toContainText(`${code}/10001`);
    await expect(grid.getByRole("row", { name: /FA-0001/ })).not.toContainText(`${code}/10001`);
    const totals = page.getByRole("region", { name: "Totaux des lignes retenues" });
    await expect(totals).toHaveText(
      /^Totaux des lignes retenues\s*Périmètre suivi\s*1\s360,50\s€\s*Exclu du périmètre suivi\s*0,00\s€\s*Total général\s*1\s360,50\s€\s*Dernier import/,
    );
    // The date of the last import is the one the service served after a real import
    // (WF-CRE-0050-A): an instant of the last minutes, not the placeholder of a project with no
    // import.
    await expect(totals).not.toContainText("Aucun import");
    const imported = await totals.locator("time").getAttribute("datetime");
    expect(imported, "the date of the last import").not.toBeNull();
    expect(Math.abs(Date.now() - Date.parse(imported ?? ""))).toBeLessThan(10 * 60_000);
    // The journal holds the import, dated today, with its counts: four lines created, none updated,
    // unchanged or rejected (WF-CRE-0050-A). The counts are the last four cells of its row.
    const journal = page.getByRole("grid", { name: "Journal des imports" });
    const entry = journal.getByRole("row").filter({ has: page.locator("time") });
    await expect(entry).toHaveCount(1, { timeout: WORKING });
    const entered = await entry.locator("time").getAttribute("datetime");
    expect(entered, "the date of the entry of the journal").not.toBeNull();
    expect(new Date(entered ?? "").toDateString(), "the entry is dated today").toBe(
      new Date().toDateString(),
    );
    expect(entered, "the entry is the last import the totals say").toBe(imported);
    const counts = await entry.getByRole("gridcell").allInnerTexts();
    expect(
      counts.slice(-4).map((text) => text.trim()),
      "created, updated, unchanged and rejected lines",
    ).toEqual(["4", "0", "0", "0"]);

    // The sort by amount and the filter on the lines of no subproject, asked of the service.
    await grid.getByRole("columnheader", { name: "Montant" }).getByRole("button").click();
    await expect(page).toHaveURL(`${address}?sort_by=amount&sort_order=asc`, { timeout: WORKING });
    await expect(lines.first()).toContainText("FA-0004", { timeout: WORKING });
    await openHydrated(page, `${address}?subproject_id=unassigned`);
    await expect(lines).toHaveCount(3, { timeout: WORKING });
    await expect(grid.getByRole("row", { name: /FA-0004/ })).toHaveCount(0);
    // The filter applies to the three totals (WF-CRE-0040-A): the line charged to the sub-project
    // leaves the tracked scope and the general total alike.
    await expect(totals).toHaveText(
      /^Totaux des lignes retenues\s*Périmètre suivi\s*1\s350,50\s€\s*Exclu du périmètre suivi\s*0,00\s€\s*Total général\s*1\s350,50\s€\s*Dernier import/,
      { timeout: WORKING },
    );

    // A line excluded with its reason: the page read anew, the totals moved to the excluded.
    await openHydrated(page, address);
    await grid.getByRole("link", { name: "FA-0003" }).click();
    await expect(page).toHaveURL(/\?line=[0-9a-f-]{36}$/, { timeout: WORKING });
    const line = page.getByRole("region", { name: "Ligne FA-0003" });
    await expect(line).toContainText("Suivie");
    await line.getByLabel("Motif de l’exclusion").fill("Câbles d'un autre projet, à réimputer");
    await line.getByRole("button", { name: "Exclure du périmètre suivi" }).click();
    // Written, the line flips its command: Next settles the action, which lifts `aria-busy`, then
    // shows the page its `refresh()` read anew, where the line offers its reinstatement, a few
    // milliseconds later (n° 22). Only the reinstatement no longer busy says both have come; the
    // exclusion no longer busy is a moment the polls of an expectation miss when the answer is
    // slow.
    await expect(
      line.getByRole("button", { name: "Réintégrer dans le périmètre suivi" }),
    ).toHaveAttribute("aria-busy", "false", { timeout: WORKING });
    await expect(line.getByRole("alert")).toHaveCount(0);
    await expect(totals).toHaveText(
      /^Totaux des lignes retenues\s*Périmètre suivi\s*1\s260,50\s€\s*Exclu du périmètre suivi\s*100,00\s€\s*Total général\s*1\s360,50\s€\s*Dernier import/,
      { timeout: WORKING },
    );
    await expect(grid.getByRole("row", { name: /FA-0003/ })).toContainText("Exclue");
    // A second import of the same period, the four lines again: the line stays excluded and the
    // totals do not move (WF-CRE-0030-A). The journal holds two imports once it is read anew.
    await importActualCosts(calls, seeded, extracted);
    await openHydrated(page, address);
    await expect(journal.getByRole("row").filter({ has: page.locator("time") })).toHaveCount(2, {
      timeout: WORKING,
    });
    await expect(grid.getByRole("row", { name: /FA-0003/ })).toContainText("Exclue", {
      timeout: WORKING,
    });
    await expect(totals).toHaveText(
      /^Totaux des lignes retenues\s*Périmètre suivi\s*1\s260,50\s€\s*Exclu du périmètre suivi\s*100,00\s€\s*Total général\s*1\s360,50\s€\s*Dernier import/,
      { timeout: WORKING },
    );
  } finally {
    await calls.dispose();
  }
});

test("keeps the filters and the sort of the three tables in the address, that the page reads again when it is opened anew @shared [WF-IHM-0130-A] [US-4620]", async ({
  page,
}) => {
  test.slow();
  // The fake back answers the same example whatever is asked: the component and page tests prove
  // what each filter asks of the server; here, that the address keeps them, each table its own.
  await openHydrated(page, WHOLE);
  const costs = page.getByRole("grid", { name: "Coûts réels" });
  await openFilters(page, page.locator("[data-slot=grid-card]"));
  await page.getByRole("searchbox", { name: "N° de pièce" }).fill("FA-2026");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/document_number=FA-2026/);
  await costs.getByRole("columnheader", { name: "Montant" }).getByRole("button").click();
  await expect(page).toHaveURL(/sort_by=amount/);
  // The journal has its own sort and filters, under the prefix `imports_`.
  const journal = page.getByRole("region", { name: "Journal des imports" });
  await journal.getByRole("columnheader", { name: "Rejetées" }).getByRole("button").click();
  await expect(page).toHaveURL(/imports_sort_by=rejected_count/);
  await openFilters(page, journal);
  // The panel opened, its first and its last fields stand in the window, not only in their aside,
  // which scrolls by itself: the grid below them is reached by that scroll (défaut n° 13 de
  // `typescript.md`).
  await expect(journal.getByRole("combobox", { name: "Par" })).toBeInViewport();
  await expect(journal.getByRole("textbox", { name: "Rejetées, du" })).toBeInViewport();
  await expect(journal.getByRole("textbox", { name: "Rejetées, au" })).toBeInViewport();
  await journal.getByRole("textbox", { name: "Rejetées, du" }).fill("10");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/imports_rejected_count_min=10/);
  // Opened anew at that address, each table shows its own filters again.
  const address = page.url();
  await openHydrated(page, address);
  await expect(
    page
      .getByRole("region", { name: "Journal des imports" })
      .getByRole("list", { name: "Filtres actifs" }),
  ).toContainText("Rejetées : 10 au moins");
  await expect(
    page.locator("[data-slot=grid-card]").getByRole("list", { name: "Filtres actifs" }),
  ).toContainText("N° de pièce : FA-2026");
});
