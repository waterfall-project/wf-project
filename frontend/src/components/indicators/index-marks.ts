// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The marks of the marked revisions an evolution of an index draws. Plain functions, apart from
 * the chart (`index-chart.tsx`, a client module), so that the screen too may ask which marks are
 * drawn before it speaks of them (#6717).
 */
import type { components } from "@/api/generated/schema";
import { monthTicks, planningInstant } from "@/components/chart/ticks";

import type { CurveSeries } from "./curve-series-chart";

/** The marks of the marked revisions, as the API reads them. */
export type IndexHistory = components["schemas"]["IndexHistory"];

/** The marks of one scope of calculation. */
export type IndexHistoryScope = components["schemas"]["IndexHistoryScope"];

/** A mark of a marked revision: its name, its marking, the indices it kept. */
export type IndexMark = IndexHistoryScope["points"][number];

/** The scope of the history the curves are read for: theirs, the first the API gives when none. */
export function scopeOf(curves: CurveSeries, history: IndexHistory): IndexHistoryScope | undefined {
  return history.scopes.find((each) => each.scope === curves.context.scope) ?? history.scopes[0];
}

/**
 * The marks of the scope the curves are read for — the scope of their context, the first the API
 * gives when it is none: the project, which the API gives first, or the only scope asked —, those
 * of a marked revision, on the axis the chart draws: a marking before its first tick or after its
 * last is not on it. The point of the day is no mark.
 */
export function marksOn(
  scope: IndexHistoryScope | undefined,
  instants: readonly string[],
): readonly IndexMark[] {
  const ticks = monthTicks(instants, true);
  const low = ticks[0];
  const high = ticks.at(-1);
  if (scope === undefined || low === undefined || high === undefined) {
    return [];
  }
  return scope.points.filter((point) => {
    const at = Date.parse(point.at);
    return point.version_name !== null && at >= low && at <= high;
  });
}

/** The marks the evolution of an index draws from these curves, none when it draws nothing. */
export function drawnMarks(curves: CurveSeries, history: IndexHistory): readonly IndexMark[] {
  if (curves.indices === null || curves.indices.length === 0) {
    return [];
  }
  return marksOn(
    scopeOf(curves, history),
    curves.indices.map((point) => planningInstant(point.date)),
  );
}
