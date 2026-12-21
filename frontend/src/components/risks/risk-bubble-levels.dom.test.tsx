// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The risk matrix on its scales by levels, its legend, its band of the opportunities and its
 * bubbles moved apart (US-4350); what the chart drew before it is tested beside it
 * (`risk-bubble-chart.dom.test.tsx`).
 */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ScatterSeriesOption } from "echarts/charts";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { ChartOption, ChartPalette, ChartProps } from "@/components/chart/chart";
import { CATALOGUES } from "@/i18n/catalogues";
import { roomForCharts } from "@/test/chart-room";
import { example } from "@/test/fixtures";

import { bandHeight, opportunityLargest } from "./bubble-frame";
import { PortfolioRiskMatrix, ProjectRiskMatrix } from "./risk-bubble-chart";
import type { RiskMatrix } from "./risk-matrix";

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

// The image is drawn on a canvas, which the simulated document does not paint: an instance in its
// place records the option it is asked to draw.
const exports = vi.hoisted(() => ({ options: [] as ChartOption[] }));
vi.mock("echarts/core", async (actual) => {
  const echarts = await actual<typeof import("echarts/core")>();
  return {
    ...echarts,
    init: (...args: Parameters<typeof echarts.init>) =>
      args[2]?.renderer === "canvas"
        ? {
            setOption: (option: ChartOption) => {
              exports.options.push(option);
            },
            getDataURL: () => "data:image/png;base64,iVBORw0KGgo=",
            dispose: () => undefined,
          }
        : echarts.init(...args),
  };
});

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/risks",
  useSearchParams: () => new URLSearchParams(),
}));

/** The colours and the font a chart is drawn in, as the probes would read them. */
const PALETTE: ChartPalette = {
  series: ["rgb(1, 1, 1)", "rgb(2, 2, 2)", "rgb(8, 8, 8)"],
  text: "rgb(3, 3, 3)",
  mark: "rgb(4, 4, 4)",
  axis: "rgb(5, 5, 5)",
  grid: "rgb(6, 6, 6)",
  background: "rgb(7, 7, 7)",
  card: "rgb(8, 8, 8)",
  zones: { nominal: "zone-nominal", watch: "zone-watch", alert: "zone-alert" },
  font: "sans-serif",
  patterns: false,
};

const MATRIX = example("risk_matrix") as RiskMatrix;
const RISKS = example("volume/portfolio_risks") as components["schemas"]["PortfolioRisks"];
const CABLING = "01926f3a-7c00-7000-8000-000000000751";
const TWIN = "twin-of-the-cabling";

/** The risk of rewiring, and a lighter twin at its very values: their bubbles would cover. */
const TWINS: RiskMatrix = {
  ...MATRIX,
  points: [
    ...MATRIX.points,
    ...MATRIX.points
      .filter(({ risk_id: id }) => id === CABLING)
      .map((point) => ({ ...point, risk_id: TWIN, label: "Twin", severity_amount: "100000.00" })),
  ],
};

/** A bubble as the chart draws it. */
interface Drawn {
  readonly id: string;
  readonly value: readonly number[];
  readonly symbolSize: number;
}

/** An axis by levels, as the option gives it. */
interface Axis {
  readonly min: number;
  readonly max: number;
  readonly axisLabel: { customValues: number[]; formatter: (value: number) => string };
}

/** A line of a series, from one point to another. */
type Line = readonly [{ readonly coord: readonly number[] }, { readonly coord: readonly number[] }];

/** The matrix of a project in English. */
function project(matrix: RiskMatrix = MATRIX) {
  charts.props = [];
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <ProjectRiskMatrix
        matrix={matrix}
        provenance={{ project: "Modernisation", code: "PRJ-001", revision: "V1" }}
        computedAt="2026-06-03T14:05:00Z"
      />
    </NextIntlClientProvider>,
  );
}

/** The matrix of the portfolio in English. */
function portfolio(matrix: RiskMatrix) {
  charts.props = [];
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <PortfolioRiskMatrix matrix={matrix} scope={RISKS.scope} />
    </NextIntlClientProvider>,
  );
}

/** The option the chart drew, and its series: the bubbles of each zone, the size, the band. */
function drawn() {
  const option = charts.props.at(-1)?.option(PALETTE);
  const series = [option?.series].flat() as ScatterSeriesOption[];
  return { option, bubbles: series.slice(2, 5), size: series[5], band: series[6] };
}

