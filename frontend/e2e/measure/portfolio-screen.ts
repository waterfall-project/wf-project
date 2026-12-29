// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The portfolio view of the report of a version (US-2970, EP-11): the list of the projects of the
 * portfolio, opened by its address, from the request to the screen usable — its value of the
 * portfolio shown and its grid holding a project. The cache of the indicators is the cost the
 * measure tells cold from hot: the first opening after the platform started, which computes what
 * the cache lacks, and the openings after it. Not a grid of the journey, so that `usable.ts` does
 * not define it: the sections the screen names are those a path of the portfolio waits for
 * (`portfolio.spec.ts`).
 *
 * The list is asked for the states the three hundred projects of table 15 are in (#5223): the
 * offers in pricing, marked or not, and the projects in progress (`reference_projects.py`), not the
 * projects in progress alone, which the server retains by default. On the reference set a list of
 * fewer projects is refused; on the witness, a trial, its number is only said.
 */
import { expect, type Page } from "@playwright/test";

import { LOADED } from "../bounds";
import type { Interval } from "./report";

/** The step of the portfolio view in the log and in the report (`version.ts`). */
export const PORTFOLIO_STEP = "portfolio.view";

/** The address of the list of the projects of the portfolio, with the states it is asked for. */
export const PORTFOLIO_ADDRESS = "/portfolio/projects?states=in_progress,pricing";

/** The projects the view of table 15 lists at least (« three hundred projects »). */
const PROJECTS_AT_LEAST = 300;

/**
 * Why a measure whose list holds `projects` is refused, none when it is not: fewer than three
 * hundred on the reference set. `from` is `MEASURE_FROM` of the Makefile, `witness` for a trial.
 */
export function portfolioShortfall(projects: number, from: string | undefined): string | undefined {
  if (from === "witness" || projects >= PROJECTS_AT_LEAST) {
    return undefined;
  }
  return (
    `the portfolio lists ${String(projects)} projects, fewer than ` +
    `${String(PROJECTS_AT_LEAST)}: the reference set is not the one restored`
  );
}

/**
 * The projects the portfolio open on `page` says it lists, logged with the durations of its
 * openings, then refused if too few (`portfolioShortfall`, of `E2E_MEASURE_FROM`).
 */
export async function listedProjects(
  page: Page,
  cold: number,
  hot: readonly number[],
): Promise<number> {
  const total = await page
    .getByRole("main")
    .getByText(/\d+ projets/)
    .first()
    .innerText();
  const projects = Number(/(\d+) projets/.exec(total)?.[1] ?? "0");
  console.log(
    `Portfolio, ${String(projects)} projects: cold ${cold.toFixed(2)} s, ` +
      `hot ${hot.map((value) => value.toFixed(2)).join(" ")} s`,
  );
  const shortfall = portfolioShortfall(projects, process.env.E2E_MEASURE_FROM);
  if (shortfall !== undefined) {
    throw new Error(shortfall);
  }
  return projects;
}

/** Open the portfolio by its address: from the request to its value and its first project shown. */
export async function openPortfolio(page: Page): Promise<Interval> {
  const start = Date.now();
  await page.goto(PORTFOLIO_ADDRESS);
  await expect(page.getByRole("region", { name: "Valeur du portefeuille" })).toBeVisible({
    timeout: LOADED,
  });
  const grid = page.getByRole("grid", { name: "Projets du portefeuille" });
  await expect(grid.getByRole("row").nth(1)).toBeVisible({ timeout: LOADED });
  return { start, end: Date.now() };
}
