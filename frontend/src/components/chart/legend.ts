// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The legend of the charts (`chart.tsx`): the patterns of the bars, which its marks must be tall
 * enough to show (WF-IHM-0070), how it looks, and the room its lines take above the plot — with
 * the measure of a text, which the head of an exported image shares.
 */
import type { LegendComponentOption } from "echarts/components";

import type { ChartOption, ChartPalette } from "./chart";

/** A pattern of a bar: the symbol ECharts repeats, how it lays it out, and how it turns it. */
export interface BarDecal {
  readonly symbol: string;
  readonly symbolSize: number;
  readonly dashArrayX?: (number | number[])[];
  readonly dashArrayY?: number[];
  readonly rotation?: number;
}

/** The symbols of the bars, which the curves of the same ranks bear on their points. */
const BAR_SYMBOLS = ["circle", "triangle", "rect"] as const;

/**
 * How those symbols are laid out, turn after turn, once all have been taken: apart, then touching
 * in bands, then in a chequerboard of large ones. Another layout, not a rotation: turned, a circle
 * is the same, and a square passes for a diamond. The first are a few pixels wide at least, or a
 * circle, a triangle and a square could not be told apart in grey (#7199).
 */
const BAR_LAYOUTS = [
  { symbolSize: 0.8, dashArrayX: [6, 3], dashArrayY: [6, 4] },
  { symbolSize: 0.8, dashArrayX: [6, 0], dashArrayY: [6, 5] },
  {
    symbolSize: 0.8,
    dashArrayX: [
      [7, 7],
      [0, 7, 7, 0],
    ],
    dashArrayY: [7, 0],
  },
];

/** A line across the whole bar, turned to hatch it. */
const HATCH = { symbol: "rect", symbolSize: 1, dashArrayX: [1, 0] };

/**
 * The fourth rank of each turn is hatched rather than marked with a fourth symbol: a diamond of a
 * few pixels is a circle (#7199). One way, then the other, then upright.
 */
const BAR_HATCHES: readonly BarDecal[] = [
  { ...HATCH, dashArrayY: [2, 4], rotation: Math.PI / 4 },
  { ...HATCH, dashArrayY: [4, 3], rotation: -Math.PI / 4 },
  { ...HATCH, dashArrayY: [2, 5], rotation: Math.PI / 2 },
];

/** The patterns of the bars by the rank of their series, after which they start again. */
export const BAR_DECALS: readonly BarDecal[] = BAR_LAYOUTS.flatMap((layout, turn) => [
  ...BAR_SYMBOLS.map((symbol) => ({ symbol, ...layout })),
  ...BAR_HATCHES.slice(turn, turn + 1),
]);

/** How wide a text is written in a font: measured by a canvas, estimated without one. */
export type Measure = (text: string) => number;

/**
 * The measure of a text in the font of the page at a size: that of a canvas of the browser; an
 * estimate by the number of its letters where the document paints none.
 */
export function measureIn(font: string, size: number): Measure {
  const context = document.createElement("canvas").getContext("2d");
  if (context === null) {
    return (text) => text.length * size * 0.6;
  }
  context.font = `${String(size)}px ${font}`;
  return (text) => context.measureText(text).width;
}

/** The dashes and gaps of a decal that gives none of its own, as ECharts draws it. */
const DECAL_DASHES = [5, 5];

/**
 * The period of a pattern in height, in pixels, the height of the tile ECharts repeats it in: its
 * dashes and gaps, once for each row of dashes across when `dashArrayX` lists several.
 */
function periodOf({ dashArrayX, dashArrayY = DECAL_DASHES }: BarDecal): number {
  const rows = dashArrayX?.some((row) => Array.isArray(row)) === true ? dashArrayX.length : 1;
  return rows * dashArrayY.reduce((sum, length) => sum + length, 0);
}

/**
 * The height of the mark of a series in a legend with the patterns, in pixels: two periods of the
 * tallest pattern of the bars (`BAR_DECALS`). A smaller mark shows only shards of its pattern
 * (#7172).
 */
const PATTERN_MARK_HEIGHT = 2 * Math.max(...BAR_DECALS.map(periodOf));

/**
 * The height of the mark of a curve in a legend with the patterns, in pixels: ECharts draws its
 * symbol 80 % of it, over its line. A taller one would hide the line, whose stroke, dashed or
 * dotted, tells apart two curves of one symbol and one colour.
 */
const CURVE_MARK_HEIGHT = 14;

/** The height of the marks of a legend with the patterns, by the series of its chart. */
function markHeightOf(series: ChartOption["series"]): number {
  const textured = [series ?? []].flat().some(({ type }) => type === "bar");
  return textured ? PATTERN_MARK_HEIGHT : CURVE_MARK_HEIGHT;
}

