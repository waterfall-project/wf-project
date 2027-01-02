// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";

import { WORKING } from "./bounds";
import { GRID, LEGEND } from "../src/components/risks/bubble-frame";
import { menuButton, openFilters, pick } from "./check-menu";
import { type Download, expect, type Locator } from "@playwright/test";

import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { scrollPageToGrid, withinBox } from "./scroll";

// The paths that read are tagged `@shared`: they play against the service too, on the risks the
// witness holds since EP-08 (US-2650). The fake back serves the first example of each read of the
// risks — the register of three risks, one in each state, its matrix, the risk of rewiring and the
// history of its reviews —, whatever the risk asked: the component and page tests prove what the
// screen asks of each. The path of the cycle of a risk writes PRJ-001, of which the account of the
// run is not a contributor (#2193): it stays with the fake back, and its twins play the service on
// a project of the run (`risks-service.spec.ts`: identify, review, declare occurred).
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const RISKS = `/projects/${PROJECT}/revisions/${REVISION}/risks`;
const CABLING = "01926f3a-7c00-7000-8000-000000000751";

/** What the card of the matrix takes of its width around the figure: its padding and its border. */
const CARD_FRAME = 42;

/** The box of an element in the window, which the page has laid out. */
async function boxOf(element: Locator) {
  const box = await element.boundingBox();
  expect(box).not.toBeNull();
  return { x: 0, y: 0, width: 0, height: 0, ...box };
}

test("reads the risks of a revision: the register and its totals, the detail of a risk, the sort and the filter asked of the server @shared [WF-RIS-0040-A]", async ({
  page,
}) => {
  // The opening and the dense grid read anew by each click, each in the bound of a grid
  // (`WORKING`): more than the thirty seconds of a test.
  test.slow();
  await openHydrated(page, RISKS);
  await expect(page).toHaveTitle(
    "Gestion des risques · Modernisation du poste de commande — Waterfall",
  );
  const grid = page.getByRole("grid", { name: "Registre des risques" });
  for (const name of [
    "Libellé",
    "Probabilité",
    "Calculé Gravité",
    "Calculé Provision",
    "Calculé Coût à la survenance",
    "État",
    "Dernier réexamen",
    "Tendance",
  ]) {
    await expect(grid.getByRole("columnheader", { name })).toBeVisible();
  }
  // The matrix is always drawn above the grid: the page scrolls to the grid, its totals, the
  // general total the server gives, in view (US-3810).
  await scrollPageToGrid(grid);
  const total = grid.getByRole("row").last();
  await expect(total).toHaveText(/^Total général\s*1\s100\s060,00\s€$/);
  expect(await withinBox(grid, total)).toBe(true);
  await expect(page.getByRole("region", { name: "Provisions des risques retenus" })).toHaveText(
    /^Provisions des risques retenus\s*Risques identifiés\s*500\s000,00\s€\s*Risques survenus\s*60,00\s€\s*Risques écartés\s*600\s000,00\s€\s*Total général\s*1\s100\s060,00\s€$/,
  );
  // The coverage of the risks, each amount as the server computes it, the variance signed.
  await expect(page.getByRole("region", { name: "Couverture des risques" })).toHaveText(
    /Réserve pour risques\s*850\s060,00\s€\s*Provisions restantes\s*500\s000,00\s€\s*Coût des risques survenus\s*200,00\s€\s*réestimé\s*Réestimé des risques survenus \(information\)\s*200,00\s€\s*Écart de couverture\s*349\s860,00\s€/,
  );
  // The bullet that closes the line of the cost is drawn by the style (jsdom does not draw it).
  const bullet = page
    .getByRole("region", { name: "Couverture des risques" })
    .locator("[data-slot='occurred-bullet']");
  await expect
    .poll(() => bullet.evaluate((el) => getComputedStyle(el, "::before").content))
    .toContain("·");

  // The detail of a risk, from its label: its notes, its provision line, its reviews.
  await grid.getByRole("link", { name: "Risque de reprise du câblage" }).click();
  await expect(page).toHaveURL(`${RISKS}?risk=${CABLING}`, { timeout: WORKING });
  const detail = page.getByRole("dialog", { name: "Risque de reprise du câblage", exact: true });
  await expect(detail).toContainText("Contrôle du câblage en atelier avant expédition");
  await expect(detail).toContainText("Présente dans le projet");
  await expect(
    detail.getByRole("table", { name: "Historique des réexamens" }).getByRole("row"),
  ).toHaveCount(5);
  await detail.getByRole("button", { name: "Fermer le détail du risque" }).click();
  await expect(page).toHaveURL(RISKS, { timeout: WORKING });
  await expect(detail).toHaveCount(0);

  // The sort by provision, and the filter by state, asked of the server by the address.
  await grid.getByRole("columnheader", { name: "Calculé Provision" }).getByRole("button").click();
  await expect(page).toHaveURL(`${RISKS}?sort_by=provision_amount&sort_order=asc`, {
    timeout: WORKING,
  });
  await openFilters(page);
  await pick(page, "Filtrer par état", "Survenu");
  await expect(page).toHaveURL(`${RISKS}?sort_by=provision_amount&sort_order=asc&states=occurred`, {
    timeout: WORKING,
  });
  await expect(menuButton(page, "Filtrer par état")).toContainText("Survenu");
});

