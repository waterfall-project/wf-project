// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The perimeter of a view of the portfolio, as the user chooses it (WF-PTF-0010): the states it
 * retains — the projects in progress, to which the offers in pricing may be added, and the projects
 * completed —, the period and the date of calculation, the node of organisation whose roles — its
 * own and those of its descendants — the labour lines are restricted to, offered as the tree the
 * server orders —, and the horizon
 * and the threshold of under-load (WF-PTF-0060), for the views that take them. A choice only
 * changes the address, under the names of the contract, and the page reads anew what the server
 * computes on it. A state shows checked as the address asks it, or, when the address asks none, as
 * the server retained it by default (`scope.states`): the front assumes no default of its own; the
 * last state checked cannot be released, a perimeter retaining at least one. A period the server
 * refuses (422) is said at its field, the start named. A change goes on from the address last asked
 * (`usePendingAddress`). The filters lie in a card of their own (`SectionCard`, EP-25), named by
 * « Périmètre du portefeuille ».
 */
"use client";

import { CalendarRange, ListFilter } from "lucide-react";
import { usePathname } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { type SubmitEvent, useEffect, useId, useOptimistic, useRef, useTransition } from "react";

import { CheckMenu } from "@/components/grid/check-menu";
import { ChoiceFilter } from "@/components/grid/choice-filter";
import { useDatedEntry } from "@/components/grid/dated-entry";
import { PendingAddress, usePendingAddress } from "@/components/grid/pending-address";
import type { PeriodRefusals } from "@/components/grid/period";
import { usePeriodProblem } from "@/components/grid/period-filter";
import { OFFSET } from "@/components/grid/query";
import { ProjectStateBadge } from "@/components/projects/project-state-badge";
import { type NodeChoice, OrgNodeFilter } from "@/components/reference/reference-filters";
import { SectionCard } from "@/components/shell/section-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatPercent } from "@/i18n/format";

import {
  AS_OF,
  FROM,
  HORIZON,
  HORIZONS,
  ORG_NODE,
  type Perimeter,
  PORTFOLIO_STATES,
  type ProjectState,
  parametersHref,
  readStates,
  STATES,
  statesValue,
  type Takes,
  THRESHOLD,
  THRESHOLDS,
  TO,
  WHOLE,
} from "./address";

/** Change parameters of the address last asked, from what it asks. */
function useParameters() {
  const pathname = usePathname();
  const { request } = usePendingAddress();
  return (change: (query: URLSearchParams) => Readonly<Record<string, string | undefined>>) => {
    request((query) => parametersHref(pathname, query, change(query)));
  };
}

/**
 * The filter by state: a menu of boxes, a box for each state of a portfolio, checked as retained —
 * or as last asked, until the server answers —, the state by its badge (#523), as the filter of the
 * home shows it (`CheckMenu`, #2916). « Par défaut » is checked while the address names no state:
 * the server chooses, and the states it retained show checked beside it. Without the states the
 * server retained — a view it did not read —, the states the address names show checked; naming
 * none, the filter is not offered: nothing would say what is retained, and a state checked would
 * restrict the perimeter to it alone in silence.
 */
function StatesFilter({
  asked,
  retained,
}: {
  readonly asked: readonly ProjectState[];
  readonly retained: readonly ProjectState[] | undefined;
}) {
  const t = useTranslations();
  const change = useParameters();
  // The states asked, checked until the server answers for them: the menu would otherwise show the
  // address until the navigation arrives, and again the address should another navigation replace
  // it (défaut n° 21 de `typescript.md`).
  const [last, show] = useOptimistic(asked);
  const [, startTransition] = useTransition();
  const shown = last.length === 0 ? (retained ?? []) : last;
  if (shown.length === 0) {
    return null;
  }
  return (
    <CheckMenu
      label={t("portfolio.perimeter.states")}
      every={t("portfolio.perimeter.byDefault")}
      multiple
      searchable={false}
      options={PORTFOLIO_STATES.map((state) => ({
        value: state,
        text: <ProjectStateBadge state={state} />,
        plain: t(`enums.ProjectState.${state}`),
        // The last state retained stays: releasing it would leave a perimeter of nothing.
        disabled: shown.length === 1 && shown.includes(state),
      }))}
      chosen={shown}
      lifted={last.length === 0}
      onChange={(_values, toggled) => {
        startTransition(() => {
          change((query) => {
            // « Par défaut » lifts the states: the server chooses.
            if (toggled === undefined) {
              show([]);
              return { [STATES]: undefined };
            }
            const before = readStates(query);
            const from = before.length === 0 ? (retained ?? []) : before;
            const next = toggled.checked
              ? [...from.filter((each) => each !== toggled.value), toggled.value as ProjectState]
              : from.filter((each) => each !== toggled.value);
            show(next);
            return { [STATES]: statesValue(next) };
          });
        });
      }}
    />
  );
}

