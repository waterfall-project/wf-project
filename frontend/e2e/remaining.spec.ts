// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import {
  type APIRequestContext,
  type Browser,
  expect,
  type Locator,
  type Page,
} from "@playwright/test";

import type { components } from "../src/api/generated/schema";
import { today } from "../src/components/remaining/address";
import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { pickEntry } from "./entry-picker";
import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { bringInProgress } from "./in-progress";
import { createOwnProject, openRevision } from "./own-project";
import { seedPlanning, type Seeded } from "./planning-seed";
import { API, type LocalPerson } from "./service/realm";
import { scrollToPosition, withinBox } from "./scroll";
import { isServerAction } from "./server-action";

// Every path is tagged `@shared` (EP-09, US-1640): it plays against the fake back, and against the
// service when the service serves what it reads. The paths that read the witness play on both: the
// service loads its structure of §4.6.2, its risk coverage and its Kanban (US-4750, surveyed in
// #6368); a short path reads the cards of the indicators and the link to the workload on a project
// the run creates; the paths that write play against the service on a project the run creates
// (`seedPlanning`, `bringInProgress`, #2193), the last of the file. The fake back serves the first
// example of each read, whatever it asks: the structure of the volumes of §4.6.2 for the nodes —
// its lines show here whatever `progress` asks, where the service renders the lines of the tasks
// started alone, completed ones not read (`WITNESS_TOTALS`); the page tests prove what the screen
// asks —, the indicators of the remaining to commit of the witness, and its Kanban on 3 June 2026.
// The journey reads the structure by marks the generator writes
// (`test_the_marks_the_journeys_read`).
// The total of the grid under sub-project 801: the service renders the started tasks alone, and
// answers none of them there, the two lines of task 9 (survey of #6368); the fake back its whole.
const WITNESS_TOTALS = inService
  ? /^Total — aucune tâche, 2 lignes$/
  : /^Total — 1\s000 tâches, 5\s000 lignes$/;
// The first row of the grid in service: row 1 is the total, row 9 the first task started (#6368).
const FIRST_STARTED_ROW = 2;
const FAKE_BACK_KEEPS_NOTHING =
  "the fake back keeps nothing of what a gesture writes; the path of the run below plays it against the service";
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";

/**
 * Drag an element onto another by the mouse, in the steps a browser starts a drag from: a press, a
 * move past its threshold, then the move to the target and the release: `dragTo`, which moves once,
 * started no drag on a card, whose press chooses it and makes its menu appear.
 */
async function dragByMouse(page: Page, source: Locator, target: Locator) {
  await source.scrollIntoViewIfNeeded();
  const from = await source.boundingBox();
  const to = await target.boundingBox();
  if (from === null || to === null) {
    throw new Error("nothing to drag");
  }
  await page.mouse.move(from.x + 20, from.y + 10);
  await page.mouse.down();
  await page.mouse.move(from.x + 30, from.y + 20, { steps: 5 });
  await page.mouse.move(to.x + 40, to.y + 40, { steps: 10 });
  await page.mouse.up();
}

/** Expect a column of the Kanban to hold so many cards, the first of them as given, in order. */
async function expectCards(column: Locator, count: number, first: readonly RegExp[]) {
  const cards = column.getByRole("listitem");
  await expect(cards).toHaveCount(count);
  for (const [index, card] of first.entries()) {
    await expect(cards.nth(index)).toHaveText(card);
  }
}

/**
 * Open the filtered address of the remaining to commit in a window, whose banner is the tallest
 * (the sub-project chip takes a line of its own), and expect the whole grid, its header, its rows
 * and its totals, in the window with the two cards of deviation, none scrolled to.
 */
async function expectWholeGridIn(page: Page, size: { width: number; height: number }) {
  await page.setViewportSize(size);
  await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
  // Both sides give the two deviations (`delta_to_reference`, `delta_to_previous_revision`).
  const indicators = page.getByRole("region", { name: "Indicateurs du reste à engager" });
  await expect(indicators).toContainText(/Marge sur le budget de référence/);
  await expect(indicators).toContainText(/Écart à la revue précédente/);
  const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
  const header = grid.getByRole("columnheader", { name: "Libellé", exact: true });
  const totals = grid.getByRole("gridcell", { name: WITNESS_TOTALS });
  await expect(header).toBeVisible();
  await expect(totals).toBeVisible();
  expect(page.viewportSize()).toEqual(size);
  const [head, foot] = await Promise.all([header.boundingBox(), totals.boundingBox()]);
  if (head === null || foot === null) {
    throw new Error("the grid has no box");
  }
  expect(head.y).toBeGreaterThanOrEqual(0);
  expect(foot.y + foot.height).toBeLessThanOrEqual(size.height);
  expect(await withinBox(grid, totals)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(
    size.height,
  );
}

test("keeps the whole grid of the remaining to commit in a window of 1366 × 768 under the cards of the deviations to the reference and to the previous review @shared [WF-CMP-0010-A]", async ({
  page,
}) => {
  test.slow();
  await expectWholeGridIn(page, { width: 1366, height: 768 });
});

test("keeps the whole grid of the remaining to commit in the window of 1280 × 720 of the browser of the tests under the same cards @shared", async ({
  page,
}) => {
  test.slow();
  await expectWholeGridIn(page, { width: 1280, height: 720 });
});

for (const width of [360, 900, 1000, 1100, 1280]) {
  test(`lays the commands of the remaining to commit out whole, beside the title on one row or under it, in a window of ${String(width)} points @shared`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
    const commands = page.locator('[data-slot="screen-commands"]').first();
    await expect(commands).toBeVisible();
    const title = page.getByRole("heading", { level: 1 }).first();
    const [box, head] = await Promise.all([commands.boundingBox(), title.boundingBox()]);
    if (box === null || head === null) {
      throw new Error("the header has no box");
    }
    expect(box.x + box.width).toBeLessThanOrEqual(width);
    const buttons = commands.locator(":scope > *");
    const count = await buttons.count();
    expect(count).toBeGreaterThanOrEqual(1);
    const rows = new Set<number>();
    for (let index = 0; index < count; index += 1) {
      const button = buttons.nth(index);
      const fits = await button.evaluate((node) => node.scrollWidth <= node.clientWidth);
      expect(fits).toBe(true);
      const at = await button.boundingBox();
      rows.add(Math.round(at?.y ?? 0));
    }
    const under = box.y >= head.y + head.height - 1;
    if (!under) {
      // Beside the title: on one row, not a column of buttons squeezed by it.
      expect(rows.size).toBe(1);
    }
  });
}

