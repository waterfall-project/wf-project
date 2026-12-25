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

/**
 * What the module keeps at most beyond what ECharts draws, for each line of a legend, in pixels:
 * it counts the whole mark of a curve and an outline on both its sides, 16 pixels, where ECharts
 * lays out its symbol, 80 % of the mark, 11.2. A line counted and not drawn adds a whole line and
 * a gap, 32 pixels at least, which this bound refuses at every width.
 */
const SPARE_PER_LINE = 5;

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
    getContentGroup(): { children(): { y: number }[] };
  };
}

/**
 * Where ECharts ends the legend of an option of this width, on how many lines it lays it, and where
 * the plot starts.
 */
function laidOut(option: ChartOption, width: number, palette = PALETTE) {
  const chart = init(null, null, { renderer: "svg", ssr: true, width, height: 400 });
  const shown = presented(option, palette, width);
  chart.setOption({ ...shown, animation: false });
  const laid = chart as unknown as Laid;
  const view = laid.getViewOfComponentModel(laid.getModel().getComponent("legend"));
  const { group } = view;
  const lines = new Set(
    view
      .getContentGroup()
      .children()
      .map(({ y }) => y),
  ).size;
  const box = group.getBoundingRect();
  chart.dispose();
  const foot = group.y + box.y + box.height;
  return { foot, lines, top: (shown.grid as { top: number }).top };
}

/** An option of one series a name, drawn by `drawn`, its legend and its plot as a chart's. */
function option(drawn: typeof bars | typeof curve, palette = PALETTE): ChartOption {
  return {
    textStyle: { fontFamily: PALETTE.font },
    legend: { top: 0, data: ROLES },
    xAxis: { type: "category", data: ["a"] },
    yAxis: { type: "value" },
    // No margin of its own: the one read is the one computed under the legend.
    grid: { top: 0 },
    series: ROLES.map((name, rank) => ({
      name,
      ...(drawn === bars ? bars(palette, rank) : curve(palette, rank, [["a", "1"]])),
    })),
  };
}

beforeAll(() => {
  // The estimate the module falls back to where the document paints no text (`measureIn`); ECharts
  // takes the height of a line of text from the width of "国", which a browser draws as wide as its
  // letters are tall.
  setPlatformAPI({
    measureText: (text, font) => {
      const size = Number(/([\d.]+)px/.exec(font ?? "")?.[1] ?? 12);
      return { width: text === "国" ? size : text.length * size * 0.6 };
    },
  });
});

describe("the plot under the legend, as ECharts lays it out", () => {
  const widths = Array.from({ length: 1161 }, (_, rank) => 240 + rank);

  // aucune exigence : la place du tracé sous la légende des motifs, détail de réalisation que le
  // Vérif de WF-IHM-0070, l'identification des séries, ne demande pas.
  it.each([
    ["bars", bars],
    ["curves", curve],
  ] as const)(
    "keeps the legend of %s above the plot at every width, 771 px among them",
    (_, drawn) => {
      const shown = option(drawn);
      const gaps = widths.map((width) => {
        const { foot, top, lines } = laidOut(shown, width);
        return { width, gap: top - foot, lines };
      });
      expect(widths).toContain(771);
      expect(gaps.filter(({ gap }) => gap < ROOM)).toEqual([]);
      expect(gaps.filter(({ gap, lines }) => gap > ROOM + lines * SPARE_PER_LINE)).toEqual([]);
    },
  );

  it.each([
    ["bars", bars],
    ["curves", curve],
  ] as const)(
    "keeps the legend of the dots of %s above the plot at every width where it wraps (#7200) [WF-CMP-0010-A]",
    (_, drawn) => {
      const palette = { ...PALETTE, patterns: false };
      const shown = option(drawn, palette);
      // A legend of one line keeps the margin of its chart, none here: only the wrapped are read.
      const gaps = widths
        .map((width) => ({ width, ...laidOut(shown, width, palette) }))
        .filter(({ lines }) => lines > 1)
        .map(({ width, foot, top, lines }) => ({ width, gap: top - foot, lines }));
      expect(gaps.length).toBeGreaterThan(500);
      expect(gaps.filter(({ gap }) => gap < ROOM)).toEqual([]);
      expect(gaps.filter(({ gap, lines }) => gap > ROOM + lines * SPARE_PER_LINE)).toEqual([]);
    },
  );
});
