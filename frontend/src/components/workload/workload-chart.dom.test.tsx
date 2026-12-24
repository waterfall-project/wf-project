// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import type { BarSeriesOption, LineSeriesOption } from "echarts/charts";
import { getInstanceByDom } from "echarts/core";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { ChartOption } from "@/components/chart/chart";
import { ChartPatternsProvider } from "@/components/chart/patterns";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatDecimal, formatTimestamp } from "@/i18n/format";
import { expectAccessible } from "@/test/axe";
import { roomForCharts } from "@/test/chart-room";
import { drawnTexts, levelTotals } from "@/test/chart-texts";
import { example } from "@/test/fixtures";

import { WorkloadChart, type WorkloadPlan } from "./workload-chart";
import { WorkloadSection } from "./workload-section";

// The address the lists of the section read, outside the router of the browser.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/workload",
  useSearchParams: () => new URLSearchParams(),
}));

/** What the instance out of the screen was handed, and what became of it. */
const canvas = vi.hoisted(() => ({
  hosts: [] as HTMLElement[],
  options: [] as unknown[],
  images: [] as unknown[],
  disposed: 0,
}));

// The screen draws in SVG, as it does; the image is drawn on a canvas, which the simulated
// document does not paint: an instance in its place records what it is asked to draw.
vi.mock("echarts/core", async (actual) => {
  const echarts = await actual<typeof import("echarts/core")>();
  return {
    ...echarts,
    init: (...args: Parameters<typeof echarts.init>) => {
      const [host, , options] = args;
      if (options?.renderer !== "canvas") {
        return echarts.init(...args);
      }
      if (host instanceof HTMLElement) {
        canvas.hosts.push(host);
      }
      return {
        setOption: (option: unknown) => canvas.options.push(option),
        getDataURL: (image: unknown) => {
          canvas.images.push(image);
          return "data:image/png;base64,iVBORw0KGgo=";
        },
        dispose: () => {
          canvas.disposed += 1;
        },
      };
    },
  };
});

type Revision = components["schemas"]["Revision"];
type OrgNode = components["schemas"]["OrgNode"];

/** The background of the charter in the light mode, as `globals.css` declares its token. */
const BACKGROUND = (() => {
  const css = readFileSync(join(import.meta.dirname, "../../theme/globals.css"), "utf-8");
  const light = /--background:\s*light-dark\((#[0-9a-f]{6}),/i.exec(css)?.[1];
  if (light === undefined) {
    throw new Error("globals.css declares no background token");
  }
  return light;
})();

const WORKLOAD = example("workload") as WorkloadPlan;
const PROJECT = "Modernisation du poste de commande";

/** Where the workload of the witness project comes from, as its screen names it. */
const PROVENANCE = {
  project: PROJECT,
  code: "PRJ-001",
  revision: "Current revision",
  detail:
    "Basis: Remaining of the current revision · Organisation node and its descendants: Bureau d’études électricité",
};

/**
 * Render the workload in English, as the screen hands it over, for an account that asks for the
 * patterns of the series of its charts or not — by default, it never asked.
 */
function english(node: ReactNode, patterns = false) {
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <ChartPatternsProvider patterns={patterns}>{node}</ChartPatternsProvider>
    </NextIntlClientProvider>,
  );
}

/** The workload of the witness project, on the revision under way, or a variant of it. */
function workload(
  variant: (plan: WorkloadPlan) => WorkloadPlan = (plan) => plan,
  patterns = false,
) {
  return english(<WorkloadChart workload={variant(WORKLOAD)} provenance={PROVENANCE} />, patterns);
}

/** The option the drawing of the workload shows, once ECharts has it. */
async function shownOption(): Promise<ChartOption> {
  const image = screen.getByRole("img", {
    name: /^Stacked bars of the load of each resource role/,
  });
  await waitFor(() => {
    expect(getInstanceByDom(image)).toBeDefined();
  });
  return getInstanceByDom(image)?.getOption() as ChartOption;
}

/** The pattern of each series of roles of an option: none for a series drawn plain. */
function decals(option: ChartOption) {
  return (option.series as BarSeriesOption[])
    .filter((each) => each.type === "bar")
    .map((each) => (each.itemStyle?.decal as { symbol?: string } | undefined)?.symbol);
}

/** The links the export clicked: the file the browser is asked to save. */
let saved: { href: string; download: string }[] = [];

beforeEach(() => {
  canvas.hosts = [];
  canvas.options = [];
  canvas.images = [];
  canvas.disposed = 0;
  saved = [];
  // The token of the background, as the charter paints it in the light mode: the simulated
  // document loads no style sheet of the application.
  const style = document.createElement("style");
  style.textContent = `.text-background { color: ${BACKGROUND}; }`;
  document.head.append(style);
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    saved.push({ href: this.href, download: this.download });
  });
});

