// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cumulative curves of a project, as the API computes them (`CurveSeries`): the S-curve of
 * the costs (FBS-4.8.7, WF-IND-0100) — the reference budget, the actual cost to the date of
 * calculation, then the project manager's projection —, shifted by the payment delays when the
 * API says so, and the curves of earned value (FBS-4.8.8, WF-IND-0110) — planned value, earned
 * value, actual cost. One curve per series, in the order of the API, named at its end by the
 * catalogue and in a legend at the head of the chart, its symbol with the patterns of the account
 * (WF-IHM-0070, US-4680) — the exported image bears the same legend (WF-IHM-0130). An amendment of
 * the reference budget is a point marked on the curve of the budget at the month of its step, with
 * the signed amount of the step as the API gives it (WF-IND-0100); a step of nil amount has none,
 * and stays in the table. An occurrence of a risk on the earned value is a mark across the chart at
 * its date. The legend names a mark only when the chart draws one. The cash out by month, when the
 * API gives it, is a table.
 *
 * Each point is a date of planning and an amount, the strings of the API: the date at midnight in
 * UTC on an axis written in UTC (`planningInstant`), the amount as written, which ECharts reads a
 * position from — nothing is summed, shifted nor ordered here: the payment delays are shifted by
 * the server. The chart carries its date of calculation, and its tables are its text alternative;
 * it is offered for export as a PNG image that names its project, its revision and its date
 * (WF-IHM-0130).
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
  END_LABEL_WIDTH,
  planningInstant,
  timeAxis,
  useProvenance,
  valueAxis,
} from "@/components/chart/chart";
import { CalculationDate } from "@/components/context/indicator";
import { isZero, signed } from "@/components/grid/signed";
import { useCurrency } from "@/currency/context";
import { formatLocale, formatMoney, formatMonth, formatPlanningDate } from "@/i18n/format";

/** Cumulative curves, as the API computes them. */
export type CurveSeries = components["schemas"]["CurveSeries"];

/** The series that cumulate dated events, drawn by steps: the earned value, the actual cost. */
const STEPPED: ReadonlySet<CurveSeries["series"][number]["name"]> = new Set([
  "earned_value",
  "actual_cost",
]);

/**
 * What a chart of cumulative curves is named — its caption, the sentence of its image, the name
 * of the file of its exported image before the code of the project —, and where it comes from.
 */
export interface CurveSeriesChartProps {
  readonly curves: CurveSeries;
  readonly title: string;
  readonly description: string;
  readonly file: string;
  readonly provenance: ChartProvenance;
}

/** A step of the curves, as the contract gives it. */
type Step = CurveSeries["steps"][number];

/**
 * What a step says of its cause: an amendment is named as such; an occurrence names the risk the
 * server attributes it to (`risk_label`, WF-IND-0140), as the computation read it — the chart reads
 * no register.
 */
function useStepCause(): (step: Step) => string {
  const t = useTranslations();
  // Stable while the language is: it is a dependency of the option, and an option that changes
  // every render has the chart destroyed and drawn again.
  return useCallback(
    (step) =>
      step.cause === "risk_occurrence" && step.risk_label !== undefined
        ? t("projectIndicators.curves.occurrenceOf", { risk: step.risk_label })
        : t(`enums.CurveSeries.steps.cause.${step.cause}`),
    [t],
  );
}

/** The name of the steps: occurrences of risks on the earned value, amendments on the budget. */
function useStepsTitle(steps: CurveSeries["steps"]): string {
  const t = useTranslations();
  return steps.some((step) => step.cause === "risk_occurrence")
    ? t("projectIndicators.curves.earnedSteps")
    : t("projectIndicators.curves.steps");
}

/**
 * The name of the mark of the steps in the legend: an amendment on the cost curves, the occurrence
 * of a risk on the earned value.
 */
function useMarkName(steps: CurveSeries["steps"]): string {
  const t = useTranslations();
  return steps.some((step) => step.cause === "risk_occurrence")
    ? t("enums.CurveSeries.steps.cause.risk_occurrence")
    : t("enums.CurveSeries.steps.cause.amendment");
}

