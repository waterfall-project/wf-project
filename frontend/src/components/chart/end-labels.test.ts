// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { ChartOption } from "./chart";
import { boundedEndLabels, END_LABEL_HEIGHT, placedAbove } from "./end-labels";

/** Three curves named at their end: their last drawn point is the height it is drawn at. */
function option(...heights: number[]): ChartOption {
  return {
    grid: { top: 80, bottom: 32 },
    series: heights.map((height) => ({
      type: "line" as const,
      endLabel: { show: true },
      labelLayout: { moveOverlap: "shiftY" as const },
      data: [
        ["a", "0"],
        ["b", String(height)],
        ["c", "-"],
      ],
    })),
  };
}

/** The option bounded in a drawing 332 pixels tall, whose floor is at 300. */
function bounded(of: ChartOption) {
  return boundedEndLabels(
    of,
    () => 332,
    ([, value]) => [0, Number(value)],
  );
}

/** How each series of an option lays its name out. */
function layouts({ series }: ChartOption) {
  return [series ?? []].flat().map((each) => (each as { labelLayout: unknown }).labelLayout);
}

// aucune exigence : la place des noms en bout de courbe (US-4850e), dont aucune US n'écrit de
// critère.
describe("the names at the end of the curves (#7203)", () => {
  it("holds above the floor of the plot, apart, the names ECharts would move under it", () => {
    // The floor is at 300: two curves end on it, a third far above.
    expect(layouts(bounded(option(300, 300, 100)))).toEqual([{ dy: -24 }, { dy: -8 }, { dy: 0 }]);
    expect(placedAbove([300, 300, 100], 300)).toEqual([300 - 24, 300 - 8, 100]);
  });

  it.each([20, 30])(
    "tightens %i names that do not fit under the floor, all of them inside the plot",
    (count) => {
      // The floor is at 300 and the top of the plot at 80: 14 names fit apart, no more.
      const heights = Array.from({ length: count }, (_, rank) => 300 - rank);
      const moved = layouts(bounded(option(...heights))) as { dy: number }[];
      const centres = heights.map((height, rank) => height + (moved[rank]?.dy ?? 0));
      expect(Math.min(...centres)).toBeGreaterThanOrEqual(80 - 1e-9);
      expect(Math.max(...centres)).toBeLessThanOrEqual(300 - END_LABEL_HEIGHT / 2);
      // Tightened evenly, in the order of their curves: one same step between two neighbours, the
      // whole room divided among them. Under the height of a line, two names overlap in part.
      const apart = [...centres]
        .reverse()
        .map((centre, rank, all) => centre - (all[rank - 1] ?? 0));
      const step = (300 - END_LABEL_HEIGHT / 2 - 80) / (count - 1);
      expect(step).toBeLessThan(END_LABEL_HEIGHT);
      for (const each of apart.slice(1)) {
        expect(each).toBeCloseTo(step);
      }
    },
  );

  it("leaves the names to ECharts when none would pass the floor", () => {
    const high = option(100, 100, 300 - END_LABEL_HEIGHT);
    expect(bounded(high)).toBe(high);
    // Nor anything of a chart without a name at the end of a curve, whose size it does not ask.
    const none: ChartOption = { grid: { bottom: 32 }, series: [{ type: "bar", data: [] }] };
    expect(
      boundedEndLabels(
        none,
        () => {
          throw new Error("asked");
        },
        () => [0, 0],
      ),
    ).toBe(none);
  });
});
