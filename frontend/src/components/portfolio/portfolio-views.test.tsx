// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatDecimal, TIME_ZONE } from "@/i18n/format";
import { example } from "@/test/fixtures";
import { textOfMarkup } from "@/test/page-stream";

import { PortfolioValueView } from "./portfolio-value";
import { CostStructureView, WorkloadView } from "./portfolio-views";

type Schemas = components["schemas"];

/** What a view says in English, its tags left out, one space apart. */
function text(view: ReactNode): string {
  return textOfMarkup(
    renderToStaticMarkup(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone={TIME_ZONE}>
        {view}
      </NextIntlClientProvider>,
    ),
  )
    .replace(/&lt;/g, "<")
    .replace(/\s+/g, " ");
}

/** A share too small to show, as the catalogue says it in English. */
const TINY = "<0.01%";

describe("the shares of the portfolio, never « 0 % » when they are not nil (#626)", () => {
  it("says a share of the cost structure too small to show below the smallest shown", () => {
    // A variant of `volume/portfolio_cost_structure`: the share of the provision in the remaining,
    // 0.1, changed to 0.00003.
    const structure = example(
      "volume/portfolio_cost_structure",
    ) as Schemas["PortfolioCostStructure"];
    const remaining = structure.remaining_by_cost_type.map((part) =>
      part.label === "Provision"
        ? { ...part, share: { is_computable: true, value: "0.00003", reason: null } }
        : part,
    );
    const said = text(
      <CostStructureView structure={{ ...structure, remaining_by_cost_type: remaining }} />,
    );
    expect(said).toContain(`Provision 151,220,053.68 ${TINY}`);
  });

  it("says a share of a nil total not computable, with its reason [WF-IND-0010-A] [WF-PTF-0080-A]", () => {
    // A variant of `volume/portfolio_cost_structure`: the share of the provision, not computable.
    const structure = example(
      "volume/portfolio_cost_structure",
    ) as Schemas["PortfolioCostStructure"];
    const remaining = structure.remaining_by_cost_type.map((part) =>
      part.label === "Provision"
        ? { ...part, share: { is_computable: false, value: null, reason: "no_total" as const } }
        : part,
    );
    const said = text(
      <CostStructureView structure={{ ...structure, remaining_by_cost_type: remaining }} />,
    );
    expect(said).toContain("The total is zero.");
  });

  it("says a load too small to show below the smallest shown", () => {
    // A variant of `portfolio_workload`: the load of the first month of the first role, 0.9637,
    // changed to 0.00003.
    const workload = example("portfolio_workload") as Schemas["PortfolioWorkload"];
    const [role, ...others] = workload.roles;
    const [month, ...rest] = role?.months ?? [];
    if (role === undefined || month === undefined) {
      throw new Error("The example lacks a role with its months");
    }
    const load = { ...month, load_ratio: { is_computable: true, value: "0.00003", reason: null } };
    const said = text(
      <WorkloadView
        workload={{ ...workload, roles: [{ ...role, months: [load, ...rest] }, ...others] }}
      />,
    );
    expect(said).toContain(`${formatDecimal(month.hours, "en")} h ${TINY}`);
  });

  it("says a conversion rate too small to show below the smallest shown", () => {
    // A variant of `volume/portfolio_value`: its conversion rate, 0.4, changed to 0.00003.
    const value = example("volume/portfolio_value") as Schemas["PortfolioValue"];
    const rate = { is_computable: true, value: "0.00003", reason: null };
    expect(text(<PortfolioValueView value={{ ...value, conversion_rate: rate }} />)).toContain(
      `Conversion rate ${TINY}`,
    );
  });
});

describe("the sections of the views of the portfolio in cards (EP-25, US-2150)", () => {
  /** The cards of section of a view, by their name, in English. */
  function cards(view: ReactNode): string[] {
    const markup = renderToStaticMarkup(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone={TIME_ZONE}>
        {view}
      </NextIntlClientProvider>,
    );
    return [...markup.matchAll(/<section aria-label="([^"]+)" data-slot="section-card"/g)].map(
      (found) => found[1] ?? "",
    );
  }

  it("sets each table of the cost structure in a card named by its title [WF-IHM-0100-A]", () => {
    const structure = example(
      "volume/portfolio_cost_structure",
    ) as Schemas["PortfolioCostStructure"];
    expect(cards(<CostStructureView structure={structure} />)).toEqual([
      "Reference budget by cost type",
      "Remaining to commit by cost type",
      "Labour by organisation node",
    ]);
  });

  it("sets the value of the portfolio in a card named by its title [WF-IHM-0100-A]", () => {
    const value = example("volume/portfolio_value") as Schemas["PortfolioValue"];
    expect(cards(<PortfolioValueView value={value} />)).toEqual(["Portfolio value"]);
  });
});