test("shows the trend of a risk by an icon with its name, and sorts and filters the register on it, asked of the server [WF-RIS-0040-A] [WF-IHM-0070-A] [US-3160]", async ({
  page,
}) => {
  // The fake back serves the register of its example, whatever the query: the risk of rewiring is
  // up, the occurred and the dismissed ones have no trend.
  test.skip(inService, "the fake back serves the register of its example, whatever the query");
  test.slow();
  await openHydrated(page, RISKS);
  const grid = page.getByRole("grid", { name: "Registre des risques" });
  const row = grid.getByRole("row").filter({ hasText: "Risque de reprise du câblage" });
  await expect(row.getByRole("img", { name: "En hausse" })).toBeVisible();
  await expect(
    grid.getByRole("row").filter({ hasText: "Retard de livraison des armoires" }).getByRole("img", {
      name: "En hausse",
    }),
  ).toHaveCount(0);
  await grid.getByRole("columnheader", { name: "Tendance" }).getByRole("button").click();
  const asked = () => Object.fromEntries(new URL(page.url()).searchParams);
  await expect.poll(asked, { timeout: WORKING }).toEqual({ sort_by: "trend", sort_order: "asc" });
  await openFilters(page);
  await pick(page, "Filtrer par tendance", "En hausse");
  await expect
    .poll(asked, { timeout: WORKING })
    .toEqual({ sort_by: "trend", sort_order: "asc", trends: "up" });
});

