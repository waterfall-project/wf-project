// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import type { BarSeriesOption, LineSeriesOption } from "echarts/charts";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import {
  type ChartOption,
  type ChartPalette,
  type ChartProps,
  presented,
} from "@/components/chart/chart";
import { ChartPatternsProvider } from "@/components/chart/patterns";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatDecimal } from "@/i18n/format";
import { expectAccessible } from "@/test/axe";
import { roomForCharts } from "@/test/chart-room";
import { drawnTexts } from "@/test/chart-texts";
import { example } from "@/test/fixtures";

import { WorkloadView } from "./portfolio-views";

type Workload = components["schemas"]["PortfolioWorkload"];

// The charts render as they would, and keep what they were handed: their option among it.
const charts = vi.hoisted((): { props: ChartProps[] } => ({ props: [] }));
vi.mock("@/components/chart/chart", async (original) => {
  const actual = await original<typeof import("@/components/chart/chart")>();
  const { createElement } = await import("react");
  return {
    ...actual,
    Chart: (props: ChartProps) => {
      charts.props.push(props);
      return createElement(actual.Chart, props);
    },
  };
});

/** What the instance out of the screen that draws the exported image was handed. */
const canvas = vi.hoisted(() => ({ options: [] as unknown[] }));

// The screen draws in SVG, as it does; the image is drawn on a canvas, which the simulated
// document does not paint: an instance in its place records what it is asked to draw.
vi.mock("echarts/core", async (actual) => {
  const echarts = await actual<typeof import("echarts/core")>();
  return {
    ...echarts,
    init: (...args: Parameters<typeof echarts.init>) => {
      const [, , options] = args;
      if (options?.renderer !== "canvas") {
        return echarts.init(...args);
      }
      return {
        setOption: (option: unknown) => canvas.options.push(option),
        getDataURL: () => "data:image/png;base64,iVBORw0KGgo=",
        dispose: () => undefined,
      };
    },
  };
});

/** The colours and the font a chart is drawn in, as the probes would read them. */
const PALETTE: ChartPalette = {
  series: ["rgb(1, 1, 1)", "rgb(2, 2, 2)"],
  text: "rgb(3, 3, 3)",
  mark: "rgb(4, 4, 4)",
  axis: "rgb(5, 5, 5)",
  grid: "rgb(6, 6, 6)",
  background: "rgb(7, 7, 7)",
  card: "rgb(8, 8, 8)",
  zones: { nominal: "nominal", watch: "watch", alert: "alert" },
  font: "sans-serif",
  patterns: false,
};

const WORKLOAD = example("portfolio_workload") as Workload;
const NODE_WORKLOAD = example("portfolio_workload_org_node") as Workload;

/** The capacity of the perimeter of the example, as the screen says it in English. */
const CAPACITY = `${formatDecimal(WORKLOAD.capacity_monthly_hours, "en")} h per month`;

/**
 * The symbols of the patterns, which the roles take in their order: the fourth hatched by a turned
 * line across the bar (`BAR_DECALS`), the fifth the first symbol again, laid another way.
 */
const SYMBOLS = ["circle", "triangle", "rect", "rect", "circle"];

/** The symbols the roles of a workload bear, each that of its rank. */
function symbolsOf({ roles }: Workload) {
  return SYMBOLS.slice(0, roles.length);
}

/**
 * The aggregated workload in English, as the page hands it over, for an account that asks for the
 * patterns of the series of its charts or not — by default, it never asked.
 */
function aggregated(workload: Workload = WORKLOAD, patterns = false, locale: "en" | "fr" = "en") {
  charts.props = [];
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <ChartPatternsProvider patterns={patterns}>
        <WorkloadView workload={workload} />
      </ChartPatternsProvider>
    </NextIntlClientProvider>,
  );
}

