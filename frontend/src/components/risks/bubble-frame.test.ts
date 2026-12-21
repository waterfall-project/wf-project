// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { bandHeight, GRID, opportunityLargest } from "./bubble-frame";

describe("the frame of the bubble chart of the risks [US-4820]", () => {
  it("puts the top of the plot under the three lines of the legend [US-4820]", () => {
    // The padding (5), three lines of 16, two gaps of 6, and 5 under the legend.
    expect(GRID.top).toBe(70);
  });

  it("gives the band of the opportunities its height in the least room, by the levels [US-4820]", () => {
    // 288 less the margins (70 and 44) is 174 of plot, shared by 4.8 units, the band taking 0.6.
    expect(bandHeight(4)).toBeCloseTo(21.75);
    expect(bandHeight()).toBe(bandHeight(4));
    // 174 shared by 2.8 units: fewer levels, a higher band.
    expect(bandHeight(2)).toBeCloseTo((174 * 0.6) / 2.8);
  });

  it("keeps the largest bubble of an opportunity 2 pixels inside its band on each side [US-4820]", () => {
    expect(opportunityLargest(4)).toBe(17);
  });
});
