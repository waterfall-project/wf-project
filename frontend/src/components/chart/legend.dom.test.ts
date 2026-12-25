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

/**
 * The widths the legend is held at, from 240 to 1400 px, in bands of a case each: a chart laid out
 * at every one of them in a single case overran the time of a test on a slow runner (#7430).
 */
const BANDS = [
  [240, 433],
  [434, 627],
  [628, 821],
  [822, 1014],
  [1015, 1207],
  [1208, 1400],
] as const;

/** Every width of a band, its two ends included. */
function widthsOf(from: number, to: number): number[] {
  return Array.from({ length: to - from + 1 }, (_, rank) => from + rank);
}

/** A case for each drawing on each band. */
const CASES = (
  [
    ["bars", bars],
    ["curves", curve],
  ] as const
).flatMap(([name, drawn]) => BANDS.map(([from, to]) => [name, from, to, drawn] as const));

describe("the plot under the legend, as ECharts lays it out", () => {
  it("is held at every width from 240 to 1400 px, 771 among them, by the bands [US-5560]", () => {
    expect(BANDS.flatMap(([from, to]) => widthsOf(from, to))).toEqual(
      Array.from({ length: 1161 }, (_, rank) => 240 + rank),
    );
  });

  it.each(CASES)(
    "keeps the legend of %s above the plot at every width from %i to %i px [WF-CMP-0010-A]",
    (_, from, to, drawn) => {
      const shown = option(drawn);
      const gaps = widthsOf(from, to).map((width) => {
        const { foot, top, lines } = laidOut(shown, width);
        return { width, gap: top - foot, lines };
      });
      expect(gaps.filter(({ gap }) => gap < ROOM)).toEqual([]);
      expect(gaps.filter(({ gap, lines }) => gap > ROOM + lines * SPARE_PER_LINE)).toEqual([]);
    },
  );

  it.each(CASES)(
    "keeps the legend of the dots of %s above the plot where it wraps, from %i to %i px (#7200) [WF-CMP-0010-A]",
    (_, from, to, drawn) => {
      const palette = { ...PALETTE, patterns: false };
      const shown = option(drawn, palette);
      const widths = widthsOf(from, to);
      // A legend of one line keeps the margin of its chart, none here: only the wrapped are read.
      const gaps = widths
        .map((width) => ({ width, ...laidOut(shown, width, palette) }))
        .filter(({ lines }) => lines > 1)
        .map(({ width, foot, top, lines }) => ({ width, gap: top - foot, lines }));
      // Most widths of each band wrap: no band passes on an empty reading.
      expect(gaps.length).toBeGreaterThan(widths.length / 2);
      expect(gaps.filter(({ gap }) => gap < ROOM)).toEqual([]);
      expect(gaps.filter(({ gap, lines }) => gap > ROOM + lines * SPARE_PER_LINE)).toEqual([]);
    },
  );
});
