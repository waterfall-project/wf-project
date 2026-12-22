// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The bars of a chart too narrow for the thread of the colour of the page that parts them: over an
 * axis of time of some forty months in a window of 360 points, a bar is under three pixels wide,
 * and the thread erases it (#7202, WF-CMP-0010).
 */
import type { ChartOption } from "./chart";

type Series = Extract<ChartOption["series"], readonly unknown[]>[number];

/** The width of a bar, in pixels, below which it is drawn without its outline. */
export const THIN_BAR = 8;

/** The widest a bar is drawn, and the share of the room of its month it takes (`bars`). */
export const BAR_MAX_WIDTH = 28;
export const BAR_SHARE = 0.5;

/** The instants the bars of a series are drawn at, as their points say them. */
function instantsOf(data: unknown): number[] {
  return Array.isArray(data)
    ? data.flatMap((point: unknown) => {
        const [at] = Array.isArray(point) ? (point as unknown[]) : [];
        const instant = typeof at === "string" ? Date.parse(at) : at;
        return typeof instant === "number" && Number.isFinite(instant) ? [instant] : [];
      })
    : [];
}

/**
 * The width of the bars of an option in a drawing of the width given, on its axis of time between
 * its bounds (`timeAxis`): the share of the room between its two closest instants. None without
 * such an axis, or with a single instant, whose bar is wide.
 */
export function barWidthOf(
  { grid, xAxis, series }: ChartOption,
  width: number,
): number | undefined {
  if (grid === undefined || Array.isArray(grid) || xAxis === undefined || Array.isArray(xAxis)) {
    return undefined;
  }
  const { left, right } = grid;
  const { min, max } = xAxis as { readonly min?: unknown; readonly max?: unknown };
  if (
    typeof left !== "number" ||
    typeof right !== "number" ||
    typeof min !== "number" ||
    typeof max !== "number"
  ) {
    return undefined;
  }
  const instants = [series ?? []]
    .flat()
    .flatMap((each) => (each.type === "bar" ? instantsOf(each.data) : []));
  const sorted = [...new Set(instants)].sort((one, other) => one - other);
  const gaps = sorted.slice(1).map((instant, rank) => instant - (sorted[rank] ?? instant));
  if (gaps.length === 0 || max <= min || width <= left + right) {
    return undefined;
  }
  const room = ((width - left - right) * Math.min(...gaps)) / (max - min);
  return Math.min(BAR_MAX_WIDTH, room * BAR_SHARE);
}

/** A series of bars without its outline; a series of another kind as it is. */
function thinned(series: Series): Series {
  if (series.type !== "bar") {
    return series;
  }
  const drawn: { readonly itemStyle?: object } = series;
  // Assigned, not spread: the union of the series marks the `itemStyle` of another deprecated.
  return Object.assign({}, series, { itemStyle: { ...drawn.itemStyle, borderWidth: 0 } });
}

/** The series of an option whose bars are thinner than `THIN_BAR`, drawn without their outline. */
export function thinnedBars(option: ChartOption, width: number): Pick<ChartOption, "series"> {
  const barWidth = barWidthOf(option, width);
  return barWidth === undefined || barWidth >= THIN_BAR
    ? {}
    : { series: [option.series ?? []].flat().map(thinned) };
}
