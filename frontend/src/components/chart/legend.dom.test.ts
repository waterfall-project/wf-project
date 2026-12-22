// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The room `plotUnderLegend` keeps above the plot, held against what ECharts lays out: the legend
 * is drawn by ECharts itself, its texts measured as the module measures them.
 */
import { init, setPlatformAPI } from "echarts/core";
import { beforeAll, describe, expect, it } from "vitest";

import { bars, type ChartOption, type ChartPalette, curve, presented } from "./chart";

const PALETTE: ChartPalette = {
  series: ["rgb(1, 1, 1)", "rgb(2, 2, 2)"],
  text: "rgb(3, 3, 3)",
  mark: "rgb(4, 4, 4)",
  axis: "rgb(5, 5, 5)",
  grid: "rgb(6, 6, 6)",
  background: "rgb(7, 7, 7)",
  card: "rgb(8, 8, 8)",
  zones: { nominal: "nominal", watch: "watch", alert: "alert" },
  font: "sans-serif",
  patterns: true,
};

/** The room kept between the foot of a legend and the plot, where the top value is written. */
const ROOM = 16;

/** Eight roles whose legend ECharts wrapped, at 771 px, on a line the module did not count. */
const ROLES = [
  "Chargé d'études",
  "Ingénieur électricien",
  "Metteur en service",
  "Monteur câbleur",
  "Technicien de mise en service",
  "Ingénieur mécanicien",
  "Dessinateur projeteur",
  "Chef de projet",
];

/** The part of the legend view of ECharts the test reads, which its types leave out. */
interface Laid {
  getModel(): { getComponent(type: "legend"): unknown };
  getViewOfComponentModel(model: unknown): {
    group: { y: number; getBoundingRect(): { y: number; height: number } };
  };
}

/** Where ECharts ends the legend of an option of this width, and where the plot starts. */
function laidOut(option: ChartOption, width: number) {
  const chart = init(null, null, { renderer: "svg", ssr: true, width, height: 400 });
  const shown = presented(option, PALETTE, width);
  chart.setOption({ ...shown, animation: false });
  const laid = chart as unknown as Laid;
  const { group } = laid.getViewOfComponentModel(laid.getModel().getComponent("legend"));
  const box = group.getBoundingRect();
  chart.dispose();
  return { foot: group.y + box.y + box.height, top: (shown.grid as { top: number }).top };
}

/** An option of one series a name, drawn by `drawn`, its legend and its plot as a chart's. */
function option(drawn: typeof bars | typeof curve): ChartOption {
  return {
    textStyle: { fontFamily: PALETTE.font },
    legend: { top: 0, data: ROLES },
    xAxis: { type: "category", data: ["a"] },
    yAxis: { type: "value" },
    grid: { top: 48 },
    series: ROLES.map((name, rank) => ({
      name,
      ...(drawn === bars ? bars(PALETTE, rank) : curve(PALETTE, rank, [["a", "1"]])),
    })),
  };
}

beforeAll(() => {
  // The estimate the module falls back to where the document paints no text (`measureIn`).
  setPlatformAPI({
    measureText: (text, font) => ({
      width: text.length * Number(/([\d.]+)px/.exec(font ?? "")?.[1] ?? 12) * 0.6,
    }),
  });
});

describe("the plot under the legend of the patterns, as ECharts lays it out", () => {
  const widths = Array.from({ length: 1161 }, (_, rank) => 240 + rank);

  it.each([
    ["bars", bars],
    ["curves", curve],
  ] as const)(
    "keeps the legend of %s above the plot at every width, 771 px among them [WF-IHM-0070-A]",
    (_, drawn) => {
      const shown = option(drawn);
      const covered = widths.filter((width) => {
        const { foot, top } = laidOut(shown, width);
        return foot + ROOM > top;
      });
      expect(widths).toContain(771);
      expect(covered).toEqual([]);
    },
  );
});
