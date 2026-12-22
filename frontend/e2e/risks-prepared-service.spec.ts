// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { BAND, GRID, IN_BAND } from "../src/components/risks/bubble-frame";
import { MARKING, WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { abandonOwnTask, addOwnTask, identifyRisk } from "./risk-seed";
import { API } from "./service/realm";

// The risk prepared as a differential (EP-30, US-3150): the whole path of the definition of fini
// and the opportunity, against the service alone — the fake back keeps nothing of what is written,
// and serves the first example of each answer. Each path takes a project of the run, never PRJ-001
// (#2193).
const SERVICE_ONLY =
  "the service keeps what is written and runs the task, which the fake back does not";

test("prepares a risk as a differential — a task added, a line modified, a task abandoned —, updates its own estimate after an entry of the project, reviews it and declares it occurred: the main structure keeps what it received and applies what the own estimate designates (FBS-4.6) @shared [WF-INTF-0010-A] [US-3150] [WF-RIS-0030-A] [WF-RIS-0060-A] [WF-RIS-0070-A]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { seeded, risks, own } = await identifyRisk(
      page,
      browser,
      calls,
      manager,
      "Risque préparé",
      "Chute de la grue",
    );
    // Prepared: a task added, a line of the base modified, a task of the base abandoned.
    await openHydrated(page, own);
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    await expect(grid).toBeVisible({ timeout: WORKING });
    const idle = () => expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
    await addOwnTask(page, grid, "Bâche");
    await idle();
    const at = await columnsOf(grid, {
      effort: "Charge (h)",
      reference: /Montant \(année de réf\.\)$/,
    });
    const line = grid.getByRole("row", { name: /Mise en service — Monteur câbleur/ });
    const effort = line.getByRole("gridcell").nth(at.effort);
    await effort.click();
    await page.keyboard.press("Enter");
    await page.keyboard.type("20");
    await page.keyboard.press("Enter");
    await idle();
    await expect(line.getByRole("gridcell").nth(at.reference)).toHaveAccessibleName(
      /^Calculé 1\s600,00\s€ Base : 800,00\s€$/,
      { timeout: WORKING },
    );
    await abandonOwnTask(page, grid, "Revue de conception");
    await idle();

    // An entry of the project, in the main structure: the own estimate is to be updated.
    // The revision the risk is declared on is the current one, not the marked one the seed holds.
    const current = /\/revisions\/([0-9a-f-]{36})\/risks$/.exec(risks)?.[1];
    if (current === undefined) {
      throw new Error(`the address of the register names no revision: ${risks}`);
    }
    const base = `${API}/projects/${seeded.ids.project}/revisions/${current}/structures`;
    const structures = await calls.get(base, { headers: seeded.headers });
    expect(structures.status(), "GET structures").toBe(200);
    const root = ((await structures.json()) as { structure_id: string; kind: string }[]).find(
      ({ kind }) => kind === "main",
    );
    if (root === undefined) {
      throw new Error("the current revision has a main structure");
    }
    const written = await calls.post(`${base}/${root.structure_id}/nodes`, {
      headers: seeded.headers,
      data: {
        kind: "task",
        parent_id: null,
        task: { label: "Tâche du projet", duration: { value: "1", unit: "d" } },
      },
    });
    expect(written.status(), "POST nodes of the main structure").toBe(201);
    await openHydrated(page, own);
    await expect(page.getByRole("note").filter({ hasText: "est à actualiser" })).toBeVisible({
      timeout: WORKING,
    });

    // Updated from the review, which asks first, then reviewed from the severity recomputed.
    await openHydrated(page, risks);
    await page.getByRole("link", { name: "Chute de la grue" }).click();
    const detail = page.getByRole("dialog", { name: "Chute de la grue", exact: true });
    await detail.getByRole("button", { name: "Réexaminer" }).click();
    await page
      .getByRole("region", { name: "Mise à jour du chiffrage du risque" })
      .getByRole("button", { name: "Mettre à jour le chiffrage du risque" })
      .click();
    const review = page.getByRole("dialog", { name: /Réexaminer/ });
    await expect(review).toContainText(/gravité recalculée est de/, { timeout: WORKING });
    await review.getByRole("button", { name: "Réexaminer" }).click();
    await expect(review).toBeHidden({ timeout: WORKING });
    await expect(detail.getByRole("status").filter({ hasText: "réexaminé" })).toBeVisible({
      timeout: WORKING,
    });

    // Declared occurred: the report names what the own estimate adds, modifies and abandons.
    await detail.getByRole("button", { name: "Déclarer survenu" }).click();
    const declare = detail.getByRole("form", { name: "Déclarer survenu" });
    const differences = declare.getByRole("table", { name: /écarts/i });
    await expect(differences).toBeVisible({ timeout: WORKING });
    await expect(
      differences.getByRole("row", { name: /Bâche/ }).getByRole("cell").first(),
    ).toHaveAccessibleName("Ajouté");
    await expect(
      differences
        .getByRole("row", { name: /Monteur câbleur/ })
        .getByRole("cell")
        .first(),
    ).toHaveAccessibleName("Modifié");
    await expect(
      declare
        .getByRole("region", { name: "Tâches terminées par la survenance" })
        .getByText(/Revue de conception/),
    ).toBeVisible();
    await declare.getByRole("button", { name: "Déclarer le risque survenu" }).click();
    // The sheet is modal: the risk shows the success of its task, then it is closed to reach the
    // tracker of the shell under it.
    await expect(
      detail.getByText(/La survenance de « Chute de la grue » est terminée/),
    ).toBeVisible({ timeout: MARKING });
    await detail.getByRole("button", { name: "Fermer le détail du risque" }).click();
    await expect(detail).toBeHidden({ timeout: WORKING });
    await page.getByRole("button", { name: /^Tâches et messages/ }).click();
    const task = page
      .getByRole("dialog", { name: "Tâches et messages" })
      .getByRole("region", { name: "Tâches de fond" })
      .getByRole("listitem")
      .filter({ hasText: "Survenance d’un risque « Chute de la grue »" });
    await expect(task.getByText("Réussie")).toBeVisible({ timeout: MARKING });
    await page.keyboard.press("Escape");

    // The main structure holds what it received and what the own estimate designated.
    await openHydrated(page, `${seeded.own.path}/revisions/${current}/estimate`);
    const main = page.getByRole("treegrid", { name: "Grille de devis" });
    await expect(main.getByRole("gridcell", { name: /Tâche Tâche du projet$/ })).toBeVisible({
      timeout: WORKING,
    });
    await expect(
      main.getByRole("gridcell", {
        name: /Issue de la survenance du risque « Chute de la grue » Bâche$/,
      }),
    ).toBeVisible();
    await expect(main.getByRole("gridcell", { name: /Tâche Revue de conception$/ })).toBeVisible();
    // The line modified in the own estimate is the one of the main structure now: 20 h, 1 600,00 €.
    const received = await columnsOf(main, {
      effort: "Charge (h)",
      reference: /Montant \(année de réf\.\)$/,
    });
    const modified = main.getByRole("row", { name: /Mise en service — Monteur câbleur/ });
    await expect(modified.getByRole("gridcell").nth(received.effort)).toHaveText(/^20(,00)?$/, {
      timeout: WORKING,
    });
    await expect(modified.getByRole("gridcell").nth(received.reference)).toHaveAccessibleName(
      /^Calculé 1\s600,00\s€$/,
    );
  } finally {
    await calls.dispose();
  }
});