afterEach(() => {
  document.head.querySelectorAll("style").forEach((style) => {
    style.remove();
  });
  vi.restoreAllMocks();
});

// Each drawing has the room a page gives it: ECharts measures it as it draws.
roomForCharts();

describe("the workload of a project", () => {
  it("writes in its drawing the total of each month at the top of its bar [WF-DEV-0070-A] [US-5360]", async () => {
    workload();
    const image = screen.getByRole("img", {
      name: /^Stacked bars of the load of each resource role/,
    });
    const totals = WORKLOAD.monthly_totals.map((each) => formatDecimal(each.hours, "en"));
    await waitFor(() => {
      expect(drawnTexts(image)).toEqual(expect.arrayContaining(totals));
    });
  });

  it("draws every level total of a chart 320 px wide [WF-DEV-0070-A] [WF-CMP-0010-A] [US-5360]", async () => {
    // Twelve months of two figures: the most that are written level.
    // No labelLayout on level totals: held by the options test of stacked-load.test.ts.
    workload((plan) => ({
      ...plan,
      monthly_totals: Array.from({ length: 12 }, (_, rank) => ({
        month: `${String(2027 + Math.floor(rank / 12))}-${String((rank % 12) + 1).padStart(2, "0")}`,
        hours: "80",
      })),
    }));
    const image = screen.getByRole("img", {
      name: /^Stacked bars of the load of each resource role/,
    });
    await shownOption();
    getInstanceByDom(image)?.resize({ width: 320, animation: { duration: 0 } });
    getInstanceByDom(image)?.getZr().flush();
    expect(levelTotals(image, ["80"])).toEqual({ drawn: 12, covering: 0 });
  });

  it("stacks the load of each role by month in bars, as the API gave them, and draws no capacity nor ratio, the total of each month at the top of its bar [WF-DEV-0070-A]", async () => {
    workload();
    const image = screen.getByRole("img", {
      name: /^Stacked bars of the load of each resource role/,
    });
    await waitFor(() => {
      expect(getInstanceByDom(image)).toBeDefined();
    });
    const option = getInstanceByDom(image)?.getOption() as ChartOption;
    const series = option.series as (BarSeriesOption | LineSeriesOption)[];
    expect(series.slice(0, 2).map((each) => [each.type, each.name])).toEqual([
      ["bar", "Ingénieur électricien"],
      ["bar", "Technicien de mise en service"],
    ]);
    // In plain colours, slim and rounded: the account never asked for the patterns.
    expect(decals(option)).toEqual([undefined, undefined, undefined]);
    expect(series[0]).toMatchObject({ barWidth: "50%", itemStyle: { borderRadius: 3 } });
    // The legend at the top left, an entry a dot; the axis of the hours without its line.
    expect(option.legend).toMatchObject([{ left: 0, icon: "circle", selectedMode: false }]);
    expect(option.yAxis).toMatchObject([{ min: 0, axisLine: { show: false } }]);
    // The wirer, loaded on fewer months, is aligned to the same instants as the other roles: the
    // chart uses the shared function, which stacks by rank.
    const instantsOf = (each: BarSeriesOption | LineSeriesOption | undefined) =>
      (each?.data as unknown[][] | undefined)?.map(([instant]) => instant);
    expect(series[2]?.name).toBe("Monteur câbleur");
    expect(instantsOf(series[2])).toEqual(instantsOf(series[0]));
    expect(instantsOf(series[1])).toEqual(instantsOf(series[0]));
    // What is left of the connection of the terminal blocks and of the drawn tasks under way, in
    // June after the calculation, then the wiring on site and the tasks that follow.
    expect(series[0]?.data?.slice(0, 2)).toEqual([
      ["2026-06-01T00:00:00Z", "1465.75"],
      ["2026-07-01T00:00:00Z", "2622.41"],
    ]);
    // The bars and the totals alone: the capacity of each role, that of the whole installation, is
    // in the table, in regard of its load, never drawn — a line that would crush the bars (#375,
    // option b).
    expect(series.map((each) => each.type)).toEqual(["bar", "bar", "bar", "line"]);
    // One stack, a bar a month divided by role.
    expect(series.slice(0, 3).map((each) => (each as BarSeriesOption).stack)).toEqual([
      "load",
      "load",
      "load",
    ]);
    // The total of a month is the server's, drawn as the label of an invisible line, never a sum.
    const total = series[3] as LineSeriesOption;
    expect(total).toMatchObject({ type: "line", name: "Total", silent: true });
    expect(total.data).toEqual(
      WORKLOAD.monthly_totals.map((each) => [`${each.month}-01T00:00:00Z`, each.hours]),
    );
    const label = total.label?.formatter as (point: unknown) => string;
    const [first] = WORKLOAD.monthly_totals;
    expect(label({ value: [`${first?.month ?? ""}-01T00:00:00Z`, first?.hours] })).toBe(
      new Intl.NumberFormat("en", { minimumFractionDigits: 2 }).format(Number(first?.hours)),
    );
    // Its months on an axis in UTC, June 2026 to August 2029: a tick every six months over so
    // long a range, from the first of 2026 to the first of 2030.
    expect(option.useUTC).toBe(true);
    // The instance gives back each of its components as a list.
    const [xAxis] = option.xAxis as { axisLabel: { customValues: number[] } }[];
    const ticks = xAxis?.axisLabel.customValues.map((tick) => new Date(tick).toISOString());
    expect([ticks?.at(0), ticks?.at(-1), ticks?.length]).toEqual([
      "2026-01-01T00:00:00.000Z",
      "2030-01-01T00:00:00.000Z",
      9,
    ]);
  });

  it("draws its axis of months from the totals of the server, not from the roles [WF-DEV-0070-A]", async () => {
    // A variant of the example, not an answer of the fake back: the totals run one month past the
    // last month of the example, which moves the upper bound of the axis, a tick every six months,
    // to July 2030.
    expect(WORKLOAD.monthly_totals.at(-1)?.month).toBe("2029-08");
    workload((plan) => ({
      ...plan,
      monthly_totals: [...plan.monthly_totals, { month: "2030-02", hours: "10.00" }],
    }));
    const image = screen.getByRole("img", {
      name: /^Stacked bars of the load of each resource role/,
    });
    await waitFor(() => {
      expect(getInstanceByDom(image)).toBeDefined();
    });
    const option = getInstanceByDom(image)?.getOption() as ChartOption;
    const [xAxis] = option.xAxis as { min: number; max: number }[];
    expect([xAxis?.min, xAxis?.max].map((bound) => new Date(bound ?? NaN).toISOString())).toEqual([
      "2026-01-01T00:00:00.000Z",
      "2030-07-01T00:00:00.000Z",
    ]);
  });

  it("draws an axis without bounds nor ticks when the server gives no total [WF-DEV-0070-A]", async () => {
    // A variant of the example, not an answer of the fake back: no total at all.
    workload((plan) => ({ ...plan, monthly_totals: [] }));
    const image = screen.getByRole("img", {
      name: /^Stacked bars of the load of each resource role/,
    });
    await waitFor(() => {
      expect(getInstanceByDom(image)).toBeDefined();
    });
    const option = getInstanceByDom(image)?.getOption() as ChartOption;
    const [xAxis] = option.xAxis as {
      min?: unknown;
      max?: unknown;
      axisLabel: { customValues: number[] };
    }[];
    expect(xAxis?.min).toBeUndefined();
    expect(xAxis?.max).toBeUndefined();
    expect(xAxis?.axisLabel.customValues).toEqual([]);
  });

  it("lists each month of each role, its capacity in regard of its load, and its zone by the one signal, a role without load said so — no ratio [WF-DEV-0070-A] [WF-IHM-0070-A]", () => {
    // La capacité de chaque rôle est affichée : in the table, against the load of each month; the
    // plan of a project presents no ratio of its load to it (#375, option b).
    workload();
    expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "Role",
      "Month",
      "Load (h)",
      "Capacity (h per month)",
      "Zone",
    ]);
    const rows = screen.getAllByRole("row").slice(1);
    const listed = rows.map((row) => row.textContent);
    expect(listed.slice(0, 2)).toEqual([
      "Ingénieur électricienJune 20261,465.752,426.67Nominal",
      "Ingénieur électricienJuly 20262,622.412,426.67Alert",
    ]);
    expect(listed).toContain("Technicien de mise en serviceDecember 20261,183.321,733.33Nominal");
    expect(listed.slice(-2)).toEqual([
      "Monteur câbleurMarch 2028560.98693.33Nominal",
      "Monteur câbleurApril 20289.14693.33Nominal",
    ]);
    expect(listed.join("")).not.toContain("%");
    expect(listed).toHaveLength(38 + 38 + 8);
    expect(screen.getByText(/^Computed on/)).toBeInTheDocument();
  });

  it("lists the plan in a table a screen reader reads as such", async () => {
    // The check of the axis on its own, on a window of the rows — three months of each role rather
    // than the eighty-four of the example (docs/dev/typescript.md, defect 23): the rows are alike.
    const { container } = workload((plan) => ({
      ...plan,
      roles: plan.roles.map((role) => ({ ...role, months: role.months.slice(0, 3) })),
    }));
    expect(screen.getAllByRole("row")).toHaveLength(1 + 3 * 3);
    await expectAccessible(container);
  });

  it("exports at the keyboard a PNG image that bears the name of the project, the revision and the date of calculation, the basis and the node filtered, on the background of the charter [WF-IHM-0130-A]", async () => {
    const user = userEvent.setup();
    workload();
    const command = screen.getByRole("button", { name: "Export as PNG" });
    await user.tab();
    expect(command).toHaveFocus();
    await user.keyboard("{Enter}");

    expect(canvas.options).toHaveLength(1);
    const option = canvas.options[0] as ChartOption;
    expect(option.title).toMatchObject({
      text: `Project workload — ${PROJECT}`,
      subtext: `Revision: Current revision · Basis: Remaining of the current revision · Organisation node and its descendants: Bureau d’études électricité · Computed on ${formatTimestamp(WORKLOAD.context.computed_at, "en")}`,
    });
    // The colour the probe of the token resolves to, as the simulated document writes it back.
    expect(option.backgroundColor).toBe(BACKGROUND);
    // Its legend and its bars as on the screen, below the head — a line of title, a line of
    // provenance, and their margins (12 + 24 + 6 + 16 + 14) —, drawn at once.
    expect(option.legend).toMatchObject({ top: 72, selectedMode: false });
    // The legend and the upright totals of 39 months, under the head of the image.
    expect(option.grid).toMatchObject({ top: 95 + 72 });
    expect(
      (option.series as (BarSeriesOption | LineSeriesOption)[]).map((each) => each.name),
    ).toEqual([
      "Ingénieur électricien",
      "Technicien de mise en service",
      "Monteur câbleur",
      "Total",
    ]);
    expect(option.animation).toBe(false);
    expect(canvas.images).toEqual([{ type: "png", pixelRatio: 2, backgroundColor: BACKGROUND }]);
    expect(saved).toEqual([
      { href: "data:image/png;base64,iVBORw0KGgo=", download: "workload-PRJ-001.png" },
    ]);
    // The instance out of the screen is released, and its host gone.
    expect(canvas.disposed).toBe(1);
    expect(canvas.hosts[0]?.isConnected).toBe(false);
  });
});

