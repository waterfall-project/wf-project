// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The stacks of bars in a drawing 320 px wide, under a legend of several lines (#7316): what is
 * written over the plot — the totals of the months, the capacity, the currency — stands under the
 * legend, and the room of the legend is taken once; the currency, which names the axis of the
 * spending projection, does not touch the total of a month either (#7324). Read in the SVG ECharts
 * drew.
 */
import { render, screen } from "@testing-library/react";
import { setPlatformAPI } from "echarts/core";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { ChartPatternsProvider } from "@/components/chart/patterns";
import { PortfolioWorkloadChart } from "@/components/portfolio/workload-chart";
import { SpendingChart } from "@/components/spending/spending-chart";
import type { SpendingPlan } from "@/components/spending/spending-rows";
import { CurrencyProvider } from "@/currency/context";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { WorkloadChart, type WorkloadPlan } from "./workload-chart";

type PortfolioWorkload = components["schemas"]["PortfolioWorkload"];

const WIDTH = 320;
/** The height of `h-72`, which the drawing of a chart has without the room of its legend. */
const HEIGHT = 288;

const NAMES = [
  "Technicien de mise en service sur site",
  "Ingénieur électricien des automatismes",
  "Dessinateur projeteur en installation",
];

/** The load of a month, a tick of the axis: its bar reaches the top of the plot. */
const PEAK = "1000.00";

const PROVENANCE = { project: "Poste", code: "PRJ-001", revision: "Current revision" };

/** Months in a row, each as loaded as the axis is high. */
function monthsOf(count: number): string[] {
  return Array.from(
    { length: count },
    (_, rank) =>
      `${String(2027 + Math.floor(rank / 12))}-${String((rank % 12) + 1).padStart(2, "0")}`,
  );
}

/** Three roles of long names, the first of which carries the whole load. */
function rolesOf<R extends { readonly months: readonly object[] }>(
  roles: readonly R[],
  count: number,
) {
  const [role] = roles;
  const [month] = role?.months ?? [];
  if (role === undefined || month === undefined) {
    throw new Error("the example has no loaded role");
  }
  return NAMES.map((label, rank) => ({
    ...role,
    resource_role_id: `role-${String(rank)}`,
    cost_type_id: `type-${String(rank)}`,
    label,
    months:
      rank > 0
        ? []
        : monthsOf(count).map((each) => ({ ...month, month: each, hours: PEAK, amount: PEAK })),
  }));
}

const WORKLOAD = example("workload") as WorkloadPlan;
const PORTFOLIO = example("portfolio_workload") as PortfolioWorkload;
const SPENDING = example("spending") as SpendingPlan;

const CHARTS: Readonly<Record<string, (count: number) => ReactNode>> = {
  "the workload of a project": (count) => (
    <WorkloadChart
      workload={{
        ...WORKLOAD,
        roles: rolesOf(WORKLOAD.roles, count),
        monthly_totals: monthsOf(count).map((month) => ({ month, hours: PEAK })),
      }}
      provenance={PROVENANCE}
    />
  ),
  "the workload of the portfolio": (count) => (
    <PortfolioWorkloadChart
      workload={{
        ...PORTFOLIO,
        capacity_monthly_hours: PEAK,
        roles: rolesOf(PORTFOLIO.roles, count),
        monthly_totals: monthsOf(count).map((month) => ({ month, hours: PEAK })),
      }}
    />
  ),
  "the spending projection": (count) => (
    <SpendingChart
      spending={{
        ...SPENDING,
        cost_types: rolesOf(SPENDING.cost_types, count),
        monthly_totals: monthsOf(count).map((month) => ({ month, amount: PEAK })),
      }}
      provenance={PROVENANCE}
    />
  ),
};

/** The top and the foot of a drawn text: level, 12 px tall; upright, 5.8 px a character. */
function bandOf(text: Element): { readonly top: number; readonly foot: number } {
  const transform = text.getAttribute("transform") ?? "";
  const anchor = Number((transform.match(/-?[\d.]+/g) ?? []).at(-1) ?? NaN);
  if (transform.startsWith("matrix")) {
    return { top: anchor - text.textContent.length * 5.8, foot: anchor };
  }
  const middle = anchor + Number(text.getAttribute("y") ?? 0);
  return { top: middle - 6, foot: middle + 6 };
}

/** Draw a chart 320 px wide: the lines of its legend, and what it writes over its plot. */
function drawnNarrow(chart: ReactNode, patterns: boolean) {
  render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <CurrencyProvider currency="EUR">
        <ChartPatternsProvider patterns={patterns}>{chart}</ChartPatternsProvider>
      </CurrencyProvider>
    </NextIntlClientProvider>,
  );
  const texts = [...screen.getByRole("img").querySelectorAll("text")];
  const legend = texts.filter((text) => NAMES.includes(text.textContent)).map(bandOf);
  // What is written over the plot: a text holding the figure of a total — the totals, the label of
  // a capacity —, and the currency, which names an axis. The ticks of the axis have no decimals.
  const over = texts.filter((text) => /1,000\.00|^EUR$/.test(text.textContent)).map(bandOf);
  // The currency and the totals, each apart: the name of the axis stands above the first total.
  const named = texts.filter((text) => text.textContent === "EUR").map(bandOf);
  const written = texts.filter((text) => /^€?1,000\.00$/.test(text.textContent)).map(bandOf);
  return {
    lines: new Set(legend.map(({ top }) => top)).size,
    foot: Math.max(...legend.map(({ foot }) => foot)),
    over: Math.min(...over.map(({ top }) => top)),
    // The totals alone, as hours or as money: nothing else is exactly their figure.
    totals: written.length,
    // The room between the foot of the name of the axis and the top of the highest total.
    clear: Math.min(...written.map(({ top }) => top)) - Math.max(...named.map(({ foot }) => foot)),
  };
}

