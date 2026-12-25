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
 *
 * The top of the axis is always a graduation (#7219): a top handed as it comes — the capacity, the
 * tallest bar, the room above it — is one ECharts stops at and writes, a figure out of step hard
 * against the last graduation.
 */
import { number } from "echarts/core";

/** The capacity is "far" when it is more than this many times the tallest bar. */
export const CAPACITY_FAR_RATIO = 4;

/** The room left above the tallest bar when the axis is bound by the load, as a factor of it. */
export const LOAD_HEADROOM = 1.1;

/** The graduations ECharts aims at between zero and the top of an axis of values. */
const GRADUATIONS = 5;

/** What the chart draws of the capacity, and the top of its axis. */
export interface CapacityAxis {
  /** The capacity is far above the bars: it is said by a label, not drawn as a line. */
  readonly far: boolean;
  /**
   * The top of the axis, a graduation at or above what it has to reach, and the step between two
   * graduations; both absent when the axis is left to the chart (no capacity to reach).
   */
  readonly max?: number;
  readonly interval?: number;
}

/**
 * The axis from zero to the first graduation at or above `reach`; the chart's own for none. The
 * curves of the indices end on it too (`indicators/index-chart.tsx`, #7387).
 */
export function topped(reach: number): Pick<CapacityAxis, "max" | "interval"> {
  if (reach <= 0) {
    return {};
  }
  // The step ECharts would take of this range.
  const interval = number.nice(reach / GRADUATIONS, true);
  // Rounded as the step is written: 3 × 0.2 would otherwise stand a hair above its graduation.
  const max = number.round(Math.ceil(reach / interval) * interval, number.getPrecision(interval));
  return { max, interval };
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
    return { far: false };
  }
  const reach = Number(capacity);
  const peak = Math.max(0, ...totals.map(Number));
  if (peak > 0 && reach > peak * CAPACITY_FAR_RATIO) {
    return { far: true, ...topped(peak * LOAD_HEADROOM) };
  }
  // It reaches the capacity too, which ECharts does not do for a marked line: it would be cut.
  return { far: false, ...topped(Math.max(peak, reach)) };
}