/** The option of the chart the view drew, in the palette above. */
function drawn() {
  const option = charts.props.at(-1)?.option(PALETTE);
  return { option, series: [option?.series].flat() as (BarSeriesOption | LineSeriesOption)[] };
}

/** The distinct patterns of the series of an option, whole: symbol, size and layout. */
function patternsOf(series: BarSeriesOption[]) {
  return new Set(series.map((each) => JSON.stringify(each.itemStyle?.decal)));
}

/** The two series of the capacity, those that mark a line: its dashed line, then its label. */
function capacityOf(series: (BarSeriesOption | LineSeriesOption)[]) {
  return series.filter((each) => each.markLine !== undefined) as LineSeriesOption[];
}

roomForCharts();

/**
 * The top and the bottom, in pixels of the SVG, of the highest text of the drawing that says
 * `written`: a level text stands 6 px on each side of its middle, an upright one rises from its
 * anchor by less than 6 px a character. The ticks of the axis, which may say the same number, are
 * left of the plot and lower than its top.
 */
function drawnBand(drawing: Element, written: string): readonly [number, number] {
  const bands = [...drawing.querySelectorAll("text")]
    .filter((text) => text.textContent === written)
    .map((text): readonly [number, number] => {
      const transform = text.getAttribute("transform") ?? "";
      const numbers = (transform.match(/-?[\d.]+/g) ?? []).map(Number);
      const anchor = numbers.at(-1) ?? NaN;
      if (transform.startsWith("matrix")) {
        return [anchor - written.length * 6, anchor];
      }
      const middle = anchor + Number(text.getAttribute("y") ?? 0);
      return [middle - 6, middle + 6];
    });
  expect(bands).not.toEqual([]);
  return bands.reduce((highest, each) => (each[0] < highest[0] ? each : highest));
}