/**
 * The measures of a legend, in pixels: the width of a mark with the patterns and the size of the
 * dot without them, what the outline of a bar adds on each side of its mark (ECharts draws it 2
 * pixels wide, half of it outside; the mark of a curve has less of it, and is given the same room),
 * the gap ECharts leaves between a mark and its name, that between two entries, across and down,
 * the padding it gives a legend, the size of its letters, the room kept under it, where an axis
 * writes its top value, and the room an axis of values that bears a name, written above its top
 * value, takes besides, within the band its chart keeps there if any (`plotBand`).
 */
const LEGEND = {
  markWidth: 22,
  dotSize: 10,
  outline: 1,
  textGap: 5,
  itemGap: 16,
  padding: 5,
  textSize: 12,
  room: 16,
  nameRoom: 12,
} as const;

/**
 * How a legend looks: at the top left, its names in the colour of the text; an entry a dot of the
 * colour of its series — or, with the patterns, the mark the series is drawn with, a bar with its
 * pattern, a curve with its symbol, large enough to be told apart, tall for the pattern of a bar.
 */
export function legendLook(
  palette: ChartPalette,
  series: ChartOption["series"],
): LegendComponentOption {
  const entry = palette.patterns
    ? { itemWidth: LEGEND.markWidth, itemHeight: markHeightOf(series) }
    : { icon: "circle", itemWidth: LEGEND.dotSize, itemHeight: LEGEND.dotSize };
  return { left: 0, itemGap: LEGEND.itemGap, textStyle: { color: palette.text }, ...entry };
}

/** The lines the entries of a legend take in a width, laid one after another as ECharts does. */
function legendLines(
  entries: NonNullable<LegendComponentOption["data"]>,
  font: string,
  widest: number,
  markWidth: number,
  outline: number,
): number {
  const { textGap, itemGap, textSize } = LEGEND;
  const measure = measureIn(font, textSize);
  let lines = 1;
  let x = 0;
  for (const entry of entries) {
    const name = typeof entry === "string" ? entry : (entry.name ?? "");
    // The name starts after the mark: the outline widens an entry on its left only.
    const item = outline + markWidth + textGap + measure(name);
    if (x > 0 && x + item > widest) {
      lines += 1;
      x = 0;
    }
    x += item + itemGap;
  }
  return lines;
}

/**
 * The room a legend and what an option writes over its plot take, in a drawing of the width given;
 * none without the patterns for a legend of one line, which keeps the margin its chart wrote for
 * it.
 */
function roomUnder(
  entries: NonNullable<LegendComponentOption["data"]>,
  { yAxis, series, plotBand = 0 }: ChartOption,
  { patterns, font }: ChartPalette,
  width: number,
): number | undefined {
  const { markWidth, dotSize, outline, textSize, itemGap, padding, room, nameRoom } = LEGEND;
  // ECharts outlines the mark of a bar, and with the patterns that of a curve; not its plain dot.
  const barred = [series ?? []].flat().some(({ type }) => type === "bar");
  const edge = patterns || barred ? outline : 0;
  const mark = patterns ? markWidth : dotSize;
  const lines = legendLines(entries, font, width - 2 * padding, mark, edge);
  if (!patterns && lines === 1) {
    return undefined;
  }
  const named = [yAxis ?? []].flat().some((axis) => "name" in axis);
  // A line is as tall as its mark and its outline, or as its letters.
  const line = Math.max((patterns ? markHeightOf(series) : dotSize) + 2 * edge, textSize);
  const foot = 2 * padding + lines * line + (lines - 1) * itemGap;
  // Both are written on the plot, side by side: the taller holds the other.
  return foot + room + Math.max(named ? nameRoom : 0, plotBand);
}

/**
 * The plot of an option moved down under its legend: the legend takes as many lines as its names
 * need in the width of the drawing, which a margin written once cannot foresee — taller lines with
 * the patterns, whose marks are larger. The margin the option gives stays when it is enough, and
 * the band it keeps for itself under the legend (`plotBand`) is kept under its last line; a legend
 * with marks of its own size keeps the margin its chart computed.
 */
export function plotUnderLegend(
  option: ChartOption,
  palette: ChartPalette,
  width: number,
): Pick<ChartOption, "grid"> {
  const { legend, grid } = option;
  if (
    width <= 0 ||
    legend === undefined ||
    Array.isArray(legend) ||
    legend.itemHeight !== undefined ||
    grid === undefined ||
    Array.isArray(grid) ||
    typeof grid.top !== "number"
  ) {
    return {};
  }
  const under = roomUnder(legend.data ?? [], option, palette, width);
  return under === undefined ? {} : { grid: { ...grid, top: Math.max(grid.top, under) } };
}

/** The margin above the plot of an option, when it says it in pixels. */
function marginOf({ grid }: ChartOption): number {
  return grid === undefined || Array.isArray(grid) || typeof grid.top !== "number" ? 0 : grid.top;
}

/**
 * What the legend adds to the margin an option declares, once presented (`plotUnderLegend`): the
 * screen makes its drawing that much taller, so that the plot keeps the height it was written for,
 * however many lines the legend takes (WF-CMP-0010).
 */
export function legendRoom(declared: ChartOption, shown: ChartOption): number {
  return marginOf(shown) - marginOf(declared);
}
