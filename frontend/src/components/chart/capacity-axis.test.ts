// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { CAPACITY_FAR_RATIO, LOAD_HEADROOM, capacityAxis } from "./capacity-axis";

describe("the axis of a chart of load [US-4330]", () => {
  it("is bound a little above the tallest bar when the capacity is far above it", () => {
    const axis = capacityAxis(["1900.00", "22189.02"], "1360666.67");
    expect(axis).toEqual({ far: true, max: 25000, interval: 5000 });
    expect(axis.max).toBeGreaterThanOrEqual(22189.02 * LOAD_HEADROOM);
  });

  it("reaches the capacity when it is not far, and the tallest bar when higher", () => {
    expect(capacityAxis(["100", "250"], "1000")).toEqual({ far: false, max: 1000, interval: 200 });
    expect(capacityAxis(["2000"], "1000")).toEqual({ far: false, max: 2000, interval: 500 });
  });

  // The capacity as the top, then the tallest bar: neither is a round figure (#7219).
  it.each([
    [["1135130.22"], "1148853.33"],
    [["1251492.64"], "1148853.33"],
    [["0.55"], "0.4"],
  ])("tops the axis of %s under %s on a graduation [US-5540]", (totals, capacity) => {
    const { max = 0, interval = 1 } = capacityAxis(totals, capacity);
    expect(max).toBeGreaterThanOrEqual(Math.max(Number(totals[0]), Number(capacity)));
    expect(max / interval).toBeCloseTo(Math.round(max / interval), 9);
    expect(String(max).replace(/[0.]+$/, "").length).toBeLessThanOrEqual(3);
  });

  it("switches at the named ratio: at it, the capacity is drawn; above it, said by a label", () => {
    const peak = 1000;
    expect(capacityAxis([String(peak)], String(peak * CAPACITY_FAR_RATIO)).far).toBe(false);
    expect(capacityAxis([String(peak)], String(peak * CAPACITY_FAR_RATIO + 1)).far).toBe(true);
  });

  it("leaves the axis to the chart without a capacity, and draws the capacity without a load", () => {
    expect(capacityAxis(["10"], undefined)).toEqual({ far: false });
    expect(capacityAxis([], "500")).toEqual({ far: false, max: 500, interval: 100 });
    expect(capacityAxis([], "0")).toEqual({ far: false });
  });
});
