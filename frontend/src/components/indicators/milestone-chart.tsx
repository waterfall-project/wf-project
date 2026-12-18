// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The tracking of the milestones, the time/time diagram (WF-IND-0090): for each milestone entered
 * in the tracking, the date each marked revision forecast for it, as a function of the date of its
 * marking, and no point at the current day — a milestone that holds draws a horizontal line, one
 * that slips climbs. The diagonal of equal dates is drawn from the earliest marking the API gives,
 * of any milestone, to the date of calculation; the curve of a milestone stops where the API
 * stops it, at its completion.
 *
 * Each point is drawn by its kind, which the service says (US-4690): the front compares no date
 * (WF-ARC-0020). A point `overdue`, the forecast date passed with the milestone not crossed, is a
 * cross bearing its mention, where the crossing `completion` is a dot: they differ by their shape
 * and their words, not by their colour alone (WF-IHM-0070). The table says the same on the row of
 * the point, and says of a milestone that no marked revision forecasts yet — no point — that no
 * review forecasts it yet. The chart is offered for export as a PNG image that names its project,
 * its revision and its date (WF-IHM-0130).
 *
 * The forecast is a date of planning, without a time zone: it is placed at midnight in UTC and
 * its axis written in UTC, so that no zone moves it a day (`planningInstant`). ECharts places the
 * ticks of both axes of a chart in one time zone (`useUTC`): the axis of the markings, by month,
 * is written in UTC too, and each marking, an instant, in the local time of the workstation in
 * the table. The chart carries its date of calculation, and the table is its text alternative.
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";

import type { components } from "@/api/generated/schema";
import {
  Chart,
  type ChartOption,
  type ChartPalette,
  type ChartProvenance,
  curve,
  escapeHtml,
  END_LABEL_WIDTH,
  planningInstant,
  timeAxis,
  timeOrdinate,
  useProvenance,
} from "@/components/chart/chart";
import { CalculationDate } from "@/components/context/indicator";
import { LocalTime } from "@/components/local-time";
import { formatLocale, formatPlanningDate } from "@/i18n/format";

/** The tracking of the milestones, as the API reads it. */
export type MilestoneTracking = components["schemas"]["MilestoneTracking"];

/** The tracking of the milestones of a project, and where it comes from. */
export interface MilestoneChartProps {
  readonly tracking: MilestoneTracking;
  readonly provenance: ChartProvenance;
}

/** The earliest of the markings the API gives, of any milestone: where the diagonal starts. */
function earliestMarking(tracking: MilestoneTracking): string | undefined {
  let earliest: string | undefined;
  for (const milestone of tracking.milestones) {
    for (const { marked_at: marked } of milestone.points) {
      if (earliest === undefined || Date.parse(marked) < Date.parse(earliest)) {
        earliest = marked;
      }
    }
  }
  return earliest;
}

/** A cross, which the symbols of the series — dot, triangle, square, diamond — never are. */
const OVERDUE_SYMBOL = "path://M-1,-3L1,-3L1,-1L3,-1L3,1L1,1L1,3L-1,3L-1,1L-3,1L-3,-1L-1,-1Z";

/**
 * The milestone whose point of overdue a tooltip is on, from the parameters ECharts hands it: the
 * series and the data it names.
 */
function overdueAt(params: unknown, milestones: MilestoneTracking["milestones"]) {
  if (typeof params !== "object" || params === null) return undefined;
  const { seriesIndex, dataIndex } = params as { seriesIndex?: unknown; dataIndex?: unknown };
  if (typeof seriesIndex !== "number" || typeof dataIndex !== "number") return undefined;
  const milestone = milestones[seriesIndex];
  return milestone?.points[dataIndex]?.kind === "overdue" ? milestone : undefined;
}

