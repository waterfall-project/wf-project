// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { WORKING } from "./bounds";
import { openFilters, pick } from "./check-menu";
import { expect, test } from "@playwright/test";

import { axeViolations } from "./axe";
import { compile } from "./compile";
import { setExpanded, sortUntilAddress } from "./hydration";
import { withinBox } from "./scroll";

// The fake back serves the first example of each read: the session, whose role grants the whole
// catalogue — the consultation of the journal included —, the journal of the installation on
// 3 June 2026, thirty-six inscriptions, whatever the filters, the search, the sort or the page
// asked, the authors and the projects the journal names, and the projects of the witness: the page
// and component tests prove what the screen asks of each, and that a session without the
// consultation finds it not found.
const JOURNAL = "/admin/audit-log";
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
/** The risks of the revision in progress, where the risk 752 occurred, its detail open. */
const RISK = `/projects/${PROJECT}/revisions/01926f3a-7c00-7000-8000-000000000102/risks?risk=01926f3a-7c00-7000-8000-000000000752`;

test("reaches the journal of audit from the navigation of the administration, and reads it on a grid that holds in the window", async ({
  page,
}) => {
  await compile(page.request, JOURNAL, `/projects/${PROJECT}`, RISK);
  await page.goto("/admin/users");
  const nav = page.getByRole("navigation", { name: "Fonctions" });
  await setExpanded(nav.getByRole("button", { name: "Administration", exact: true }), true);
  await nav.getByRole("link", { name: "Journal d’audit" }).click();
  await expect(page).toHaveURL(JOURNAL, { timeout: WORKING });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Journal d’audit");
  await expect(page).toHaveTitle("Journal d’audit — Waterfall");

  const grid = page.getByRole("grid", { name: "Journal d’audit" });
  await expect(
    grid.getByRole("row", {
      name: /Camille Martin waterfall-front Survenance d’un risque Risque Retard de livraison des armoires/,
    }),
  ).toContainText("PRJ-001 · Modernisation du poste de commande");
  // An account created says its action and, under it, where it was created: two lines of small
  // type that keep the height of a row, which the windowing of the rows counts on (ROW_REM).
  const created = grid.getByRole("row", { name: /Créé par le fournisseur d’identité/ });
  await expect(created).toContainText("Création d’un compte");
  expect((await created.boundingBox())?.height).toBe(28);
  // Each date in the local time of the workstation, once the browser has written it.
  await expect(grid.getByRole("row").nth(1).locator("time")).not.toBeEmpty();
  // The totals, how many the server retained, in view: their cells stick to the foot of the grid.
  await expect(grid.getByRole("row").last()).toHaveText("43 inscriptions");
  const totals = grid.getByRole("gridcell", { name: "43 inscriptions" });
  await expect.poll(() => withinBox(grid, totals)).toBe(true);
  // Nothing modifies nor deletes an inscription: no command (WF-SEC-0030).
  await expect(
    page.getByRole("main").getByRole("button", { name: /Supprimer|Modifier/ }),
  ).toHaveCount(0);
  expect(await axeViolations(page, "main")).toEqual([]);

  // The project of an inscription, which the session may open, leads to it.
  await grid
    .getByRole("row", { name: /Retard de livraison des armoires/ })
    .getByRole("link", { name: "PRJ-001 · Modernisation du poste de commande" })
    .click();
  // The page of the project leads on to its revision in progress, on its planning (US-0720): the
  // address awaited is the one it settles on, not the one it passes through (#1920).
  await expect(page).toHaveURL(new RegExp(`/projects/${PROJECT}/revisions/[^/]+/planning$`), {
    timeout: WORKING,
  });

  // The risk, which lives in a revision, leads to the risks of the one the inscription names.
  await page.goBack();
  await grid.getByRole("link", { name: "Retard de livraison des armoires", exact: true }).click();
  await expect(page).toHaveURL(RISK, { timeout: WORKING });
});

