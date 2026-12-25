// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { chooseStructure } from "./banner";
import { MARKING, WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { PANEL, TRACKER } from "./names";
import { SEEDED } from "./planning-seed";
import { addOwnTask, identifyRisk } from "./risk-seed";

// What the fake back cannot replay: the success of a task of occurrence (#1830) — its exemples hold
// the queued task alone, and the contract is not given another — and the risk it then reads
// occurred. The path plays against the service, on a project the run creates and takes In progress.
const SERVICE_ONLY =
  "the service keeps what is written and runs the task, which the fake back does not";

test("writes the risk after a cell of its own estimate was entered and the detail found again in the same tab, with no stale version @shared [US-2640] [WF-RIS-0010-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { risks, own } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Risque devis propre",
      "Fuite du toit",
    );
    // The detail of the risk, mounted from the register: the counter of the risk it reads is the
    // one the entry below will advance.
    await openHydrated(page, risks);
    await page.getByRole("link", { name: "Fuite du toit" }).click();
    const detail = page.getByRole("dialog", { name: "Fuite du toit", exact: true });
    await expect(detail.getByRole("button", { name: "Réexaminer" })).toBeVisible();
    // A first review, which advances the counter of the risk the detail holds.
    await detail.getByRole("button", { name: "Réexaminer" }).click();
    await page
      .getByRole("dialog", { name: /Réexaminer/ })
      .getByRole("button", { name: "Réexaminer" })
      .click();
    await expect(detail.getByRole("status").filter({ hasText: "réexaminé" })).toBeVisible({
      timeout: WORKING,
    });
    // The sheet is modal: closed, to leave for the own estimate in the same tab, by the links of
    // the shell; a cell is entered.
    await detail.getByRole("button", { name: "Fermer le détail du risque" }).click();
    await expect(detail).toBeHidden({ timeout: WORKING });
    await page.getByRole("link", { name: "Chiffrage et devis", exact: true }).click();
    await expect(page).toHaveURL(/\/estimate/, { timeout: WORKING });
    // #1369: the structure of the own estimate of the risk created is listed, and opens (against
    // the service).
    await chooseStructure(page, "Risques", /Fuite du toit/);
    await expect(page).toHaveURL(/structure=/, { timeout: WORKING });
    expect(page.url()).toBe(own);
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    await expect(grid).toBeVisible({ timeout: WORKING });
    // A task entered in its own estimate, born whole (US-3070), is a write of the structure of the
    // risk, which advances the counter of the risk (#1626).
    await addOwnTask(page, grid, "Bâche");
    // Back to the detail in the same tab by the history, without reloading the document: the
    // commands read the risk anew on the way back (#6756), and the second review is written from
    // the counter the entry advanced (#1626). The browser of this run reads the page anew on the
    // way back by itself: the case proves the journey holds, the unit tests
    // (`risk-lifecycle.dom.test.tsx`) prove the reading.
    // Closing the sheet wrote the address: the way back goes to the one that names the risk, three
    // entries back from the structure (`structure=`): the estimate, the register bare, the
    // register on the risk (`?risk=`). The address is awaited, so that a closing of the sheet which
    // replaced an entry instead of adding one would be seen.
    await page.goBack();
    await page.goBack();
    await page.goBack();
    await expect(page).toHaveURL(/risk=/, { timeout: WORKING });
    await expect(detail).toBeVisible({ timeout: WORKING });
    await detail.getByRole("button", { name: "Réexaminer" }).click();
    const review = page.getByRole("dialog", { name: /Réexaminer/ });
    await review.getByRole("button", { name: "Réexaminer" }).click();
    // The form closes on the answer; a refusal (412) would be told under it, and keep it open.
    await expect(review).toBeHidden({ timeout: WORKING });
    await expect(detail.getByRole("alert")).toHaveCount(0);
  } finally {
    await calls.dispose();
  }
});