test("reads the remaining to commit of a revision: its indicators, its grid, the tasks not started on demand, and the Kanban of the three states without any percentage to enter @shared [WF-RAE-0030-A]", async ({
  page,
}) => {
  // Three bounds of a screen of grid (`WORKING`): more than the thirty seconds of a test.
  test.slow();
  // The Kanban, a screen of its own reached by a click, compiled first (`e2e/compile.ts`).
  await compile(page.request, `${IN_REVISION}/kanban`);
  await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
  await expect(page).toHaveTitle(
    "Estimation du reste à engager · Modernisation du poste de commande — Waterfall",
  );

  // The indicators in cards, dated, each figure as the server gives it, the coverage of the risks
  // in a card of its own. The service answers 200 € under the example of 3 June 2026 (#6645), to
  // return to with #6645. Its amount is computed the day of the run, so that the path asks for a
  // positive one, never its value: it fails on a remaining at 0,00 €.
  const indicators = page.getByRole("region", { name: "Indicateurs du reste à engager" });
  await expect(indicators).toContainText(
    inService
      ? /Reste à engager\s*(?:\d\s?)*[1-9](?:\s?\d)*,\d\d\s€/
      : /Reste à engager\s*69\s226\s836,25\s€/,
  );
  await expect(indicators).toContainText("Calculé le");
  await expect(page.getByRole("region", { name: "Couverture des risques" })).toHaveText(
    /Réserve pour risques\s*850\s060,00\s€\s*Provisions restantes\s*500\s000,00\s€\s*Coût des risques survenus\s*200,00\s€\s*réestimé\s*Réestimé des risques survenus \(information\)\s*200,00\s€\s*Écart de couverture\s*349\s860,00\s€/,
  );
  // Each sub-project in the zone the server classes it in, named, never by its colour alone.
  // The control station and the tests and commissioning within their budget, in nominal; the whole
  // without sub-project in alert: the disbursement of its lines is projected from another year.
  const balances = page.getByRole("region", {
    name: "Reste à engager par sous-projet, et marge sur le budget",
  });
  await expect(balances.getByRole("img", { name: "Alerte" })).toHaveCount(1);
  await expect(balances.getByRole("img", { name: "Nominal" })).toHaveCount(2);

  // The grid, its amounts computed, its totals those of the answer, in the window.
  const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
  for (const name of [
    "Libellé",
    "Avancement",
    "Fin",
    "Calculé Montant budgété",
    "Charge (h) à la revue précédente",
    "Calculé Réestimé à la revue précédente",
    "Charge (h)",
    "Calculé Montant réestimé",
  ]) {
    await expect(grid.getByRole("columnheader", { name, exact: true })).toBeVisible();
  }
  const totals = grid.getByRole("gridcell", { name: WITNESS_TOTALS });
  expect(await withinBox(grid, totals)).toBe(true);
  // The service reads the tasks started alone (`WITNESS_TOTALS`): no completed task, so that row 2
  // is not rendered, and row 9 in view.
  const done = grid.getByRole("row", { name: /^2 .*Études de détail/ });
  await (inService
    ? expect(done).toHaveCount(0)
    : expect(done.getByRole("img", { name: "Terminée" })).toHaveCount(1));
  // Row 9 may be past the rows in view under the indicators: scrolled to, so that it is checked in
  // the window whatever the height of the grid, never in the margin the grid renders around it.
  const review = await scrollToPosition(grid, inService ? FIRST_STARTED_ROW : 9);
  await expect(review).toHaveAccessibleName(/^9 .*Câblage des armoires/);
  await expect(review.getByRole("img", { name: "Démarrée" })).toBeVisible();
  // The revision in progress may be re-estimated: undo and redo are placed, not wired yet. The
  // account of the run reads PRJ-001 alone in the service (#2193): no undo there.
  const undo = page.getByRole("button", { name: "Annuler" });
  await (inService
    ? expect(undo).toHaveCount(0)
    : expect(undo).toHaveAttribute("aria-disabled", "true"));

  // The tasks not started, on demand, a filter of the bar of the grid (US-4320): the address asks
  // the server for them, the context kept, and the filter shows it pressed. The address changes
  // once the screen has read the grid anew, a thousand tasks: the bound of the screens of grids
  // (#315), not the five seconds of an assertion.
  const showNotStarted = page.getByRole("button", { name: "Tâches non démarrées", exact: true });
  await expect(showNotStarted).toHaveAttribute("aria-pressed", "false");
  await showNotStarted.click();
  await expect(page).toHaveURL(
    `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}&progress=not_started%2Cstarted`,
    { timeout: WORKING },
  );
  await expect(showNotStarted).toHaveAttribute("aria-pressed", "true");

  // The Kanban, in the same context: the tasks not started, started and completed, no figure to
  // enter. It reads the thousand tasks of the structure too: the same bound.
  await page.getByRole("main").getByRole("link", { name: "Kanban", exact: true }).click();
  await expect(page).toHaveURL(`${IN_REVISION}/kanban?subproject_id=${SUBPROJECT}`, {
    timeout: WORKING,
  });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Kanban — démarrage des tâches");
  // Every task of the structure that is not a summary, each column in the order of the plan: the
  // tasks of the core first, then those drawn around it (EP-14/L45b), the first of them read, the
  // others counted, as `startable_tasks` gives them. Every task not started (#425), none
  // signalled: the factory acceptance waits for the wiring.
  const notStarted = page.getByRole("region", { name: "Non démarrées" });
  await expectCards(notStarted, 925, [
    /^13\s*Jalon\s*Réception usine\s*Fin le 30\/06\/2026$/,
    /^20\s*Montage des armoires sur site\s*Fin le 18\/12\/2026$/,
    /^23\s*Mise en service\s*Fin le 01\/01\/2027$/,
    /^27\s*Préparation 1\.1\.1\s*Fin le 14\/07\/2026$/,
  ]);
  const started = page.getByRole("region", { name: "Démarrées", exact: true });
  await expectCards(started, 8, [
    /^4\s*Pupitres opérateurs\s*Fin le 24\/04\/2026/,
    /^9\s*Câblage des armoires\s*Fin le 30\/06\/2026$/,
    /^311\s*Revue 1\.2\.11\s*Fin le 10\/06\/2026$/,
  ]);
  // A finish is overdue against the date of the calculation: that of the example, 3 June 2026, for
  // the fake back; that of the schedule of the witness for the service, which flags none (#6645):
  // to return to with #6645.
  await expect(started.getByRole("img", { name: "Fin dépassée" })).toHaveCount(inService ? 0 : 1);
  // The tasks completed, each with the date it was, which the Kanban reopens (#425).
  const completed = page.getByRole("region", { name: "Terminées" });
  await expectCards(completed, 27, [
    /^2\s*Études de détail\s*Terminée le 10\/04\/2026$/,
    /^5\s*Revue de conception\s*Terminée le 24\/04\/2026$/,
    /^6\s*Jalon\s*Réception des études\s*Terminée le 24\/04\/2026$/,
    /^7\s*Dossier de conception\s*Terminée le 15\/04\/2026$/,
    /^15\s*Relance du fournisseur\s*Terminée le 08\/05\/2026$/,
    /^17\s*Transport exceptionnel\s*Terminée le 15\/05\/2026$/,
    /^247\s*Préparation 1\.2\.1\s*Terminée le 01\/05\/2026$/,
  ]);
  const main = page.getByRole("main");
  for (const role of ["textbox", "spinbutton", "slider", "combobox"] as const) {
    await expect(main.getByRole(role)).toHaveCount(0);
  }
  // The only button in main is the help button of the screen header (WF-IHM-0140).
  await expect(main.getByRole("button")).toHaveCount(1);
  await expect(main.getByRole("button", { name: "Aide", exact: true })).toHaveCount(1);

  // The filters live in the address: a label searched narrows the three columns, whatever the
  // accents, and each column that hides cards says how many it shows [WF-RAE-0030-A].
  await main.getByRole("searchbox", { name: "Rechercher une tâche" }).fill("ETUDES");
  await main.getByRole("searchbox", { name: "Rechercher une tâche" }).press("Enter");
  await expect(page).toHaveURL(/[?&]q=ETUDES(&|$)/, { timeout: WORKING });
  await expect(page.getByRole("heading", { name: /^Terminées\s+2 sur 27$/ })).toBeVisible({
    timeout: WORKING,
  });
  await expect(completed.getByRole("listitem")).toHaveCount(2);
  await expect(page.getByRole("heading", { name: /^Non démarrées\s+0 sur 925$/ })).toBeVisible();
  // The tasks ready narrow the tasks not started alone. The label lifted first, so that the count
  // of the column not started holds to the filter of the tasks ready alone: the example has none
  // ready (the factory acceptance waits for the wiring), so the 925 cards all go, and the tasks
  // started and completed, which only the label narrows, are all shown again.
  await main.getByRole("searchbox", { name: "Rechercher une tâche" }).fill("");
  await main.getByRole("searchbox", { name: "Rechercher une tâche" }).press("Enter");
  await expect(page).not.toHaveURL(/[?&]q=/, { timeout: WORKING });
  await main.getByRole("checkbox", { name: "Tâches prêtes" }).check();
  await expect(page).toHaveURL(/[?&]ready=1(&|$)/, { timeout: WORKING });
  await expect(page.getByRole("heading", { name: /^Non démarrées\s+0 sur 925$/ })).toBeVisible({
    timeout: WORKING,
  });
  await expect(page.getByRole("heading", { name: "Démarrées", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Terminées", exact: true })).toBeVisible();
});

test("completes a milestone without a line from the Kanban, from its menu, at a date entered @shared [WF-RAE-0030-A]", async ({
  page,
}) => {
  test.skip(inService, FAKE_BACK_KEEPS_NOTHING);
  // Un jalon sans ligne de devis est terminé depuis le Kanban, à une date saisie. The fake back
  // keeps nothing and answers the example of its first gesture, the start of another task: what the
  // server action carries — the state the card names, the date typed, the version read — is read on
  // the request of the browser, and what the screen does with an answer is proven by
  // `kanban.dom.test.tsx`.
  test.slow();
  await compile(page.request, `${IN_REVISION}/kanban`);
  await openHydrated(page, `${IN_REVISION}/kanban`);
  const notStarted = page.getByRole("region", { name: "Non démarrées" });
  const card = notStarted.getByRole("listitem").filter({ hasText: "Réception usine" });
  await card.click();
  await expect(card).toHaveAttribute("aria-current", "true");
  await card.getByRole("button", { name: "Gestes de la tâche Réception usine" }).click();
  // The gestures the card lists, and no other: a milestone without a line is completed, never
  // started.
  const menu = page.getByRole("menu", { name: "Gestes de la tâche Réception usine" });
  await expect(menu.getByRole("menuitem")).toHaveText(["Terminer"]);
  await menu.getByRole("menuitem", { name: "Terminer" }).click();

  // The date of the event is asked, the day's proposed, and typed over.
  const date = card.getByLabel("Date de l’événement");
  await expect(date).toBeFocused();
  await expect(date).toHaveValue(/^\d{4}-\d{2}-\d{2}$/);
  await date.fill("2026-06-02");
  const sent = page.waitForRequest(
    (request) => request.method() === "POST" && (request.postData() ?? "").includes("occurred_on"),
  );
  await card.getByRole("button", { name: "Terminer" }).click();
  const body = (await sent).postData() ?? "";
  expect(body).toContain('"progress":"completed"');
  expect(body).toContain('"occurred_on":"2026-06-02"');
  expect(body).toContain('"lock_version":1');
  // The date is no longer asked, and the card, whose gesture is over, has the focus.
  await expect(card.getByLabel("Date de l’événement")).toHaveCount(0, { timeout: WORKING });
  await expect(card).toBeFocused();
});

test("carries a card by a drag and by the keys, the arrows choosing the cards from column to column, and says on the card a gesture it does not list @shared [WF-RAE-0030-A] [WF-IHM-0100-A]", async ({
  page,
}) => {
  test.skip(inService, FAKE_BACK_KEEPS_NOTHING);
  // Aucune commande ne fait passer une tâche démarrée à l'état non démarré: the cards of the
  // tasks started list no gesture to that state, and say so when one is asked. The fake back
  // answers the start of « Montage des armoires sur site », which the drag carries to the tasks
  // started, the answer replacing the card there.
  test.slow();
  await compile(page.request, `${IN_REVISION}/kanban`);
  await openHydrated(page, `${IN_REVISION}/kanban`);
  const notStarted = page.getByRole("region", { name: "Non démarrées" });
  const started = page.getByRole("region", { name: "Démarrées", exact: true });

  // The arrows choose the cards: down in a column, sideways to the card in the same place.
  await notStarted.getByRole("listitem").filter({ hasText: "Réception usine" }).click();
  await page.keyboard.press("ArrowDown");
  const mounting = notStarted.getByRole("listitem").filter({ hasText: "Montage des armoires" });
  await expect(mounting).toBeFocused();
  await page.keyboard.press("ArrowRight");
  const wiring = started.getByRole("listitem").filter({ hasText: "Câblage des armoires" });
  await expect(wiring).toBeFocused();

  // Carried to the column of the tasks not started by the keys — Shift and the left arrow — it
  // says no gesture leads there, and stays where it is.
  await page.keyboard.press("Shift+ArrowLeft");
  await expect(wiring.getByRole("alert")).toHaveText(
    "Aucun geste ne mène cette tâche vers la colonne « Non démarrées ».",
  );
  await expect(wiring).toBeFocused();

  // Dragged to the column of the tasks started, the task not started asks its date, and the answer
  // replaces the card there, the focus following it.
  await dragByMouse(page, mounting, started);
  const date = mounting.getByLabel("Date de l’événement");
  await expect(date).toBeFocused();
  await date.press("Enter");
  const moved = started.getByRole("listitem").filter({ hasText: "Montage des armoires" });
  await expect(moved).toBeVisible({ timeout: WORKING });
  await expect(moved).toBeFocused();
  await expect(
    notStarted.getByRole("listitem").filter({ hasText: "Montage des armoires" }),
  ).toHaveCount(0);
});

test("reads the cards of the remaining to commit as the service answers, the remaining by sub-project and its margin, and leads to the workload on the remaining under way @shared [WF-RAE-0020-A] [WF-DEV-0070-A]", async ({
  page,
}) => {
  // Not guarded: the cards play against the service on a project the run creates, which holds
  // nothing yet, and against the fake back on the witness; the front computes none of the figures.
  test.slow();
  let revision = IN_REVISION;
  let query = `?subproject_id=${SUBPROJECT}`;
  if (inService) {
    const own = await createOwnProject(page, "Reste lu");
    await openRevision(page, own);
    revision = `${own.path}/revisions/${new URL(page.url()).searchParams.get("revision_id") ?? ""}`;
    query = "";
  }
  await compile(page.request, `${revision}/workload`);
  await page.setViewportSize({ width: 1280, height: 800 });
  await openHydrated(page, `${revision}/remaining${query}`);
  const indicators = page.getByRole("region", { name: "Indicateurs du reste à engager" });
  await expect(indicators).toContainText(
    inService ? /Reste à engager\s*0,00\s€/ : /Reste à engager\s*69\s226\s836,25\s€/,
    { timeout: WORKING },
  );
  await expect(indicators).toContainText("Calculé le");
  const balances = page.getByRole("region", {
    name: "Reste à engager par sous-projet, et marge sur le budget",
  });
  await expect(balances).toBeVisible();
  // In service, nothing to commit: no alert; off service, the example's whole without sub-project.
  await expect(balances.getByRole("img", { name: "Alerte" })).toHaveCount(inService ? 0 : 1);
  await page.getByRole("main").getByRole("link", { name: "Charge", exact: true }).click();
  await expect(page.getByLabel("Base", { exact: true })).toHaveValue("", {
    timeout: WORKING,
  });
  // The revision under way is the entry of the list that lifts the filter (value ""), US-3820.
  expect(new URL(page.url()).searchParams.get("basis")).toBe("current_remaining");
});

test("leads from the remaining to commit to the workload of the project, on the remaining of the revision under way, in the same context @shared [WF-DEV-0070-A]", async ({
  page,
}) => {
  test.slow();
  await compile(page.request, `${IN_REVISION}/workload`);
  // The cards, with the currency closing each amount, wrap a line more (see the first test): the
  // window is 800 points high so that the title of the screen and the totals of the grid are in
  // view.
  await page.setViewportSize({ width: 1280, height: 800 });
  await openHydrated(page, `${IN_REVISION}/remaining?subproject_id=${SUBPROJECT}`);
  await expect(page.getByRole("heading", { level: 1 })).toBeInViewport({ ratio: 1 });
  await expect(
    page
      .getByRole("treegrid", { name: "Grille de reste à engager" })
      .getByRole("gridcell", { name: /^Total — / }),
  ).toBeInViewport({ ratio: 1 });
  await page.getByRole("main").getByRole("link", { name: "Charge", exact: true }).click();
  await expect(page).toHaveURL(
    `${IN_REVISION}/workload?subproject_id=${SUBPROJECT}&basis=current_remaining`,
    { timeout: WORKING },
  );
  await expect(page.getByLabel("Base", { exact: true })).toHaveValue("", {
    timeout: WORKING,
  });
});

test("carries a line to a sub-project from the menu of its cell, and takes it out of any, the column being shown @shared [WF-PRJ-0050-A] [WF-RAE-0040-A]", async ({
  page,
}) => {
  test.skip(inService, FAKE_BACK_KEEPS_NOTHING);
  // Le passage à un autre sous-projet d'une ligne d'une tâche non démarrée aboutit. The fake back
  // keeps nothing, and serves the first example of `updateEstimateLine` whatever was sent, the
  // entry of a figure of another line: what the grid sends, and the line answered shown in the
  // column, are proven by `choice-menu.dom.test.tsx`; the journey proves the column, the menu and
  // the sentence the screen says, in a browser. Row 24 of the example is a line of a task not
  // started, « Mise en service sur site », which names its sub-project among the fields it accepts.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/remaining`);
  const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
  // The column of the sub-project starts hidden, and is shown from the menu of the columns.
  await expect(grid.getByRole("columnheader", { name: "Sous-projet" })).toHaveCount(0);
  await page.getByRole("button", { name: "Colonnes" }).click();
  await page.getByRole("menuitemcheckbox", { name: "Sous-projet" }).click();
  await page.keyboard.press("Escape");
  const at = await columnsOf(grid, { label: "Libellé", subproject: "Sous-projet" });

  const line = await scrollToPosition(grid, 24);
  await expect(line).toHaveAccessibleName(/^24 .*Mise en service sur site/);
  const cell = line.getByRole("gridcell").nth(at.subproject);
  await expect(cell).toHaveText("Poste de commande");
  await expect(cell).toHaveAttribute("aria-readonly", "true");

  // The radio buttons: none for the sub-project, and every sub-project of the project, the line's
  // checked.
  await line.getByRole("gridcell").nth(at.label).click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Sous-projet" })
    .click();
  const radios = page.getByRole("menu", { name: "Sous-projet" });
  await expect(radios.getByRole("menuitemradio")).toHaveText([
    "Aucun sous-projet",
    "PRJ-001/SP-CMD — Poste de commande",
    "PRJ-001/SP-ESS — Essais et mise en service",
  ]);
  await expect(
    radios.getByRole("menuitemradio", { name: "PRJ-001/SP-CMD — Poste de commande" }),
  ).toHaveAttribute("aria-checked", "true");
  await radios
    .getByRole("menuitemradio", { name: "PRJ-001/SP-ESS — Essais et mise en service" })
    .click();
  const said = page.getByText("Sous-projet de « Mise en service sur site » mis à jour.");
  await expect(said).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  // Taken out of any: the menu offers it, the second write is the server action that carries a null
  // sub-project, and the screen says the sub-project was updated. The line of the example bears a
  // budget; the figures of the line do not take part in the write, which a line added after the
  // reference (a nil budget, WF-RAE-0040-A) would send the same, proven by the DOM tests.
  await line.getByRole("gridcell").nth(at.label).click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Sous-projet" })
    .click();
  const removal = page.waitForRequest(
    (request) =>
      isServerAction(request) && (request.postData() ?? "").includes('"subproject_id":null'),
    { timeout: WORKING },
  );
  await page
    .getByRole("menu", { name: "Sous-projet" })
    .getByRole("menuitemradio", { name: "Aucun sous-projet" })
    .click();
  expect((await removal).postData()).toContain('"lock_version"');
  await expect(said).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
  await expect(page.getByRole("alert")).toBeEmpty();
});

test("starts a task from the Kanban and completes a milestone, on a project the run creates: the lines of the task started appear in the grid, the tasks not started on demand, each as the service answers @shared [WF-RAE-0030-A] [WF-RAE-0040-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  // Une tâche passée à l'état démarré voit ses lignes apparaître dans la grille de reste à
  // engager ; une tâche non démarrée n'y apparaît qu'à la demande ; un jalon sans ligne de devis
  // est terminé depuis le Kanban, à une date saisie. The project is the run's own, taken In
  // progress (`bringInProgress`): the witness is never written by a path (#2193).
  test.skip(!inService, "the fake back keeps nothing: the paths above play the gestures on it");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const seeded = await seedPlanning(page, browser, calls, manager, "Reste lancé");
    await bringInProgress(page, calls, seeded);
    await openRevision(page, seeded.own);
    const open = new URL(page.url()).searchParams.get("revision_id") ?? "";
    const revision = `${seeded.own.path}/revisions/${open}`;
    await openHydrated(page, `${revision}/kanban`);
    await expect(page.getByRole("note")).toHaveCount(0);
    const notStarted = page.getByRole("region", { name: "Non démarrées" });
    const started = page.getByRole("region", { name: "Démarrées", exact: true });
    const completed = page.getByRole("region", { name: "Terminées" });
    const card = (name: string) => notStarted.getByRole("listitem").filter({ hasText: name });
    // The gestures a card lists, and no other: a milestone is never started; a task with a line
    // in the plan is started.
    const gestures = async (name: string) => {
      await card(name).click();
      await card(name)
        .getByRole("button", { name: `Gestes de la tâche ${name}` })
        .click();
      return page.getByRole("menu", { name: `Gestes de la tâche ${name}` });
    };
    const menu = await gestures("Réception des études");
    await expect(menu.getByRole("menuitem", { name: "Terminer" })).toBeVisible();
    await expect(menu.getByRole("menuitem", { name: "Démarrer" })).toHaveCount(0);
    await menu.getByRole("menuitem", { name: "Terminer" }).click();
    const done = card("Réception des études");
    await done.getByLabel("Date de l’événement").fill("2026-06-02");
    await done.getByRole("button", { name: "Terminer" }).click();
    await expect(
      completed.getByRole("listitem").filter({ hasText: "Réception des études" }),
    ).toContainText("Terminée le 02/06/2026", { timeout: WORKING });
    expect(await notStarted.getByText("Réception des études").count()).toBe(0);
    await expect(page.getByRole("note")).toHaveCount(0);

    // Started, the task with a line is in the column of the tasks started, and its line is in the
    // grid; the tasks not started are there on demand alone.
    const starting = await gestures("Mise en service");
    await starting.getByRole("menuitem", { name: "Démarrer" }).click();
    await card("Mise en service").getByLabel("Date de l’événement").press("Enter");
    await expect(started.getByRole("listitem").filter({ hasText: "Mise en service" })).toBeVisible({
      timeout: WORKING,
    });
    await openHydrated(page, `${revision}/remaining`);
    const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
    // The task and its line.
    await expect(grid.getByRole("row", { name: /Mise en service/ })).toHaveCount(2, {
      timeout: WORKING,
    });
    await expect(grid.getByRole("row", { name: /Études de détail/ })).toHaveCount(0);
    await page.getByRole("button", { name: "Tâches non démarrées", exact: true }).click();
    await expect(page).toHaveURL(/progress=not_started%2Cstarted$/, { timeout: WORKING });
    await expect(grid.getByRole("row", { name: /Études de détail/ })).toBeVisible({
      timeout: WORKING,
    });
    await expect(page.getByRole("note")).toHaveCount(0);

    // The remaining of its only line set to nought completes the task started, at the day proposed
    // (WF-RAE-0040-A): the dialog of the date, then the task in the column of the tasks completed.
    const at = await columnsOf(grid, { hours: /^Charge \(h\)$/ });
    await grid
      .getByRole("row", { name: /Mise en service/ })
      .nth(1)
      .getByRole("gridcell")
      .nth(at.hours)
      .click();
    await page.keyboard.press("F2");
    await page.getByRole("textbox", { name: "Charge (h)" }).fill("0");
    await page.keyboard.press("Enter");
    const asking = page.getByRole("dialog", { name: "Terminer la tâche" });
    // The server action leaves before the click returns: the screen is left once it has answered.
    const written = page.waitForResponse(
      (response) => response.request().method() === "POST" && response.url().includes(revision),
      { timeout: WORKING },
    );
    await asking.getByRole("button", { name: "Terminer la tâche" }).click();
    expect((await written).ok()).toBe(true);
    await expect(asking).toBeHidden({ timeout: WORKING });
    // The entry replayed with the day is written once the service has answered: the screen is read
    // anew until the task is in the column of the tasks completed, whatever the load.
    await expect(async () => {
      await openHydrated(page, `${revision}/kanban`);
      await expect(
        completed.getByRole("listitem").filter({ hasText: "Mise en service" }),
      ).toContainText(/Terminée le \d{2}\/\d{2}\/\d{4}/, { timeout: 5_000 });
    }).toPass({ timeout: 2 * WORKING });
    await expect(started.getByRole("listitem").filter({ hasText: "Mise en service" })).toHaveCount(
      0,
    );
  } finally {
    await calls.dispose();
  }
});

/** The category of expense the insertion chooses: active and `non_labor` in the reference. */
const EXPENSE = "Sous-traitance";

/**
 * What the screens say of the reference of a project in progress: its row of the history of the
 * revisions, and the revision it designates.
 */
async function referenceOf(page: Page, seeded: Seeded) {
  await openHydrated(page, `${seeded.own.path}/revisions`);
  const history = page.getByRole("table", { name: "Historique des révisions" });
  // Case-sensitive: the header « Année de référence » is not the row of the reference.
  const row = history.getByRole("row").filter({ hasText: /Référence/ });
  await expect(row).toHaveCount(1, { timeout: WORKING });
  const href = (await row.getByRole("link").first().getAttribute("href")) ?? "";
  const reference = new URL(href, "http://localhost").searchParams.get("revision_id") ?? "";
  return { reference };
}

/**
 * The figures the service serves for the project in progress (`getProjectIndicators`, WF-IND-0010),
 * read by the API under the token of its creator: the reference budget, and the planned value of
 * the current day, with the day the service computed it (`context.computed_at`, taken in the time
 * zone of the installation, the one the service counts its calendar days in: US-2200). `as_of` pins
 * neither: the project has no revision marked In progress (the one it has was marked before the
 * passage, and kept no indicator: 409), and a reading kept at the marking would be immune to the
 * gesture, so it could not see a drift the gesture caused.
 */
async function figuresOf(calls: APIRequestContext, seeded: Seeded) {
  const read = await calls.get(`${API}/projects/${seeded.ids.project}/indicators`, {
    headers: seeded.headers,
  });
  expect(read.status()).toBe(200);
  const body = (await read.json()) as components["schemas"]["ProjectIndicators"];
  const installation = await calls.get(`${API}/installation`);
  expect(installation.status()).toBe(200);
  const { time_zone: timeZone } =
    (await installation.json()) as components["schemas"]["Installation"];
  return {
    budget: body.reference_budget,
    planned: body.planned_value,
    day: today(timeZone, new Date(body.context.computed_at)),
  };
}

/**
 * The figures before the gesture: both asserted non-zero, since a service that answered « 0.00 »
 * everywhere would leave every comparison between two readings true. The planned value is positive
 * because the planning starts on a fixed day of the past (`Extras.pastStart`).
 */
async function figuresBefore(calls: APIRequestContext, seeded: Seeded) {
  const before = await figuresOf(calls, seeded);
  expect(Number(before.budget)).toBeGreaterThan(0);
  expect(Number(before.planned)).toBeGreaterThan(0);
  return before;
}

/**
 * The figures read again after the gesture are those of before (WF-RAE-0040-A): the reference
 * budget always, the planned value when the two readings were computed the same day (a run over
 * midnight moves it, and says nothing of the gesture).
 */
async function expectFiguresKept(
  calls: APIRequestContext,
  seeded: Seeded,
  before: Awaited<ReturnType<typeof figuresOf>>,
) {
  const after = await figuresOf(calls, seeded);
  expect(after.budget).toBe(before.budget);
  if (after.day === before.day) {
    expect(after.planned).toBe(before.planned);
  }
}

/**
 * Take a project the run creates, seeded with a planning, to In progress, and open the grid of its
 * remaining to commit with the tasks not started shown (none is started: the grid is empty
 * without them). Returns the address of the revision in progress, the grid, and the cell of the
 * label of the task « Mise en service », focused, with what the planning was seeded as.
 */
async function openOwnRemaining(
  page: Page,
  browser: Browser,
  calls: APIRequestContext,
  manager: LocalPerson | undefined,
  name: string,
) {
  const seeded = await seedPlanning(page, browser, calls, manager, name, { pastStart: true });
  await bringInProgress(page, calls, seeded);
  // The reference as the project in progress has it, read before the grid is opened (the read
  // leaves the page).
  const reference = await referenceOf(page, seeded);
  await openRevision(page, seeded.own);
  const open = new URL(page.url()).searchParams.get("revision_id") ?? "";
  const revision = `${seeded.own.path}/revisions/${open}`;
  await openHydrated(page, `${revision}/remaining?progress=not_started%2Cstarted`);
  const grid = page.getByRole("treegrid", { name: "Grille de reste à engager" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const cell = grid
    .getByRole("row", { name: /Mise en service/ })
    .first()
    .getByRole("gridcell")
    .nth(at.label);
  await expect(cell).toBeVisible({ timeout: WORKING });
  await cell.click();
  await expect(cell).toBeFocused();
  return { seeded, reference, revision, grid, cell };
}

test("adds a task from the remaining to commit of a project in progress the run creates: it appears in the planning of the revision in progress @shared [WF-RAE-0040-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  // The twin against the service of the path of `structure.spec.ts` (#2909): the witness is never
  // written by a path (#2193), the project is the run's own, taken In progress (`bringInProgress`).
  test.skip(!inService, "the fake back keeps nothing: `structure.spec.ts` plays the gesture on it");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { seeded, reference, revision, grid, cell } = await openOwnRemaining(
      page,
      browser,
      calls,
      manager,
      "Reste ajouté",
    );
    const before = await figuresBefore(calls, seeded);
    await page.keyboard.press("Control+Insert");
    const dialog = page.getByRole("dialog", { name: "Insérer au-dessous" });
    await dialog.getByRole("textbox", { name: "Libellé" }).fill("Reprise des borniers");
    await dialog.getByRole("button", { name: "Créer" }).click();
    await expect(page.getByText("« Reprise des borniers » créée.")).toBeVisible({
      timeout: WORKING,
    });
    await expect(dialog).toHaveCount(0);
    await expect(cell).toBeFocused();
    // The task is among the tasks of the grid read anew...
    await expect(grid.getByRole("row", { name: /Reprise des borniers/ })).toBeVisible({
      timeout: WORKING,
    });
    // ... among the tasks not started alone (WF-RAE-0040-A): a task created is not started.
    await openHydrated(page, `${revision}/remaining?progress=not_started`);
    await expect(grid.getByRole("row", { name: /Reprise des borniers/ })).toBeVisible({
      timeout: WORKING,
    });
    // ... and in the planning of the revision in progress.
    await openHydrated(page, `${revision}/planning`);
    await expect(
      page
        .getByRole("treegrid", { name: "Grille de planning" })
        .getByRole("row", { name: /Reprise des borniers/ }),
    ).toBeVisible({ timeout: WORKING });
    // ... while the reference is the same revision, without the task.
    const kept = await referenceOf(page, seeded);
    expect(kept.reference).toBe(reference.reference);
    // ... and the reference budget does not move (WF-RAE-0040-A).
    await expectFiguresKept(calls, seeded, before);
    await openHydrated(page, `${seeded.own.path}/revisions/${reference.reference}/planning`);
    const referenced = page.getByRole("treegrid", { name: "Grille de planning" });
    await expect(referenced.getByRole("row", { name: /Mise en service/ })).toBeVisible({
      timeout: WORKING,
    });
    await expect(referenced.getByRole("row", { name: /Reprise des borniers/ })).toHaveCount(0);
  } finally {
    await calls.dispose();
  }
});

test("inserts a line in the remaining to commit of a project in progress the run creates, named, of a category and of a quantity @shared [WF-RAE-0040-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  // The twin against the service of the path of `structure.spec.ts` (#2909), on the run's own
  // project, as above.
  test.skip(!inService, "the fake back keeps nothing: `structure.spec.ts` plays the gesture on it");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { seeded, grid, cell } = await openOwnRemaining(
      page,
      browser,
      calls,
      manager,
      "Reste inséré",
    );
    const before = await figuresBefore(calls, seeded);
    await cell.click({ button: "right" });
    await page
      .getByRole("menu", { name: "Menu de la cellule" })
      .getByRole("menuitem", { name: "Insérer une ligne" })
      .click();
    const dialog = page.getByRole("dialog", { name: "Insérer une ligne" });
    // A category of expense of the reference (`non_labor`), by its label, found by typing it.
    await pickEntry(page, dialog, "category", EXPENSE);
    await dialog.getByRole("textbox", { name: "Libellé" }).fill("Consommables d’essais");
    await dialog.getByRole("textbox", { name: "Quantité" }).fill("2,5");
    await dialog.getByRole("button", { name: "Insérer", exact: true }).click();
    await expect(page.getByText("« Consommables d’essais » créée.")).toBeVisible({
      timeout: WORKING,
    });
    await expect(dialog).toHaveCount(0);
    await expect(cell).toBeFocused();
    const created = grid.getByRole("row", { name: /Consommables d’essais/ });
    await expect(created).toBeVisible({ timeout: WORKING });
    const at = await columnsOf(grid, { quantity: /^Qté$/ });
    await expect(created.getByRole("gridcell").nth(at.quantity)).toHaveText("2,5");
    // The grid does not name the category: it marks the line as a line of expense (a role would
    // make a line of labour), and the quantity is the one entered.
    await expect(created.getByRole("img", { name: "Ligne de débours" })).toBeVisible();
    // The line is added to the revision in progress, which the reference ignores: the reference
    // budget does not move (WF-RAE-0040-A).
    await expectFiguresKept(calls, seeded, before);
  } finally {
    await calls.dispose();
  }
});

