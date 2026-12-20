// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Page } from "@playwright/test";

import {
  BANNER_TEXT,
  banner,
  chooseStructure,
  expectProject,
  expectRevision,
  filterChips,
  openRevisions,
  revisionButton,
  revisionEntry,
  structureButton,
  structureTab,
  structureTabs,
} from "./banner";
import { WORKING } from "./bounds";
import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { checkOpened, type Opener } from "./opened";
import { createOwnProject, openRevision } from "./own-project";
import { rowAt } from "./scroll";

// The reading context of the screens of a project, against the fake back and, tagged `@shared`,
// against the service. The service plays the banner on the screens it serves: those of a project
// created, its settings, its revisions, its planning (EP-06, US-1470), its estimate (EP-07,
// US-1560), its remaining to commit (EP-09), its indicators (EP-10, US-1730), its risks and its
// differential structures (EP-08, US-2640).

// The fake back serves the first example of each operation: the project in progress, its
// current revision — a draft, without a version name —, its structures — the main one, the
// amendment 2, a differential not merged, and the own estimates of three risks —, and its two
// sub-projects. A marked
// revision is shown by the tests of the banner, from the example the contract names.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;

// The screens of the data of a project, one test for each: the reads of PRJ-001 are heavy, and in
// the queue, under the load of three workers, all the screens in one test overran the thirty
// seconds of a test (#4911). Each screen keeps its assertions and its bound.
test("the remaining to commit of a project names the project by the breadcrumb, the revision shown by the button of the banner, and offers the choice of a base @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  await page.goto(`${IN_REVISION}/remaining`);
  // Le projet est nommé par l'en-tête du menu et par le fil d'Ariane, et non plus par le bandeau ;
  // la révision est nommée par le bouton-sélecteur du bandeau.
  await expectProject(page, "Modernisation du poste de commande");
  await expect(banner(page)).not.toContainText("Modernisation du poste de commande");
  // The label is read in clear on the button; the mention « lecture seule » follows the mode of the
  // reading (the fake back reads it for writing, the service of the path reads it read only), so
  // the whole text of the button is not asserted.
  await expect(revisionButton(page, BANNER_TEXT.underWay)).toContainText(BANNER_TEXT.underWay);
  // The choice of a base, a button alone while the grid compares nothing, named for a screen reader
  // (US-2330).
  await expect(banner(page).getByRole("button", { name: "Comparer à…" })).toBeVisible();
});

test("from one function of the revision to the next, the banner names the same project and revision @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  // The risks, a screen of its own reached by a click, compiled first (`e2e/compile.ts`). The path
  // leaves from the exchanges, a lighter read than the remaining to commit (measure: #4911).
  await compile(page.request, `${IN_REVISION}/risks`);
  await page.goto(`${IN_REVISION}/exchanges`);
  await page
    .getByRole("navigation", { name: "Fonctions" })
    .getByRole("link", { name: "Gestion des risques" })
    .click();
  await expect(page).toHaveURL(`${IN_REVISION}/risks`);
  await expectProject(page, "Modernisation du poste de commande");
  await expectRevision(page, BANNER_TEXT.underWay);
});

test("the page of a project leads to its revision in progress, which names the project @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  // The planning the page of the project leads to, compiled first (`e2e/compile.ts`).
  await compile(page.request, `${IN_REVISION}/planning`);
  // The page of the project itself leads to its revision in progress, which names it too (US-0720).
  await page.goto(`/projects/${PROJECT}`);
  await expect(page).toHaveURL(`${IN_REVISION}/planning`);
  await expectProject(page, "Modernisation du poste de commande");
});

test("an active filter is visible without opening the panel of filters @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  // The indicators read both the sub-project and the date: their banner shows both (#302).
  await page.goto(`${IN_REVISION}/indicators?subproject_id=${SUBPROJECT}&as_of=2026-05-31`);
  const chips = filterChips(page);
  // The sub-project restricts every figure but the tracking of the milestones (WF-IND-0020).
  await expect(chips).toHaveText([
    "Sous-projet : PRJ-001/SP-CMD — Poste de commande, hors suivi des jalons",
    "Date de calcul : 31 mai 2026",
  ]);
  await expect(chips.first()).toBeVisible();
  await expect(chips.last()).toBeVisible();

  // A chip lifts its filter, and the other one stays in the address and in the banner.
  await banner(page)
    .getByRole("link", { name: "Lever le filtre « Date de calcul : 31 mai 2026 »" })
    .click();
  await expect(page).toHaveURL(`${IN_REVISION}/indicators?subproject_id=${SUBPROJECT}`);
  await expect(chips).toHaveText([
    "Sous-projet : PRJ-001/SP-CMD — Poste de commande, hors suivi des jalons",
  ]);
});

