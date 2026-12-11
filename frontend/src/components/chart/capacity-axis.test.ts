// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { CAPACITY_FAR_RATIO, LOAD_HEADROOM, capacityAxis } from "./capacity-axis";

describe("the axis of a chart of load [US-4330]", () => {
  it("is bound a little above the tallest bar when the capacity is far above it", () => {
    const axis = capacityAxis(["1900.00", "22189.02"], "1360666.67");
    expect(axis).toEqual({ far: true, max: 22189.02 * LOAD_HEADROOM });
  });

  it("reaches the capacity when it is not far, and the tallest bar when higher", () => {
    const axis = capacityAxis(["100", "250"], "1000");
    expect(axis.far).toBe(false);
    const max = axis.max as (range: { max: number }) => number;
    expect(max({ max: 250 })).toBe(1000);
    expect(max({ max: 2000 })).toBe(2000);
  });

  it("switches at the named ratio: at it, the capacity is drawn; above it, said by a label", () => {
    const peak = 1000;
    expect(capacityAxis([String(peak)], String(peak * CAPACITY_FAR_RATIO)).far).toBe(false);
    expect(capacityAxis([String(peak)], String(peak * CAPACITY_FAR_RATIO + 1)).far).toBe(true);
  });

  it("leaves the axis to the chart without a capacity, and draws the capacity without a load", () => {
    expect(capacityAxis(["10"], undefined)).toEqual({ far: false, max: undefined });
    expect(capacityAxis([], "500").far).toBe(false);
  });
});
