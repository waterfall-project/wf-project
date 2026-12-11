// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The vertical axis of a chart of load (US-4330, #5644), used by the aggregated workload: the axis
 * of hours reaches the capacity when it is within the reach of the bars, so that its dashed line
 * is drawn above them; when the capacity is far above the tallest bar, the axis stops a little
 * above that bar — the bars would be crushed into a line otherwise — and the capacity is recalled
 * by a label at the top of the chart, with its value, in place of a line out of the field. The
 * chart of a project draws no capacity, so it does not use this rule (#375 b). The hours are the
 * server's strings: only the tallest total is read here, nothing is summed (WF-ARC-0020).
 */

/** The capacity is "far" when it is more than this many times the tallest bar. */
export const CAPACITY_FAR_RATIO = 4;

/** The room left above the tallest bar when the axis is bound by the load, as a factor of it. */
export const LOAD_HEADROOM = 1.1;

/** What the chart draws of the capacity, and the top of its axis. */
export interface CapacityAxis {
  /** The capacity is far above the bars: it is said by a label, not drawn as a line. */
  readonly far: boolean;
  /**
   * The top of the axis: a function of the extent of the data, or a number when the load binds it;
   * absent when the axis is left to the chart (no capacity to reach).
   */
  readonly max: number | ((range: { readonly max: number }) => number) | undefined;
}

/**
 * Where the axis stops, given the total of each month and the capacity of the perimeter, if any.
 * Without a capacity, or without a load, the axis is the chart's own.
 */
export function capacityAxis(
  totals: readonly string[],
  capacity: string | undefined,
): CapacityAxis {
  if (capacity === undefined) {
    return { far: false, max: undefined };
  }
  const reach = Number(capacity);
  const peak = Math.max(0, ...totals.map(Number));
  if (peak > 0 && reach > peak * CAPACITY_FAR_RATIO) {
    return { far: true, max: peak * LOAD_HEADROOM };
  }
  // It reaches the capacity too, which ECharts does not do for a marked line: it would be cut.
  return { far: false, max: ({ max }) => Math.max(max, reach) };
}