test("a grid opened on a differential structure names it, chosen in the banner, and the main structure again @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  // Une grille ouverte sur une structure différentielle nomme cette structure. The fake back serves
  // the nodes of the amendment at its address (`nodes_amendment`, #1219): what the page asks of
  // each structure is proven by `planning/page.test.tsx`.
  const amendment = "01926f3a-7c00-7000-8000-000000000203";
  await openHydrated(page, `${IN_REVISION}/planning`);
  // « Structure » is three tabs, the last two with their counts; the word is no longer on the
  // banner (US-4200). The fake back lists one amendment and three risks; the counts of the witness
  // of the service are its own.
  if (!inService) {
    await expect(structureTabs(page).getByRole("tab")).toHaveText([
      "Projet",
      "Avenants 1",
      "Risques 3",
    ]);
  }
  await expect(structureTab(page, "Projet")).toHaveAttribute("aria-selected", "true");
  await expect(banner(page)).not.toContainText(/structure/i);
  await chooseStructure(page, "Avenants");
  await expect(page).toHaveURL(`${IN_REVISION}/planning?structure=${amendment}`, {
    timeout: WORKING,
  });
  // Sur un avenant, l'onglet actif dit sa nature et le sélecteur voisin nomme le différentiel lu.
  await expect(structureTab(page, "Avenants")).toHaveAttribute("aria-selected", "true");
  await expect(structureButton(page, "Avenants", "Avenant 2 — reprise des essais")).toHaveText(
    "Avenant 2 — reprise des essais",
  );
  // The grid reads the nodes of the amendment, each marked by the difference the server renders
  // (US-0500), a task modified only where a value the planning shows differs (US-4920). The
  // planning asks for tasks alone (`kinds`): the lines of the amendment are not among its rows. The
  // fake back marks its first five tasks, in this order, as
  // `test_the_ranks_among_the_tasks_the_planning_journeys_read` holds (tools/tests/
  // test_mockstructure.py): a task modified, a task modified by its amounts alone, which the
  // planning does not mark, two tasks added, a task modified again. The service marks the tasks the
  // amendment 2 touches among the thousand of the witness: the installation on site modified at
  // the thirteenth row, two tasks added at the fifteenth, the commissioning modified at the
  // seventeenth; the tasks modified by their amounts alone — the control station and its
  // cabling at the seventh and eighth rows, the assembly on site at the fourteenth — bear no mark.
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const mark = (row: number) => rowAt(grid, row).getByRole("gridcell").first();
  await expect(grid.getByRole("columnheader").first()).toHaveAccessibleName("Écart");
  const marks: readonly (readonly [row: number, shown: string])[] = inService
    ? [
        [7, ""],
        [8, ""],
        [13, "MModifié"],
        [14, ""],
        [15, "+Ajouté"],
        [16, "+Ajouté"],
        [17, "MModifié"],
      ]
    : [
        [1, "MModifié"],
        [2, ""],
        [3, "+Ajouté"],
        [4, "+Ajouté"],
        [5, "MModifié"],
      ];
  for (const [row, shown] of marks) {
    await expect(mark(row)).toHaveText(shown, { timeout: WORKING });
  }
  // The head of the grid names it too.
  await expect(page.getByRole("main")).toContainText("Avenant 2 — reprise des essais ·");

  // The main structure is read by default: chosen, the address no longer names one.
  await chooseStructure(page, "Projet");
  await expect(page).toHaveURL(`${IN_REVISION}/planning`, { timeout: WORKING });
  await expect(structureButton(page, "Avenants")).toHaveCount(0);
});