describe("the patterns of the roles, on the preference of the account", () => {
  it("tells each role apart in grey by the pattern of its rank, which the legend shows, when the account asks for it; without it, its tooltip and its table name each role [WF-IHM-0070-A]", async () => {
    const roles = WORKLOAD.roles.map((role) => role.label);
    const patterned = workload(undefined, true);
    const option = await shownOption();
    // A pattern each, all apart: a copy in grey still tells the roles apart.
    expect(decals(option)).toEqual(["circle", "triangle", "rect"]);
    expect(option.legend).toMatchObject([{ data: roles, itemWidth: 22 }]);
    expect(option.legend).not.toMatchObject([{ icon: "circle" }]);
    patterned.unmount();

    workload();
    const plain = await shownOption();
    expect(decals(plain)).toEqual([undefined, undefined, undefined]);
    // The tooltip of a month names each role loaded that month.
    const [tooltip] = plain.tooltip as { formatter: (params: unknown) => string }[];
    const said = tooltip?.formatter(
      roles.map((label) => ({
        seriesName: label,
        marker: "",
        value: ["2026-06-01T00:00:00Z", "10.00"],
      })),
    );
    for (const label of roles) {
      expect(said).toContain(label);
    }
    // And the table of the values names each role.
    const named = screen.getAllByRole("rowheader").map((header) => header.textContent);
    expect(new Set(named)).toEqual(new Set(roles));
  });

  it("draws the same workload for two accounts, with the patterns for the one who asked for them and without for the other [WF-ADM-0040-A]", async () => {
    const one = workload(undefined, true);
    const withPatterns = await shownOption();
    one.unmount();
    workload();
    const without = await shownOption();
    // The same data, presented according to the settings of each.
    const data = (option: ChartOption) =>
      (option.series as BarSeriesOption[]).map((each) => [each.name, each.data]);
    expect(data(without)).toEqual(data(withPatterns));
    expect(decals(withPatterns)).toEqual(["circle", "triangle", "rect"]);
    expect(decals(without)).toEqual([undefined, undefined, undefined]);
  });

  it.each([
    [true, ["circle", "triangle", "rect"]],
    [false, [undefined, undefined, undefined]],
  ])(
    "exports a PNG image whose bars bear their patterns as the preference of who exports says: %s [WF-IHM-0130-A]",
    async (patterns, expected) => {
      const user = userEvent.setup();
      workload(undefined, patterns);
      await user.click(screen.getByRole("button", { name: "Export as PNG" }));
      const option = canvas.options[0] as ChartOption;
      const series = option.series as BarSeriesOption[];
      expect(
        series
          .filter((each) => each.type === "bar")
          .map((each) => (each.itemStyle?.decal as { symbol?: string } | undefined)?.symbol),
      ).toEqual(expected);
      // Its legend follows the drawing: a dot without the patterns, the bar with its pattern with
      // them.
      expect((option.legend as { icon?: string }).icon).toBe(patterns ? undefined : "circle");
      expect(saved).toHaveLength(1);
    },
  );
});