test("draws the matrix at once over the whole width between the cards and the grid, the count of each cell in a table under it, the page scrolling to the foot of the grid at 768 high @shared [WF-IHM-0070-A] [US-3810]", async ({
  page,
}) => {
  await openHydrated(page, RISKS);
  const grid = page.getByRole("grid", { name: "Registre des risques" });
  // The matrix, a bubble chart over the whole width between the cards and the grid; the count of
  // each cell stays in a table under it, each named by its signal, never by its colour alone.
  const figure = page.getByRole("figure", { name: "Matrice des risques" });
  // The matrix is always drawn, with no command to fold it (US-3810, against #1252).
  const drawing = figure.getByRole("img", { name: /^Nuage de bulles des risques/ });
  await expect(drawing.locator("svg")).toBeVisible();
  await expect(figure.getByRole("button", { name: "Graphique", exact: true })).toHaveCount(0);
  // Between the cards and the grid, over the whole width.
  const shown = await boxOf(figure);
  const cardsBox = await boxOf(page.getByRole("region", { name: "Couverture des risques" }));
  const registerBox = await boxOf(grid);
  expect(shown.y).toBeGreaterThan(cardsBox.y + cardsBox.height - 1);
  expect(shown.y + shown.height).toBeLessThan(registerBox.y + 1);
  // The drawing fills the card, within its padding (20 points each side, and its border): it is
  // as wide as the pane the register is shown in less that.
  const paneBox = await boxOf(page.getByRole("region", { name: "Volet du registre" }));
  expect((await boxOf(drawing)).width).toBeGreaterThan(paneBox.width - CARD_FRAME - 1);
  // At 768 high the page scrolls to reach the bottom of the grid: its total row is in view then.
  await page.setViewportSize({ width: 1366, height: 768 });
  // The page really scrolls at that height: its content is taller than the window.
  expect(
    await page.evaluate(() => {
      const root = document.scrollingElement;
      return root !== null && root.scrollHeight > root.clientHeight;
    }),
  ).toBe(true);
  await scrollPageToGrid(grid);
  const total = grid.getByRole("row").last();
  expect(await withinBox(grid, total)).toBe(true);
  await figure.getByText("Valeurs du graphique").click();
  const matrix = figure.getByRole("table", {
    name: "Décompte des risques identifiés par case de la matrice",
  });
  await expect(matrix.getByRole("columnheader", { name: "10 % et plus" })).toBeVisible();
  await expect(matrix.getByRole("rowheader", { name: "60 % et plus" })).toBeVisible();
  await expect(matrix.getByRole("img", { name: "Alerte" })).toHaveCount(3);
});

test("keeps the register within its pane at 1366 points, the trend column among the others: no horizontal scroll @shared (#5558)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await openHydrated(page, RISKS);
  const grid = page.getByRole("grid", { name: "Registre des risques" });
  await expect(grid).toBeVisible();
  await expect(grid.getByRole("columnheader", { name: "Tendance" })).toBeVisible();
  const pane = page.getByRole("region", { name: "Volet du registre" });
  await expect(pane).toBeVisible();
  // The box of the grid that scrolls, whose width the columns fix, is no wider than the pane.
  const overflow = await grid.evaluate((table) => {
    const box = table.parentElement;
    return box === null ? Number.NaN : box.scrollWidth - box.clientWidth;
  });
  expect(overflow).toBeLessThanOrEqual(0);
  expect(await pane.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
});

test("keeps the pane of the register, and the page, from scrolling sideways at 1366 points with the detail of a risk open over them @shared [US-4360] (#5558)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await openHydrated(page, `${RISKS}?risk=${CABLING}`);
  await expect(
    page.getByRole("dialog", { name: "Risque de reprise du câblage", exact: true }),
  ).toBeVisible();
  // The page under the sheet is out of the accessibility tree while it is open: by its attribute.
  const pane = page.locator('section[aria-label="Volet du registre"]');
  await expect(pane).toBeVisible();
  // The detail slides over the register, which keeps its width: neither the pane nor the page
  // scrolls sideways (#5558).
  expect(await pane.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  expect(
    await page.evaluate(() => {
      const root = document.scrollingElement;
      return root !== null && root.scrollWidth <= root.clientWidth;
    }),
  ).toBe(true);
});

test("leads from the label of a risk to its detail from the keyboard alone @shared [WF-IHM-0100-A]", async ({
  page,
}) => {
  await openHydrated(page, RISKS);
  const grid = page.getByRole("grid", { name: "Registre des risques" });
  await grid.getByRole("gridcell", { name: "Risque de reprise du câblage" }).click({
    position: { x: 2, y: 2 },
  });
  // The click made the cell the active one, and did not follow the link it holds.
  await expect(page).toHaveURL(RISKS);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(`${RISKS}?risk=${CABLING}`, { timeout: WORKING });
  await expect(
    page.getByRole("dialog", { name: "Risque de reprise du câblage", exact: true }),
  ).toBeVisible();
});