test("the tabs of what the grid reads hold one stop of the tabulation, go by the arrows, open at Enter, and are 24 points high, as the button beside them [US-4200] [WF-IHM-0100-A]", async ({
  page,
}) => {
  // Les onglets suivent le motif des onglets (flèches, un seul arrêt de tabulation), chacun a un
  // nom accessible qui dit ce qu'il lit, et leur cible fait au moins 24 px de haut.
  const risk = "01926f3a-7c00-7000-8000-000000000204";
  await openHydrated(page, `${IN_REVISION}/planning`);
  const project = structureTab(page, "Projet");
  await expect(structureTab(page, "Avenants")).toHaveAccessibleName("Avenants 1, 1 avenant");
  await expect(structureTab(page, "Risques")).toHaveAccessibleName(
    "Risques 3, 3 chiffrages de risques",
  );
  // The tabulation reaches the tab read, and leaves the row at the next press.
  await revisionButton(page).focus();
  await page.keyboard.press("Tab");
  await expect(project).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(structureTabs(page).getByRole("tab").and(page.locator(":focus"))).toHaveCount(0);
  await page.keyboard.press("Shift+Tab");
  await expect(project).toBeFocused();
  // The arrows go from one tab to the next, wrapping around, without leaving the screen.
  await page.keyboard.press("ArrowRight");
  await expect(structureTab(page, "Avenants")).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await expect(project).toBeFocused();
  await page.keyboard.press("ArrowLeft");
  await expect(structureTab(page, "Risques")).toBeFocused();
  await expect(page).toHaveURL(`${IN_REVISION}/planning`);
  // Enter opens the tab focused: the first own estimate of a risk, named beside the tab.
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(`${IN_REVISION}/planning?structure=${risk}`, { timeout: WORKING });
  const button = structureButton(page, "Risques", "Risque de reprise du câblage");
  await expect(button).toBeVisible();
  await structureTab(page, "Risques").focus();
  // The consumed own estimate is said so in the list of the button, which the keyboard opens.
  await page.keyboard.press("Tab");
  await expect(button).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("menu").getByRole("menuitemradio")).toHaveText([
    "Risque de reprise du câblage",
    "Retard de livraison des armoires (consommé)",
    "Indisponibilité de l'automaticien",
  ]);
  await page.keyboard.press("Escape");
  for (const target of [...(await structureTabs(page).getByRole("tab").all()), button]) {
    const box = await target.boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  }
});

test("from the same grid, another revision of the project opens by the button of the revision, whose list gives each its name, its state and the version the one under way is a copy of, without going through the history, the sub-project filtered kept [WF-IHM-0020-A]", async ({
  page,
}) => {
  // Depuis la même grille, il ouvre une autre révision du projet sans passer par l'historique. The
  // fake back lists the revisions of the witness (`revisions`), and answers any of them by its
  // first example: the address says the revision opened, the same screen with the same sub-project.
  const reference = "01926f3a-7c00-7000-8000-000000000101";
  await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
  const menu = await openRevisions(page, BANNER_TEXT.underWay);
  // Par le bouton-sélecteur de la révision, dont la liste donne pour chaque révision son nom, son
  // état et, pour la révision en cours, le nom de version dont elle est issue.
  const entries = menu.getByRole("menuitemradio");
  await expect(entries).toHaveCount(3);
  await expect(entries.nth(0)).toHaveAccessibleName(
    "Révision en cours En cours d’élaboration · issue de Référence",
  );
  await expect(entries.nth(1)).toHaveAccessibleName("Référence Marquée · référence");
  await expect(entries.nth(2)).toHaveAccessibleName("Offre v1.0 Marquée");
  await expect(menu.getByRole("menuitemradio", { checked: true })).toHaveAccessibleName(
    /^Révision en cours /,
  );
  await revisionEntry(menu, "Référence").click();
  await expect(page).toHaveURL(
    `/projects/${PROJECT}/revisions/${reference}/remaining?subproject_id=${SUBPROJECT}`,
    { timeout: WORKING },
  );
  await expect(page.getByRole("treegrid", { name: "Grille de reste à engager" })).toBeVisible({
    timeout: WORKING,
  });
  await expect(filterChips(page)).toContainText(["PRJ-001/SP-CMD — Poste de commande"]);
  // The fake back answers the revision chosen by its first example, under way: the address says
  // the revision opened, and the screen reads it.
  await expectRevision(page, BANNER_TEXT.underWay);
});

test("the screens of a project created name the project, then the revision opened, in the reading context, as the service keeps them @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the project it is asked to create");
  test.slow();
  const own = await createOwnProject(page, "Contexte");
  await openHydrated(page, `${own.path}/settings`);
  await expectProject(page, own.label);

  await openRevision(page, own);
  await expectProject(page, own.label);
  // The first revision of a project copies none: the banner names it as the revision under way.
  await expectRevision(page, BANNER_TEXT.firstUnderWay);
});