beforeAll(() => {
  // ECharts measures a text as `measureIn` estimates it where the document paints none.
  setPlatformAPI({
    measureText: (text, font) => {
      const size = Number(/([\d.]+)px/.exec(font ?? "")?.[1] ?? 12);
      return { width: text === "国" ? size : text.length * size * 0.6 };
    },
  });
});

beforeEach(() => {
  // The size of the drawing as `Chart` styles it: its own height, and the room of its legend.
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(WIDTH);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockImplementation(function (
    this: HTMLElement,
  ) {
    return HEIGHT + Number.parseFloat(this.style.getPropertyValue("--legend-room") || "0");
  });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("a stack of bars 320 px wide, under a legend of three long names (#7316)", () => {
  it.each(
    Object.keys(CHARTS).flatMap((name) =>
      [2, 24].flatMap((count) => [false, true].map((patterns) => [name, count, patterns] as const)),
    ),
  )(
    "writes nothing over the legend, whose room is taken once: %s, %i months, patterns: %s [WF-CMP-0010-A]",
    (name, count, patterns) => {
      const { lines, foot, over, totals } = drawnNarrow(CHARTS[name]?.(count), patterns);
      expect(lines).toBe(3);
      expect(totals).toBeGreaterThan(0);
      // Half of a mark of the patterns stands under the letters of its name.
      const mark = patterns ? 9 : 0;
      expect(over - foot).toBeGreaterThanOrEqual(mark);
      // The padding of the legend, 5 px, the room under it, 16, and what the room of a text keeps
      // over its letters, 12 at most: a room taken twice passes this bound.
      expect(over - foot).toBeLessThanOrEqual(mark + 5 + 16 + 12);
    },
  );
});

describe("the currency of the spending projection 320 px wide (#7324)", () => {
  it.each([2, 24].flatMap((count) => [false, true].map((patterns) => [count, patterns] as const)))(
    "does not touch the total of a month whose bar reaches the top of the plot: %i months, patterns: %s [US-5540]",
    (count, patterns) => {
      const { clear } = drawnNarrow(CHARTS["the spending projection"]?.(count), patterns);
      expect(clear).toBeGreaterThanOrEqual(0);
    },
  );

  it("does not touch it either under a legend of one line, which leaves the plot where it was [US-5540]", () => {
    const [type] = rolesOf(SPENDING.cost_types, 24);
    const spending = {
      ...SPENDING,
      cost_types: type === undefined ? [] : [{ ...type, label: "Travel" }],
      monthly_totals: monthsOf(24).map((month) => ({ month, amount: PEAK })),
    };
    const { clear } = drawnNarrow(
      <SpendingChart spending={spending} provenance={PROVENANCE} />,
      false,
    );
    expect(clear).toBeGreaterThanOrEqual(0);
  });
});
