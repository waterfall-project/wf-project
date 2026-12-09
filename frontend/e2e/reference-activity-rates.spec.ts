// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The grid of the hourly rates read for an activity (`/reference/costs`, EP-43, US-4160/L2,
 * WF-REF-0210-A), against the fake back and, for the path tagged `@shared @serial`, against the
 * service.
 *
 * The fake back serves the witness, which declares no activity: `listActivities` answers its empty
 * example, so the screen offers no choice of activity and the grid is the one of before the EPIC
 * (WF-REF-0200-A). Only the service keeps activities and own rates: the path makes two activities
 * and a category of labour of its own by the API — a default rate of 100 for the year 2090, a
 * column of its own at the end of the grid —, reads the grid for each activity, enters an own rate
 * of 120 for the first, empties the cell to remove it, and gives the installation back as it found
 * it — its activities and its nature deactivated, even on a failure (#6073): the paths after it
 * read the installation without an active activity (WF-REF-0200-A). `@serial`: while it holds
 * active activities, no other path reads a grid with no choice of activity.
 */
import { expect, type Locator, type Page } from "@playwright/test";

import { WORKING } from "./bounds";
import { activitiesApi } from "./activities-api";
import { costsApi, deactivable } from "./deactivated-costs";
import { inService, test } from "./mode";

/** A suffix no other run of the service has used, for the codes of the path. */
const STAMP = Date.now().toString(36);
/** The year of the cell the path enters: past the installation's years, a column of its own. */
const YEAR = 2090;

test("offers no choice of activity on the witness, which declares none, and reads the default rates, an activity the address names unknown [WF-REF-0200-A]", async ({
  page,
}) => {
  // [US-4160] An address that names an activity changes nothing where none is declared.
  await page.goto("/reference/costs?activity_id=01926f3a-7c00-7000-8000-000000003100");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Paramètres de coûts");
  const grid = page.getByRole("grid", { name: "Grille des taux horaires" });
  await expect(grid).toBeVisible({ timeout: WORKING });
  await expect(page.getByRole("combobox", { name: "Activité" })).toHaveCount(0);
  await expect(grid.locator("[data-rate]")).toHaveCount(0);
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

/** The cell of the year of the path in the row of its category, and the grid around it. */
function cellOf(page: Page, categoryCode: string): { grid: Locator; cell: Locator } {
  const grid = page.getByRole("grid", { name: "Grille des taux horaires" });
  const row = grid.getByRole("row", { name: new RegExp(`(^|\\s)${categoryCode}(\\s|$)`) });
  return { grid, cell: row.getByRole("gridcell").last() };
}

/** The cell clicked until React focuses it: no project witnesses the hydration of the screen. */
async function focus(cell: Locator): Promise<void> {
  await expect(async () => {
    await cell.click();
    await expect(cell).toBeFocused({ timeout: 1_000 });
  }).toPass({ timeout: WORKING });
}

test("reads the grid for each activity, tells an own rate from the default rate taken over, enters an own rate and removes it by emptying its cell, the service keeping each [WF-REF-0210-A] [WF-REF-0200-A] @shared @serial", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "The fake back keeps nothing: only the service holds the own rates.");
  test.slow();
  const own = deactivable("B");
  const codes = [`RTA-${STAMP}`, `RTB-${STAMP}`] as const;
  const [first, second] = codes;
  const labels = [`Taux A ${STAMP}`, `Taux B ${STAMP}`] as const;
  const costs = costsApi(browser, request, manager);
  const api = activitiesApi(browser, request, manager);
  const { grid, cell } = cellOf(page, own.categoryCode);
  const choice = page.getByRole("combobox", { name: "Activité" });
  /** The grid read for an option of the choice, pressed again until React answers it. */
  const choose = async (label: string, asked: RegExp) => {
    await expect(async () => {
      await choice.selectOption({ label });
      await expect(page).toHaveURL(asked, { timeout: 1_000 });
    }).toPass({ timeout: WORKING });
  };

  try {
    await costs.make(own);
    const activityA = await api.make(first, labels[0]);
    const activityB = await api.make(second, labels[1]);
    // The default rate of 100 for the year, by the API: the column of the year is the grid's.
    await api.defaultRate(own.categoryCode, YEAR, "100");

    // The default rate first: the choice offers « Taux par défaut » and each active activity.
    await page.goto(`/reference/costs?search=${own.categoryCode}`);
    await expect(grid).toBeVisible({ timeout: WORKING });
    await expect(choice).toBeVisible({ timeout: WORKING });
    await expect(choice.getByRole("option")).toContainText([
      "Taux par défaut",
      new RegExp(first),
      new RegExp(second),
    ]);
    await expect(cell).toContainText("100,00", { timeout: WORKING });
    await expect(cell.locator("[data-rate]")).toHaveCount(0);

    // Activity A: it has no rate of its own, and takes the default rate of 100 over.
    await choose(`${first} · ${labels[0]}`, new RegExp(`activity_id=${activityA.activity_id}`));
    await expect(cell.locator('[data-rate="taken"]')).toContainText("100,00", {
      timeout: WORKING,
    });
    await expect(cell).toContainText("taux par défaut repris");

    // An own rate of 120 entered over it, which the service keeps: read anew, it is the activity's.
    await focus(cell);
    await page.keyboard.type("120");
    await page.keyboard.press("Enter");
    await expect(cell.locator('[data-rate="own"]')).toContainText("120,00", { timeout: WORKING });
    await page.goto(
      `/reference/costs?search=${own.categoryCode}&activity_id=${activityA.activity_id}`,
    );
    await expect(cell.locator('[data-rate="own"]')).toContainText("120,00", { timeout: WORKING });
    await expect(cell).toContainText("taux propre");

    // Activity B has none: 100 as the default rate taken over; the default rate itself is 100.
    await choose(`${second} · ${labels[1]}`, new RegExp(`activity_id=${activityB.activity_id}`));
    await expect(cell.locator('[data-rate="taken"]')).toContainText("100,00", {
      timeout: WORKING,
    });
    await choice.selectOption({ label: "Taux par défaut" });
    await expect(page).not.toHaveURL(/activity_id=/, { timeout: WORKING });
    await expect(cell).toContainText("100,00", { timeout: WORKING });
    await expect(cell.locator("[data-rate]")).toHaveCount(0);

    // Back to A: emptying the cell removes its own rate, and its rate is 100 again.
    await choose(`${first} · ${labels[0]}`, new RegExp(`activity_id=${activityA.activity_id}`));
    await expect(cell.locator('[data-rate="own"]')).toContainText("120,00", { timeout: WORKING });
    await focus(cell);
    await page.keyboard.press("F2");
    await page.keyboard.press("Control+a");
    await page.keyboard.press("Backspace");
    await page.keyboard.press("Enter");
    await expect(cell.locator('[data-rate="taken"]')).toContainText("100,00", {
      timeout: WORKING,
    });
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  } finally {
    // The installation as the path found it: no active activity, and its own nature deactivated.
    // Each restoration runs even if the one before it throws.
    try {
      await api.leave(...codes);
    } finally {
      await costs.leave(own);
    }
  }
});