/** The tables of the values of the curves: each point, each step, each month of cash out. */
function CurveValues({ curves }: { readonly curves: CurveSeries }) {
  const t = useTranslations();
  const locale = useLocale();
  const currency = useCurrency();
  const cause = useStepCause();
  const steps = curves.steps;
  const stepsTitle = useStepsTitle(steps);
  const months = curves.cash_out_by_month ?? [];
  const caption = "text-left font-medium";
  return (
    <div className="space-y-4">
      <table className="w-full text-left">
        <thead className="bg-muted text-muted-foreground">
          <tr>
            <th scope="col">{t("projectIndicators.curves.series")}</th>
            <th scope="col">{t("projectIndicators.curves.date")}</th>
            <th scope="col">{t("projectIndicators.curves.amount")}</th>
          </tr>
        </thead>
        <tbody>
          {curves.series.flatMap((series) =>
            series.points.map((point, index) => (
              <tr key={`${series.name}-${point.date}-${String(index)}`}>
                <th scope="row" className="font-normal">
                  {t(`enums.CurveSeries.series.name.${series.name}`)}
                </th>
                <td>{formatPlanningDate(point.date, locale)}</td>
                <td className="tabular-nums">{formatMoney(point.amount, locale, currency)}</td>
              </tr>
            )),
          )}
        </tbody>
      </table>
      {steps.length === 0 ? null : (
        <table className="w-full text-left">
          <caption className={caption}>{stepsTitle}</caption>
          <thead className="bg-muted text-muted-foreground">
            <tr>
              <th scope="col">{t("projectIndicators.curves.date")}</th>
              <th scope="col">{t("projectIndicators.curves.cause")}</th>
              {/* The amount of the step, signed: what the budget changes by, not the budget
                 after. */}
              <th scope="col">{t("projectIndicators.curves.stepAmount")}</th>
            </tr>
          </thead>
          <tbody>
            {steps.map((step) => (
              <tr key={`${step.date}-${step.cause}-${step.risk_id ?? ""}`}>
                <th scope="row" className="font-normal">
                  {formatPlanningDate(step.date, locale)}
                </th>
                <td>{cause(step)}</td>
                <td className="tabular-nums">{formatMoney(step.amount, locale, currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {months.length === 0 ? null : (
        <table className="w-full text-left">
          <caption className={caption}>{t("projectIndicators.curves.cashOut")}</caption>
          <thead className="bg-muted text-muted-foreground">
            <tr>
              <th scope="col">{t("projectIndicators.curves.month")}</th>
              <th scope="col">{t("projectIndicators.curves.past")}</th>
              <th scope="col">{t("projectIndicators.curves.forecast")}</th>
            </tr>
          </thead>
          <tbody>
            {months.map((month) => (
              <tr key={month.month}>
                <th scope="row" className="font-normal">
                  {formatMonth(month.month, locale)}
                </th>
                <td className="tabular-nums">{formatMoney(month.past, locale, currency)}</td>
                <td className="tabular-nums">{formatMoney(month.forecast, locale, currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/** Render cumulative curves, their steps, and the tables of their values. */
export function CurveSeriesChart({
  curves,
  title,
  description,
  file,
  provenance,
}: CurveSeriesChartProps) {
  const t = useTranslations();
  const locale = useLocale();
  const currency = useCurrency();
  const exported = useProvenance(provenance, title, curves.context.computed_at, file);
  const stepCause = useStepCause();
  const markName = useMarkName(curves.steps);

  const option = useCallback(
    (palette: ChartPalette): ChartOption => {
      const tick = new Intl.NumberFormat(formatLocale(locale));
      const steps = curves.steps;
      const occurrences = steps.some((step) => step.cause === "risk_occurrence");
      // An amendment is a point on the budget, at the month of its step, where the budget has its
      // point: one of nil amount has none (US-4680), and a step the curve has no point at has
      // nowhere to be drawn. Nothing is read from the amounts but their sign.
      const budget = curves.series.find((series) => series.name === "reference_budget");
      const amendments = occurrences
        ? []
        : steps.flatMap((step) => {
            const at = budget?.points.find((point) => point.date === step.date);
            return at === undefined || isZero(step.amount)
              ? []
              : [
                  {
                    name: stepCause(step),
                    coord: [planningInstant(step.date), at.amount],
                    label: {
                      show: true,
                      position: "top" as const,
                      color: palette.mark,
                      formatter: `${stepCause(step)} ${signed(
                        step.amount,
                        formatMoney(step.amount, locale, currency),
                      )}`,
                    },
                  },
                ];
          });
      const lines = curves.series.map((series, index) => ({
        name: t(`enums.CurveSeries.series.name.${series.name}`),
        ...curve(
          palette,
          index,
          series.points.map((point) => [planningInstant(point.date), point.amount] as const),
        ),
        ...(series === budget && amendments.length > 0
          ? {
              markPoint: {
                silent: true,
                symbol: "diamond",
                symbolSize: 12,
                itemStyle: { color: palette.mark },
                data: amendments,
              },
            }
          : {}),
        // A cumulation of dated events — the earned value at the completion of each task, the
        // actual cost at the date of each document — climbs by steps at their dates, never by a
        // slope between them (WF-IND-0110); a cumulation spread over durations is a line.
        ...(STEPPED.has(series.name) ? { step: "end" as const } : {}),
      }));
      return {
        // Its axis of time is in UTC: its ticks too (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // The legend names every series, at the top left (`Chart`), whatever their points: two
        // curves that end together keep both their names (US-4680). Each is also named at its end.
        legend: {
          top: 0,
          data: [
            ...curves.series.map((series) => t(`enums.CurveSeries.series.name.${series.name}`)),
            ...(steps.length === 0 || (!occurrences && amendments.length === 0) ? [] : [markName]),
          ],
        },
        // The legend wraps on a narrow card: the grid leaves it two lines, and the label of the
        // mark under them (as the workload of the portfolio leaves a band of its own), so that no
        // entry covers the head of the plot.
        grid: { left: 80, right: END_LABEL_WIDTH + 16, top: 80, bottom: 32 },
        xAxis: timeAxis(
          palette,
          formatLocale(locale),
          [
            ...curves.series.flatMap((series) =>
              series.points.map((point) => planningInstant(point.date)),
            ),
            ...steps.map((step) => planningInstant(step.date)),
          ],
          true,
        ),
        yAxis: {
          ...valueAxis(palette, (value) => tick.format(value)),
          // The currency of the amounts is the title of the axis (WF-REF-0140), ticks bare.
          ...(currency === undefined
            ? {}
            : {
                name: currency,
                nameLocation: "end" as const,
                nameTextStyle: { color: palette.text },
              }),
        },
        series: [
          ...lines,
          // The mark of the steps is a series of its own, without a point, which the legend names:
          // an amendment shows by the point of the budget, an occurrence by a line across the
          // chart at its date, named by its cause.
          ...(occurrences
            ? [
                {
                  type: "line" as const,
                  name: markName,
                  color: palette.mark,
                  data: [],
                  markLine: {
                    symbol: "none",
                    silent: true,
                    label: { color: palette.mark, position: "insideEndTop" as const },
                    data: steps.map((step) => {
                      const cause = stepCause(step);
                      return {
                        xAxis: planningInstant(step.date),
                        name: cause,
                        label: { formatter: cause },
                        lineStyle: { color: palette.mark, type: "dashed" as const },
                      };
                    }),
                  },
                },
              ]
            : amendments.length === 0
              ? []
              : [
                  {
                    type: "line" as const,
                    name: markName,
                    color: palette.mark,
                    symbol: "diamond",
                    symbolSize: 12,
                    itemStyle: { color: palette.mark },
                    lineStyle: { opacity: 0 },
                    data: [],
                  },
                ]),
        ],
      };
    },
    [curves, currency, locale, t, stepCause, markName],
  );

  return (
    <Chart
      title={title}
      description={description}
      note={<CalculationDate context={curves.context} />}
      option={option}
      exported={exported}
    >
      <CurveValues curves={curves} />
    </Chart>
  );
}