/** The name of the drawing: the sentence that says what the chart shows. */
const DRAWING = CATALOGUES.en.portfolio.workload.description;

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the aggregated workload in a stack of bars", () => {
  it("stacks the load of each role by month, the total of each month at the top of its bar, as the server gave them [WF-PTF-0060-A]", () => {
    aggregated();
    const { option, series } = drawn();
    const count = WORKLOAD.roles.length;
    const roles = series.slice(0, count) as BarSeriesOption[];
    expect(roles.map((each) => [each.type, each.name, each.stack])).toEqual(
      WORKLOAD.roles.map((role) => ["bar", role.label, "load"]),
    );
    // In plain colours: the palette says the account never asked for the patterns.
    expect(roles.map((each) => each.itemStyle?.decal)).toEqual(roles.map(() => undefined));
    // With them, each role bears the pattern of the symbol of its rank, and no two the same one:
    // the fifth, whose symbol is the first's, has another texture.
    const patterned = charts.props.at(-1)?.option({ ...PALETTE, patterns: true });
    const withPatterns = ([patterned?.series].flat() as BarSeriesOption[]).slice(0, count);
    expect(withPatterns.map((each) => each.itemStyle?.decal)).toMatchObject(
      symbolsOf(WORKLOAD).map((symbol) => ({ symbol })),
    );
    expect(count).toBe(5);
    expect(patternsOf(withPatterns).size).toBe(count);
    expect(roles.map((each) => each.data)).toEqual(
      WORKLOAD.roles.map((role) =>
        role.months.map(({ month, hours }) => [`${month}-01T00:00:00Z`, hours]),
      ),
    );
    // The total of a month is the server's, drawn as the label of an invisible line, never a sum.
    const total = series[count] as LineSeriesOption;
    expect(total).toMatchObject({ type: "line", name: "Total", silent: true });
    expect(total.data?.slice(0, 2)).toEqual([
      ["2026-06-01T00:00:00Z", "985866.36"],
      ["2026-07-01T00:00:00Z", "1135130.22"],
    ]);
    const label = total.label?.formatter as (point: unknown) => string;
    expect(label({ value: ["2026-06-01T00:00:00Z", "985866.36"] })).toBe("985,866.36");
    // The legend names the roles alone.
    expect(option?.legend).toMatchObject({ data: roles.map((each) => each.name) });
    expect(option?.useUTC).toBe(true);
  });

  it("writes in its drawing the total of each month at the top of its bar, and the capacity above them, readable [WF-PTF-0060-A] [US-5360]", () => {
    aggregated();
    const texts = drawnTexts(screen.getByRole("img", { name: DRAWING }));
    for (const { hours } of WORKLOAD.monthly_totals) {
      expect(texts).toContain(formatDecimal(hours, "en"));
    }
    expect(texts).toContain(`Capacity: ${CAPACITY}`);
    // Its label is not faded away with the line it hangs on, which is not drawn.
    const label = [...document.querySelectorAll("text")].find(
      (each) => each.textContent === `Capacity: ${CAPACITY}`,
    );
    expect(label?.getAttribute("fill-opacity") ?? "1").toBe("1");
  });

  it("draws the capacity of the perimeter the server rendered as a dashed line, and says it [WF-PTF-0060-A]", () => {
    aggregated();
    const { series } = drawn();
    const [line, said] = capacityOf(series);
    expect(line?.data).toEqual([]);
    expect(line?.markLine?.data).toEqual([
      {
        yAxis: WORKLOAD.capacity_monthly_hours,
        lineStyle: { color: PALETTE.mark, type: "dashed" },
      },
    ]);
    // Said above the plot, on an axis of its own, away from the totals of the months.
    expect(said).toMatchObject({ yAxisIndex: 1, data: [] });
    const label = said?.markLine?.label?.formatter as () => string;
    expect(label()).toBe(`Capacity: ${CAPACITY}`);
    expect(screen.getByText(`Capacity of the perimeter: ${CAPACITY}.`)).toBeVisible();
  });

  it("extends the axis to the capacity, which ECharts would cut off, its top a graduation [WF-PTF-0060-A] [US-5540]", () => {
    aggregated();
    const { option } = drawn();
    const { max, interval } = [option?.yAxis].flat()[0] as { max: number; interval: number };
    // The tallest total of the example, 1,135,130.22 h, is under the capacity, 1,148,853.33 h.
    expect([max, interval]).toEqual([1_200_000, 200_000]);
    expect(max).toBeGreaterThan(Number(WORKLOAD.capacity_monthly_hours));
    // What ECharts then writes up the axis, in the SVG it drew: no figure out of step.
    const written = [...document.querySelectorAll("svg text")].map((each) => each.textContent);
    expect(written).toContain("1,200,000");
    expect(written).not.toContain("1,148,853.33");
  });

  it("ranks the points of a role loaded on fewer months at the ranks of the others, and lists none of its empty months in the tooltip [WF-DEV-0070-A]", () => {
    // A variant of the example, not an answer of the fake back: the last role keeps its last two
    // months, as the service gives a role only the months it is loaded on.
    const others = WORKLOAD.roles.slice(0, -1);
    const last = WORKLOAD.roles.at(-1);
    if (others.length === 0 || last === undefined) {
      throw new Error("The example lacks two roles");
    }
    aggregated({ ...WORKLOAD, roles: [...others, { ...last, months: last.months.slice(-2) }] });
    const { series, option } = drawn();
    const a = series[0] as BarSeriesOption;
    const c = series[others.length] as BarSeriesOption;
    const instants = (data: BarSeriesOption["data"]) =>
      data?.map((point) => (point as string[])[0]);
    expect(instants(c.data)).toEqual(instants(a.data));
    expect(c.data?.slice(0, 4).map((point) => (point as string[])[1])).toEqual([
      "-",
      "-",
      "-",
      "-",
    ]);
    const tooltip = option?.tooltip as { formatter: (params: unknown) => string };
    const month = c.data?.[0] as string[];
    expect(
      tooltip.formatter([
        { seriesName: last.label, marker: "", value: month },
        { seriesName: "Total", marker: "", value: [month[0], "10.00"] },
      ]),
    ).toBe(["<b>June 2026</b>", "Total <b>10.00 h</b>"].join("<br/>"));
  });

  it("lists the roles and their hours in the tooltip of a month, the label of a role escaped", () => {
    aggregated();
    const { option } = drawn();
    const tooltip = option?.tooltip as { formatter: (params: unknown) => string };
    const row = (name: string, hours: string, marker: string) => ({
      seriesName: name,
      marker,
      value: ["2026-07-01T00:00:00Z", hours],
    });
    expect(
      tooltip.formatter([
        row("Ingénieur <b>électricien</b>", "733321.89", "<i></i>"),
        row("Monteur câbleur", "0", "<u></u>"),
        row("Total", "1135130.19", ""),
      ]),
    ).toBe(
      [
        "<b>July 2026</b>",
        "<i></i>Ingénieur &lt;b&gt;électricien&lt;/b&gt; <b>733,321.89 h</b>",
        "<u></u>Monteur câbleur <b>0 h</b>",
        "Total <b>1,135,130.19 h</b>",
      ].join("<br/>"),
    );
  });

  it("shows the zone the server rendered for a month, a month at 120 % of the capacity signalled as such [WF-PTF-0060-A]", async () => {
    // The front shows the zone the server renders, it classes nothing: a variant of
    // `portfolio_workload` whose first month of the first role, 0.9637, is written as the server
    // would write it at 1.2, in the alert zone.
    const [role, ...others] = WORKLOAD.roles;
    const [month, ...rest] = role?.months ?? [];
    if (role === undefined || month === undefined) {
      throw new Error("The example lacks a role with its months");
    }
    const overloaded = {
      ...month,
      load_ratio: { is_computable: true, value: "1.2", reason: null },
      zone: "alert" as const,
    };
    const { container } = aggregated({
      ...WORKLOAD,
      roles: [{ ...role, months: [overloaded, ...rest] }, ...others],
    });
    const figure = screen.getByRole("figure", { name: "Stacked load by role and by month" });
    const table = screen.getByRole("table", { name: "Load by role and by month" });
    // Under the chart, in the order of the page.
    expect(figure.compareDocumentPosition(table)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    const cells = within(
      screen.getByRole("row", { name: (name) => name.startsWith(role.label) }),
    ).getAllByRole("cell");
    expect(cells[1]).toHaveTextContent(`${formatDecimal(role.capacity_monthly_hours, "en")} h`);
    expect(cells[2]).toHaveTextContent(`${formatDecimal(month.hours, "en")} h`);
    expect(cells[2]).toHaveTextContent("120%");
    // The zone the server classes the month in, by the one signal.
    expect(cells[2]?.querySelector("[role=img]")).toHaveAccessibleName("Alert");
    await expectAccessible(container);
  });

  it("lists the total of each month in the values of the chart", () => {
    aggregated();
    const figure = screen.getByRole("figure", { name: "Stacked load by role and by month" });
    const rows = within(figure).getAllByRole("row", { hidden: true });
    expect(rows[0]).toHaveTextContent("MonthTotal (h)");
    expect(rows[1]).toHaveTextContent("June 2026985,866.36");
    expect(rows).toHaveLength(1 + WORKLOAD.monthly_totals.length);
  });
});

