// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The chart of the aggregated workload (FBS-2.2, WF-PTF-0060): the load of the perimeter in a
 * stack of bars, one a month divided by role, the total of each month at the top of its bar, and
 * the capacity of the perimeter — the sum of the capacities of the roles retained, with the
 * node of organisation filtered or without it — as a dashed line across them. The capacity, the
 * total of each month and the load of each role are the server's (`capacity_monthly_hours`,
 * `monthly_totals`, `roles`): nothing is summed here (WF-ARC-0020). The table of the roles, their
 * capacity, their rate of load and their signals, is drawn under it by the view. The chart is
 * exported as a PNG image that names the perimeter, its horizon, the node and the date of
 * calculation (WF-IHM-0130, `usePortfolioExport`).
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";

import type { components } from "@/api/generated/schema";
import {
  Chart,
  type ChartOption,
  type ChartPalette,
  planningInstant,
  timeAxis,
  valueAxis,
} from "@/components/chart/chart";
import { capacityAxis } from "@/components/chart/capacity-axis";
import {
  alignedLoad,
  LEGEND_BAND,
  monthTooltip,
  monthTotals,
  stackedRoles,
  totalsLayout,
} from "@/components/workload/stacked-load";
import { formatDecimal, formatLocale, formatMonth } from "@/i18n/format";

import { usePortfolioExport } from "./provenance";

type PortfolioWorkload = components["schemas"]["PortfolioWorkload"];

/** The band of the label of the capacity, between the legend and the totals, in pixels. */
const CAPACITY_BAND = 18;

/** Render the aggregated workload: a stack of bars, the line of the capacity, the totals. */
export function PortfolioWorkloadChart({ workload }: { readonly workload: PortfolioWorkload }) {
  const t = useTranslations("portfolio.workload");
  const locale = useLocale();
  const { roles, monthly_totals: totals, capacity_monthly_hours: capacity, scope } = workload;
  const capacityLine = t("capacityLine", { hours: formatDecimal(capacity, locale) });
  const total = t("total");
  const totalSeries = t("totalSeries");

  const option = useCallback(
    (palette: ChartPalette): ChartOption => {
      const tick = new Intl.NumberFormat(formatLocale(locale));
      // The stack reads a value where the contract names hours: the same strings, only aligned.
      const stacked = alignedLoad(roles, "hours");
      const monthly = totals.map(({ month, hours }) => ({ month, value: hours }));
      const axis = capacityAxis(
        totals.map((each) => each.hours),
        capacity,
      );
      const { room } = totalsLayout(monthly, (value) => formatDecimal(value, locale));
      const value = valueAxis(palette, (each) => tick.format(each));
      const band = CAPACITY_BAND + room;
      return {
        // Its axis of time is in UTC: its ticks too (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // The legend names the roles, at the top left (`Chart`).
        legend: { top: 0, data: roles.map((role) => role.label) },
        // Above the plot, from the top: the legend, the label of the capacity, then the room of the
        // total of a bar that reaches the top, so that none covers another (US-4330, US-5360); the
        // last two stay under a legend of several lines (`plotBand`).
        grid: { left: 56, right: 24, top: LEGEND_BAND + band, bottom: 32 },
        plotBand: band,
        xAxis: timeAxis(
          palette,
          formatLocale(locale),
          totals.map((each) => planningInstant(each.month)),
          true,
        ),
        yAxis: [
          {
            ...value,
            // A load is never negative: its axis starts at zero. It reaches the capacity, which
            // ECharts does not do for a marked line, unless the capacity is far above the bars: the
            // axis is then bound by the load (`capacityAxis`, US-4330); its top is a graduation
            // either way (#7219). The scale is not broken: a month far above the others crushes
            // them, which the tooltip and the table give.
            min: 0,
            ...(axis.max === undefined ? {} : { max: axis.max, interval: axis.interval }),
          },
          // Not shown: its top is the top of the plot, where the label of the capacity is hung.
          { type: "value" as const, show: false, min: 0, max: 1 },
        ],
        tooltip: monthTooltip(palette, locale, (hours) => t("hours", { hours })),
        series: [
          ...stackedRoles(palette, stacked),
          monthTotals(palette, totalSeries, monthly, locale),
          // The capacity is two series, without a point and out of the legend: only their marked
          // lines are drawn. The first is the dashed line across the bars, none when the capacity
          // is far above them; the second says it above the plot, away from the totals.
          {
            type: "line" as const,
            name: capacityLine,
            color: palette.mark,
            data: [],
            markLine: {
              symbol: "none",
              silent: true,
              label: { show: false },
              data: axis.far
                ? []
                : [
                    {
                      yAxis: capacity,
                      lineStyle: { color: palette.mark, type: "dashed" as const },
                    },
                  ],
            },
          },
          {
            type: "line" as const,
            name: capacityLine,
            yAxisIndex: 1,
            data: [],
            markLine: {
              symbol: "none",
              silent: true,
              // No line, but by its width: an opacity would fade its label too.
              lineStyle: { width: 0 },
              label: {
                color: palette.mark,
                position: "insideEndTop" as const,
                // Above the room of the totals.
                distance: [0, room],
                formatter: () => capacityLine,
              },
              data: [{ yAxis: 1, name: capacityLine }],
            },
          },
        ],
      };
    },
    [roles, totals, capacity, capacityLine, totalSeries, locale, t],
  );

  const exported = usePortfolioExport(scope, t("exportTitle"), t("file"), workload.months);
  return (
    <Chart
      title={t("chartTitle")}
      description={t("description")}
      note={
        <p className="text-sm text-muted-foreground">
          {t("capacityNote", { hours: formatDecimal(capacity, locale) })}
        </p>
      }
      option={option}
      exported={exported}
    >
      <table className="w-full text-left">
        <caption className="sr-only">{t("values")}</caption>
        <thead className="bg-muted text-muted-foreground">
          <tr>
            <th scope="col">{t("month")}</th>
            <th scope="col">{total}</th>
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {totals.map((each) => (
            <tr key={each.month}>
              <th scope="row" className="font-normal">
                {formatMonth(each.month, locale)}
              </th>
              <td>{formatDecimal(each.hours, locale)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Chart>
  );
}
