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
 * The curves of earned value carry a reading cursor, the axis tooltip of the workload charts
 * (`monthTooltip`): over a month, the planned value, the earned value, the actual cost, and the
 * cost index and schedule index of that month, as the service rendered them (`indices`,
 * WF-IND-0130) — the front divides nothing (WF-ARC-0020), and an index it could not compute says
 * so. The table of the values by month, reached by the keyboard under the chart, holds the same
 * five values.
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
  escapeHtml,
  planningInstant,
  timeAxis,
  useProvenance,
  valueAxis,
} from "@/components/chart/chart";
import { CalculationDate } from "@/components/context/indicator";
import { isZero, signed } from "@/components/grid/signed";
import { monthTooltip } from "@/components/workload/stacked-load";
import { useCurrency } from "@/currency/context";
import { formatLocale, formatMoney, formatMonth, formatPlanningDate } from "@/i18n/format";

import { type IndexValue, useIndexText } from "./index-figure";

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

/** A line of the reading cursor: the name of an index and its text, as HTML. */
function indexLine(name: string, text: string): string {
  return `${escapeHtml(name)} <b>${escapeHtml(text)}</b>`;
}

/**
 * The five values of each month of the earned value curves, as the reading cursor gives them: the
 * planned value, the earned value and the actual cost the series carry at the date of the month,
 * the two indices the service rendered for it — a month an index cannot be computed for says so,
 * never a zero. A series with no point at that date says so, never a cell left empty: the planned
 * value gives none at the date of calculation when it falls between two months (WF-IND-0110).
 */
function MonthlyValues({
  curves,
  indices,
}: {
  readonly curves: CurveSeries;
  readonly indices: NonNullable<CurveSeries["indices"]>;
}) {
  const t = useTranslations();
  const locale = useLocale();
  const currency = useCurrency();
  const indexText = useIndexText();
  const amountAt = (name: CurveSeries["series"][number]["name"], date: string) => {
    const point = curves.series
      .find((series) => series.name === name)
      ?.points.find((each) => each.date === date);
    return point === undefined
      ? t("projectIndicators.curves.notProvided")
      : formatMoney(point.amount, locale, currency);
  };
  const index = (value: IndexValue) => indexText(value);
  return (
    <table className="w-full text-left">
      <caption className="text-left font-medium">{t("projectIndicators.curves.monthly")}</caption>
      <thead className="bg-muted text-muted-foreground">
        <tr>
          <th scope="col">{t("projectIndicators.curves.date")}</th>
          <th scope="col">{t("enums.CurveSeries.series.name.planned_value")}</th>
          <th scope="col">{t("enums.CurveSeries.series.name.earned_value")}</th>
          <th scope="col">{t("enums.CurveSeries.series.name.actual_cost")}</th>
          <th scope="col">{t("indicator.names.costIndex")}</th>
          <th scope="col">{t("indicator.names.scheduleIndex")}</th>
        </tr>
      </thead>
      <tbody>
        {indices.map((month) => (
          <tr key={month.date}>
            <th scope="row" className="font-normal">
              {formatPlanningDate(month.date, locale)}
            </th>
            <td className="tabular-nums">{amountAt("planned_value", month.date)}</td>
            <td className="tabular-nums">{amountAt("earned_value", month.date)}</td>
            <td className="tabular-nums">{amountAt("actual_cost", month.date)}</td>
            <td className="tabular-nums">{index(month.cost_index)}</td>
            <td className="tabular-nums">{index(month.schedule_index)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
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
      {curves.indices === null || curves.indices.length === 0 ? null : (
        <MonthlyValues curves={curves} indices={curves.indices} />
      )}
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
  const indexText = useIndexText();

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
                      formatter: () =>
                        `${stepCause(step)} ${signed(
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
      // The reading cursor of the earned value: the month under the pointer, the planned value, the
      // earned value, the actual cost, and the two indices of that month, as the service rendered
      // them (`indices`, which the cost curve has none of).
      const readings = curves.indices;
      const earned = t("enums.CurveSeries.series.name.earned_value");
      const tooltip =
        readings === null
          ? {}
          : {
              tooltip: monthTooltip(
                palette,
                locale,
                (shown) => shown,
                (value) => formatMoney(value, locale, currency),
                (read) => {
                  const at = read.get(earned);
                  const month = readings.find((each) => at?.startsWith(each.date) === true);
                  return month === undefined
                    ? []
                    : [
                        indexLine(t("indicator.names.costIndex"), indexText(month.cost_index)),
                        indexLine(
                          t("indicator.names.scheduleIndex"),
                          indexText(month.schedule_index),
                        ),
                      ];
                },
              ),
            };
      return {
        ...tooltip,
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
        // mark under them, so that no entry covers the head of the plot.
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
                        label: { formatter: () => cause },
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
    [curves, currency, locale, t, stepCause, markName, indexText],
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
