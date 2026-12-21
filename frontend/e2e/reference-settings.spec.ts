// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The screens of the settings of the risks and of the indicators (`/reference/risks`,
 * `/reference/indicators`): the risk matrix, the thresholds of the indices and the delay between
 * two reviews, against the fake back and, tagged `@shared`, against the service.
 *
 * The fake back keeps nothing and answers the first example of the operation whatever was written:
 * against it, the journey asserts the answer it shows. In service (`inService`) the journey asserts
 * what the service kept, read anew after a reload; it writes values valid on every run, and puts
 * back what it read before writing, even after a failure, so that it can be replayed on the same
 * installation and leaves the witness as it found it.
 */
import { expect, type Locator, type Page } from "@playwright/test";

import { WORKING } from "./bounds";
import { inService, test } from "./mode";

/**
 * Open a form of the settings: no project is opened here, nothing witnesses the hydration, so the
 * command is pressed again until React opens its form, and never once it is open.
 */
async function openForm(page: Page, form: Locator, command: string): Promise<void> {
  await expect(async () => {
    if (!(await form.isVisible())) {
      await page.getByRole("button", { name: command }).click({ timeout: 1_000 });
    }
    await expect(form).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: WORKING });
}

/**
 * Play a restoration, keeping its failure aside: it never replaces the error of the path. The
 * failure is also written to the console and to the annotations of the test, so that it shows
 * even when the body of the path failed first and the final assertion is never reached.
 */
async function attempt(failures: unknown[], restoration: () => Promise<void>): Promise<void> {
  try {
    await restoration();
  } catch (error) {
    failures.push(error);
    const said = error instanceof Error ? error.message : String(error);
    console.error(`RESTORATION FAILED, the installation holds the written values: ${said}`);
    test.info().annotations.push({ type: "restoration failed", description: said });
  }
}

/**
 * What the paths write: a witness read holding them was left by a pass killed, or failed, before
 * putting it back, unless they are its legitimate values, which the paths cannot tell apart.
 */
const WRITTEN_BOUNDS = ["25", "55", "75"] as const;
const WRITTEN_THRESHOLDS = ["0,95", "0,85", "0,95", "0,85"] as const;
const WRITTEN_DELAY = "6";

/** Refuse to read, as what to put back, the values the path itself writes. */
function readNotWritten(read: readonly string[], written: readonly string[], what: string): void {
  if (read.length === written.length && read.every((value, at) => value === written[at])) {
    throw new Error(
      `${what} already hold the values this path writes (${written.join(" ")}): either a previous pass was killed, or failed, before putting the witness back (restore it by hand), or these are the legitimate values of this witness (the path must then write other values)`,
    );
  }
}

/** The three bounds of probability of the form of the matrix. */
const BOUNDS = ["Première borne", "Deuxième borne", "Troisième borne"] as const;