test("slides the detail of a risk over the page, goes through the risks from its header and gives the focus back to the row @shared [US-4360]", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await openHydrated(page, RISKS);
  const grid = page.getByRole("grid", { name: "Registre des risques" });
  const before = await boxOf(grid);
  await grid.getByRole("link", { name: "Risque de reprise du câblage" }).click();
  // The page under the sheet is out of the accessibility tree while it is open.
  const under = page.locator('[role="grid"][aria-label="Registre des risques"]');
  const sheet = page.getByRole("dialog", { name: "Risque de reprise du câblage", exact: true });
  await expect(sheet).toBeVisible({ timeout: WORKING });
  // Over the page, from its right edge, wider than the 24 rem column it replaces; the page keeps
  // its width.
  const shown = await boxOf(sheet);
  expect(shown.width).toBeGreaterThan(384);
  expect(shown.x + shown.width).toBeCloseTo(1366, 0);
  const during = await boxOf(under);
  expect(during.width).toBeCloseTo(before.width, 0);
  // The steps go through the register without closing the sheet, the address following.
  const steps = sheet.getByRole("group", { name: "Risques du registre" });
  const step = steps.getByRole("link").first();
  await step.click();
  await expect(page).not.toHaveURL(`${RISKS}?risk=${CABLING}`, { timeout: WORKING });
  await expect(page).toHaveURL(/risk=/);
  // The sheet stays, and its page read the risk anew: from the first risk of the register,
  // « précédent » is now available (the fake back serves one detail whatever the risk, so the
  // title does not tell).
  // The panel is the one dialog of the page: a second one would fail the strict mode here.
  const open = page.getByRole("dialog");
  await expect(open.getByRole("link", { name: "Risque précédent" })).toBeVisible({
    timeout: WORKING,
  });
  // Escape closes it, and the focus is the row of the risk shown. The step just clicked holds the
  // focus, and its tooltip, the topmost layer, would take the first Escape. To leave one Escape
  // for the sheet, the pointer goes out of the way and the focus is given to the "previous" step
  // (a command's tooltip opens on the focus): its tooltip is awaited, dismissed by an Escape of
  // its own, and the sheet is still there before the one Escape that closes it.
  await page.mouse.move(0, 0);
  const reached = new URL(page.url()).searchParams.get("risk") ?? "";
  const previous = open.getByRole("link", { name: "Risque précédent" });
  // A key first: after the click of the step, a focus no key preceded opens no tooltip
  // (radix-ui 1.10).
  await page.keyboard.press("Shift");
  await previous.focus();
  // The tooltip of that step, by its name: the label of the risk the step leads to, which the
  // register lists. Another tooltip left open on the page would not be this one.
  const aimedAt =
    new URL((await previous.getAttribute("href")) ?? "", page.url()).searchParams.get("risk") ?? "";
  // The register stays out of the accessibility tree while the sheet is open: read by its markup.
  const aimedLabel = (await under.locator(`a[href*="risk=${aimedAt}"]`).innerText()).trim();
  const tooltip = page.getByRole("tooltip", { name: aimedLabel, exact: true });
  await expect(tooltip).toBeVisible({ timeout: WORKING });
  await page.keyboard.press("Escape");
  await expect(tooltip).toHaveCount(0);
  await expect(page).toHaveURL(/risk=/);
  await expect(open).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(RISKS, { timeout: WORKING });
  await expect(open).toHaveCount(0);
  // The focus is on the cell of the row of the risk shown, not on any other cell of the register.
  await expect(
    grid.locator("td[data-row]").filter({ has: page.locator(`a[href*="risk=${reached}"]`) }),
  ).toBeFocused();
});

test("names the category and the sub-project a risk designates for its provision, in its detail (EP-14/L42p) @shared [WF-RIS-0010-A] [US-2640]", async ({
  page,
}) => {
  await openHydrated(page, `${RISKS}?risk=${CABLING}`);
  const provision = page
    .getByRole("dialog", { name: "Risque de reprise du câblage", exact: true })
    .getByRole("region", { name: "Ligne de provision" });
  await expect(provision).toContainText(
    /Catégorie\s*Provisions pour risques\s*Sous-projet\s*Hors sous-projet/,
  );
});

