// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** Whether a chart is drawn anew at each size, for `Chart` (`chart.tsx`). */
import type { ChartOption } from "./chart";
import { namedAtItsEnd } from "./end-labels";

/**
 * Whether the drawing of an option depends on its size: its legend wraps on other lines, unless
 * the chart sized its marks and its margin itself, its bars may be thin, and the names of its
 * curves are held above the floor of its plot; or it says so itself (`followsWidth`).
 */
export function followsSize({ legend, series, followsWidth }: ChartOption): boolean {
  const wraps = legend !== undefined && !Array.isArray(legend) && legend.itemHeight === undefined;
  return (
    followsWidth === true ||
    wraps ||
    [series ?? []].flat().some((each) => each.type === "bar" || namedAtItsEnd(each))
  );
}