describe("the export of the aggregated workload", () => {
  it("names the perimeter, the node of organisation and the date of calculation in the image [WF-IHM-0130-A]", () => {
    aggregated(NODE_WORKLOAD);
    const exported = charts.props.at(-1)?.exported?.();
    expect(exported).toEqual({
      title: "Aggregated workload",
      subtitle:
        "In progress and Pricing · 300 projects · calculated on 3 Jun 2026 · Horizon: June 2026 to November 2026 · Labour of Direction technique and of its descendants",
      fileName: "aggregated-workload-portfolio-2026-06-03.png",
    });
    expect(screen.getByRole("button", { name: "Export as PNG" })).toBeVisible();
  });

  it.each([
    [true, symbolsOf(NODE_WORKLOAD)],
    [false, NODE_WORKLOAD.roles.map(() => undefined)],
  ])(
    "draws in its image the patterns of the roles as the preference of who exports says: %s [WF-IHM-0130-A]",
    async (patterns, expected) => {
      canvas.options = [];
      vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
      aggregated(NODE_WORKLOAD, patterns);
      await userEvent.click(screen.getByRole("button", { name: "Export as PNG" }));
      const option = canvas.options[0] as ChartOption;
      const roles = (option.series as BarSeriesOption[]).filter((each) => each.type === "bar");
      expect(roles).toHaveLength(NODE_WORKLOAD.roles.length);
      expect(
        roles.map((each) => (each.itemStyle?.decal as { symbol?: string } | undefined)?.symbol),
      ).toEqual(expected);
      expect(patternsOf(roles).size).toBe(patterns ? roles.length : 1);
    },
  );
});