test("poses the title of the second line of the action only where the browser cuts its text short", async ({
  page,
}) => {
  await page.goto(JOURNAL);
  const grid = page.getByRole("grid", { name: "Journal d’audit" });
  const created = grid.getByRole("row", { name: /Créé par le fournisseur d’identité/ });
  await expect(created).toBeVisible({ timeout: WORKING });
  // The second line of each cell of the action that has one, under the line of the action itself.
  const SECOND = 'td[data-column="action"] > span > span:nth-child(2)';
  const lines = grid.locator(SECOND);
  await expect(lines).not.toHaveCount(0);
  const origin = created.locator(SECOND);
  await expect(origin).toHaveText("Créé par le fournisseur d’identité");
  // The lines whose title says otherwise than the browser's own measure of their text.
  const mismatches = () =>
    lines.evaluateAll(
      (spans) =>
        spans.filter((span) => span.hasAttribute("title") !== span.scrollWidth > span.clientWidth)
          .length,
    );
  // As the fonts of the workstation lay the journal out, a title exactly where a text is cut.
  await expect.poll(mismatches, { timeout: WORKING }).toBe(0);

  // The width of the column, given by its handle step by step to the bound it tells: once the cells
  // have taken it, the titles have followed.
  const handle = grid.getByRole("separator", { name: "Largeur de la colonne Action" });
  const cell = created.locator('td[data-column="action"]');
  const widen = async (bound: "aria-valuemin" | "aria-valuemax") => {
    const width = Number(await handle.getAttribute(bound));
    const key = bound === "aria-valuemin" ? "ArrowLeft" : "ArrowRight";
    await handle.focus();
    // A step of the keyboard moves it by a few points: a hundred cover any width it takes.
    for (let step = 0; step < 100; step += 1) {
      if (Number(await handle.getAttribute("aria-valuenow")) === width) {
        break;
      }
      await page.keyboard.press(key);
    }
    await expect(handle).toHaveAttribute("aria-valuenow", String(width));
    await expect
      .poll(() => cell.evaluate((td) => Math.round(td.getBoundingClientRect().width)))
      .toBe(width);
    await expect.poll(mismatches, { timeout: WORKING }).toBe(0);
  };
  // At its narrowest, no second line holds — whatever the fonts, no sentence holds in the few dozen
  // points of the cell —: each is cut, and carries its whole text as its title.
  await widen("aria-valuemin");
  await expect(origin).toHaveAttribute("title", "Créé par le fournisseur d’identité");
  expect(
    await lines.evaluateAll((spans) =>
      spans.every(
        (span) =>
          span.scrollWidth > span.clientWidth && span.getAttribute("title") === span.textContent,
      ),
    ),
  ).toBe(true);
  // At its widest, the origin of the account — a few words, in hundreds of points whatever the
  // fonts — is shown whole, and its title is gone.
  await widen("aria-valuemax");
  await expect(origin).not.toHaveAttribute("title");
  expect(await origin.evaluate((span) => span.scrollWidth <= span.clientWidth)).toBe(true);
});

