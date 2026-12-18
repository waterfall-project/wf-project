// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The evolution of an index — the index of cost (FBS-4.8.4) or of schedule (FBS-4.8.5) — for the
 * scope the screen reads, the project or a sub-project (WF-IND-0130, WF-IND-0020): one curve, a
 * point at the end of each month and the last at the date of calculation, which the service
 * computes with the earned value curves (`CurveSeries.indices`, read once by the page for the
 * revision, the date and the scope of the reading), with the thresholds of watch and alert of the
 * reference drawn across (WF-REF-0170). Each point is drawn in the colour of its zone, which the
 * table says by `Signal` (WF-IHM-0070). A month the API could not compute is a gap in the curve,
 * and a row of the table that says why — never a zero (WF-IND-0010). The front divides nothing
 * (WF-ARC-0020): it reads the indices the service rendered.
 *
 * The revisions marked from the state In progress are marks across the chart at their marking,
 * named by their version name and dated (`getIndexHistory`, WF-DAT-0040), those that fall on the
 * axis drawn; a second table names them with the indices their marking kept. The point of the day
 * that `getIndexHistory` still returns is not drawn: the curve ends on the date of calculation.
 *
 * The chart carries the date the evolution is computed at (WF-IHM-0020), which is not that of the
 * marks when the address asks a date (`as_of`): the marks always run to the current day. The tables
 * of the values are the text alternative of the chart. The chart draws the values as the API wrote
 * them, the strings themselves: ECharts reads a position from them, and the figures shown are
 * formatted from the same strings (`formatDecimal`).
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useMemo } from "react";

import type { components } from "@/api/generated/schema";
import {
  Chart,
  type ChartOption,
  type ChartPalette,
  END_LABEL_WIDTH,
  GAP,
  curve,
  monthTicks,
  planningInstant,
  timeAxis,
  valueAxis,
} from "@/components/chart/chart";
import { CalculationDate } from "@/components/context/indicator";
import { LocalTime } from "@/components/local-time";
import { Signal } from "@/components/signal/signal";
import { compareDecimals, formatDecimal, formatLocale, formatPlanningDate } from "@/i18n/format";

import type { CurveSeries } from "./curve-series-chart";
import { IndexFigure, type IndexValue } from "./index-figure";

/** The marks of the marked revisions, as the API reads them. */
export type IndexHistory = components["schemas"]["IndexHistory"];

/** The marks of one scope of calculation. */
type IndexHistoryScope = components["schemas"]["IndexHistoryScope"];

/** A mark of a marked revision: its name, its marking, the indices it kept. */
type IndexMark = IndexHistoryScope["points"][number];

/** Which index a chart follows. */
export type IndexKind = "cost" | "schedule";

/** The field of a point and the thresholds of each index, as the contract names them. */
const FIELDS = {
  cost: { point: "cost_index", watch: "cost_watch", alert: "cost_alert" },
  schedule: { point: "schedule_index", watch: "schedule_watch", alert: "schedule_alert" },
} as const;

/**
 * The name of a scope: the project and « unassigned » by the catalogue, a sub-project by its label.
 */
function useScopeName() {
  const t = useTranslations();
  return useCallback(
    (scope: IndexHistoryScope) => {
      if (scope.scope === "project" || scope.scope === "unassigned") {
        return t(`enums.Scope.${scope.scope}`);
      }
      return scope.label ?? t("projectIndicators.unnamedSubproject");
    },
    [t],
  );
}

/**
 * The marks of the scope the curves are read for — the scope of their context, the first the API
 * gives when it is none: the project, which the API gives first, or the only scope asked —, those
 * of a marked revision, on the axis the chart draws: a marking before its first tick or after its
 * last is not on it. The point of the day is no mark.
 */
function marksOn(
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

/** The evolution of one index, its marks and its thresholds, for the scope read. */
export interface IndexChartProps {
  readonly kind: IndexKind;
  /** The earned value curves, which carry the index of each month (`indices`). */
  readonly curves: CurveSeries;
  /** The marks of the marked revisions, for the scope read. */
  readonly history: IndexHistory;
}

/** Render the chart of the evolution of one index, and the tables of its values. */
export function IndexChart({ kind, curves, history }: IndexChartProps) {
  const t = useTranslations("projectIndicators.history");
  if (curves.indices === null || curves.indices.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("empty")}</p>;
  }
  return <IndexEvolution kind={kind} curves={curves} indices={curves.indices} history={history} />;
}

