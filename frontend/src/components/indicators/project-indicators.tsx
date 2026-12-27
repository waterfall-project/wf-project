// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The indicators of a project (FBS-4.8.1 to FBS-4.8.5), one card each, as the API computes them
 * (WF-IND-0040 to WF-IND-0080): the financial progress with the consumption of the budget; the
 * three projections at completion, named by their hypothesis, together with their variance from
 * the budget; the physical progress; the index of cost and the index of schedule, each with its
 * zone by `Signal` (WF-IHM-0070), its variance and the evolution of the index at a monthly step
 * (WF-IND-0130).
 *
 * Every indicator carries the date it is computed at (WF-IHM-0020): a value under `Computable`
 * through `ComputedIndicator`, the figures of a card under the date of its card. Nothing is
 * summed, divided nor compared here (WF-ARC-0020): an amount is the API's string, formatted; a
 * value the API could not compute is said so with its reason; a zone is the API's, and a zone
 * the API leaves out shows no signal.
 */
import { useLocale, useTranslations } from "next-intl";
import type { ReactNode } from "react";

import type { components } from "@/api/generated/schema";
import type { ChartProvenance } from "@/components/chart/chart";
import { type CalculationContext, ComputedIndicator } from "@/components/context/indicator";
import { FiguresCard } from "@/components/figures-card";
import { Signal } from "@/components/signal/signal";
import { scrollingList } from "@/components/ui/table";
import { cn } from "@/components/ui/utils";
import { formatMoney } from "@/i18n/format";

import { ChartHelp, type HelpedChart } from "./chart-help";
import type { CurveSeries } from "./curve-series-chart";
import { type IndexHistory, IndexChart } from "./index-chart";

/** The indicators of a project, as the API computes them. */
export type ProjectIndicators = components["schemas"]["ProjectIndicators"];

/** An amount of the contract, always computed. */
type Money = components["schemas"]["Money"];

/** The name of a figure in the catalogues. */
type FigureName =
  | "referenceBudget"
  | "plannedValue"
  | "earnedValue"
  | "actualCost"
  | "remaining"
  | "costVariance"
  | "scheduleVariance";

/**
 * The figures of a card, each named, its amount the API's; one the API leaves out, not shown. In
 * two columns, or, for a card as wide as the screen, on one line (`row`).
 */
function Figures({
  figures,
  currency,
  row = false,
}: {
  readonly figures: readonly [FigureName, Money | undefined][];
  readonly currency: string | undefined;
  readonly row?: boolean;
}) {
  const t = useTranslations("projectIndicators.figures");
  const locale = useLocale();
  return (
    <dl className={cn(row ? "flex flex-wrap gap-x-8 gap-y-2" : "grid grid-cols-2 gap-x-4 gap-y-2")}>
      {figures.map(([name, amount]) =>
        amount === undefined ? null : (
          <div key={name} className="space-y-0.5">
            <dt className="text-xs text-muted-foreground">{t(name)}</dt>
            <dd className="font-semibold tabular-nums">{formatMoney(amount, locale, currency)}</dd>
          </div>
        ),
      )}
    </dl>
  );
}

/**
 * A card of the screen: its title, the date its figures are computed at, its content; a chart's
 * card carries in its header the button of the help of the chart (`help`, WF-IHM-0140).
 */
function IndicatorCard({
  title,
  context,
  help,
  className,
  children,
}: {
  readonly title: string;
  readonly context: CalculationContext;
  readonly help?: HelpedChart;
  readonly className?: string;
  readonly children: ReactNode;
}) {
  return (
    <FiguresCard
      title={title}
      context={context}
      spacious
      {...(className === undefined ? {} : { className })}
      {...(help === undefined ? {} : { aside: <ChartHelp chart={help} title={title} /> })}
    >
      {children}
    </FiguresCard>
  );
}