test("inserts three lines in a row by « Insérer, puis une autre » in the remaining to commit of a project in progress the run creates: the grid reads them in the order entered under their task, the focus on the last @shared [US-3650]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  // The twin against the service of `insert-line.spec.ts`, which reads only the bodies the dialog
  // sends: here the service keeps the lines, and the order the grid reads them in is the order the
  // chain placed them in, each after the one just created.
  test.skip(!inService, "the fake back keeps nothing: `insert-line.spec.ts` reads the bodies sent");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { grid, cell } = await openOwnRemaining(page, browser, calls, manager, "Reste chaîné");
    await cell.click({ button: "right" });
    await page
      .getByRole("menu", { name: "Menu de la cellule" })
      .getByRole("menuitem", { name: "Insérer une ligne" })
      .click();
    const dialog = page.getByRole("dialog", { name: "Insérer une ligne" });
    const labels = ["Chaîne un", "Chaîne deux", "Chaîne trois"] as const;
    for (const [at, label] of labels.entries()) {
      await pickEntry(page, dialog, "category", EXPENSE);
      await dialog.getByRole("textbox", { name: "Libellé" }).fill(label);
      const last = at === labels.length - 1;
      await dialog
        .getByRole("button", { name: last ? "Insérer" : "Insérer, puis une autre", exact: true })
        .click();
      await expect(page.getByText(`« ${label} » créée.`)).toBeVisible({ timeout: WORKING });
    }
    await expect(dialog).toHaveCount(0);
    // The grid read anew shows the three lines side by side, in the order they were entered.
    const rows = grid.getByRole("row", { name: /Chaîne (un|deux|trois)/ });
    await expect(rows).toHaveCount(3, { timeout: WORKING });
    const at = await columnsOf(grid, { label: "Libellé" });
    for (const [index, label] of labels.entries()) {
      await expect(rows.nth(index).getByRole("gridcell").nth(at.label)).toContainText(label);
    }
    // The focus is on the last line created, which the reading anew brings.
    await expect(rows.last().getByRole("gridcell").nth(at.label)).toBeFocused({
      timeout: WORKING,
    });
  } finally {
    await calls.dispose();
  }
});