test("declares a risk occurred against the service: the report, the task succeeded with its message, and the risk read occurred (FBS-4.6) @shared [WF-INTF-0010-A] [US-2640] [WF-RIS-0060-A] [WF-IHM-0020-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { risks, own } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Risque survenu",
      "Grue indisponible",
    );
    // The own estimate is born whole and designates nothing (US-3070): the path writes the
    // difference itself, a task added to it, so that the report has one to name (#4884).
    // The address is reached by the client navigation of the identification: opening it anew is the
    // hydration probe, so that the menu gestures of the grid find their handlers.
    await openHydrated(page, own);
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    await expect(grid).toBeVisible({ timeout: WORKING });
    await addOwnTask(page, grid, "Étaiement");
    // The register lists it; its detail declares it occurred, from the report the service computed.
    await openHydrated(page, risks);
    await page.getByRole("link", { name: "Grue indisponible" }).click();
    const detail = page.getByRole("dialog", { name: "Grue indisponible", exact: true });
    await detail.getByRole("button", { name: "Déclarer survenu" }).click();
    const declare = detail.getByRole("form", { name: "Déclarer survenu" });
    // The report of the service names the difference the path wrote (WF-RIS-0060-A, US-3100).
    await expect(
      declare.getByRole("region", { name: "Compte rendu de la survenance" }),
    ).toBeVisible({ timeout: WORKING });
    const differences = declare.getByRole("table", { name: /écarts/i });
    await expect(differences).toBeVisible({ timeout: WORKING });
    // The mark of the row, doubled by a word, tells the nature of the difference: an added task.
    await expect(
      differences
        .getByRole("row", { name: /Étaiement/ })
        .getByRole("cell")
        .first(),
    ).toHaveAccessibleName("Ajouté");
    await declare.getByRole("button", { name: "Déclarer le risque survenu" }).click();
    await expect(
      detail.getByText(/La survenance de « Grue indisponible » est confiée/),
    ).toBeVisible({ timeout: WORKING });
    // The success of the task itself, in its message (#1830): the detail says the occurrence done.
    await expect(
      detail.getByText(
        "La survenance de « Grue indisponible » est terminée : son chiffrage est fusionné dans le projet.",
      ),
    ).toBeVisible({ timeout: MARKING });
    // The sheet is modal: closed, to reach the tracker of the shell under it.
    await detail.getByRole("button", { name: "Fermer le détail du risque" }).click();
    await expect(detail).toBeHidden({ timeout: WORKING });
    // The task succeeded, the service says it, and the risk is read anew, occurred.
    await page.getByRole("button", { name: TRACKER }).click();
    const task = page
      .getByRole("dialog", { name: PANEL })
      .getByRole("region", { name: "Tâches de fond" })
      .getByRole("listitem")
      .filter({ hasText: "Survenance d’un risque « Grue indisponible »" });
    await expect(task.getByText("Réussie")).toBeVisible({ timeout: MARKING });
    await task.getByRole("button", { name: "Recharger l’écran" }).click();
    await page
      .getByRole("grid", { name: "Registre des risques" })
      .getByRole("link", { name: "Grue indisponible", exact: true })
      .click();
    // Read anew, the risk is occurred: no command of entry is offered, « Réexaminer » says why.
    await expect(detail.getByRole("button", { name: "Réexaminer" })).toHaveAccessibleDescription(
      /risque non survenu/,
      { timeout: WORKING },
    );
    await expect(detail.getByRole("button", { name: "Déclarer survenu" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  } finally {
    await calls.dispose();
  }
});

