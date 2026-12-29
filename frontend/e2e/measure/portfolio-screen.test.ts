// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The portfolio view the report of a version measures (`portfolio-screen.ts`): the states it asks,
 * and the number of projects under which the measure is refused.
 */
import type { Page } from "@playwright/test";
import { afterEach, describe, expect, it, vi } from "vitest";

import { readStates } from "../../src/components/portfolio/address";
import { listedProjects, PORTFOLIO_ADDRESS, portfolioShortfall } from "./portfolio-screen";

describe("the portfolio view of the measure", () => {
  it("asks the offers in pricing and the projects in progress, as the screen reads its address [US-5380]", () => {
    const { pathname, searchParams } = new URL(PORTFOLIO_ADDRESS, "http://localhost");
    expect(pathname).toBe("/portfolio/projects");
    expect(readStates(searchParams)).toEqual(["in_progress", "pricing"]);
  });

  it.each([undefined, "reference"])(
    "refuses a list under three hundred projects on the reference set, MEASURE_FROM %s [US-5380]",
    (from) => {
      expect(portfolioShortfall(299, from)).toMatch(/lists 299 projects, fewer than 300/);
      expect(portfolioShortfall(185, from)).toBeDefined();
    },
  );

  it.each([300, 361])("takes a list of %i projects on the reference set [US-5380]", (projects) => {
    expect(portfolioShortfall(projects, "reference")).toBeUndefined();
  });

  it("does not refuse the witness, a trial, whatever it lists [US-5380]", () => {
    expect(portfolioShortfall(5, "witness")).toBeUndefined();
    expect(portfolioShortfall(0, "witness")).toBeUndefined();
  });
});

/** A page of the portfolio whose main region says `said`. */
function portfolioSaying(said: string) {
  const innerText = vi.fn(() => Promise.resolve(said));
  const getByText = vi.fn(() => ({ first: () => ({ innerText }) }));
  const getByRole = vi.fn(() => ({ getByText }));
  return { page: { getByRole } as unknown as Page, getByRole };
}

describe("the number of projects the measure reads on the portfolio", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("is that of the main region, said with the durations [US-5380]", async () => {
    vi.stubEnv("E2E_MEASURE_FROM", "reference");
    const said = vi.spyOn(console, "log").mockImplementation(() => undefined);
    const { page, getByRole } = portfolioSaying("361 projets");
    await expect(listedProjects(page, 2.5, [1, 0.75])).resolves.toBe(361);
    expect(getByRole).toHaveBeenCalledWith("main");
    expect(said).toHaveBeenCalledWith("Portfolio, 361 projects: cold 2.50 s, hot 1.00 0.75 s");
  });

  it("is said in the log, then refused under three hundred on the reference set [US-5380]", async () => {
    vi.stubEnv("E2E_MEASURE_FROM", "reference");
    const said = vi.spyOn(console, "log").mockImplementation(() => undefined);
    const { page } = portfolioSaying("185 projets");
    await expect(listedProjects(page, 2, [1])).rejects.toThrow(/lists 185 projects/);
    expect(said).toHaveBeenCalledWith("Portfolio, 185 projects: cold 2.00 s, hot 1.00 s");
  });

  it("is only said on the witness [US-5380]", async () => {
    vi.stubEnv("E2E_MEASURE_FROM", "witness");
    vi.spyOn(console, "log").mockImplementation(() => undefined);
    await expect(listedProjects(portfolioSaying("5 projets").page, 2, [1])).resolves.toBe(5);
  });
});
