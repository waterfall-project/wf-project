// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { bandHeight, GRID, opportunityLargest, ROOM } from "./bubble-frame";

describe("the frame of the bubble chart of the risks [US-4820]", () => {
  it("gives the band of the opportunities its height in the least room, by the levels [US-4820]", () => {
    // The plot is what the margins leave of the room, shared by 4.8 units, the band taking 0.6.
    const plot = ROOM.height - GRID.top - GRID.bottom;
    expect(bandHeight(4)).toBeCloseTo((plot * 0.6) / 4.8);
    expect(bandHeight()).toBe(bandHeight(4));
    // Fewer levels, a higher band: 2.8 units.
    expect(bandHeight(2)).toBeCloseTo((plot * 0.6) / 2.8);
  });

  it("keeps the largest bubble of an opportunity 2 pixels inside its band on each side [US-4820]", () => {
    expect(opportunityLargest(4)).toBe(17);
  });
});
