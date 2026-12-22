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
  monthTooltip,
  monthTotals,
  stackedRoles,
} from "@/components/workload/stacked-load";
import { formatDecimal, formatLocale, formatMonth } from "@/i18n/format";

import { usePortfolioExport } from "./provenance";

type PortfolioWorkload = components["schemas"]["PortfolioWorkload"];

/** The room the label of a capacity far above the bars takes under the legend, in pixels. */
const FAR_LABEL_BAND = 24;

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
      const band = axis.far ? FAR_LABEL_BAND : 0;
      return {
        // Its axis of time is in UTC: its ticks too (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // The legend names the roles, at the top left (`Chart`).
        legend: { top: 0, data: roles.map((role) => role.label) },
        // The label of a capacity far above the bars sits above the line, at the top of the axis:
        // the grid leaves it a band of its own under the legend, so that neither touches the
        // other, nor the total of the tallest month under the line (US-4330).
        grid: { left: 56, right: 24, top: 48 + band, bottom: 32 },
        plotBand: band,
        xAxis: timeAxis(
          palette,
          formatLocale(locale),
          totals.map((each) => planningInstant(each.month)),
          true,
        ),
        yAxis: {
          ...valueAxis(palette, (value) => tick.format(value)),
          // A load is never negative: its axis starts at zero. It reaches the capacity, which
          // ECharts does not do for a marked line, unless the capacity is far above the bars: the
          // axis is then bound by the load (`capacityAxis`, US-4330). The scale is not broken: a
          // month far above the others crushes them, which the tooltip and the table give.
          min: 0,
          ...(axis.max === undefined ? {} : { max: axis.max }),
        },
        tooltip: monthTooltip(palette, locale, (hours) => t("hours", { hours })),
        series: [
          ...stackedRoles(palette, stacked),
          monthTotals(palette, totalSeries, monthly, locale),
          {
            // The capacity is a series of its own, without a point and out of the legend: only its
            // marked line is drawn, dashed, across the bars.
            type: "line" as const,
            name: capacityLine,
            color: palette.mark,
            data: [],
            markLine: {
              symbol: "none",
              silent: true,
              label: { color: palette.mark, position: "insideEndTop" as const },
              data: [
                axis.far && typeof axis.max === "number"
                  ? {
                      // Far above the bars: no line out of the field, the capacity is said by a
                      // label at the top of the chart, on its right, where the axis stops; the
                      // line itself is not drawn. The screen and the exported image share it.
                      yAxis: axis.max,
                      name: capacityLine,
                      // Opaque by itself: ECharts gives a label the opacity of its line (#7201).
                      label: { formatter: () => capacityLine, opacity: 1 },
                      lineStyle: { color: palette.mark, opacity: 0 },
                    }
                  : {
                      yAxis: capacity,
                      name: capacityLine,
                      label: { formatter: () => capacityLine },
                      lineStyle: { color: palette.mark, type: "dashed" as const },
                    },
              ],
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
