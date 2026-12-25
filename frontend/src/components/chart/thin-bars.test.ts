// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The width `barWidthOf` computes for the bars of an axis of time, held against what ECharts lays
 * out, over forty months at the widths of a drawing.
 */
import { init } from "echarts/core";
import { describe, expect, it } from "vitest";

import { bars, type ChartOption, type ChartPalette, presented, timeAxis } from "./chart";
import { barWidthOf, THIN_BAR } from "./thin-bars";

const PALETTE: ChartPalette = {
  series: ["rgb(1, 1, 1)"],
  text: "rgb(3, 3, 3)",
  mark: "rgb(4, 4, 4)",
  axis: "rgb(5, 5, 5)",
  grid: "rgb(6, 6, 6)",
  background: "rgb(7, 7, 7)",
  card: "rgb(8, 8, 8)",
  zones: { nominal: "nominal", watch: "watch", alert: "alert" },
  font: "sans-serif",
  patterns: false,
};

const MONTHS = Array.from({ length: 40 }, (_, rank) => new Date(Date.UTC(2026, rank, 1)));

const OPTION: ChartOption = {
  useUTC: true,
  grid: { left: 56, right: 24, top: 48, bottom: 32 },
  xAxis: timeAxis(
    PALETTE,
    "fr",
    MONTHS.map((month) => month.toISOString()),
    true,
  ),
  yAxis: { type: "value" },
  series: [{ ...bars(PALETTE, 0), data: MONTHS.map((month) => [month.toISOString(), "10"]) }],
};

/** The width ECharts draws the first bar of an option at, in a drawing of the width given. */
function drawnWidth(width: number): number {
  const chart = init(null, null, { renderer: "svg", ssr: true, width, height: 300 });
  chart.setOption({ ...OPTION, animation: false });
  const laid = chart as unknown as {
    getModel(): {
      getSeriesByIndex(rank: number): {
        getData(): { getItemLayout(at: number): { width: number } };
      };
    };
  };
  const drawn = Math.abs(laid.getModel().getSeriesByIndex(0).getData().getItemLayout(1).width);
  chart.dispose();
  return drawn;
}

describe("the width of the bars of an axis of time (#7202)", () => {
  // aucune exigence : la justesse du calcul de la largeur, détail de réalisation ; ce que
  // l'écran en fait est éprouvé plus bas.
  it.each([294, 360, 600, 1000, 1280])(
    "is that ECharts lays out, within a tenth, at %i px",
    (width) => {
      const computed = barWidthOf(OPTION, width) ?? 0;
      const drawn = drawnWidth(width);
      expect(Math.abs(computed - drawn)).toBeLessThanOrEqual(drawn / 10);
      expect(computed < THIN_BAR).toBe(drawn < THIN_BAR);
    },
  );
});

describe("the outline of thin bars (#7202)", () => {
  /** An option of three months of bars over a year of axis, drawn at a width. */
  function barred(width: number, patterns: boolean, months = 3) {
    const at = (month: number) => Date.UTC(2026, month, 1);
    const option = presented(
      {
        grid: { left: 56, right: 24, top: 48 },
        xAxis: { type: "time", min: at(0), max: at(40) },
        series: [
          {
            ...bars({ ...PALETTE, patterns }, 0),
            data: Array.from({ length: months }, (_, rank) => [at(rank), "1"]),
          },
          { type: "line", data: [[at(0), "1"]] },
        ],
      },
      { ...PALETTE, patterns },
      width,
    );
    return option.series as { type: string; itemStyle?: { borderWidth?: number } }[];
  }

  it.each([false, true])(
    "leaves out the outline of bars too thin for it, over forty months at 360 points, and keeps it on wide ones, patterns: %s (#7202) [WF-CMP-0010-A]",
    (patterns) => {
      expect(barred(294, patterns)[0]?.itemStyle?.borderWidth).toBe(0);
      expect(barred(1280, patterns)[0]?.itemStyle?.borderWidth).toBe(1);
      // A series of another kind is left as it is.
      expect(barred(294, patterns)[1]?.itemStyle).toBeUndefined();
      // A single month, or no width: nothing to judge the bar by.
      expect(barred(294, patterns, 1)[0]?.itemStyle?.borderWidth).toBe(1);
      expect(barred(0, patterns)[0]?.itemStyle?.borderWidth).toBe(1);
    },
  );
});