test("shows the report of the occurrence before confirming, as the project manager of the project, and abandons without writing @shared [US-3540] [WF-RIS-0060-A] [WF-IHM-0110-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { risks } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Risque abandonné",
      "Grue abandonnée",
    );
    // The account of the run is the project manager of the project it created: the command is
    // offered, and the report of the diff is read before anything is confirmed.
    await openHydrated(page, risks);
    await page.getByRole("link", { name: "Grue abandonnée" }).click();
    const detail = page.getByRole("dialog", { name: "Grue abandonnée", exact: true });
    await detail.getByRole("button", { name: "Déclarer survenu" }).click();
    const declare = detail.getByRole("form", { name: "Déclarer survenu" });
    // Its own estimate, born whole, designates nothing (US-3070): the report is read, with no
    // difference.
    const report = declare.getByRole("region", { name: "Compte rendu de la survenance" });
    await expect(report).toBeVisible({ timeout: WORKING });
    // The region is mounted at once: wait until the read is over, then see the report read and
    // the confirmation offered (it stays disabled until the report is read).
    await expect(report).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
    await expect(report.getByText("Lecture du compte rendu…")).toBeHidden();
    await expect(report.getByRole("alert")).toBeHidden();
    const confirm = declare.getByRole("button", { name: "Déclarer le risque survenu" });
    await expect(confirm).toBeEnabled({ timeout: WORKING });
    await expect(confirm).not.toHaveAttribute("aria-disabled", "true");
    // Abandoned: the form closes and nothing is declared.
    await declare.getByRole("button", { name: "Annuler" }).click();
    await expect(declare).toBeHidden();
    await expect(detail.getByText(/est confiée/)).toBeHidden();
    // The state of the risk, read anew: the abandon wrote nothing, the risk is not occurred, and
    // the command is still offered (#5498).
    await page.reload();
    const reread = page.getByRole("dialog", { name: "Grue abandonnée", exact: true });
    await expect(reread).toBeVisible({ timeout: WORKING });
    const again = reread.getByRole("button", { name: "Déclarer survenu" });
    await expect(again).toBeVisible({ timeout: WORKING });
    await expect(again).not.toHaveAttribute("aria-disabled", "true");
    await expect(again).toBeEnabled();
  } finally {
    await calls.dispose();
  }
});

// A risk declared with its cost line is chiffré in the same operation: the service computes the
// severity and the provision, which the fake back, serving examples, does not.
const FIRST_LINE_SERVICE_ONLY =
  "the service computes the severity of the line declared, which the fake back does not";

test("declares a risk with a cost line of 200 at 30 %: severity 200, provision 60, the line added under its task @shared [US-4990] [WF-RIS-0010-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, FIRST_LINE_SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { risks } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Risque avec ligne",
      "Retard du fournisseur",
      {
        probability: "30",
        disbursement: "200",
        category: "Sous-traitance",
        task: SEEDED[1],
      },
    );
    // The own estimate it leads to presents the line added: the category chosen by its name, the
    // 200 entered.
    const line = page
      .getByRole("treegrid", { name: "Grille de devis" })
      .getByRole("row")
      .filter({ hasText: "Sous-traitance" })
      .filter({ hasText: "200,00" });
    await expect(line).toHaveCount(1, { timeout: WORKING });
    await openHydrated(page, risks);
    const row = page.getByRole("row").filter({ hasText: "Retard du fournisseur" });
    const register = page.getByRole("grid", { name: "Registre des risques" });
    const at = await columnsOf(register, { severity: /Gravité$/, provision: /Provision$/ });
    // Each amount in its own cell, whole and positive: no digit before it nor after it, no minus
    // before it. The cell holds the formatted amount alone, its mark Σ being an image.
    await expect(row.getByRole("gridcell").nth(at.severity)).toHaveText(/^[^\d−-]*200,00\D*$/);
    await expect(row.getByRole("gridcell").nth(at.provision)).toHaveText(/^[^\d−-]*60,00\D*$/);
  } finally {
    await calls.dispose();
  }
});

test("declares a risk without a cost line: its severity is null @shared [US-4990] [WF-RIS-0010-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, FIRST_LINE_SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { risks } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Risque sans ligne",
      "Retard sans ligne",
    );
    await openHydrated(page, risks);
    const row = page.getByRole("row").filter({ hasText: "Retard sans ligne" });
    const register = page.getByRole("grid", { name: "Registre des risques" });
    const at = await columnsOf(register, { severity: /Gravité$/ });
    // The cell of the severity, and zero whole: no digit before it nor after it.
    await expect(row.getByRole("gridcell").nth(at.severity)).toHaveText(/^\D*0,00\D*$/);
  } finally {
    await calls.dispose();
  }
});