/** The chart of an evolution that has points. */
function IndexEvolution({
  kind,
  curves,
  indices,
  history,
}: IndexChartProps & {
  readonly indices: NonNullable<CurveSeries["indices"]>;
}) {
  const t = useTranslations("projectIndicators.history");
  const locale = useLocale();
  const scopeName = useScopeName();
  const fields = FIELDS[kind];
  const scope =
    history.scopes.find((each) => each.scope === curves.context.scope) ?? history.scopes[0];
  // Stable while the props are: they are dependencies of the option, and an option that changes
  // every render has the chart destroyed and drawn again.
  const instants = useMemo(() => indices.map((point) => planningInstant(point.date)), [indices]);
  const marks = useMemo(() => marksOn(scope, instants), [scope, instants]);
  const watch = history.thresholds[fields.watch];
  const alert = history.thresholds[fields.alert];
  const name = scope === undefined ? t("whole") : scopeName(scope);

  const option = useCallback(
    (palette: ChartPalette): ChartOption => {
      const tick = new Intl.NumberFormat(formatLocale(locale));
      const day = new Intl.DateTimeFormat(formatLocale(locale), { dateStyle: "medium" });
      const thresholds = [
        { name: t("watch"), value: watch, type: "dashed" as const },
        { name: t("alert"), value: alert, type: "dotted" as const },
      ];
      const line = curve(
        palette,
        0,
        indices.map((point) => {
          const { value } = point[fields.point];
          return [planningInstant(point.date), value.is_computable ? (value.value ?? GAP) : GAP];
        }),
      );
      return {
        // Its axis of time is in UTC, the dates of its points having no time zone (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // No legend: the curve is named at its end (`curve`).
        grid: { left: 48, right: END_LABEL_WIDTH + 16, top: 24, bottom: 32 },
        xAxis: timeAxis(palette, formatLocale(locale), instants, true),
        yAxis: {
          ...valueAxis(palette, (value) => tick.format(value)),
          // An index is never negative: its axis starts at zero, drawn even when no point is. It
          // reaches the highest threshold too, which ECharts does not do for a marked line: both
          // thresholds would be cut when every point is under them (WF-IND-0130).
          min: 0,
          max: ({ max }: { readonly max: number }) =>
            Math.max(max, Number(compareDecimals(watch, alert) < 0 ? alert : watch)),
        },
        series: [
          {
            ...line,
            name,
            // Each point in the colour of its zone, which the table says in words.
            data: indices.map((point, rank) => {
              const { zone } = point[fields.point];
              return {
                value: line.data[rank] ?? [],
                ...(zone === null ? {} : { itemStyle: { color: palette.zones[zone] } }),
              };
            }),
          },
          // The thresholds are a series of their own, without a point and out of the legend:
          // no curve shown or not carries them.
          {
            type: "line" as const,
            name: t("thresholds"),
            // In the colour of the marks, not the default of ECharts, though nothing of it is drawn
            // but its marked lines.
            color: palette.mark,
            data: [],
            markLine: {
              symbol: "none",
              silent: true,
              label: { color: palette.mark, position: "insideEndTop" as const },
              data: thresholds.map((threshold) => ({
                yAxis: threshold.value,
                name: threshold.name,
                label: { formatter: threshold.name },
                lineStyle: { color: palette.mark, type: threshold.type },
              })),
            },
          },
          // The marked revisions, a line across the chart at their marking, named and dated.
          ...(marks.length === 0
            ? []
            : [
                {
                  type: "line" as const,
                  name: t("marks"),
                  color: palette.mark,
                  data: [],
                  markLine: {
                    symbol: "none",
                    silent: true,
                    label: {
                      color: palette.mark,
                      position: "insideEndTop" as const,
                      rotate: 90,
                    },
                    data: marks.map((mark) => {
                      const text = `${mark.version_name ?? ""} ${day.format(new Date(mark.at))}`;
                      return {
                        xAxis: mark.at,
                        name: text,
                        // A function, not the string: ECharts reads a string as a template (`{b}`),
                        // and a version name is typed by a user.
                        label: { formatter: () => text },
                        lineStyle: { color: palette.mark, type: "solid" as const, width: 1 },
                      };
                    }),
                  },
                },
              ]),
        ],
      };
    },
    [indices, instants, marks, fields.point, watch, alert, locale, t, name],
  );

  const values = { watch: formatDecimal(watch, locale), alert: formatDecimal(alert, locale) };
  return (
    <Chart
      title={t(`${kind}Title`)}
      description={t(`${kind}Description`, values)}
      note={<CalculationDate context={curves.context} />}
      option={option}
    >
      <div className="space-y-4">
        <table className="w-full text-left">
          <caption className="text-left font-medium">{name}</caption>
          <thead className="bg-muted text-muted-foreground">
            <tr>
              <th scope="col">{t("date")}</th>
              <th scope="col">{t("value")}</th>
              <th scope="col">{t("zone")}</th>
            </tr>
          </thead>
          <tbody>
            {indices.map((point) => {
              const index: IndexValue = point[fields.point];
              return (
                <tr key={point.date}>
                  <th scope="row" className="font-normal">
                    {formatPlanningDate(point.date, locale)}
                  </th>
                  <td className="tabular-nums">
                    <IndexFigure index={index} />
                  </td>
                  <td>{index.zone === null ? null : <Signal zone={index.zone} />}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {marks.length === 0 ? null : (
          <table className="w-full text-left">
            <caption className="text-left font-medium">{t("marks")}</caption>
            <thead className="bg-muted text-muted-foreground">
              <tr>
                <th scope="col">{t("revision")}</th>
                <th scope="col">{t("date")}</th>
                <th scope="col">{t("value")}</th>
                <th scope="col">{t("zone")}</th>
              </tr>
            </thead>
            <tbody>
              {marks.map((mark) => {
                const index: IndexValue = mark[fields.point];
                return (
                  <tr key={`${mark.revision_id}-${mark.at}`}>
                    <th scope="row" className="font-normal">
                      {mark.version_name}
                    </th>
                    <td>
                      <LocalTime value={mark.at} />
                    </td>
                    <td className="tabular-nums">
                      <IndexFigure index={index} />
                    </td>
                    <td>{index.zone === null ? null : <Signal zone={index.zone} />}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </Chart>
  );
}