test("sorts the journal on its columns both ways and filters it by the server, under the names of the contract, back to its first page [WF-IHM-0060-A]", async ({
  page,
}) => {
  test.slow();
  await page.goto(`${JOURNAL}?offset=10`);
  const grid = page.getByRole("grid", { name: "Journal d’audit" });
  const date = grid.getByRole("columnheader", { name: /^Date/ });
  await expect(date).toHaveAttribute("aria-sort", "descending");
  // The newest first unless asked: the header asks the oldest first, then the newest again.
  await sortUntilAddress(date, grid, `${JOURNAL}?sort_by=occurred_at&sort_order=asc`);
  await date.getByRole("button").click();
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=occurred_at&sort_order=desc`, {
    timeout: WORKING,
  });
  await expect(date).toHaveAttribute("aria-sort", "descending");
  // The author, sorted by the server: the header asks it ascending, the date header then unsorted.
  await grid
    .getByRole("columnheader", { name: /^Auteur/ })
    .getByRole("button")
    .click();
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=actor&sort_order=asc`, { timeout: WORKING });
  await expect(date).not.toHaveAttribute("aria-sort", "descending");
  // The date, from another sort, asks the most recent first, as the server gives them unasked.
  await date.getByRole("button").click();
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=occurred_at&sort_order=desc`, {
    timeout: WORKING,
  });

  // The platform alone, then the backups, in a menu of the actions; the filters are folded into a
  // panel, closed until the bar opens it (#2916).
  await openFilters(page);
  await pick(page, "Filtrer par nature d’auteur", "La plateforme");
  await expect(page).toHaveURL(
    `${JOURNAL}?sort_by=occurred_at&sort_order=desc&actor_kind=platform`,
    {
      timeout: WORKING,
    },
  );
  await pick(page, "Action", "Sauvegarde");
  await expect(page).toHaveURL(
    `${JOURNAL}?sort_by=occurred_at&sort_order=desc&actor_kind=platform&actions=backup`,
    { timeout: WORKING },
  );
  await page.getByRole("combobox", { name: "Projet" }).selectOption(PROJECT);
  await expect(page).toHaveURL(new RegExp(`actions=backup&project_id=${PROJECT}$`), {
    timeout: WORKING,
  });

  // The history of an object: its whole history, the other filters lifted, its sort kept; named,
  // and lifted in turn.
  await grid
    .getByRole("link", { name: "Histoire de «\u00a0Retard de livraison des armoires\u00a0»" })
    .click();
  await expect(page).toHaveURL(
    `${JOURNAL}?sort_by=occurred_at&sort_order=desc&object_kind=risk&object_id=01926f3a-7c00-7000-8000-000000000752`,
    { timeout: WORKING },
  );
  const chips = page.getByRole("list", { name: "Filtres actifs" });
  await expect(chips).toContainText("Objet : Retard de livraison des armoires");
  await chips
    .getByRole("button", { name: "Retirer le filtre Objet : Retard de livraison des armoires" })
    .click();
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=occurred_at&sort_order=desc&object_kind=risk`, {
    timeout: WORKING,
  });
  // The cross lifted took the focus with it: it goes to the cross of the chip before it.
  await expect(
    chips.getByRole("button", { name: /^Retirer le filtre Nature de l’objet/ }),
  ).toBeFocused();

  // The inscriptions of one request: the merge of the amendment, every other filter lifted.
  const merge = "01926f3a-7c00-7000-8000-000800000018";
  await grid
    .getByRole("link", { name: `Les inscriptions de la corrélation ${merge}` })
    .first()
    .click();
  await expect(page).toHaveURL(
    `${JOURNAL}?sort_by=occurred_at&sort_order=desc&correlation_id=${merge}`,
    { timeout: WORKING },
  );
  await openFilters(page);
  await expect(page.getByRole("searchbox", { name: "Corrélation" })).toHaveValue(merge);
});

test("says by which client each author acted, in a column left empty without one, sorted both ways and filtered, the filter kept in the address with the others [WF-SEC-0030-A]", async ({
  page,
}) => {
  test.slow();
  await page.goto(JOURNAL);
  const grid = page.getByRole("grid", { name: "Journal d’audit" });
  const client = grid.getByRole("columnheader", { name: "Client", exact: true });
  await expect(client).toBeVisible({ timeout: WORKING });
  await expect(
    grid.getByRole("row", { name: /Retard de livraison des armoires/ }).first(),
  ).toContainText("waterfall-front");
  // The platform acts through no client: its cell is empty.
  const platform = grid.getByRole("row", { name: /La plateforme/ }).first();
  await expect(platform.locator('td[data-column="client"]')).toHaveText("");

  await sortUntilAddress(client, grid, `${JOURNAL}?sort_by=client&sort_order=asc`);
  await expect(client).toHaveAttribute("aria-sort", "ascending");
  await client.getByRole("button").click();
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=client&sort_order=desc`, { timeout: WORKING });
  await expect(client).toHaveAttribute("aria-sort", "descending");

  await openFilters(page);
  await page.getByRole("combobox", { name: "Client" }).selectOption("waterfall-front");
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=client&sort_order=desc&client=waterfall-front`, {
    timeout: WORKING,
  });
  await page.getByRole("combobox", { name: "Projet" }).selectOption(PROJECT);
  await expect(page).toHaveURL(
    `${JOURNAL}?sort_by=client&sort_order=desc&client=waterfall-front&project_id=${PROJECT}`,
    { timeout: WORKING },
  );
  await page
    .getByRole("list", { name: "Filtres actifs" })
    .getByRole("button", { name: "Retirer le filtre Client : waterfall-front" })
    .click();
  await expect(page).toHaveURL(`${JOURNAL}?sort_by=client&sort_order=desc&project_id=${PROJECT}`, {
    timeout: WORKING,
  });
});
