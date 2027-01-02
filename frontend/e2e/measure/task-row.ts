// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The row of the task a user of the measure writes, in a planning whose rows are not where the
 * search of the task left them (`steps.ts`): found by the label it was given, among those the grid
 * renders around its position.
 */
import type { Locator } from "@playwright/test";

/**
 * The row of a grid that bears a label, near a position the grid was scrolled to. The grid renders
 * a window of its rows alone: a task moved out of it is not there to be found, which is said
 * (US-5470) rather than left to a count that expects 1. Only a wait that times out says so; any
 * other error of it is thrown as it is.
 */
export async function rowOfLabel(
  grid: Locator,
  label: string,
  position: number,
  timeout: number,
): Promise<Locator> {
  const row = grid.getByRole("row").filter({ hasText: label });
  try {
    await row.first().waitFor({ state: "attached", timeout });
  } catch (error) {
    if (!(error instanceof Error) || error.name !== "TimeoutError") {
      throw error;
    }
    throw new Error(
      `the task « ${label} » is not among the rows rendered around position ` +
        `${String(position)}: it lies out of the virtualised window of the grid`,
      { cause: error },
    );
  }
  const found = await row.count();
  if (found !== 1) {
    throw new Error(`${String(found)} rows bear the label « ${label} », one expected`);
  }
  return row;
}

/** A text as a pattern takes it, its special characters escaped. */
export function escaped(text: string): string {
  return text.replaceAll(/[$()*+.?[\\\]^{|}]/g, String.raw`\$&`);
}

/**
 * The rows of a grid whose cell of the label reads exactly a label, or matches a pattern, among
 * those it renders.
 */
export function rowLabelled(grid: Locator, label: RegExp | string): Locator {
  const pattern = typeof label === "string" ? new RegExp(`^\\s*${escaped(label)}\\s*$`) : label;
  return grid
    .locator("tbody tr[aria-rowindex]")
    .filter({ has: grid.page().locator('td[data-column="label"]').filter({ hasText: pattern }) });
}