/** The dates a view takes: the bounds of its period, if it has one, and the date of calculation. */
const DATES = { period: ["from", "to", "asOf"], date: ["asOf"] } as const;

/** The fields marked wrong, of which the first takes the focus when a view comes back refused. */
const WRONG = '[aria-invalid="true"]';

/**
 * The bounds of the period, if the view takes one, and the date of calculation, sent together. An
 * entry is dated by the dates of the address (`useDatedEntry`): dates the address changes — back in
 * the history — show anew, and the form keeps the focus. A side of the period the server refuses
 * (422) — an end before the start — is said at its field, the start named, as the period of the
 * actual costs says it (`usePeriodProblem`), and takes the focus each time the view comes back
 * refused.
 */
function DatesForm({
  perimeter,
  fields,
  refused,
}: {
  readonly perimeter: Perimeter;
  readonly fields: (typeof DATES)[keyof typeof DATES];
  readonly refused: PeriodRefusals | undefined;
}) {
  const t = useTranslations("portfolio.perimeter");
  const problemOf = usePeriodProblem("date");
  const form = useRef<HTMLFormElement>(null);
  const ids = { from: useId(), to: useId(), asOf: useId() };
  const { entered, enter, sent } = useDatedEntry<"from" | "to" | "asOf">(
    `${perimeter.from ?? ""}/${perimeter.to ?? ""}/${perimeter.asOf ?? ""}`,
  );
  const dates = {
    from: entered.from ?? perimeter.from ?? "",
    to: entered.to ?? perimeter.to ?? "",
    asOf: entered.asOf ?? perimeter.asOf ?? "",
  };
  const change = useParameters();
  // The sides refused, by what they are and the dates they came back for: a view refused anew takes
  // the focus to its field, the same side refused again too.
  const refusal =
    refused === undefined
      ? undefined
      : JSON.stringify([perimeter.from, perimeter.to, perimeter.asOf, refused]);
  useEffect(() => {
    if (refusal !== undefined) {
      form.current?.querySelector<HTMLElement>(WRONG)?.focus();
    }
  }, [refusal]);
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    // Sent, the dates arrive as the address writes them: only what is typed after them stays.
    sent();
    change(() => ({
      [AS_OF]: dates.asOf,
      ...(fields.length === 1 ? {} : { [FROM]: dates.from, [TO]: dates.to }),
    }));
  };
  return (
    <form
      ref={form}
      aria-label={t("period")}
      onSubmit={submit}
      className="flex flex-wrap items-start gap-2"
    >
      {fields.map((field) => {
        const sideRefusal = field === "asOf" ? undefined : refused?.[field];
        const problem = `${ids[field]}-problem`;
        return (
          <div key={field} className="flex flex-col gap-1">
            <div className="flex items-center gap-2">
              <Label htmlFor={ids[field]}>{t(field)}</Label>
              <Input
                id={ids[field]}
                type="date"
                value={dates[field]}
                // A period is never asked backwards: its start no later than its end (WF-PTF-0010).
                max={field === "from" && dates.to !== "" ? dates.to : undefined}
                min={field === "to" && dates.from !== "" ? dates.from : undefined}
                aria-invalid={sideRefusal === undefined ? undefined : true}
                aria-describedby={sideRefusal === undefined ? undefined : problem}
                onChange={(event) => {
                  enter(field, event.target.value);
                }}
                className="h-8 w-40"
              />
            </div>
            {sideRefusal === undefined ? null : (
              <p id={problem} className="text-xs text-destructive">
                {/* The other side absent, the server completed the period with its default. */}
                {problemOf(sideRefusal, perimeter[field === "from" ? "to" : "from"] === undefined)}
              </p>
            )}
          </div>
        );
      })}
      <Button type="submit" size="sm" variant="outline">
        <CalendarRange aria-hidden="true" className="size-4" />
        {t("apply")}
      </Button>
    </form>
  );
}

/**
 * The values a parameter of a view proposes, and the one chosen when it is none of them: a value
 * the address asks, or the one the server retained, shows chosen under its own name.
 */
function withChosen(proposed: readonly string[], chosen: string | undefined): readonly string[] {
  return chosen === undefined || proposed.includes(chosen) ? proposed : [...proposed, chosen];
}