/** The projections at completion, by hypothesis, with their variance from the budget. */
function Projections({
  indicators,
  currency,
}: {
  readonly indicators: ProjectIndicators;
  readonly currency: string | undefined;
}) {
  const t = useTranslations("projectIndicators.projections");
  const locale = useLocale();
  const { projections, context } = indicators;
  const money = (amount: Money | null | undefined) =>
    amount === null || amount === undefined ? null : formatMoney(amount, locale, currency);
  // Wider than its card in a narrow window, the table scrolls in it, by the keyboard too.
  const amounts = scrollingList(t("title"));
  return (
    <>
      <div {...amounts} className={cn("overflow-x-auto", amounts.className)}>
        <table className="w-full text-left text-sm">
          <thead className="bg-muted text-muted-foreground">
            <tr>
              <th scope="col">{t("hypothesis")}</th>
              <th scope="col" className="text-right">
                {t("amount")}
              </th>
              <th scope="col" className="text-right">
                {t("variance")}
              </th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            <tr>
              <th scope="row" className="font-normal">
                {t("atBudget")}
              </th>
              <td className="text-right">{money(projections.at_budget)}</td>
              <td className="text-right">{money(projections.variance_at_budget)}</td>
            </tr>
            <tr>
              <th scope="row" className="font-normal">
                {t("projectManager")}
              </th>
              <td className="text-right">{money(projections.project_manager)}</td>
              <td className="text-right">{money(projections.variance_project_manager)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <ComputedIndicator
        indicator="indicator.names.projectionAtObservedRate"
        value={projections.at_observed_rate}
        context={context}
        date="held"
        currency={currency}
      />
      {projections.variance_at_observed_rate === null ? null : (
        <p className="text-sm">
          {t("varianceAtObservedRate", {
            variance: formatMoney(projections.variance_at_observed_rate, locale, currency),
          })}
        </p>
      )}
    </>
  );
}

/** An index, its zone when the API gives one, and the evolution of the index. */
function IndexCard({
  kind,
  indicators,
  history,
  curves,
  currency,
  provenance,
}: {
  readonly provenance: ChartProvenance;
  readonly currency: string | undefined;
  readonly kind: "cost" | "schedule";
  readonly indicators: ProjectIndicators;
  readonly history: IndexHistory;
  readonly curves: CurveSeries;
}) {
  const t = useTranslations("projectIndicators");
  const index = kind === "cost" ? indicators.cost_index : indicators.schedule_index;
  const figures: readonly [FigureName, Money | undefined][] =
    kind === "cost"
      ? [
          ["costVariance", indicators.cost_variance],
          ["earnedValue", indicators.earned_value],
          ["actualCost", indicators.actual_cost],
        ]
      : [
          ["scheduleVariance", indicators.schedule_variance],
          ["earnedValue", indicators.earned_value],
          ["plannedValue", indicators.planned_value],
        ];
  return (
    <IndicatorCard
      title={t(`${kind}.title`)}
      context={indicators.context}
      help={kind === "cost" ? "costIndex" : "scheduleIndex"}
    >
      <div className="flex flex-wrap items-start gap-4">
        <ComputedIndicator
          indicator={
            kind === "cost" ? "indicator.names.costIndex" : "indicator.names.scheduleIndex"
          }
          value={index.value}
          context={indicators.context}
          date="held"
        />
        {index.zone === null ? null : <Signal zone={index.zone} />}
      </div>
      <Figures figures={figures} currency={currency} />
      <IndexChart kind={kind} curves={curves} history={history} provenance={provenance} />
    </IndicatorCard>
  );
}

/** The indicators of a project and the evolution of its indices. */
export interface ProjectIndicatorCardsProps {
  readonly indicators: ProjectIndicators;
  /** The marks of the marked revisions, for the sub-project the indicators are read for. */
  readonly history: IndexHistory;
  /**
   * The curves of earned value, which carry the index of each month (`indices`) for the revision,
   * the date and the sub-project of the reading.
   */
  readonly curves: CurveSeries;
  /** What the images of the evolutions of the indices say of the curves. */
  readonly provenance: ChartProvenance;
  /** The currency of the installation, which every amount carries; none when it is unknown. */
  readonly currency: string | undefined;
}

/** Render the indicators of a project, one card for each function FBS-4.8.1 to FBS-4.8.5. */
export function ProjectIndicatorCards({
  indicators,
  history,
  curves,
  currency,
  provenance,
}: ProjectIndicatorCardsProps) {
  const t = useTranslations("projectIndicators");
  const { context } = indicators;
  // The one column of a narrow window is declared, its floor zero: an implicit one is never
  // narrower than its cards, and the drawing of a chart, whose width ECharts writes in pixels,
  // would hold it at the width it had before the window shrank (#7438).
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <IndicatorCard title={t("financial.title")} context={context}>
        <div className="flex flex-wrap gap-8">
          <ComputedIndicator
            indicator="indicator.names.financialProgress"
            value={indicators.financial_progress}
            context={context}
            date="held"
          />
          <ComputedIndicator
            indicator="indicator.names.budgetConsumption"
            value={indicators.budget_consumption}
            context={context}
            date="held"
          />
        </div>
        <Figures
          figures={[
            ["actualCost", indicators.actual_cost],
            ["remaining", indicators.remaining],
            ["referenceBudget", indicators.reference_budget],
          ]}
          currency={currency}
        />
      </IndicatorCard>
      <IndicatorCard title={t("projections.title")} context={context}>
        <Projections indicators={indicators} currency={currency} />
      </IndicatorCard>
      <IndicatorCard title={t("physical.title")} context={context} className="lg:col-span-2">
        <div className="flex flex-wrap items-center gap-x-10 gap-y-2">
          <ComputedIndicator
            indicator="indicator.names.physicalProgress"
            value={indicators.physical_progress}
            context={context}
            date="held"
          />
          <Figures
            row
            figures={[
              ["earnedValue", indicators.earned_value],
              ["referenceBudget", indicators.reference_budget],
            ]}
            currency={currency}
          />
        </div>
      </IndicatorCard>
      <IndexCard
        kind="cost"
        indicators={indicators}
        history={history}
        curves={curves}
        currency={currency}
        provenance={provenance}
      />
      <IndexCard
        kind="schedule"
        indicators={indicators}
        history={history}
        curves={curves}
        currency={currency}
        provenance={provenance}
      />
    </div>
  );
}
