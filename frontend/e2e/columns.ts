// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The columns of a dense grid in a journey, found by their heading as a user reads them, never by
 * a position written in the journey (#400): a column added to a grid moves the others, and a
 * journey that counted them would land on the wrong cell.
 */
import { expect, type Locator, type Page } from "@playwright/test";

/**
 * The position of each column among the cells of a row, by its heading — its accessible name, a
 * narrow column named by the icon that heads it, a computed one after its mark —, the number of
 * the row first: the position of the cell, which `getByRole("gridcell").nth` takes.
 */
export async function columnsOf<K extends string>(
  grid: Locator,
  headings: Readonly<Record<K, string | RegExp>>,
): Promise<Readonly<Record<K, number>>> {
  const entries = await Promise.all(
    Object.entries<string | RegExp>(headings).map(async ([key, heading]) => {
      const header = grid.getByRole("columnheader", { name: heading });
      const position = await header.evaluate((cell) =>
        cell instanceof HTMLTableCellElement ? cell.cellIndex : -1,
      );
      if (position < 0) {
        throw new Error(`no column headed ${String(heading)}`);
      }
      return [key, position] as const;
    }),
  );
  // Each key of the headings, given its position.
  return Object.fromEntries(entries) as Record<K, number>;
}

/**
 * Show columns a grid hides by default — the planning hides all but the columns of use (US-3720) —
 * by the menu « Colonnes », each by the label it has there; a column already shown stays. The menu
 * is closed after.
 */
export async function showColumns(page: Page, labels: readonly string[]): Promise<void> {
  await setColumns(page, labels, true);
}

/**
 * Hide columns again by the same menu, each by the label it has there; a column already hidden
 * stays. The menu is closed after. The preference of the grid is written once the user pauses:
 * a journey that must leave it as it found it waits for that write.
 */
export async function hideColumns(page: Page, labels: readonly string[]): Promise<void> {
  await setColumns(page, labels, false);
}

async function setColumns(page: Page, labels: readonly string[], shown: boolean): Promise<void> {
  const wanted = shown ? "true" : "false";
  const other = shown ? "false" : "true";
  await page.getByRole("button", { name: /^Colonnes/ }).click();
  for (const name of labels) {
    const item = page.getByRole("menuitemcheckbox", { name, exact: true });
    if ((await item.getAttribute("aria-checked")) === other) {
      await item.click();
    }
    await expect(item).toHaveAttribute("aria-checked", wanted);
  }
  await page.keyboard.press("Escape");
  await expect(page.getByRole("menu")).toBeHidden();
}