test("the planning of a project created names the project and the revision in progress it leads to, as the service keeps them @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the project it is asked to create");
  test.slow();
  const own = await createOwnProject(page, "Contexte du planning");
  await openRevision(page, own);
  // The page of the project leads to the planning of its revision in progress (US-0720).
  await page.goto(own.path);
  await expect(page).toHaveURL(new RegExp(`${own.path}/revisions/[^/]+/planning$`), {
    timeout: WORKING,
  });
  await expectProject(page, own.label);
  await expectRevision(page, BANNER_TEXT.firstUnderWay);
  await expect(page.getByRole("treegrid", { name: "Grille de planning" })).toBeVisible({
    timeout: WORKING,
  });
});

test("the estimate of a project created names the project and the revision in progress, in the reading context, and shows no note of the mock-up, as the service keeps them @shared [WF-IHM-0020-A]", async ({
  page,
}) => {
  test.skip(!inService, "the fake back keeps nothing of the project it is asked to create");
  test.slow();
  const own = await createOwnProject(page, "Contexte du devis");
  await openRevision(page, own);
  const revision = new URL(page.url()).searchParams.get("revision_id");
  expect(revision, "the revision opened").not.toBeNull();
  await openHydrated(page, `${own.path}/revisions/${revision ?? ""}/estimate`);
  await expectProject(page, own.label);
  await expectRevision(page, BANNER_TEXT.firstUnderWay);
  await expect(page.getByRole("treegrid", { name: "Grille de devis" })).toBeVisible({
    timeout: WORKING,
  });
  await expect(page.getByRole("main").getByRole("note")).toHaveCount(0);
});

// The base of a comparison, chosen in the banner of the three grids (US-2330). The fake back lists
// the revisions of the witness (`revisions`) — the current one, a copy of the reference, the
// reference and the offer v1.0 —, and answers any comparison by its first example (`comparison`).
const REFERENCE = "01926f3a-7c00-7000-8000-000000000101";
const COMPARED = `base_revision_id=${REFERENCE}`;
const CHOOSE_BASE = "Comparer à…";
const CHANGE_BASE = "Comparée à «\u00a0Référence\u00a0», changer de base";
const COMPARED_TO = "Comparée à «\u00a0Référence\u00a0»";

test("from the estimate of the revision under way, a marked revision is chosen for base without leaving the screen, which names it, and the comparison is lifted without opening any panel [WF-IHM-0020-A]", async ({
  page,
}) => {
  // Depuis la grille de devis de la révision en cours, l'utilisateur choisit une révision marquée
  // pour base sans quitter l'écran ; l'écran la nomme, et la comparaison se lève sans ouvrir aucun
  // panneau.
  await openHydrated(page, `${IN_REVISION}/estimate`);
  await banner(page).getByRole("button", { name: CHOOSE_BASE }).click();
  const menu = page.getByRole("menu");
  await expect(menu.getByRole("menuitemradio")).toHaveText(["Référence (référence)", "Offre v1.0"]);
  await menu.getByRole("menuitemradio", { name: "Référence (référence)" }).click();
  await expect(page).toHaveURL(`${IN_REVISION}/estimate?${COMPARED}`, { timeout: WORKING });
  const compared = banner(page).getByRole("definition").filter({ hasText: COMPARED_TO });
  await expect(compared).toBeVisible();
  await expect(page.getByRole("treegrid", { name: "Grille de devis" })).toBeVisible({
    timeout: WORKING,
  });

  // A link of the banner lifts the comparison: no menu, no panel.
  await banner(page)
    .getByRole("link", { name: "Lever la comparaison avec «\u00a0Référence\u00a0»" })
    .click();
  await expect(page).toHaveURL(`${IN_REVISION}/estimate`, { timeout: WORKING });
  await expect(compared).toHaveCount(0);
  await expect(banner(page).getByRole("button", { name: CHOOSE_BASE })).toBeVisible();
});

/** The height of the banner in the window. */
async function bannerHeight(page: Page): Promise<number> {
  const box = await banner(page).boundingBox();
  expect(box, "the banner is drawn").not.toBeNull();
  return box?.height ?? 0;
}

/**
 * Every command of the banner — the button of the revision, the choices, the links that lift a
 * filter or the comparison — lies in the window and takes the focus, and is a target of 24 points
 * at least.
 */
