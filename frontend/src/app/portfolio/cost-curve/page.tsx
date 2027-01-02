// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The S-curve of the portfolio (FBS-2.6, WF-PTF-0100), at the route of its function: over the
 * horizon the address asks (`horizon_months`), the three cumulative curves of the projects of the
 * perimeter — the reference budget, the actual cost to the date of calculation, the project
 * managers' projection beyond — summed month by month by the server (WF-IND-0100). Read as
 * cash-out when the address asks it (`payment_delays`, the convention of the indicators of a
 * project), the server shifts the curves of each project by its payment delays and details the
 * cash-out month by month, the past and the forecast, which a second chart shows. Nothing is
 * summed nor shifted here; the command only changes the address, the rest of it kept. The period
 * of the projects completed it adds to the perimeter is the address's (`from`, `to`), the months of
 * the curve those of the horizon, whatever the period (WF-PTF-0100); a period the server refuses is
 * said at its field, the view unread (`RefusedView`).
 */
import { Banknote } from "lucide-react";
import type { Metadata } from "next";
import { useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { serverClient } from "@/api/server";
import { PendingAddress } from "@/components/grid/pending-address";
import { PAYMENT_DELAYS } from "@/components/indicators/indicator-sections";
import {
  parametersHref,
  perimeterQuery,
  readHorizon,
  readPerimeter,
} from "@/components/portfolio/address";
import { PerimeterBar } from "@/components/portfolio/perimeter";
import { CashOutChart, PortfolioCurveChart } from "@/components/portfolio/portfolio-charts";
import { PortfolioHeader, portfolioLabel } from "@/components/portfolio/portfolio-header";
import { ViewSection } from "@/components/portfolio/portfolio-value";
import { GridCard } from "@/components/shell/grid-card";
import { FUNCTION_DENSITY } from "@/components/shell/function-display";
import { Screen } from "@/components/shell/page-header";
import { AppLink } from "@/components/ui/app-link";
import { buttonVariants } from "@/components/ui/button";
import { type PageSearchParams, pageSearch } from "@/navigation/context";

import { screenMetadata } from "../../title";
import { readView, RefusedView } from "../refused";

type Schemas = components["schemas"];

/** The S-curve takes a period (WF-PTF-0010), not a node of organisation. */
const TAKES = { period: true, node: false } as const;

/** The route of the screen. */
const ROUTE = "/portfolio/cost-curve";

/** Title the tab with the function. */
export function generateMetadata(): Promise<Metadata> {
  return screenMetadata(portfolioLabel("portfolio_cost_curve"));
}

/** The query of the address as Next hands it, the first value of each parameter. */
function queryOf(search: PageSearchParams): URLSearchParams {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(search)) {
    const first = typeof value === "string" ? value : value?.[0];
    if (first !== undefined) {
      query.set(name, first);
    }
  }
  return query;
}

/**
 * The command that reads the S-curve as cash-out, or comes back to the cumulative costs: as the
 * server says the curves are — shifted or not —, not as asked.
 */
function PaymentDelaysToggle({
  shifted,
  query,
}: {
  readonly shifted: boolean;
  readonly query: URLSearchParams;
}) {
  const t = useTranslations("portfolio.costCurve");
  return (
    <AppLink
      href={parametersHref(ROUTE, query, { [PAYMENT_DELAYS]: shifted ? undefined : "true" })}
      scroll={false}
      className={buttonVariants({ variant: "outline", size: "sm" })}
    >
      <Banknote aria-hidden="true" />
      {shifted ? t("undelay") : t("delay")}
    </AppLink>
  );
}

/**
 * The card of the S-curve: the command that reads it as cash-out, outlined, at the right of the
 * title of the card, and the chart, which names itself and holds its own commands.
 */
function CurveSection({
  curves,
  query,
}: {
  readonly curves: Schemas["PortfolioCostCurve"];
  readonly query: URLSearchParams;
}) {
  const t = useTranslations("portfolio.costCurve");
  return (
    <ViewSection
      title={t("section")}
      commands={<PaymentDelaysToggle shifted={curves.payment_delays} query={query} />}
    >
      <PortfolioCurveChart curves={curves} scope={curves.scope} />
    </ViewSection>
  );
}

/** Render the S-curve of the portfolio, on the perimeter and the horizon asked. */
export default async function PortfolioCostCurvePage({
  searchParams,
}: {
  searchParams: Promise<PageSearchParams>;
}) {
  const asked = await searchParams;
  const search = pageSearch(asked);
  const perimeter = readPerimeter(search);
  const horizon = readHorizon(search);
  const delays = search.get(PAYMENT_DELAYS) === "true";
  const read = await readView("getPortfolioCostCurve", () =>
    serverClient().GET("/portfolio/cost-curve", {
      params: {
        query: {
          ...perimeterQuery(perimeter, TAKES),
          ...(horizon === undefined ? {} : { horizon_months: Number(horizon) }),
          ...(delays ? { payment_delays: true } : {}),
        },
      },
    }),
  );
  if (read.kind === "refused") {
    return (
      <PendingAddress>
        <RefusedView
          fn="portfolio_cost_curve"
          perimeter={perimeter}
          refused={read.refused}
          takes={TAKES}
          view={{ horizon: horizon ?? null }}
        />
      </PendingAddress>
    );
  }
  const answer = read.data;
  return (
    <PendingAddress>
      <Screen density={FUNCTION_DENSITY.portfolio_cost_curve}>
        <PortfolioHeader fn="portfolio_cost_curve" scope={answer.scope} />
        <PerimeterBar
          perimeter={perimeter}
          retained={answer.scope.states}
          takes={TAKES}
          view={{ horizon: horizon ?? null }}
        />
        <CurveSection curves={answer} query={queryOf(asked)} />
        {answer.cash_out_by_month === null ? null : (
          <GridCard>
            <CashOutChart months={answer.cash_out_by_month} scope={answer.scope} />
          </GridCard>
        )}
      </Screen>
    </PendingAddress>
  );
}