describe("the aggregated workload far below its capacity [US-4330]", () => {
  /** The case of #5644: 1,360,666.67 h of capacity, a load of 1,900 to 22,189.02 h a month. */
  const LIGHT: Workload = {
    ...WORKLOAD,
    capacity_monthly_hours: "1360666.67",
    monthly_totals: [
      { month: "2026-06", hours: "1900.00" },
      { month: "2026-07", hours: "22189.02" },
      { month: "2026-08", hours: "9000.50" },
    ],
  };

  it("binds the axis by the load and says the capacity by a label at the top, no line out of the field [US-4330]", () => {
    aggregated(LIGHT);
    const { option, series } = drawn();
    const { max } = [option?.yAxis].flat()[0] as { max: number };
    // Every bar is visible: the axis stops a little above the tallest, 22,189.02 h.
    expect(max).toBeGreaterThan(22_189.02);
    expect(max).toBeLessThan(22_189.02 * 2);
    // The lowest bar, 1,900 h, is still readable: more than 5 % of the axis (#5644).
    expect(1900 / max).toBeGreaterThan(0.05);
    const [line, said] = capacityOf(series);
    expect(line?.markLine?.data).toEqual([]);
    const label = said?.markLine?.label?.formatter as () => string;
    expect(label()).toBe("Capacity: 1,360,666.67 h per month");
    // Hung at the top of the hidden axis, at the right end of the plot, and no line drawn.
    expect(said?.markLine?.data).toEqual([{ yAxis: 1, name: label() }]);
    expect(said?.markLine?.label?.position).toBe("insideEndTop");
    expect(said?.markLine?.lineStyle).toEqual({ width: 0 });
  });

  it("writes that label on the screen, though its line is not drawn [US-4330]", () => {
    aggregated(LIGHT);
    const { series } = drawn();
    const [, said] = capacityOf(series);
    // ECharts gives a label the opacity of its line unless it has its own (#7201): the line is
    // hidden by its width.
    const { label, lineStyle } = said?.markLine ?? {};
    expect(lineStyle?.width).toBe(0);
    expect(label?.opacity ?? lineStyle?.opacity ?? 1).toBe(1);
    const figure = screen.getByRole("figure", { name: "Stacked load by role and by month" });
    const written = [...within(figure).getByRole("img").querySelectorAll("text")].find(
      (text) => text.textContent === "Capacity: 1,360,666.67 h per month",
    );
    expect(written).toBeDefined();
    expect(written?.getAttribute("fill-opacity") ?? written?.getAttribute("opacity") ?? "1").toBe(
      "1",
    );
  });

  it("leaves the label of the capacity a band of its own, under the legend and above the totals [US-4330] [US-5360]", () => {
    aggregated(LIGHT);
    const { option, series } = drawn();
    const { top } = option?.grid as { top: number };
    const [, said] = capacityOf(series);
    const [, above] = said?.markLine?.label?.distance as number[];
    // From the plot up: the room of the totals, the label of the capacity, then the legend.
    expect(above).toBeGreaterThanOrEqual(18);
    expect(top - (above ?? 0)).toBeGreaterThanOrEqual(40 + 16);
  });

  it("keeps that band under a legend of the patterns wrapped on two lines and more [US-4330] [WF-IHM-0070-A]", () => {
    const roles = WORKLOAD.roles.map((role, rank) => ({
      ...role,
      label: `Ingénieur mécanicien ${rank.toString()}`,
    }));
    const patterned = { ...PALETTE, patterns: true };
    expect(roles.length).toBeGreaterThanOrEqual(2);
    // The capacity in the reach of the bars, then far above them: its label is above the plot.
    for (const workload of [WORKLOAD, LIGHT]) {
      aggregated({ ...workload, roles }, true);
      const option = charts.props.at(-1)?.option(patterned) ?? {};
      // A width under which each name takes a line of its own.
      const topOf = (shown: ChartOption) =>
        (presented(shown, patterned, 240).grid as { top: number }).top;
      const [, said] = capacityOf([option.series].flat() as LineSeriesOption[]);
      const [, above] = said?.markLine?.label?.distance as number[];
      const legend = topOf({ ...option, plotBand: 0 });
      expect(legend).toBeGreaterThan((option.grid as { top: number }).top);
      // The label, 18 px, over the room of the totals.
      expect(topOf(option)).toBe(legend + 18 + (above ?? 0));
    }
  });

  it.each([
    ["level", ["990.00", "1000.00", "400.00"]],
    ["upright", ["1340000.50", "1360666.67", "1340000.50", "1360666.67", "900000.00", "1.00"]],
  ])(
    "draws the label of the capacity clear of the totals that reach it, %s [US-4330] [US-5360]",
    (_, hours) => {
      const capacity = hours[1] ?? "";
      const months = hours.map((each, rank) => ({
        month: `2026-${String(rank + 6).padStart(2, "0")}`,
        hours: each,
      }));
      // One role that carries the whole load, so that the bars reach the capacity.
      aggregated({
        ...WORKLOAD,
        capacity_monthly_hours: capacity,
        monthly_totals: months,
        roles: WORKLOAD.roles.slice(0, 1).map((role) => ({
          ...role,
          months: months.flatMap((each) => role.months.slice(0, 1).map((m) => ({ ...m, ...each }))),
        })),
      });
      const drawing = screen.getByRole("img", { name: DRAWING });
      const said = `Capacity: ${formatDecimal(capacity, "en")} h per month`;
      const [, bottom] = drawnBand(drawing, said);
      for (const each of hours) {
        const [top] = drawnBand(drawing, formatDecimal(each, "en"));
        expect(top).toBeGreaterThanOrEqual(bottom);
      }
    },
  );

  it.each([
    ["en", "Capacity: 1,360,666.67 h per month"],
    ["fr", "Capacité : 1\u202f360\u202f666,67 h par mois"],
  ] as const)(
    "draws the same label and axis in the exported image, in %s [US-4330]",
    async (locale, label) => {
      canvas.options = [];
      vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
      aggregated(LIGHT, false, locale);
      await userEvent.click(
        screen.getByRole("button", { name: locale === "en" ? "Export as PNG" : /PNG/ }),
      );
      const option = canvas.options[0] as ChartOption;
      const said = (option.series as LineSeriesOption[]).find((each) => each.yAxisIndex === 1);
      expect((said?.markLine?.label?.formatter as () => string)()).toBe(label);
      expect(([option.yAxis].flat()[0] as { max: number }).max).toBeLessThan(50_000);
      expect((option.grid as { top: number }).top).toBeGreaterThanOrEqual(64);
    },
  );
});