async function expectCommandsReached(page: Page, width: string, folding = false): Promise<void> {
  if (folding) {
    // « Écarts seulement » joins the banner as the page hydrates: wait for it, so that the commands
    // are counted whole and none is detached while it takes the focus.
    await expect(
      banner(page).getByRole("button", { name: "Écarts seulement" }),
      `${width}: « Écarts seulement » beside « Comparer à… »`,
    ).toBeVisible({ timeout: WORKING });
  }
  const commands = banner(page).locator("button, a");
  const count = await commands.count();
  expect(count, `${width}: the banner offers commands`).toBeGreaterThan(0);
  for (let at = 0; at < count; at += 1) {
    const command = commands.nth(at);
    const said = `${width}: « ${(await command.getAttribute("aria-label")) ?? ""} »`;
    await expect.soft(command, `${said} in the window`).toBeInViewport();
    // Every command — the choices, the crosses that lift a filter or the comparison — is a target
    // of 24 points at least (#6032).
    const box = await command.boundingBox();
    expect.soft(box?.height ?? 0, `${said} 24 points high at least`).toBeGreaterThanOrEqual(24);
    expect.soft(box?.width ?? 0, `${said} 24 points wide at least`).toBeGreaterThanOrEqual(24);
    await command.focus();
    await expect.soft(command, `${said} takes the focus`).toBeFocused();
  }
}

test("the banner holds in one row of 32 points at 1366 points, without a card, and in two on a narrow window; every command of it stays reached at 150 % [US-4200] [WF-IHM-0100-A]", async ({
  page,
}) => {
  // Le bandeau tient en une ligne de 32 px, sans carte, à 1366 px de large ; il passe à deux
  // lignes sur un écran étroit, et aucune commande n'y devient inatteignable à 150 %
  // d'agrandissement. The planning compared to the reference holds the most of it: the revision,
  // the structure, the base chosen and its choice.
  const address = `${IN_REVISION}/planning?${COMPARED}`;
  await compile(page.request, address);
  await page.setViewportSize({ width: 1366, height: 768 });
  await openHydrated(page, address);
  // One row: 32 points, its bottom border within.
  expect(await bannerHeight(page), "the banner at 1366 points").toBeLessThanOrEqual(32);
  // No card: neither a rounded corner nor a shadow.
  const card = await banner(page).evaluate((element) => {
    const style = getComputedStyle(element);
    return { radius: style.borderTopLeftRadius, shadow: style.boxShadow };
  });
  expect(card).toEqual({ radius: "0px", shadow: "none" });
  await expectCommandsReached(page, "1366 points", true);

  // 150 % of 1366 points: 911. Two rows at most, every command reached.
  await page.setViewportSize({ width: 911, height: 512 });
  await openHydrated(page, address);
  expect(await bannerHeight(page), "the banner at 911 points").toBeLessThanOrEqual(64);
  await expectCommandsReached(page, "911 points", true);

  // A narrow window: two rows, the name of the revision wrapped within its button, never cut.
  await page.setViewportSize({ width: 360, height: 800 });
  await openHydrated(page, `${IN_REVISION}/planning`);
  const height = await bannerHeight(page);
  expect(height, "the banner at 360 points").toBeGreaterThan(32);
  expect(height, "the banner at 360 points").toBeLessThanOrEqual(64);
  await expectCommandsReached(page, "360 points");
  // Below 640 points « Comparer à… » is not shown, the icon and the arrow keeping the row, and the
  // button keeps its name accessible [US-4200] [WF-IHM-0020-A].
  const choose = banner(page).getByRole("button", { name: CHOOSE_BASE });
  await expect(choose).toBeVisible();
  const shown = await choose
    .getByText(CHOOSE_BASE)
    .evaluate((text) => text.getBoundingClientRect().width);
  expect(shown, "« Comparer à… » drawn at 360 points").toBeLessThanOrEqual(1);
  // The mention « En cours · issue de … » is read whole on the button, not cut by an ellipsis.
  const named = revisionButton(page);
  await expect(named).toContainText("En cours · issue de");
  const clipped = await named.evaluate((button) =>
    [...button.querySelectorAll("span")].some((one) => one.scrollWidth > one.clientWidth),
  );
  expect(clipped, "the name of the revision clipped at 360 points").toBe(false);
});