test("modifies the risk matrix and the thresholds of the indices in their forms, a bound out of order refused before asking, no mock-up notice, the service alone proving it kept them, what it read put back even after a failure (US-0810/L2) [US-3380] @shared @serial [WF-REF-0160-A] [WF-REF-0170-A] [WF-REF-0180-A]", async ({
  page,
}) => {
  test.slow();
  const notRestored: unknown[] = [];
  await page.goto("/reference/risks");
  await expect(page.getByRole("note")).toHaveCount(0);

  const matrix = page.getByRole("dialog", { name: "Modifier la matrice de risques" });
  const probabilities = matrix.getByRole("group", { name: "Bornes de probabilité (%)" });
  const zone = matrix
    .getByRole("group", { name: "Probabilité, niveau 1" })
    .getByRole("combobox", { name: "Gravité, niveau 4" });
  // What the installation holds, read in the form before anything is written, and put back by the
  // `finally` even after a failure: the matrix and the thresholds of the witness are read by the
  // paths that follow, and a second pass on the same platform reads what the first one left.
  let foundBounds: string[] = [];
  let foundZone = "";
  let sentMatrix = false;
  try {
    await openForm(page, matrix, "Modifier la matrice de risques");
    foundBounds = await Promise.all(
      BOUNDS.map((name) => probabilities.getByRole("textbox", { name }).inputValue()),
    );
    foundZone = await zone.inputValue();
    readNotWritten(foundBounds, WRITTEN_BOUNDS, "The bounds of the matrix");
    // Les six bornes sont saisissables et ordonnées : une borne sous la précédente est refusée.
    const second = probabilities.getByRole("textbox", { name: "Deuxième borne" });
    await second.fill("5");
    await matrix.getByRole("button", { name: "Enregistrer" }).click();
    await expect(second).toBeFocused();
    await expect(second).toHaveAccessibleDescription(
      "Les bornes doivent être strictement croissantes.",
    );
    await second.fill("55");
    // The outer bounds are written too, so that the journey does not depend on the seeding.
    await probabilities.getByRole("textbox", { name: "Première borne" }).fill("25");
    await probabilities.getByRole("textbox", { name: "Troisième borne" }).fill("75");
    await zone.selectOption({ label: "Alerte" });
    sentMatrix = true;
    await matrix.getByRole("button", { name: "Enregistrer" }).click();
    await expect(matrix).toBeHidden({ timeout: WORKING });
    await expect(page.getByRole("status").filter({ hasText: "enregistrée" })).toHaveText(
      "Matrice de risques enregistrée.",
    );
    // The fake back answers the first example of the operation whatever was written; the service
    // answers the bounds it kept, the second one as written, read anew after a reload.
    if (inService) {
      await page.reload();
    }
    await expect(
      page.getByRole("table", { name: "Bornes de la matrice de risques" }).getByRole("row", {
        name: inService ? "Probabilité 25 % 55 % 75 %" : "Probabilité 10 % 30 % 60 %",
      }),
    ).toHaveCount(1, { timeout: WORKING });
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  } finally {
    if (inService && sentMatrix) {
      // The restoration stands alone and never replaces the error that brought us here.
      await attempt(notRestored, async () => {
        await page.goto("/reference/risks");
        await openForm(page, matrix, "Modifier la matrice de risques");
        for (const [index, name] of BOUNDS.entries()) {
          await probabilities.getByRole("textbox", { name }).fill(foundBounds[index] ?? "");
        }
        await zone.selectOption({ value: foundZone });
        await matrix.getByRole("button", { name: "Enregistrer" }).click();
        await expect(matrix).toBeHidden({ timeout: WORKING });
        await page.reload();
        await openForm(page, matrix, "Modifier la matrice de risques");
        for (const [index, name] of BOUNDS.entries()) {
          await expect(probabilities.getByRole("textbox", { name })).toHaveValue(
            foundBounds[index] ?? "",
          );
        }
        await expect(zone).toHaveValue(foundZone);
        await page.keyboard.press("Escape");
      });
    }
  }

  await page.goto("/reference/indicators");
  const thresholds = page.getByRole("dialog", { name: "Modifier les seuils et le délai" });
  const delay = thresholds.getByRole("textbox", {
    name: "Délai maximal entre deux révisions marquées (semaines)",
  });
  const INDICES = ["Indice de coût", "Indice de délai"] as const;
  const LEVELS = ["Seuil de vigilance", "Seuil d’alerte"] as const;
  const field = (index: string, level: string) =>
    thresholds.getByRole("group", { name: index }).getByRole("textbox", { name: level });
  let foundThresholds: string[] = [];
  let foundDelay = "";
  let sentThresholds = false;
  try {
    await openForm(page, thresholds, "Modifier les seuils et le délai");
    foundThresholds = await Promise.all(
      INDICES.flatMap((index) => LEVELS.map((level) => field(index, level).inputValue())),
    );
    foundDelay = await delay.inputValue();
    readNotWritten(
      [...foundThresholds, foundDelay],
      [...WRITTEN_THRESHOLDS, WRITTEN_DELAY],
      "The thresholds and the delay",
    );
    // Les quatre seuils sont saisissables ; le délai est saisissable en semaines.
    await field("Indice de coût", "Seuil de vigilance").fill("0,95");
    await field("Indice de coût", "Seuil d’alerte").fill("0,85");
    await field("Indice de délai", "Seuil de vigilance").fill("0,95");
    await field("Indice de délai", "Seuil d’alerte").fill("0,85");
    await delay.fill("6");
    sentThresholds = true;
    await thresholds.getByRole("button", { name: "Enregistrer" }).click();
    await expect(thresholds).toBeHidden({ timeout: WORKING });
    await expect(page.getByRole("status").filter({ hasText: "enregistrés" })).toHaveText(
      "Seuils et délai enregistrés.",
    );
    if (inService) {
      await page.reload();
    }
    await expect(
      page
        .getByRole("table", { name: "Seuils d’alerte des indices" })
        .getByRole("row", { name: "Indice de coût 0,95 0,85" }),
    ).toHaveCount(1);
    await expect(page.getByText("6 semaines")).toBeVisible();
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  } finally {
    if (inService && sentThresholds) {
      await attempt(notRestored, async () => {
        await page.goto("/reference/indicators");
        await openForm(page, thresholds, "Modifier les seuils et le délai");
        const pairs = INDICES.flatMap((index) => LEVELS.map((level) => field(index, level)));
        for (const [at, input] of pairs.entries()) {
          await input.fill(foundThresholds[at] ?? "");
        }
        await delay.fill(foundDelay);
        await thresholds.getByRole("button", { name: "Enregistrer" }).click();
        await expect(thresholds).toBeHidden({ timeout: WORKING });
        await page.reload();
        await openForm(page, thresholds, "Modifier les seuils et le délai");
        for (const [at, input] of pairs.entries()) {
          await expect(input).toHaveValue(foundThresholds[at] ?? "");
        }
        await expect(delay).toHaveValue(foundDelay);
        await page.keyboard.press("Escape");
      });
    }
  }
  // A restoration that failed leaves the service changed: the path, which passed, does not.
  expect(notRestored, "the restorations that failed").toEqual([]);
});

test("offers no deletion on the settings of the risks and of the indicators, whose matrix and thresholds are constants to modify, not objects to deactivate (US-0880) @shared [WF-REF-0010-A]", async ({
  page,
}) => {
  for (const [address, table, modification] of [
    ["/reference/risks", "Bornes de la matrice de risques", "Modifier la matrice de risques"],
    ["/reference/indicators", "Seuils d’alerte des indices", "Modifier les seuils et le délai"],
  ] as const) {
    await page.goto(address);
    // The screen is read, its one command offered: nothing deactivates, nothing deletes.
    await expect(page.getByRole("table", { name: table })).toBeVisible();
    await expect(page.getByRole("button", { name: modification })).toBeVisible();
    const main = page.getByRole("main");
    await expect(main.getByRole("button", { name: /supprim|effac|delete/i })).toHaveCount(0);
    await expect(main.getByRole("link", { name: /supprim|effac|delete/i })).toHaveCount(0);
    await expect(main.getByRole("button", { name: /désactiv/i })).toHaveCount(0);
  }
});