/** Render the time/time diagram of the milestones, and the table of its values. */
export function MilestoneChart({ tracking, provenance }: MilestoneChartProps) {
  const t = useTranslations("projectIndicators.milestones");
  const locale = useLocale();
  const { milestones, context } = tracking;
  const first = earliestMarking(tracking);
  const completion = (on: string | null) =>
    on === null ? t("notCompleted") : formatPlanningDate(on, locale);
  const exported = useProvenance(provenance, t("chartTitle"), context.computed_at, t("file"));

  const option = useCallback(
    (palette: ChartPalette): ChartOption => {
      const short = t("overdueShort");
      const points = milestones.flatMap((milestone) => milestone.points);
      const markings = points.map((point) => point.marked_at);
      const forecasts = points.map((point) => planningInstant(point.forecast_date));
      const diagonal =
        first === undefined
          ? []
          : [
              {
                type: "line" as const,
                name: t("diagonal"),
                color: palette.mark,
                symbol: "none",
                silent: true,
                lineStyle: { type: "dotted" as const },
                endLabel: { show: true, formatter: "{a}", color: palette.mark },
                data: [
                  [first, first],
                  [context.computed_at, context.computed_at],
                ],
              },
            ];
      return {
        // Its axes of time are in UTC: their ticks too (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // No legend: each curve is named at its end (`curve`), the diagonal too.
        grid: { left: 96, right: END_LABEL_WIDTH + 16, top: 24, bottom: 32 },
        xAxis: timeAxis(palette, formatLocale(locale), [...markings, context.computed_at], true),
        // The forecasts, and the diagonal of equal dates, which runs over the markings.
        yAxis: timeOrdinate(
          palette,
          formatLocale(locale),
          [...forecasts, ...markings, context.computed_at],
          true,
        ),
        // The mention entire of a cross, which its label gives short: one tooltip on the cross,
        // none on the other points.
        tooltip: {
          trigger: "item" as const,
          confine: true,
          formatter: (params: unknown) => {
            const at = overdueAt(params, milestones);
            return at === undefined
              ? ""
              : `${escapeHtml(at.label)}<br/>${escapeHtml(t("overdueNote"))}`;
          },
        },
        series: [
          ...milestones.map((milestone, index) => {
            const drawn = curve(
              palette,
              index,
              milestone.points.map(
                (point) => [point.marked_at, planningInstant(point.forecast_date)] as const,
              ),
            );
            return {
              name: milestone.label,
              ...drawn,
              // The point of a date passed is a cross with its mention; the others keep the
              // symbol of the curve. The kind is the service's: no date is compared here.
              data: milestone.points.map((point, at) =>
                point.kind === "overdue"
                  ? {
                      value: drawn.data[at],
                      symbol: OVERDUE_SYMBOL,
                      symbolSize: 14,
                      label: {
                        show: true,
                        position: "top" as const,
                        // Short on the chart, which has no room for the whole mention near its
                        // right edge or beside a neighbouring cross: the tooltip and the table
                        // carry the mention entire. A function, never a template of ECharts.
                        formatter: () => short,
                        color: palette.text,
                      },
                    }
                  : drawn.data[at],
              ),
            };
          }),
          ...diagonal,
        ],
      };
    },
    [milestones, context.computed_at, first, locale, t],
  );

  return (
    <Chart
      title={t("chartTitle")}
      description={t("description")}
      note={<CalculationDate context={context} />}
      option={option}
      exported={exported}
    >
      <table className="w-full text-left">
        <thead className="bg-muted text-muted-foreground">
          <tr>
            <th scope="col">{t("milestone")}</th>
            <th scope="col">{t("markedAt")}</th>
            <th scope="col">{t("forecast")}</th>
            <th scope="col">{t("completedOn")}</th>
            <th scope="col">{t("note")}</th>
          </tr>
        </thead>
        <tbody>
          {milestones.flatMap((milestone) =>
            milestone.points.length === 0
              ? [
                  <tr key={milestone.lineage_id}>
                    <th scope="row" className="font-normal">
                      {milestone.label}
                    </th>
                    <td />
                    <td />
                    <td>{completion(milestone.completed_on)}</td>
                    <td>{t("noReview")}</td>
                  </tr>,
                ]
              : milestone.points.map((point) => (
                  <tr key={`${milestone.lineage_id}-${point.kind}-${point.marked_at}`}>
                    <th scope="row" className="font-normal">
                      {milestone.label}
                    </th>
                    <td>
                      <LocalTime value={point.marked_at} />
                    </td>
                    <td>{formatPlanningDate(point.forecast_date, locale)}</td>
                    <td>{completion(milestone.completed_on)}</td>
                    <td>{point.kind === "overdue" ? t("overdueNote") : ""}</td>
                  </tr>
                )),
          )}
        </tbody>
      </table>
    </Chart>
  );
}