describe("the export of the workload from its section", () => {
  it("names in its image the basis the API read and the label of the node the address filters, as the section composes them [WF-IHM-0130-A]", async () => {
    const user = userEvent.setup();
    const marked = example("workload_marked_remaining") as WorkloadPlan;
    english(
      <WorkloadSection
        workload={{ kind: "read", data: marked }}
        asked={{
          basis: "marked_remaining",
          revision: undefined,
          orgNode: "01926f3a-7c00-7000-8000-000000000471",
        }}
        bases={["reference_budget", "marked_remaining", "current_remaining"]}
        marked={(example("revisions_marked") as { items: Revision[] }).items}
        orgNodes={example("org_nodes") as OrgNode[]}
        project={{ label: PROJECT, code: "PRJ-001" }}
        shown={undefined}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Export as PNG" }));
    const option = canvas.options[0] as ChartOption;
    expect(option.title).toMatchObject({
      text: `Project workload — ${PROJECT}`,
      subtext: `Revision: Référence · Basis: Remaining of a marked revision · Organisation node and its descendants: Bureau d'études électricité · Computed on ${formatTimestamp(marked.context.computed_at, "en")}`,
    });
    expect(saved).toEqual([
      { href: "data:image/png;base64,iVBORw0KGgo=", download: "workload-PRJ-001.png" },
    ]);
  });
});