test("prepares an opportunity — a task abandoned in the own estimate of a risk — and reads it in the register, in the matrix and in the cloud of points, at the lowest level @shared [US-3140] [US-3150] [WF-RIS-0040-A] [WF-IHM-0070-A]", async ({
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
      "Opportunité",
      "Chantier raccourci",
    );
    // The task « Mise en service » and its line are abandoned: the own estimate costs less than
    // its base, the severity of the risk is negative.
    await openHydrated(page, own);
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    await expect(grid).toBeVisible({ timeout: WORKING });
    await abandonOwnTask(page, grid, "Mise en service");
    await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

    // The register: the mention, beside a negative severity, on the risk and on no other.
    await openHydrated(page, risks);
    const register = page.getByRole("grid", { name: "Registre des risques" });
    const row = register.getByRole("row", { name: /Chantier raccourci/ });
    await expect(row).toContainText("Opportunité", { timeout: WORKING });
    await expect(row).toContainText(/[-\u2212\u2010-\u2013]\s?800,00/);
    await expect(register.getByText("Opportunité")).toHaveCount(1);

    // The matrix: counted in the cell of the lowest level of severity, the first of its row.
    const figure = page.getByRole("figure", { name: "Matrice des risques" });
    await figure.getByText("Valeurs du graphique").click();
    const counts = figure.getByRole("table", {
      name: "Décompte des risques identifiés par case de la matrice",
    });
    await expect(counts.getByRole("columnheader", { name: /^Moins de 1\s%/ })).toBeVisible();
    const cells = await counts
      .getByRole("row")
      .evaluateAll((rows) =>
        rows.map((each) => [...each.querySelectorAll("td")].map((cell) => cell.innerText.trim())),
      );
    const counted = cells.filter((each) => each.some((text) => /^1\b/.test(text)));
    expect(counted, "one row counts the risk").toHaveLength(1);
    expect(counted[0]?.findIndex((text) => /^1\b/.test(text))).toBe(0);

    // The values folded again, the drawing keeps its place for the bubble.
    await figure.getByText("Valeurs du graphique").click();

    // The cloud of points: the opportunity is drawn, named by its risk and its zone.
    const drawing = figure.getByRole("img", { name: /^Nuage de bulles des risques/ });
    const bubble = figure.getByRole("img", { name: /^Chantier raccourci, zone / });
    await expect(bubble).toHaveCount(1);
    // Its position, read in the page without the canvas: the mark is the centre of the bubble, in
    // the middle of the band of the opportunities, under the matrix (US-4350). The plot runs from
    // `GRID.top` under the top of the drawing (the legend above) to `GRID.bottom` above its foot,
    // over the severity axis from the foot of the band to the top of the matrix (4 levels): the
    // middle of the band is `IN_BAND − BAND.bottom` units above the foot of the plot (#5842).
    await expect(drawing).toBeVisible();
    await expect
      .poll(async () => {
        const [plot, mark] = await Promise.all([drawing.boundingBox(), bubble.boundingBox()]);
        if (plot === null || mark === null) {
          return undefined;
        }
        const unit = (plot.height - GRID.top - GRID.bottom) / (4 - BAND.bottom);
        const foot = plot.y + plot.height - GRID.bottom;
        return Math.abs(mark.y + mark.height / 2 - (foot - (IN_BAND - BAND.bottom) * unit)) <= 1;
      })
      .toBe(true);
  } finally {
    await calls.dispose();
  }
});
