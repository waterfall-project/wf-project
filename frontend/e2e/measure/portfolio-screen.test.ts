// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The portfolio view the report of a version measures (`portfolio-screen.ts`): the states it asks,
 * and the number of projects under which the measure is refused.
 */
import { describe, expect, it } from "vitest";

import { readStates } from "../../src/components/portfolio/address";
import { PORTFOLIO_ADDRESS, portfolioShortfall } from "./portfolio-screen";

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
