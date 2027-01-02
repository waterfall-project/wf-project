// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The figures and the tables of the views of the portfolio (FBS-2.2 to FBS-2.7), each as the server
 * computes it on the perimeter retained: its performance (WF-PTF-0070), the structure of its costs
 * (WF-PTF-0080), its risks and their coverage (WF-PTF-0090, WF-RIS-0050), its aggregated workload
 * (WF-PTF-0060) and the health of its steering (WF-PTF-0110). Nothing is summed, averaged,
 * divided, sorted nor filtered here
 * (WF-ARC-0020): a sum is marked computed, Σ (WF-IHM-0030), a value the server could not compute is
 * said so with its reason, never zero, and a zone is the one the server classes, shown by the one
 * signal (WF-IHM-0070). Every figure carries the date of calculation of its view, under its title
 * (`PortfolioHeader`). Each project named opens (WF-PTF-0030). Nothing is entered: the views
 * consolidate, they do not modify.
 */
import { useFormatter, useLocale, useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { ComputableValue } from "@/components/computable-value";
import { ComputedAmount, ComputedTotal } from "@/components/computed-amount";
import { FiguresList } from "@/components/figures-card";
import { CELL, ListTable } from "@/components/projects/project-tables";
import { PortfolioRiskMatrix } from "@/components/risks/risk-bubble-chart";
import { OccurredCost } from "@/components/risks/risk-coverage";
import { GridCard } from "@/components/shell/grid-card";
import { Signal } from "@/components/signal/signal";
import { AppLink } from "@/components/ui/app-link";
import { TableCell, TableRow } from "@/components/ui/table";
import { formatDecimal, formatMonth, formatPlanningDate, formatShare } from "@/i18n/format";

import { CardRow, Figure, ViewSection } from "./portfolio-value";
import { PortfolioWorkloadChart } from "./workload-chart";

type Schemas = components["schemas"];
type IndexValue = Schemas["IndexValue"];
type AmountByKey = Schemas["AmountByKey"];

/**
 * A link that opens a project of the portfolio (WF-PTF-0030); the name alone, without a link, when
 * the caller cannot open it (`can_open` false).
 */
function ProjectLink({
  id,
  label,
  canOpen,
}: {
  readonly id: string;
  readonly label: string;
  readonly canOpen: boolean;
}) {
  if (!canOpen) {
    return <>{label}</>;
  }
  return (
    <AppLink href={`/projects/${id}`} className="underline-offset-2 hover:underline">
      {label}
    </AppLink>
  );
}

/** An index of the portfolio, its zone by the one signal; its value or why it has none. */
function PortfolioIndex({ name, index }: { readonly name: string; readonly index: IndexValue }) {
  const locale = useLocale();
  return (
    <Figure name={name}>
      <span className="inline-flex items-center gap-3">
        <ComputableValue value={index.value} format={(value) => formatDecimal(value, locale)} />
        {index.zone === null ? null : <Signal zone={index.zone} />}
      </span>
    </Figure>
  );
}

/** An amount the server may leave out: marked computed, or nothing. */
function OptionalComputedAmount({ amount }: { readonly amount: string | null | undefined }) {
  return amount === null || amount === undefined ? null : <ComputedAmount amount={amount} />;
}

/** Render the indices, the variances, the projections and the distribution by zone. */
export function PerformanceView({
  performance,
}: {
  readonly performance: Schemas["PortfolioPerformance"];
}) {
  const t = useTranslations();
  const format = useFormatter();
  const { projections } = performance;
  const rows = [
    [
      "atBudget",
      <ComputedAmount key="at" amount={projections.at_budget} />,
      projections.variance_at_budget,
    ],
    [
      "projectManager",
      <ComputedAmount key="pm" amount={projections.project_manager} />,
      projections.variance_project_manager,
    ],
    [
      "atObservedRate",
      <ComputableValue
        key="rate"
        value={projections.at_observed_rate}
        format={(value) => <ComputedAmount amount={value} />}
      />,
      projections.variance_at_observed_rate,
    ],
  ] as const;
  return (
    <>
      <ViewSection title={t("portfolio.performance.indices")}>
        <FiguresList>
          <PortfolioIndex name={t("indicator.names.costIndex")} index={performance.cost_index} />
          <PortfolioIndex
            name={t("indicator.names.scheduleIndex")}
            index={performance.schedule_index}
          />
          <Figure name={t("projectIndicators.figures.costVariance")}>
            <OptionalComputedAmount amount={performance.cost_variance} />
          </Figure>
          <Figure name={t("projectIndicators.figures.scheduleVariance")}>
            <OptionalComputedAmount amount={performance.schedule_variance} />
          </Figure>
          <Figure name={t("projectIndicators.figures.referenceBudget")}>
            <OptionalComputedAmount amount={performance.reference_budget} />
          </Figure>
        </FiguresList>
      </ViewSection>
      <ViewSection title={t("portfolio.performance.projections")}>
        <ListTable
          label={t("portfolio.performance.projections")}
          columns={[
            t("projectIndicators.projections.hypothesis"),
            t("projectIndicators.projections.amount"),
            t("projectIndicators.projections.variance"),
          ]}
        >
          {rows.map(([name, amount, variance]) => (
            <TableRow key={name}>
              <TableCell className={CELL}>{t(`portfolio.performance.${name}`)}</TableCell>
              <TableCell className={`${CELL} tabular-nums`}>{amount}</TableCell>
              <TableCell className={`${CELL} tabular-nums`}>
                <OptionalComputedAmount amount={variance} />
              </TableCell>
            </TableRow>
          ))}
        </ListTable>
      </ViewSection>
      <ViewSection title={t("portfolio.performance.distribution")}>
        <ListTable
          label={t("portfolio.performance.distribution")}
          columns={[
            t("portfolio.performance.index"),
            t("portfolio.performance.zone"),
            t("portfolio.performance.projects"),
          ]}
        >
          {performance.zone_distribution.map((entry) => (
            <TableRow key={`${entry.index}-${entry.zone}`}>
              <TableCell className={CELL}>
                {t(`enums.PortfolioPerformance.zone_distribution.index.${entry.index}`)}
              </TableCell>
              <TableCell className={CELL}>
                <Signal zone={entry.zone} />
              </TableCell>
              <TableCell className={`${CELL} tabular-nums`}>
                {format.number(entry.project_count)}
              </TableCell>
            </TableRow>
          ))}
        </ListTable>
      </ViewSection>
    </>
  );
}

/**
 * The amount of a key whose share names missing hourly rates (`params.missing_rates`, #4349): the
 * sum of what the projects it computes give, said partial, with the reason the share carries and
 * the categories and the years without an hourly rate. A key whose share is not computable without
 * those params has a complete amount: only its share falls, for want of a total. Nothing is
 * computed here: the amount is the server's, shown as it is.
 */
function PartialAmount({
  amount,
  share,
}: {
  readonly amount: string;
  readonly share: Schemas["Computable"];
}) {
  const t = useTranslations("portfolio.costStructure");
  const reasons = useTranslations("enums.NotComputableReason");
  const rates = share.params?.missing_rates ?? [];
  return (
    <>
      <ComputedAmount amount={amount} />
      <span className="block text-xs text-muted-foreground">
        {share.reason === null
          ? t("partial")
          : t("partialBecause", { reason: reasons(share.reason) })}
      </span>
      {rates.length === 0 ? null : (
        <ul className="text-xs text-muted-foreground">
          {rates.map((rate) => (
            <li key={`${rate.cost_category_id}-${rate.year.toString()}`}>
              {t("missingRate", {
                category: rate.label ?? t("unnamed"),
                year: rate.year.toString(),
              })}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** A breakdown by key — a nature of cost, a node of organisation —: amount and share of each. */
function Breakdown({
  title,
  keyName,
  parts,
}: {
  readonly title: string;
  readonly keyName: string;
  readonly parts: readonly AmountByKey[];
}) {
  const t = useTranslations("portfolio.costStructure");
  const bounds = useTranslations("share");
  const locale = useLocale();
  return (
    <ViewSection title={title}>
      <ListTable label={title} columns={[keyName, t("amount"), t("share")]}>
        {parts.map((part) => (
          <TableRow key={part.key}>
            <TableCell className={CELL}>{part.label ?? t("unnamed")}</TableCell>
            <TableCell className={`${CELL} tabular-nums`}>
              {(part.share.params?.missing_rates ?? []).length === 0 ? (
                <ComputedAmount amount={part.amount} />
              ) : (
                <PartialAmount amount={part.amount} share={part.share} />
              )}
            </TableCell>
            <TableCell className={`${CELL} tabular-nums`}>
              <ComputableValue
                value={part.share}
                format={(share) => formatShare(share, locale, bounds)}
              />
            </TableCell>
          </TableRow>
        ))}
      </ListTable>
    </ViewSection>
  );
}

/** Render the structure of the costs: by nature on the budget and the remaining, labour by node. */
export function CostStructureView({
  structure,
}: {
  readonly structure: Schemas["PortfolioCostStructure"];
}) {
  const t = useTranslations("portfolio.costStructure");
  return (
    <>
      <p className="text-sm text-muted-foreground">{t("noActualCost")}</p>
      <CardRow>
        <Breakdown
          title={t("budget")}
          keyName={t("nature")}
          parts={structure.budget_by_cost_type}
        />
        <Breakdown
          title={t("remaining")}
          keyName={t("nature")}
          parts={structure.remaining_by_cost_type}
        />
      </CardRow>
      <Breakdown title={t("labor")} keyName={t("orgNode")} parts={structure.labor_by_org_node} />
    </>
  );
}

/**
 * Render the risks: their total, the heaviest with their project, the coverage of the risks over
 * the perimeter — the reference reserves against the remaining provisions and the cost of the
 * risks occurred, and the signed variance, each a sum the server made (WF-PTF-0090) —, the
 * reestimated cost of the occurred risks in regard of their cost, an information the variance does
 * not count (WF-RIS-0050, #1953), the matrix, the period.
 */
export function PortfolioRisksView({ risks }: { readonly risks: Schemas["PortfolioRisks"] }) {
  const t = useTranslations("portfolio.risks");
  return (
    <>
      <CardRow>
        <ViewSection title={t("provisions")}>
          <FiguresList>
            <ComputedTotal name={t("identifiedTotal")} amount={risks.identified_total} />
            <ComputedTotal name={t("occurred")} amount={risks.period_outcome.occurred_provisions} />
            <ComputedTotal
              name={t("dismissed")}
              amount={risks.period_outcome.dismissed_provisions}
            />
          </FiguresList>
        </ViewSection>
        <ViewSection title={t("coverage")}>
          <FiguresList>
            <ComputedTotal name={t("reserve")} amount={risks.coverage.reserve} />
            <ComputedTotal
              name={t("remainingProvisions")}
              amount={risks.coverage.remaining_provisions}
            />
            <OccurredCost coverage={risks.coverage} />
            <ComputedTotal name={t("coverageVariance")} amount={risks.coverage.coverage_variance} />
          </FiguresList>
        </ViewSection>
      </CardRow>
      <ViewSection title={t("heaviest")}>
        <ListTable label={t("heaviest")} columns={[t("risk"), t("project"), t("provision")]}>
          {risks.heaviest.map((risk) => (
            <TableRow key={risk.risk_id}>
              <TableCell className={CELL}>{risk.label}</TableCell>
              <TableCell className={CELL}>
                <ProjectLink
                  id={risk.project_id}
                  label={risk.project_label}
                  canOpen={risk.can_open}
                />
              </TableCell>
              <TableCell className={`${CELL} tabular-nums`}>
                <ComputedAmount amount={risk.provision_amount} />
              </TableCell>
            </TableRow>
          ))}
        </ListTable>
      </ViewSection>
      <GridCard>
        <PortfolioRiskMatrix matrix={risks.matrix} scope={risks.scope} />
      </GridCard>
    </>
  );
}

/**
 * Render the aggregated workload: its chart — the stack of the load by role, the total of each
 * month and the dashed line of the capacity of the perimeter —, then the table under it: for each
 * role, its capacity and, month by month, its load, its rate and its signal (WF-PTF-0060).
 */
export function WorkloadView({ workload }: { readonly workload: Schemas["PortfolioWorkload"] }) {
  const t = useTranslations("portfolio.workload");
  const bounds = useTranslations("share");
  const locale = useLocale();
  if (workload.roles.length === 0) {
    return (
      <ViewSection title={t("title")}>
        <p className="text-sm text-muted-foreground">{t("none")}</p>
      </ViewSection>
    );
  }
  return (
    <>
      <GridCard>
        <PortfolioWorkloadChart workload={workload} />
      </GridCard>
      <ViewSection title={t("title")}>
        <div className="overflow-x-auto">
          <ListTable
            label={t("title")}
            columns={[
              t("role"),
              t("capacity"),
              // The months of the horizon head the columns; each role has one for each, in order.
              ...workload.months.map((month) => formatMonth(month, locale)),
            ]}
          >
            {workload.roles.map((role) => (
              <TableRow key={role.resource_role_id}>
                <TableCell className={CELL}>{role.label}</TableCell>
                <TableCell className={`${CELL} tabular-nums`}>
                  {t("hours", { hours: formatDecimal(role.capacity_monthly_hours, locale) })}
                </TableCell>
                {role.months.map((month) => (
                  <TableCell key={month.month} className={`${CELL} tabular-nums`}>
                    <span className="flex flex-col">
                      <span>{t("hours", { hours: formatDecimal(month.hours, locale) })}</span>
                      <span className="inline-flex items-center gap-1">
                        <Signal zone={month.zone} variant="icon" />
                        <ComputableValue
                          value={month.load_ratio}
                          format={(ratio) => formatShare(ratio, locale, bounds)}
                        />
                      </span>
                    </span>
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </ListTable>
        </div>
      </ViewSection>
    </>
  );
}

/** A signal of the health of the steering. */
type PilotSignal = Schemas["PilotHealth"]["signals"][number];

/**
 * What a signal names besides its project, as the server gives it: the weeks since the last marked
 * revision, the milestone overdue and its date of reference; nothing for a signal that names none.
 */
function SignalDetail({ signal }: { readonly signal: PilotSignal }) {
  const t = useTranslations("portfolio.pilotHealth.detail");
  const locale = useLocale();
  const params = signal.params ?? {};
  const { weeks_since_last_mark: weeks, milestone_label: milestone } = params;
  const date = params.reference_date;
  if (signal.code === "review_overdue" && weeks !== undefined) {
    return <span className="block text-muted-foreground">{t("reviewOverdue", { weeks })}</span>;
  }
  if (signal.code === "contractual_milestone_overdue" && milestone !== undefined) {
    return (
      <span className="block text-muted-foreground">
        {date === undefined
          ? milestone
          : t("milestoneOverdue", { milestone, date: formatPlanningDate(date, locale) })}
      </span>
    );
  }
  return null;
}

/** Render the signals of the health of the steering, each with its project, which it opens. */
export function PilotHealthView({ health }: { readonly health: Schemas["PilotHealth"] }) {
  const t = useTranslations();
  if (health.signals.length === 0) {
    return (
      <ViewSection title={t("portfolio.pilotHealth.signals")}>
        <p className="text-sm text-muted-foreground">{t("portfolio.pilotHealth.none")}</p>
      </ViewSection>
    );
  }
  return (
    <ViewSection title={t("portfolio.pilotHealth.signals")}>
      <ListTable
        label={t("portfolio.pilotHealth.signals")}
        columns={[
          t("portfolio.pilotHealth.project"),
          t("portfolio.pilotHealth.signal"),
          t("portfolio.pilotHealth.zone"),
        ]}
      >
        {health.signals.map((signal, rank) => (
          // A project may give the same signal twice — two milestones overdue —: its rank tells
          // them apart.
          <TableRow key={`${signal.project_id}-${signal.code}-${rank.toString()}`}>
            <TableCell className={CELL}>
              <ProjectLink
                id={signal.project_id}
                label={signal.project_label}
                canOpen={signal.can_open}
              />
            </TableCell>
            <TableCell className={CELL}>
              {t(`enums.PilotHealth.signals.code.${signal.code}`)}
              <SignalDetail signal={signal} />
            </TableCell>
            <TableCell className={CELL}>
              <Signal zone={signal.zone} />
            </TableCell>
          </TableRow>
        ))}
      </ListTable>
    </ViewSection>
  );
}