test("lays the provisions and the coverage of the risks side by side on a wide window @shared [WF-RIS-0050-A]", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await openHydrated(page, RISKS);
  const provisions = await page
    .getByRole("region", { name: "Provisions des risques retenus" })
    .boundingBox();
  const coverage = await page.getByRole("region", { name: "Couverture des risques" }).boundingBox();
  expect(provisions).not.toBeNull();
  expect(coverage).not.toBeNull();
  // On the one row: the same top, the second one to the right of the first.
  expect(coverage?.y).toBeCloseTo(provisions?.y ?? Number.NaN, 0);
  expect(coverage?.x ?? 0).toBeGreaterThan((provisions?.x ?? 0) + (provisions?.width ?? 0) - 1);
});

test("places the risks as bubbles that a hover tells and a click opens, the zones named in their areas @shared [WF-IHM-0070-A]", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 900 });
  await openHydrated(page, RISKS);
  const figure = page.getByRole("figure", { name: "Matrice des risques" });
  const drawing = figure.getByRole("img", { name: /^Nuage de bulles des risques/ });
  await expect(drawing.locator("svg")).toBeVisible();
  // The zones are named in their areas, not told by their colour alone: the sixteen cells, the same
  // size on the scales by levels, are each named — six of the nominal zone, seven of the watch zone
  // and three of the alert zone —, and the legend names each zone once more (US-4350).
  for (const [zone, count] of [
    ["Nominal", 7],
    ["Vigilance", 8],
    ["Alerte", 4],
  ] as const) {
    const names = drawing.locator("text", { hasText: new RegExp(`^${zone}$`) });
    await expect(names, `the zones named ${zone}`).toHaveCount(count);
    for (const name of await names.all()) {
      await expect(name).toBeVisible();
    }
  }
  // The chart draws the identified risks alone, round, in the colour of their zone: no state is
  // named.
  for (const state of ["Identifié", "Survenu", "Écarté"]) {
    await expect(drawing.locator("text", { hasText: new RegExp(`^${state}$`) })).toHaveCount(0);
  }
  // Each bubble bears a name, its risk and its zone, which the screen gives and the drawing's
  // attributes do not (#4633). The heaviest risk identified (1 250 000,00) is the largest bubble:
  // 40 points across, the risk dismissed (12 000 000,00) is not drawn.
  const bubble = figure.getByRole("img", { name: "Risque de reprise du câblage, zone Vigilance" });
  await expect(bubble).toHaveCount(1);
  const where = await boxOf(bubble);
  expect(where.width).toBeCloseTo(40, 0);
  expect(where.height).toBeCloseTo(where.width, 0);
  const heaviest = { x: where.x + where.width / 2, y: where.y + where.height / 2 };
  await page.mouse.move(heaviest.x, heaviest.y);
  await expect(drawing).toContainText("Risque de reprise du câblage");
  await expect(drawing).toContainText("Gravité : 1 250 000,00 € (1,78 %)");
  await page.mouse.click(heaviest.x, heaviest.y);
  await expect(page).toHaveURL(`${RISKS}?risk=01926f3a-7c00-7000-8000-000000000751`, {
    timeout: WORKING,
  });
});

