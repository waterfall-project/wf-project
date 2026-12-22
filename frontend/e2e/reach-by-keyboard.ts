// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A cell of a grid reached by the arrows of the keyboard in a journey (WF-IHM-0100): the cell the
 * path starts from, of the same row, is clicked, and only the way from there to the cell aimed at
 * is made by the arrows.
 */
import { expect, type Locator, type Page } from "@playwright/test";

import { WORKING } from "./bounds";

/**
 * Where the focus is, with respect to a cell aimed at, read in the page: on it, still to its left
 * in its row — the arrows reach it —, or out of reach of the arrows to the right, which only move
 * along a row: passed, in another row, or not on a cell at all.
 */
type Reach = "on-target" | "to-the-left" | "passed" | "in-another-row" | "outside-a-cell";

/** The place of the focus with respect to a cell, in the order of the row it is in. */
function reachOf(target: Element): Reach {
  const cell = document.activeElement?.closest('[role="gridcell"], td, th') ?? null;
  const row = cell?.parentElement ?? null;
  if (cell === null || row === null) {
    return "outside-a-cell";
  }
  if (cell === target) {
    return "on-target";
  }
  if (row !== target.parentElement) {
    return row.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_PRECEDING
      ? "passed"
      : "in-another-row";
  }
  return [...row.children].indexOf(cell) < [...row.children].indexOf(target)
    ? "to-the-left"
    : "passed";
}

/** What each way out of reach says, for the failure of the path. */
const OUT_OF_REACH: Readonly<Record<Exclude<Reach, "on-target" | "to-the-left">, string>> = {
  passed: "the focus is past the cell aimed at, in its row or after it: the arrows only go right",
  "in-another-row": "the focus is in another row than the cell aimed at: the arrows stay in a row",
  "outside-a-cell": "the focus is out of a cell of the grid: the arrows no longer move it by cell",
};

/**
 * Reach a cell of a grid from the cell of another, which is clicked: from there, by the arrows of
 * the keyboard alone, each press moves the focus one cell to the right, until it is on the cell.
 * The place of the focus is compared to that of the cell before each press (#3909): the path fails
 * at once, saying why, when the cell is passed, in another row, or the focus is out of a cell, and
 * not when the wait ends.
 */
export async function reachByKeyboard(page: Page, from: Locator, to: Locator): Promise<void> {
  await from.click();
  const end = Date.now() + WORKING;
  for (;;) {
    const reach = await to.evaluate(reachOf);
    if (reach === "on-target") {
      break;
    }
    if (reach !== "to-the-left") {
      throw new Error(`the cell aimed at cannot be reached by ArrowRight: ${OUT_OF_REACH[reach]}`);
    }
    if (Date.now() > end) {
      throw new Error("the cell aimed at was not reached by ArrowRight in the time given");
    }
    const before = await page.evaluateHandle(() => document.activeElement);
    try {
      await page.keyboard.press("ArrowRight");
      // The press is taken once the focus has left the cell it was on.
      await expect
        .poll(() => page.evaluate((cell) => document.activeElement !== cell, before), {
          timeout: 1_000,
          message: "ArrowRight does not move the focus: it is on the last cell it reaches",
        })
        .toBe(true);
    } finally {
      await before.dispose();
    }
  }
  await expect(to).toBeFocused();
}
