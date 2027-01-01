// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The hourly rates of the year the paths and the measures are played in (US-5410). A revision
 * opened takes the year of its opening as its year of reference, and its labour lines are priced
 * at the rates of that year (WF-DEV-0010): the witness and the reference set stop at the year
 * they were written with, so that from the next one every entry was refused,
 * `HOURLY_RATE_MISSING`. The preparation of the run enters them, as a holder of the role «
 * Manager » would, by the operations of the contract: each rate of the latest year the grid
 * rates, for a category the year has none of. A category the latest year leaves without a rate
 * stays without one. The holder is an account of its own, retired once the rates are entered.
 */
import { type APIRequestContext, type Browser, expect } from "@playwright/test";

import type { components } from "../../src/api/generated/schema";

import { accountAdministrator, accountToken, API, localAccount, type Person } from "./realm";

type Grid = components["schemas"]["HourlyRateGrid"];

/** The largest page of the contract: the grids read here hold fewer categories. */
const PAGE = 500;
const A_DAY = 24 * 60 * 60 * 1000;
/** The bound of the test of a setup that prepares the rates, in milliseconds (#7863). */
export const PREPARED_RATES = 60_000;

/**
 * The years a revision opened during the run may take, the earliest first: that of now, that of
 * tomorrow, for a run that passes the new year or an installation whose time zone is ahead, and
 * that of yesterday, for one whose time zone is behind.
 */
export function yearsOfTheRun(now: number = Date.now()): number[] {
  const days = [now - A_DAY, now, now + A_DAY];
  return [...new Set(days.map((at) => new Date(at).getUTCFullYear()))];
}

/**
 * Enter the rates of the years of the run the installation lacks. `timeout` is the wait of the
 * pages of the realm where the holder sets its password, the default of Playwright without it.
 */
export async function enterRatesOfTheRun(
  browser: Browser,
  calls: APIRequestContext,
  timeout?: number,
): Promise<void> {
  const administrator = await accountAdministrator(browser, calls);
  const manager = await localAccount(browser, administrator, timeout);
  try {
    await administrator.giveAlso(manager.id, [["Manager", []]]);
    await entered(browser, calls, manager);
  } finally {
    await administrator.retire(manager.email);
  }
}

/** The rates the years of the run lack, entered by the holder of the role « Manager ». */
async function entered(browser: Browser, calls: APIRequestContext, manager: Person): Promise<void> {
  const authorized = async () => ({
    Authorization: `Bearer ${await accountToken(browser, manager)}`,
  });
  const read = async (): Promise<Grid> => {
    const answer = await calls.get(`${API}/reference/hourly-rates`, {
      headers: await authorized(),
      params: { limit: PAGE },
    });
    expect(answer.status(), "GET hourly-rates").toBe(200);
    const grid = (await answer.json()) as Grid;
    expect(grid.rows.length, "the grid read whole").toBeLessThan(PAGE);
    return grid;
  };
  for (const year of yearsOfTheRun()) {
    const { rows } = await read();
    const cells = rows.flatMap((row) => row.cells.filter((cell) => cell !== null));
    const latest = Math.max(...cells.map((cell) => cell.year).filter((each) => each < year));
    const held = new Set(
      cells.filter((cell) => cell.year === year).map((cell) => cell.cost_category_id),
    );
    const missing = cells.filter(
      (cell) => cell.year === latest && !held.has(cell.cost_category_id),
    );
    for (const { cost_category_id: id, amount } of missing) {
      const written = await calls.put(
        `${API}/reference/cost-categories/${id}/hourly-rates/${String(year)}`,
        { headers: await authorized(), data: { amount } },
      );
      expect(written.status(), "PUT hourly-rates").toBe(200);
    }
  }
}