for (const width of [911, 360, 320]) {
  test(`keeps the legend of the matrix, five entries in three lines at most, above the plot at ${String(width)} points, the navigation open @shared [US-4350] [US-4820]`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 900 });
    await openHydrated(page, RISKS);
    const figure = page.getByRole("figure", { name: "Matrice des risques" });
    const drawing = figure.getByRole("img", { name: /^Nuage de bulles des risques/ });
    await expect(drawing.locator("svg")).toBeVisible();
    const entries = [
      "Nominal",
      "Vigilance",
      "Alerte",
      "Taille : gravité en montant",
      "Opportunité : bande du bas",
    ];
    // The legend is in the drawing: its texts, one by entry, are all there, each wholly in it. A
    // zone is named in the matrix too: the entry is the topmost text that bears the name. The
    // lowest of the five ends above the top of the plot (`GRID.top`), and they stand on no more
    // lines than the margin is made for (`LEGEND`).
    await expect
      .poll(async () => {
        const frame = await drawing.boundingBox();
        if (frame === null) {
          return undefined;
        }
        const legend: { x: number; y: number; width: number; height: number }[] = [];
        for (const entry of entries) {
          const all = await drawing.locator("text", { hasText: new RegExp(`^${entry}$`) }).all();
          const boxes = (await Promise.all(all.map((each) => each.boundingBox())))
            .filter((box) => box !== null)
            .sort((one, other) => one.y - other.y);
          if (boxes[0] !== undefined) {
            legend.push(boxes[0]);
          }
        }
        return {
          entries: legend.length,
          within: legend.every(
            (box) =>
              box.y >= frame.y - 1 &&
              box.x >= frame.x - 1 &&
              box.x + box.width <= frame.x + frame.width + 1,
          ),
          lines: new Set(legend.map((box) => Math.round(box.y))).size <= LEGEND.lines,
          under: Math.max(...legend.map((box) => box.y + box.height)) <= frame.y + GRID.top,
        };
      })
      .toEqual({ entries: entries.length, within: true, lines: true, under: true });
  });
}

test("exports the matrix as a PNG image named after the project and its revision @shared [WF-IHM-0130-A]", async ({
  page,
}) => {
  await openHydrated(page, RISKS);
  const command = page
    .getByRole("figure", { name: "Matrice des risques" })
    .getByRole("button", { name: "Exporter en PNG" });
  let download: Download | undefined;
  await expect(async () => {
    [download] = await Promise.all([
      page.waitForEvent("download", { timeout: 1_000 }),
      command.click(),
    ]);
  }).toPass({ timeout: WORKING });
  expect(download?.suggestedFilename()).toBe("matrice-des-risques-PRJ-001.png");
});