/** The bubbles of every zone, by the risk they stand for. */
function bubblesById(): Record<string, Drawn> {
  return Object.fromEntries(
    drawn()
      .bubbles.flatMap((each) => each.data as Drawn[])
      .map((each) => [each.id, each] as const),
  );
}

roomForCharts();

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the risk matrix on a scale by levels", () => {
  it("bears the bounds of the levels on the ticks: each lower bound, the probability up to 100 %, the open end of the severity bare [US-4350]", () => {
    project();
    const { option } = drawn();
    const across = option?.xAxis as Axis;
    const up = option?.yAxis as Axis;
    expect([across.min, across.max]).toEqual([0, 4]);
    expect(across.axisLabel.customValues.map((value) => across.axisLabel.formatter(value))).toEqual(
      ["0%", "10%", "30%", "60%", "100%"],
    );
    expect(up.max).toBe(4);
    expect(up.axisLabel.customValues.map((value) => up.axisLabel.formatter(value))).toEqual([
      "0%",
      "1%",
      "5%",
      "10%",
    ]);
  });

  it("leaves above the plot the lines of the legend it draws [US-4820]", () => {
    project();
    const { option } = drawn();
    const legend = option?.legend as {
      padding: number;
      itemGap: number;
      itemHeight: number;
      textStyle: { lineHeight: number };
    };
    // A line is as high as the higher of its icon and its text, both as ECharts is given them.
    const line = Math.max(legend.itemHeight, legend.textStyle.lineHeight);
    // The padding, three lines, the two gaps between them, then 5 pixels before the plot.
    expect((option?.grid as { top: number }).top).toBe(
      legend.padding + 3 * line + 2 * legend.itemGap + 5,
    );
  });

  it("tells in a legend the colour and the stroke of each zone, what the size of a bubble measures, and the opportunity, inert [US-4350]", () => {
    project();
    const { option, size, band } = drawn();
    const legend = option?.legend as {
      selectedMode: boolean;
      data: { name: string; icon: string; itemStyle: Record<string, unknown> }[];
    };
    expect(legend.selectedMode).toBe(false);
    expect(legend.data.map(({ name, icon }) => [name, icon])).toEqual([
      ["Nominal", "rect"],
      ["Watch", "rect"],
      ["Alert", "rect"],
      ["Size: severity in amount", "circle"],
      ["Opportunity: lower band", "rect"],
    ]);
    // A zone: a frame in its colour and in the stroke of its sides, on the ground of the page.
    expect(legend.data.slice(0, 3).map(({ itemStyle }) => itemStyle)).toEqual(
      (
        [
          ["zone-nominal", "solid"],
          ["zone-watch", "dashed"],
          ["zone-alert", "dotted"],
        ] as const
      ).map(([colour, stroke]) => ({
        color: PALETTE.background,
        borderColor: colour,
        borderWidth: 2,
        borderType: stroke,
        opacity: 1,
      })),
    );
    // The two entries that are no zone are series of their own, without a point.
    expect([size?.name, size?.data, band?.name, band?.data]).toEqual([
      "Size: severity in amount",
      [],
      "Opportunity: lower band",
      [],
    ]);
  });

  it("draws the opportunities in a band of their own under the matrix, named and not coloured, the probability axis under it [US-4350]", () => {
    project(example("risk_matrix_opportunity") as RiskMatrix);
    const { option, band } = drawn();
    const [[from, to]] = band?.markArea?.data as unknown as [
      [
        { name: string; xAxis: number; yAxis: number; itemStyle: { color: string } },
        { xAxis: number; yAxis: number },
      ],
    ];
    expect([from.name, from.xAxis, from.yAxis, to.xAxis, to.yAxis]).toEqual([
      "Opportunities",
      0,
      -0.8,
      4,
      -0.2,
    ]);
    expect(from.itemStyle.color).toBe(PALETTE.background);
    expect(option?.yAxis).toMatchObject({ min: -0.8 });
    expect(option?.xAxis).toMatchObject({ axisLine: { onZero: false } });
    // The one opportunity is in the band, every other risk above the foot of the matrix.
    const opportunities = Object.values(bubblesById()).filter(({ value }) => (value[1] ?? 0) < 0);
    expect(opportunities.map(({ value }) => value[1])).toEqual([-0.5]);
  });

  it("keeps the bubble of an opportunity, even the heaviest of the chart, within its band: not larger than the band is high in the least room, so as not to spill over onto the axis nor the matrix [US-4350]", () => {
    const matrix = example("risk_matrix_opportunity") as RiskMatrix;
    // The opportunity weighs the most of the chart: it would be drawn 40 points across.
    const heavy: RiskMatrix = {
      ...matrix,
      points: matrix.points.map((point) =>
        Number(point.severity_ratio.value) < 0
          ? { ...point, severity_amount: "-999999999.00" }
          : point,
      ),
    };
    project(heavy);
    const opportunity = Object.values(bubblesById()).find(({ value }) => (value[1] ?? 0) < 0);
    expect(opportunity?.symbolSize).toBe(opportunityLargest(4));
    expect(opportunity?.symbolSize).toBeLessThan(bandHeight(4));
    expect(opportunity?.symbolSize).toBeGreaterThanOrEqual(12);
  });

  it("moves apart two bubbles that would cover each other, the lighter one led to its exact value by a thin line, both named where they are drawn [US-4350]", () => {
    project(TWINS);
    const by = bubblesById();
    const exact = [2 + 1 / 3, 1 + 0.0078 / 0.04];
    const near = (value: readonly number[] | undefined) =>
      (value ?? []).map((each) => Math.round(each * 1e9) / 1e9);
    // The heavier keeps its place; the lighter is moved.
    expect(near(by[CABLING]?.value)).toEqual(near(exact));
    const twin = by[TWIN]?.value;
    expect(twin).not.toEqual(by[CABLING]?.value);
    // The thin line of the watch zone, under the bubbles, from the exact value to the one moved.
    const watch = drawn().bubbles.find(({ name }) => name === "Watch");
    expect(watch?.markLine).toMatchObject({ silent: true, z: 2, lineStyle: { width: 1 } });
    const lines = watch?.markLine?.data as unknown as Line[];
    expect(lines.map(([start, end]) => [near(start.coord), end.coord])).toEqual([
      [near(exact), twin],
    ]);
    // The marks that name the bubbles are where they are drawn, both seen.
    const marks = charts.props.at(-1)?.marks ?? [];
    expect(marks.find(({ name }) => name.startsWith("Twin,"))?.value).toEqual(twin);
    expect(screen.getAllByRole("img", { name: /, Watch zone$/ })).toHaveLength(2);
  });

  it("still tells the exact values of a bubble moved apart, in its tooltip [US-4350]", () => {
    project(TWINS);
    const tooltip = drawn().option?.tooltip as { formatter: (params: unknown) => string };
    const said = tooltip.formatter({ data: { id: TWIN } });
    expect(said).toContain("Probability : 40%");
    expect(said).toContain("(1.78%)");
  });

  it("lays out the same matrix on the same scale in a project and in the portfolio [US-4350]", () => {
    project(RISKS.matrix);
    const fromProject = drawn();
    const placesInProject = bubblesById();
    cleanup();
    portfolio(RISKS.matrix);
    const fromPortfolio = drawn();
    for (const axis of ["xAxis", "yAxis"] as const) {
      expect(fromPortfolio.option?.[axis]).toMatchObject({
        min: (fromProject.option?.[axis] as { min: number }).min,
        max: (fromProject.option?.[axis] as { max: number }).max,
      });
    }
    const placesInPortfolio = bubblesById();
    expect(Object.keys(placesInPortfolio).length).toBeGreaterThan(0);
    for (const [id, bubble] of Object.entries(placesInPortfolio)) {
      expect(bubble.value).toEqual(placesInProject[id]?.value);
    }
  });

  it("bears its legend and its band in the exported PNG image [US-4350] [WF-IHM-0130-A]", () => {
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    project();
    exports.options = [];
    fireEvent.click(screen.getByRole("button", { name: "Export as PNG" }));
    const [image] = exports.options;
    const legend = image?.legend as { data: { name: string }[]; top: number };
    expect(legend.data.map(({ name }) => name)).toContain("Opportunity: lower band");
    expect(legend.data.map(({ name }) => name)).toContain("Size: severity in amount");
    // Moved down under the title and the provenance of the image, as the plot.
    expect(legend.top).toBeGreaterThan(0);
    const series = [image?.series].flat() as ScatterSeriesOption[];
    expect(series.map(({ name }) => name)).toContain("Opportunity: lower band");
  });
});