/**
 * The figures a card says, the date they were computed at left out: each reading of the service
 * dates them anew, whatever they are.
 */
async function figures(card: Locator): Promise<string> {
  const said = await card.innerText();
  return said
    .split("\n")
    .filter((line) => !line.startsWith("Calculé le"))
    .join("\n");
}

test("follows a line re-estimated in the cards of the remaining to commit, its total, its margin and the margin of its sub-project, once the write answered, without the page read anew nor the cursor moved, on a project the run creates @shared [US-3920]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  // FCO-01 (#4437): the cards are rendered anew by a server action once the writes of the grid
  // answered (decision 7 of EP-34), never by the page read anew. The fake back keeps nothing.
  test.skip(!inService, "the fake back keeps nothing: `cards-reading.dom.test.tsx` proves it");
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { revision, grid } = await openOwnRemaining(page, browser, calls, manager, "Reste suivi");
    const indicators = page.getByRole("region", { name: "Indicateurs du reste à engager" });
    const balances = page.getByRole("region", {
      name: "Reste à engager par sous-projet, et marge sur le budget",
    });
    await expect(indicators).toContainText("Marge sur le budget de référence", {
      timeout: WORKING,
    });
    const before = { total: await figures(indicators), balances: await figures(balances) };
    // The page read anew asks its address of the server of Next by a GET flagged `rsc`; the server
    // action that renders the cards is a POST. A document loaded again loses the mark it was given.
    const readAnew: string[] = [];
    page.on("request", (request) => {
      if (request.method() === "GET" && request.headers().rsc !== undefined) {
        readAnew.push(request.url());
      }
    });
    await page.evaluate(() => {
      document.documentElement.dataset.kept = "yes";
    });
    // The only line of « Mise en service », 10 hours, re-estimated to 20: twice its remaining.
    const at = await columnsOf(grid, { hours: /^Charge \(h\)$/ });
    await grid
      .getByRole("row", { name: /Mise en service/ })
      .nth(1)
      .getByRole("gridcell")
      .nth(at.hours)
      .click();
    await page.keyboard.press("F2");
    await page.getByRole("textbox", { name: "Charge (h)" }).fill("20");
    await page.keyboard.press("Enter");
    // Where the cursor went as the entry was validated: it stays there.
    await page.evaluate(() => {
      document.activeElement?.setAttribute("data-cursor", "");
    });
    await expect.poll(() => figures(indicators), { timeout: WORKING }).not.toBe(before.total);
    await expect(indicators).toContainText(/Marge sur le budget de référence\s*-/);
    await expect.poll(() => figures(balances)).not.toBe(before.balances);
    await expect(balances).toContainText(/marge -/);
    await expect(page.locator("[data-cursor]")).toBeFocused();
    expect(await page.evaluate(() => document.documentElement.dataset.kept)).toBe("yes");
    expect(readAnew.filter((url) => url.includes(`${revision}/remaining`))).toEqual([]);
    // The cards are those the service gives now: the screen opened anew shows the same figures,
    // the signal of the sub-project included.
    const after = {
      total: await figures(indicators),
      balances: await figures(balances),
      signals: await balances.getByRole("img").count(),
    };
    await openHydrated(page, `${revision}/remaining?progress=not_started%2Cstarted`);
    await expect.poll(() => figures(indicators), { timeout: WORKING }).toBe(after.total);
    expect(await figures(balances)).toBe(after.balances);
    await expect(balances.getByRole("img")).toHaveCount(after.signals);
  } finally {
    await calls.dispose();
  }
});