test("walks the screens of the cycle of a risk: identify it, open an estimate, review it, declare it occurred, without pricing anything [WF-RIS-0010-A] [WF-RIS-0060-A]", async ({
  page,
}) => {
  // The fake back keeps no state: it serves the first example of each answer — the risk declared
  // (754, its own structure 208), then the risk of rewiring for the detail, its review confirmed
  // and its occurrence queued — so that the steps are played one after the other from the screens
  // they lead to, never from one another's effects (#1350).
  test.slow();
  await compile(page.request, `/projects/${PROJECT}/revisions/${REVISION}/estimate`);
  await openHydrated(page, RISKS);

  // Identify: the form, then the own estimate of the risk in the grid of the estimate, to price.
  await page.getByRole("button", { name: "Identifier un risque" }).click();
  const identify = page.getByRole("dialog", { name: "Identifier un risque" });
  await identify.getByRole("textbox", { name: "Libellé" }).fill("Indisponibilité de la grue");
  await identify.getByRole("textbox", { name: "Probabilité (%)" }).fill("20");
  await identify.getByRole("button", { name: "Créer" }).click();
  await expect(page).toHaveURL(/\/estimate\?.*structure=01926f3a-7c00-7000-8000-000000000208/, {
    timeout: WORKING,
  });
  // The structure 208 is a counterfactual no read of the fake back knows (the screen says it is not
  // found): the own estimate that is priced is that of the risk of rewiring, its structure 204.
  await openHydrated(
    page,
    `/projects/${PROJECT}/revisions/${REVISION}/estimate?structure=01926f3a-7c00-7000-8000-000000000204`,
  );
  await expect(page.getByRole("treegrid", { name: "Grille de devis" })).toBeVisible({
    timeout: WORKING,
  });

  // Review: confirmed with no change, the status says it.
  await openHydrated(page, `${RISKS}?risk=${CABLING}`);
  const detail = page.getByRole("dialog", { name: "Risque de reprise du câblage", exact: true });
  await detail.getByRole("button", { name: "Réexaminer" }).click();
  const review = page.getByRole("dialog", { name: "Réexaminer « Risque de reprise du câblage »" });
  await expect(review.getByRole("textbox", { name: "Probabilité (%)" })).toHaveValue("40");
  // The dialog of the command opens above the sheet of the detail (US-4360): what stands at its
  // centre is the dialog's own, not the sheet's.
  expect(
    await review.evaluate((dialog) => {
      const box = dialog.getBoundingClientRect();
      const top = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
      return top !== null && dialog.contains(top);
    }),
  ).toBe(true);
  await review.getByRole("button", { name: "Réexaminer" }).click();
  await expect(detail.getByRole("status").filter({ hasText: "réexaminé" })).toHaveText(
    "Risque « Risque de reprise du câblage » réexaminé.",
  );

  // A risk a marked revision cites is not deleted: the command says why.
  await expect(detail.getByRole("button", { name: "Supprimer le risque" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );

  // Declare occurred: the confirmation says the provision withdrawn, then the task is queued.
  await detail.getByRole("button", { name: "Déclarer survenu" }).click();
  const declare = detail.getByRole("form", { name: "Déclarer survenu" });
  await expect(declare).toContainText("sa ligne de provision est retirée du reste à engager");
  await expect(declare.getByRole("table", { name: /écarts/i })).toBeVisible({ timeout: WORKING });
  await declare.getByRole("button", { name: "Déclarer le risque survenu" }).click();
  await expect(
    detail.getByText(/La survenance de « Risque de reprise du câblage » est confiée/),
  ).toBeVisible();
});

test("shows the report of the occurrence in the marks before confirming, and abandons without writing @shared [WF-RIS-0060-A] [WF-IHM-0110-A]", async ({
  page,
}) => {
  test.skip(
    inService,
    `declaring a risk occurred is reserved to the project managers, and the account of the run is none of PRJ-001 (#2193): its twin plays the service on a project of the run (\`risks-service.spec.ts\`)`,
  );
  await openHydrated(page, `${RISKS}?risk=${CABLING}`);
  const detail = page.getByRole("dialog", { name: "Risque de reprise du câblage", exact: true });
  await detail.getByRole("button", { name: "Déclarer survenu" }).click();
  const declare = detail.getByRole("form", { name: "Déclarer survenu" });
  const table = declare.getByRole("table", { name: /écarts/i });
  await expect(table).toBeVisible({ timeout: WORKING });
  // The marks of the diff of the grids, each doubled by a word, read on the example of the report
  // the fake back serves (`risk_occurrence_report`), and the provision withdrawn. The task and the
  // link added carry one label: the row names its kind to tell them apart.
  const example = JSON.parse(
    readFileSync(`${import.meta.dirname}/../../fixtures/api/risk_occurrence_report.json`, "utf8"),
  ) as { value: { differences: { change: string; target: string; label: string }[] } };
  const marks: Record<string, string> = { added: "Ajouté", updated: "Modifié", removed: "Retiré" };
  const kinds: Record<string, string> = { task: "Tâche ", link: "Liaison " };
  const shown = example.value.differences.filter((difference) => difference.change in marks);
  expect(shown.length).toBeGreaterThanOrEqual(6);
  for (const difference of shown) {
    const mark = marks[difference.change] ?? "";
    const kind = difference.change === "added" ? (kinds[difference.target] ?? "") : "";
    const row = table.getByRole("row", {
      name: new RegExp(
        `^${mark} ${kind}.*${difference.label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`,
      ),
    });
    await expect(row.getByRole("cell").first()).toHaveAccessibleName(mark);
  }
  // No row beyond the example's (#5766): the table holds its head and one row for each difference
  // — the task kept, which bears no mark, included — and the six marked rows above are among them.
  await expect(table.getByRole("row")).toHaveCount(example.value.differences.length + 1);
  await expect(declare).toContainText("500 000,00 € de provision en moins");
  // Abandoned: the form closes and nothing is declared.
  await declare.getByRole("button", { name: "Annuler" }).click();
  await expect(declare).toBeHidden();
  await expect(detail.getByText(/est confiée/)).toBeHidden();
});
