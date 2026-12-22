// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The names at the end of the curves (`curve`), held above the floor of the plot (US-4850,
 * #7203): ECharts moves them apart within the whole drawing, so that the name of a curve ending on
 * the floor of the plot is written over the dates of the axis. Only where a name would pass the
 * floor are they placed here instead, apart and above it; anywhere else, ECharts lays them.
 */
import type { LineSeriesOption } from "echarts/charts";

import type { ChartOption } from "./chart";

/** The height of the line of a name at the end of a curve, in pixels (`curve`). */
export const END_LABEL_HEIGHT = 16;

/**
 * The centres of names apart from one another, in the order given: moved down from the highest, as
 * ECharts moves them, then, below the floor of the plot, held above it. Names too many to stand a
 * line apart between the ceiling and the floor are tightened evenly, as ECharts squeezes them:
 * they overlap, but none leaves the plot.
 */
export function placedAbove(
  centres: readonly number[],
  floor: number,
  ceiling = END_LABEL_HEIGHT / 2,
): number[] {
  const bottom = floor - END_LABEL_HEIGHT / 2;
  const gaps = Math.max(centres.length - 1, 1);
  const pitch = Math.min(END_LABEL_HEIGHT, (bottom - ceiling) / gaps);
  const order = centres
    .map((_, rank) => rank)
    .sort((a, b) => (centres[a] ?? 0) - (centres[b] ?? 0));
  const placed = [...centres];
  let next = ceiling;
  for (const rank of order) {
    placed[rank] = Math.max(centres[rank] ?? 0, next);
    next = placed[rank] + pitch;
  }
  let last = bottom;
  for (const rank of order.reverse()) {
    placed[rank] = Math.min(placed[rank] ?? 0, last);
    last = placed[rank] - pitch;
  }
  return placed;
}

/** Whether a name centred at each of these heights, moved apart downwards, would pass the floor. */
function passes(centres: readonly number[], floor: number): boolean {
  let next = -Infinity;
  for (const centre of [...centres].sort((a, b) => a - b)) {
    next = Math.max(centre, next) + END_LABEL_HEIGHT;
  }
  // The last name ends half a line under its centre, a line before the next one.
  return next - END_LABEL_HEIGHT / 2 > floor;
}

/** The position and value of the last point a curve draws, the one its name stands at. */
function endOf({ data = [] }: LineSeriesOption): [string, string] | undefined {
  return data
    .map((point) => (Array.isArray(point) ? point : (point as { value?: unknown }).value))
    .findLast((point): point is [string, string] => Array.isArray(point) && point[1] !== "-");
}

/** Whether a series of an option is named at its end. */
export function namedAtItsEnd(series: unknown): boolean {
  return (series as LineSeriesOption).endLabel?.show === true;
}

/**
 * An option whose names at the end of the curves stay above the floor of the plot, given how tall
 * the chart that drew it is and where it puts each point (`pixelOf`, its position in pixels); the
 * option itself when none would pass it.
 */
export function boundedEndLabels(
  option: ChartOption,
  height: () => number,
  pixelOf: (point: [string, string]) => unknown,
): ChartOption {
  const { grid } = option;
  if (grid === undefined || Array.isArray(grid) || typeof grid.bottom !== "number") {
    return option;
  }
  const series = [option.series ?? []].flat();
  const ends = series.flatMap((each, index) => {
    const point = namedAtItsEnd(each) ? endOf(each as LineSeriesOption) : undefined;
    const at = point === undefined ? undefined : pixelOf(point);
    return Array.isArray(at) && typeof at[1] === "number" && isFinite(at[1])
      ? [{ index, centre: at[1] }]
      : [];
  });
  if (ends.length === 0) {
    return option;
  }
  const floor = height() - grid.bottom;
  const centres = ends.map((end) => end.centre);
  if (!passes(centres, floor)) {
    return option;
  }
  // A name at the top of the plot stands on its edge: none is placed higher.
  const ceiling = typeof grid.top === "number" ? grid.top : undefined;
  const placed = placedAbove(centres, floor, ceiling);
  const moved = new Map(
    ends.map((end, rank) => [end.index, (placed[rank] ?? end.centre) - end.centre]),
  );
  return {
    ...option,
    series: series.map((each, index) => {
      const dy = moved.get(index);
      return dy === undefined ? each : { ...each, labelLayout: { dy } };
    }),
  };
}
