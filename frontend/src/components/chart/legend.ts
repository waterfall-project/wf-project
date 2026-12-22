// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The legend of the charts (`chart.tsx`): the textures of the bars, which its marks must be tall
 * enough to show with the patterns (WF-IHM-0070), how it looks, and the room its lines take above
 * the plot — with the measure of a text, which the head of an exported image shares.
 */
import type { LegendComponentOption } from "echarts/components";

import type { ChartOption, ChartPalette } from "./chart";

/**
 * How the symbols of the bars are laid out, turn after turn, once the four have all been taken:
 * small dots apart, then symbols that touch in bands, then a chequerboard of large ones. Another
 * layout, not a rotation: turned, a circle is the same, and a square passes for a diamond.
 */
export const BAR_TEXTURES: readonly {
  readonly symbolSize: number;
  readonly dashArrayX?: (number | number[])[];
  readonly dashArrayY?: number[];
}[] = [
  { symbolSize: 0.6 },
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
 * The height of the mark of a series in a legend with the patterns, in pixels: two periods of the
 * taller texture of the first two turns of the symbols (`BAR_TEXTURES`), the period of a texture
 * being its dashes and gaps in height. A smaller mark shows only shards of its pattern (#7172).
 */
const PATTERN_MARK_HEIGHT =
  2 *
  Math.max(
    ...BAR_TEXTURES.slice(0, 2).map(({ dashArrayY = DECAL_DASHES }) =>
      dashArrayY.reduce((sum, length) => sum + length, 0),
    ),
  );

/**
 * The measures of a legend with the patterns, in pixels: the width of a mark, the gap ECharts
 * leaves between a mark and its name, that between two entries, across and down, the padding it
 * gives a legend, the size of its letters, the room kept under it, where an axis writes its top
 * value — what a plot 48 pixels down leaves under one line of marks —, and the room an axis of
 * values that bears a name, written above its top value, takes besides.
 */
const PATTERN_LEGEND = {
  markWidth: 22,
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
 * pattern, a curve with its symbol, large enough to be told apart.
 */
export function legendLook(palette: ChartPalette): LegendComponentOption {
  const entry = palette.patterns
    ? { itemWidth: PATTERN_LEGEND.markWidth, itemHeight: PATTERN_MARK_HEIGHT }
    : { icon: "circle", itemWidth: 10, itemHeight: 10 };
  return { left: 0, itemGap: PATTERN_LEGEND.itemGap, textStyle: { color: palette.text }, ...entry };
}

/** The lines the entries of a legend take in a width, laid one after another as ECharts does. */
function legendLines(
  entries: NonNullable<LegendComponentOption["data"]>,
  font: string,
  widest: number,
): number {
  const { markWidth, textGap, itemGap, textSize } = PATTERN_LEGEND;
  const measure = measureIn(font, textSize);
  let lines = 1;
  let x = 0;
  for (const entry of entries) {
    const name = typeof entry === "string" ? entry : (entry.name ?? "");
    const item = markWidth + textGap + measure(name);
    if (x > 0 && x + item > widest) {
      lines += 1;
      x = 0;
    }
    x += item + itemGap;
  }
  return lines;
}

/**
 * The plot of an option with the patterns, moved down under its legend: the marks are taller, and
 * the legend takes as many lines as its names need in the width of the drawing, which a margin
 * written once cannot foresee. The margin the option gives stays when it is enough; a legend with
 * marks of its own size keeps the margin its chart computed.
 */
export function plotUnderLegend(
  { legend, grid, yAxis }: ChartOption,
  palette: ChartPalette,
  width: number,
): Pick<ChartOption, "grid"> {
  if (
    !palette.patterns ||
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
  const { itemGap, padding, room, nameRoom } = PATTERN_LEGEND;
  const named = [yAxis ?? []].flat().some((axis) => "name" in axis);
  const lines = legendLines(legend.data ?? [], palette.font, width - 2 * padding);
  const foot = 2 * padding + lines * PATTERN_MARK_HEIGHT + (lines - 1) * itemGap;
  return { grid: { ...grid, top: Math.max(grid.top, foot + room + (named ? nameRoom : 0)) } };
}