/** A node of organisation the labour may be restricted to, with its depth in the tree. */
export type { NodeChoice };

/**
 * The parameters of a view: its horizon, its threshold — as the address asks them, or, for the
 * threshold the address does not name, as the server retained it. `null`: offered, on its default;
 * a key absent: not offered. Never `undefined`: the property would be lost on its way from the
 * page, a server component, to the browser.
 */
export interface ViewParameters {
  readonly horizon?: string | null;
  readonly threshold?: string | null;
}

/** The filters of the parameters of a view, those it offers. */
function ViewFilters({ view: { horizon, threshold } }: { readonly view: ViewParameters }) {
  const t = useTranslations("portfolio.perimeter");
  const locale = useLocale();
  return (
    <>
      {horizon === undefined ? null : (
        <ChoiceFilter
          name={HORIZON}
          label={t("horizon")}
          every={t("byDefault")}
          choices={withChosen(HORIZONS, horizon ?? undefined).map((months) => ({
            value: months,
            text: t("months", { months }),
          }))}
          chosen={horizon ?? undefined}
          page={OFFSET}
        />
      )}
      {threshold === undefined ? null : (
        <ChoiceFilter
          name={THRESHOLD}
          label={t("threshold")}
          every={t("byDefault")}
          choices={withChosen(THRESHOLDS, threshold ?? undefined).map((value) => ({
            value,
            text: formatPercent(value, locale),
          }))}
          chosen={threshold ?? undefined}
          page={OFFSET}
        />
      )}
    </>
  );
}

/**
 * What the perimeter shows: what the address asks, what the server retained, what the view takes.
 */
export interface PerimeterBarProps {
  readonly perimeter: Perimeter;
  /** The states the server retained; none for a view it did not read, its period refused. */
  readonly retained?: readonly ProjectState[] | undefined;
  /** What of the perimeter the view takes besides its states and its date: a period, a node. */
  readonly takes?: Takes;
  /** The nodes of organisation, when the view takes one. */
  readonly nodes?: readonly NodeChoice[];
  /** The parameters the view takes, and their value; none, and none is offered. */
  readonly view?: ViewParameters;
  /** The sides of the period the server refused (422), the view then unread; none when read. */
  readonly refused?: PeriodRefusals | undefined;
  /**
   * The view on which a project completed has no effect (WF-PTF-0060, WF-PTF-0110), which says so
   * once the server retains `completed`; none for a view where completed projects count.
   */
  readonly completedWithoutEffect?: "workload" | "pilotHealth";
}

/** The sentence of the catalogue that says, by view, that a project completed has no effect. */
const NO_EFFECT = {
  workload: "completedWithoutEffect.workload",
  pilotHealth: "completedWithoutEffect.pilotHealth",
} as const;

/** Render the perimeter of a view of the portfolio, as the address asks it. */
export function PerimeterBar({
  perimeter,
  retained,
  takes = WHOLE,
  nodes = [],
  view = {},
  refused,
  completedWithoutEffect,
}: PerimeterBarProps) {
  const t = useTranslations("portfolio.perimeter");
  // The parameters share the address last asked with the screen, or among themselves: what is
  // typed while dates sent are on their way survives their arrival, a state chosen meanwhile too.
  return (
    <PendingAddress>
      <SectionCard title={t("label")} icon={ListFilter}>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
          <StatesFilter asked={perimeter.states} retained={retained} />
          <DatesForm
            perimeter={perimeter}
            fields={takes.period ? DATES.period : DATES.date}
            refused={refused}
          />
          {/* No node to choose — none in the reference, none the API lets one read —: none offered,
          unless the address already filters on one, which stays shown to be cleared. */}
          {takes.node && (nodes.length > 0 || perimeter.orgNode !== undefined) ? (
            <OrgNodeFilter
              name={ORG_NODE}
              label={t("orgNode")}
              every={t("everyNode")}
              nodes={nodes}
              chosen={perimeter.orgNode}
              page={OFFSET}
            />
          ) : null}
          <ViewFilters view={view} />
          {/* Read from the states the server retained, never from the address, which may name none:
          the server then chooses, and the front assumes no default of its own. */}
          {completedWithoutEffect !== undefined && retained?.includes("completed") ? (
            <p role="note" className="basis-full text-sm text-muted-foreground">
              {t(NO_EFFECT[completedWithoutEffect])}
            </p>
          ) : null}
        </div>
      </SectionCard>
    </PendingAddress>
  );
}