test("a comparison active on the planning is still active on the estimate, then on the remaining to commit, with the same base [WF-IHM-0010-A]", async ({
  page,
}) => {
  // Une comparaison active sur le planning l'est encore sur le devis puis sur le reste à engager,
  // avec la même base.
  await openHydrated(page, `${IN_REVISION}/planning?${COMPARED}`);
  const functions = page.getByRole("navigation", { name: "Fonctions" });
  const compared = banner(page).getByRole("definition").filter({ hasText: COMPARED_TO });
  await expect(compared).toBeVisible();
  await functions.getByRole("link", { name: "Chiffrage et devis", exact: true }).click();
  await expect(page).toHaveURL(`${IN_REVISION}/estimate?${COMPARED}`, { timeout: WORKING });
  await expect(compared).toBeVisible();
  await functions.getByRole("link", { name: "Estimation du reste à engager", exact: true }).click();
  await expect(page).toHaveURL(`${IN_REVISION}/remaining?${COMPARED}`, { timeout: WORKING });
  await expect(compared).toBeVisible();
  await expect(page.getByRole("treegrid", { name: "Grille de reste à engager" })).toBeVisible({
    timeout: WORKING,
  });
});

test("the active filters stand on a second row, each chip with a cross of 24 points that lifts it, its restriction kept in words; no row when there is none [US-4200] [WF-IHM-0020-A]", async ({
  page,
}) => {
  // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres : les filtres actifs
  // restent en pastilles, chacune avec sa croix, sur une ligne à part quand il y en a ; les
  // restrictions d'un filtre à une part de l'écran gardent leur texte (#459).
  await page.setViewportSize({ width: 1366, height: 768 });
  await openHydrated(page, `${IN_REVISION}/remaining`);
  await expect(filterChips(page)).toHaveCount(0);
  expect(await bannerHeight(page), "the banner without a filter").toBeLessThanOrEqual(32);
  await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
  const chips = filterChips(page);
  await expect(chips).toHaveCount(1);
  await expect(chips.first()).toContainText("sur la grille seulement");
  const height = await bannerHeight(page);
  expect(height, "the banner with a filter").toBeGreaterThan(32);
  expect(height, "the banner with a filter").toBeLessThanOrEqual(64);
  const first = (await banner(page).getByRole("button").first().boundingBox())?.y ?? 0;
  const chip = (await chips.first().boundingBox())?.y ?? 0;
  expect(chip, "the chips under the row of the commands").toBeGreaterThan(first + 20);
  const lift = chips.first().getByRole("link", { name: /^Lever le filtre/ });
  const box = await lift.boundingBox();
  expect(box?.width ?? 0).toBeGreaterThanOrEqual(24);
  expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  await lift.click();
  await expect(page).toHaveURL(`${IN_REVISION}/remaining`, { timeout: WORKING });
  await expect(filterChips(page)).toHaveCount(0);
});

// The windows and the modes of the harness of the screens (`accessibility.spec.ts`): 1366 points
// and 911, what a zoom of 150 % leaves of it, in light and in dark mode.
const WINDOWS = [
  { width: 1366, height: 768 },
  { width: 911, height: 512 },
] as const;

for (const mode of ["light", "dark"] as const) {
  test.describe(`in ${mode} mode`, () => {
    test.use({ colorScheme: mode });
    testChoices();
  });
}

function testChoices(): void {
  test(`the two choices of the banner, the revision read and the base, open their menus at the keyboard, the focus in each, and pass axe's rules for WCAG A and AA at 1366 and at 911 points (#3759) [WF-IHM-0020-A]`, async ({
    page,
  }) => {
    // Les deux choix se font au clavier comme au pointeur, et la révision lue comme la base se
    // disent à un lecteur d'écran (US-2330). The banner is outside `main`: the harness of the
    // screens plays its triggers on the screen of reference alone, which names no revision
    // (`opened.ts`).
    const address = `${IN_REVISION}/planning?${COMPARED}`;
    for (const size of WINDOWS) {
      const width = `${String(size.width)} points`;
      const reopen = async (): Promise<void> => {
        await page.setViewportSize(size);
        await openHydrated(page, address);
      };
      await reopen();
      for (const [name, at] of [
        [BANNER_TEXT.underWay, revisionButton(page, BANNER_TEXT.underWay)],
        [CHANGE_BASE, banner(page).getByRole("button", { name: CHANGE_BASE })],
      ] as const) {
        await expect(at).toHaveAttribute("aria-haspopup", "menu");
        const opener: Opener = { opens: "menu", said: `the menu « ${name} »`, at, shell: true };
        await checkOpened(page, opener, width, reopen);
      }
    }
  });
}
