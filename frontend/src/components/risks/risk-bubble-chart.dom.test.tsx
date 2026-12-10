// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ScatterSeriesOption } from "echarts/charts";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { FADED, type ChartPalette, type ChartProps } from "@/components/chart/chart";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { roomForCharts } from "@/test/chart-room";
import { example } from "@/test/fixtures";

import { PortfolioRiskMatrix, ProjectRiskMatrix } from "./risk-bubble-chart";
import type { RiskMatrix } from "./risk-matrix";

type Schemas = components["schemas"];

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

// The instance of the screen is the real one; the instances made and released are counted. The
// image is drawn on a canvas, which the simulated document does not paint: an instance in its
// place records what it is asked to draw.
const instances = vi.hoisted(() => ({ made: 0, disposed: 0, images: [] as unknown[] }));
vi.mock("echarts/core", async (actual) => {
  const echarts = await actual<typeof import("echarts/core")>();
  return {
    ...echarts,
    init: (...args: Parameters<typeof echarts.init>) => {
      if (args[2]?.renderer === "canvas") {
        return {
          setOption: () => undefined,
          getDataURL: (image: unknown) => {
            instances.images.push(image);
            return "data:image/png;base64,iVBORw0KGgo=";
          },
          dispose: () => undefined,
        };
      }
      instances.made += 1;
      const chart = echarts.init(...args);
      const dispose = chart.dispose.bind(chart);
      chart.dispose = () => {
        instances.disposed += 1;
        dispose();
      };
      return chart;
    },
  };
});

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const PATHNAME = "/projects/p/revisions/r/risks";
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams("sort_by=provision_amount&sort_order=asc"),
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

/** The ratio of a point, which the examples of the matrix give computable. */
function ratioOf(point: RiskMatrix["points"][number]): string | null | undefined {
  return point.severity_ratio.value;
}

const MATRIX = example("risk_matrix") as RiskMatrix;
const RISKS = example("volume/portfolio_risks") as Schemas["PortfolioRisks"];
const CABLING = "01926f3a-7c00-7000-8000-000000000751";
const DELIVERY = "01926f3a-7c00-7000-8000-000000000752";
const AUTOMATON = "01926f3a-7c00-7000-8000-000000000753";

/** Three risks identified, one in each zone, of three severities in amount: all are drawn. */
const IDENTIFIED: RiskMatrix = {
  ...MATRIX,
  points: MATRIX.points.map((point, rank) => ({
    ...point,
    risk_id: `risk-${String(rank)}`,
    state: "identified" as const,
    zone: (["alert", "nominal", "watch"] as const)[rank] ?? "watch",
    severity_amount: String((rank + 1) * 1000),
  })),
};
/** The matrix of the example with its three risks identified, the heaviest ratio among them. */
const THREE: RiskMatrix = {
  ...MATRIX,
  points: MATRIX.points.map((point) => ({ ...point, state: "identified" as const })),
};
const PROVENANCE = {
  project: "Modernisation du poste de commande",
  code: "PRJ-001",
  revision: "V1",
};

/** The matrix of a project in English. */
function project(matrix: RiskMatrix = MATRIX) {
  charts.props = [];
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <ProjectRiskMatrix
        matrix={matrix}
        provenance={PROVENANCE}
        computedAt="2026-06-03T14:05:00Z"
      />
    </NextIntlClientProvider>,
  );
}

/**
 * The option the chart drew, in the palette above, with the series of zones, of the grid, of the
 * bubbles of each zone — the three of them, bubbles or none —, of the size and of the band of the
 * opportunities, both entries of the legend.
 */
function drawn() {
  const option = charts.props.at(-1)?.option(PALETTE);
  const series = [option?.series].flat() as ScatterSeriesOption[];
  const [zones, grid] = series;
  return { option, zones, grid, bubbles: series.slice(2, 5), size: series[5], band: series[6] };
}

/** The series of bubbles that draw at least one. */
function filled(bubbles: readonly ScatterSeriesOption[]) {
  return bubbles.filter((each) => (each.data as unknown[]).length > 0);
}

/** The `[probability, severity]` position of each bubble of a series, by the risk it stands for. */
function placed(series: ScatterSeriesOption | undefined) {
  return Object.fromEntries(
    (series?.data as { id: string; value: number[]; symbolSize: number }[] | undefined)?.map(
      (each) => [each.id, each.value] as const,
    ) ?? [],
  );
}

roomForCharts();

beforeEach(() => {
  router.push.mockClear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the risk matrix as a bubble chart", () => {
  it("is a figure named « Risk matrix » that lays each risk identified between the bounds of its cell, on the scales by levels, one series for each zone [WF-RIS-0040-A] [US-4350]", () => {
    project();
    expect(screen.getByRole("figure", { name: "Risk matrix" })).toBeInTheDocument();
    const { option, bubbles } = drawn();
    // The one risk identified of the example is in the watch zone: the occurred and the dismissed
    // ones are not drawn, and the colour is the one of the zone the server rendered (WF-ARC-0020).
    expect(filled(bubbles).map((each) => [each.type, each.name, each.symbol, each.color])).toEqual([
      ["scatter", "Watch", "circle", "zone-watch"],
    ]);
    // A probability of 40 %, a third of the way from 30 % to 60 % — the third level, from 2 to 3 —,
    // and a share of 1.78 %, 0.78 of the 4 points from 1 % to 5 % — the second level, from 1 to 2.
    const [across, up] = placed(filled(bubbles)[0])[CABLING] ?? [];
    expect(across).toBeCloseTo(2 + 1 / 3, 10);
    expect(up).toBeCloseTo(1 + 0.0078 / 0.04, 10);
    // No legend of the states: the legend tells the zones, the size and the opportunity.
    const legend = option?.legend as { data: { name: string }[] };
    expect(legend.data.map(({ name }) => name)).not.toContain("Identified");
  });

  it("reads the matrix by light dashes across the plot, its ordinate without line nor tick, and makes the zone under the pointer stand out [US-2160]", () => {
    project(IDENTIFIED);
    const { option, bubbles } = drawn();
    expect(option?.yAxis).toMatchObject({
      axisLine: { show: false },
      axisTick: { show: false },
    });
    for (const zone of bubbles) {
      expect(zone.emphasis).toMatchObject({ focus: "series" });
      expect(zone.blur).toEqual({ itemStyle: { opacity: FADED } });
    }
  });

  it("puts the dashes of the grid on the bounds of the levels of the ordinate, where its labels are, a level apart however uneven the bounds [US-2160] [US-4350]", () => {
    const uneven = ["0", "0.1", "0.4", "0.7"];
    project({
      ...IDENTIFIED,
      severity_levels: IDENTIFIED.severity_levels.map((level, rank) => ({
        ...level,
        lower: uneven[rank] ?? "0.7",
      })),
    });
    const { option, grid, bubbles } = drawn();
    const axis = option?.yAxis as { axisLabel: { formatter: (value: number) => string } };
    expect(option?.yAxis).toMatchObject({
      splitLine: { show: false },
      axisLabel: { customValues: [0, 1, 2, 3] },
    });
    expect([0, 1, 2, 3].map((value) => axis.axisLabel.formatter(value))).toEqual([
      "0%",
      "10%",
      "40%",
      "70%",
    ]);
    expect(grid?.markLine).toMatchObject({
      lineStyle: { color: PALETTE.grid, type: "dashed" },
      data: [{ yAxis: 0 }, { yAxis: 1 }, { yAxis: 2 }, { yAxis: 3 }],
    });
    expect(grid).toMatchObject({ silent: true, data: [] });
    const gridZ = (grid?.markLine as { z: number }).z;
    // Bubbles to compare with: an empty list would let the loop check nothing (#3293).
    expect(bubbles.length).toBeGreaterThan(0);
    for (const bubble of filled(bubbles)) expect(gridZ).toBeLessThan((bubble as { z: number }).z);
  });

  it("gives the bubbles of each zone the colour of the zone the server rendered, all of them round: the zone is told without its colour by its name and its stroke [WF-RIS-0040-A, WF-IHM-0070-A, US-3810] [US-4350]", () => {
    project(IDENTIFIED);
    const { bubbles } = drawn();
    expect(bubbles.map((each) => [each.name, each.symbol, each.color])).toEqual([
      ["Nominal", "circle", "zone-nominal"],
      ["Watch", "circle", "zone-watch"],
      ["Alert", "circle", "zone-alert"],
    ]);
  });

  it("draws only the risks identified, the occurred and the dismissed ones leaving the chart [WF-RIS-0040-A]", () => {
    project();
    const ids = drawn().bubbles.flatMap((each) =>
      (each.data as { id: string }[]).map(({ id }) => id),
    );
    expect(ids).toEqual([CABLING]);
    // No bubble to click for a risk occurred or dismissed, and no tooltip for it.
    router.push.mockClear();
    act(() => {
      charts.props.at(-1)?.onPoint?.(DELIVERY);
    });
    expect(router.push).not.toHaveBeenCalled();
    const tooltip = drawn().option?.tooltip as { formatter: (params: unknown) => string };
    expect(tooltip.formatter({ data: { id: AUTOMATON } })).toBe("");
  });

  it("sizes the diameter of a bubble in proportion to the severity in amount, the heaviest risk the largest bubble, none under the minimum [WF-RIS-0040-A, US-3810] [US-4350]", () => {
    // 1 000, 2 000 and 3 000: the heaviest is 40, the second two thirds of it, the lightest a third
    // of it, 13.33, above the minimum of 12.
    project(IDENTIFIED);
    const sizes = Object.fromEntries(
      drawn().bubbles.flatMap((each) =>
        (each.data as { id: string; symbolSize: number }[]).map(
          ({ id, symbolSize }) => [id, symbolSize] as const,
        ),
      ),
    );
    expect(sizes["risk-2"]).toBe(40);
    expect(sizes["risk-1"]).toBeCloseTo(80 / 3, 5);
    expect(sizes["risk-0"]).toBeCloseTo(40 / 3, 5);
    const lightest = {
      ...IDENTIFIED,
      points: IDENTIFIED.points.map((point, rank) => ({
        ...point,
        severity_amount: ["1", "1000", "100000"][rank] ?? "1",
      })),
    };
    cleanup();
    project(lightest);
    const small = drawn().bubbles.flatMap((each) =>
      (each.data as { symbolSize: number }[]).map(({ symbolSize }) => symbolSize),
    );
    // A severity far under the heaviest keeps a bubble that can be seen and clicked.
    expect(Math.min(...small)).toBe(12);
    expect(Math.max(...small)).toBe(40);
  });

  it("draws an opportunity by the absolute value of its severity, in the band under the matrix, never under the minimum nor off the chart [US-3140, US-3160, WF-RIS-0040-A] [US-4350]", () => {
    // The opportunity of the contract, of severity −6 018 and share −0.0001: drawn in the middle of
    // the band of the opportunities, under the matrix (WF-RIS-0080).
    const opportunity = example("risk_matrix_opportunity") as RiskMatrix;
    const negative = opportunity.points.findIndex(
      (point) => Number(point.severity_ratio.value) < 0,
    );
    expect(negative).toBeGreaterThanOrEqual(0);
    project(opportunity);
    const bubbles = drawn().bubbles.flatMap(
      (each) => each.data as { id: string; value: number[]; symbolSize: number }[],
    );
    const by = Object.fromEntries(bubbles.map((each) => [each.id, each] as const));
    const drawnOpportunity = by[opportunity.points[negative]?.risk_id ?? ""];
    expect(drawnOpportunity?.value[1]).toBe(-0.5);
    // The mark that names the bubble is where the bubble is drawn, not at the raw negative share.
    const marks = charts.props.at(-1)?.marks ?? [];
    const mark = marks.find((each) =>
      each.name.startsWith(`${opportunity.points[negative]?.label ?? ""},`),
    );
    expect(mark?.value[1]).toBe(drawnOpportunity?.value[1]);
    expect(drawnOpportunity?.symbolSize).toBeGreaterThanOrEqual(12);
    expect(drawnOpportunity?.symbolSize).toBeLessThanOrEqual(40);
    // The others are in the matrix, at its foot or above.
    for (const point of opportunity.points) {
      const each = by[point.risk_id];
      if (each !== undefined && point !== opportunity.points[negative]) {
        expect(each.value[1]).toBeGreaterThanOrEqual(0);
      }
    }
  });

  it("does not take a share written « -0.0000 » for an opportunity: at the foot of the matrix, not in the band [US-3140, US-3160, WF-RIS-0040-A] [US-4350]", () => {
    const base = example("risk_matrix_opportunity") as RiskMatrix;
    const nought: RiskMatrix = {
      ...base,
      points: base.points.map((point) =>
        point.severity_ratio.value?.startsWith("-")
          ? { ...point, severity_ratio: { ...point.severity_ratio, value: "-0.0000" } }
          : point,
      ),
    };
    project(nought);
    const bubbles = drawn().bubbles.flatMap(
      (each) => each.data as { id: string; value: number[] }[],
    );
    const written = nought.points.find((point) => point.severity_ratio.value === "-0.0000");
    expect(bubbles.find((each) => each.id === written?.risk_id)?.value[1]).toBe(0);
  });

  it("gives each bubble an accessible name, its risk and its zone, over the drawing and out of the way of the pointer, the same for the portfolio [US-3810, WF-RIS-0040-A]", () => {
    project();
    const bubble = screen.getByRole("img", { name: "Risque de reprise du câblage, Watch zone" });
    expect(bubble).toHaveAttribute("data-slot", "chart-mark");
    expect(bubble.className).toContain("pointer-events-none");
    expect(bubble.style.width).toBe("40px");
    expect(bubble.style.height).toBe("40px");
    cleanup();
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <PortfolioRiskMatrix matrix={RISKS.matrix} scope={RISKS.scope} />
      </NextIntlClientProvider>,
    );
    const marks = document.querySelectorAll("[data-slot='chart-mark']");
    expect(marks.length).toBeGreaterThan(0);
    for (const mark of marks) {
      expect(mark.getAttribute("aria-label")).toMatch(/, (Nominal|Watch|Alert) zone$/);
    }
  });

  it("draws the sixteen zones as areas under the bubbles, a level each way, the same size whatever the bounds, the last level up to the end of the axis [WF-RIS-0040-A] [US-4350]", () => {
    project(THREE);
    const { option, zones } = drawn();
    const areas = zones?.markArea?.data as unknown as [
      { name: string; xAxis: number; yAxis: number },
      { xAxis: number; yAxis: number },
    ][];
    expect(areas).toHaveLength(16);
    // The first cell: probability level 1 (0 to 10 %), severity level 1 (0 to 1 %), nominal — a
    // level each way, as every other.
    expect(areas[0]).toMatchObject([
      { name: "Nominal", xAxis: 0, yAxis: 0 },
      { xAxis: 1, yAxis: 1 },
    ]);
    // The last: the highest levels, unbounded, up to the end of both axes.
    const axis = option?.yAxis as { max: number };
    expect(areas[15]).toMatchObject([
      { name: "Alert", xAxis: 3, yAxis: 3 },
      { xAxis: 4, yAxis: axis.max },
    ]);
    expect(axis.max).toBe(4);
    for (const [from, to] of areas) {
      expect([to.xAxis - from.xAxis, to.yAxis - from.yAxis]).toEqual([1, 1]);
    }
    expect(zones).toMatchObject({ silent: true, data: [] });
  });

  it("tells the zones apart without their colour: each is named in its area, its sides have a stroke of its own, two sides each [WF-IHM-0070-A] [US-4350]", () => {
    project();
    const { zones } = drawn();
    const areas = zones?.markArea?.data as unknown as [
      {
        name: string;
        label: { show: boolean };
        itemStyle: { color: string };
      },
      unknown,
    ][];
    const looks = areas.map(([area]) => [area.name, area.label.show]);
    // The left side and the lower side of each zone, in the stroke of the zone: a side shared by
    // two zones is the side of one of them only, never two strokes one over the other; the zones
    // of the last column and of the last row add their outer side, the right one or the upper one
    // — the corner has both —: 32 sides and 8 more, a frame all around the matrix.
    const edges = zones?.markLine?.data as unknown as [
      { name: string; coord: [number, number]; lineStyle: { type: string } },
      { coord: [number, number] },
    ][];
    expect(edges).toHaveLength(40);
    const along = (index: 0 | 1) =>
      edges.filter(([from, to]) => from.coord[index] === to.coord[index]);
    // The right sides, at the end of the probability axis: one for each of the four levels.
    expect(along(0).filter(([from]) => from.coord[0] === 1)).toHaveLength(4);
    // The upper sides, at the end of the severity axis, one for each of the four levels.
    const top = Math.max(...edges.map(([from]) => from.coord[1]));
    expect(along(1).filter(([from]) => from.coord[1] === top)).toHaveLength(4);
    expect(new Set(edges.map(([edge]) => [edge.name, edge.lineStyle.type].join(" ")))).toEqual(
      new Set(["Nominal solid", "Watch dashed", "Alert dotted"]),
    );
    // Named in its area, every one: the cells are the same size, each with room for a line.
    expect(looks.map(([, shown]) => shown)).toEqual(Array.from({ length: 16 }, () => true));
    expect(new Set(looks.filter(([, shown]) => shown === true).map(([name]) => name))).toEqual(
      new Set(["Nominal", "Watch", "Alert"]),
    );
    // The areas are on the ground of the chart, not coloured by their zone (#1395): the strokes
    // alone carry the colour of the zone.
    expect(areas.map(([area]) => area.itemStyle.color)).toEqual(
      Array.from({ length: 16 }, () => PALETTE.background),
    );
    expect(edges.map(([edge]) => edge.name)).toContain("Alert");
    // The cells of the server stay in words under the chart, each with its signal and its count.
    const counts = screen.getByRole("table", {
      name: "Count of the risks identified by cell of the matrix",
      hidden: true,
    });
    expect(within(counts).getAllByRole("img", { hidden: true, name: "Alert" })).toHaveLength(3);
  });

  it("tells the lowest level of severity as « less than » its upper bound, where an opportunity is counted with the count the server gave [US-3140] [WF-RIS-0040-A]", () => {
    const opportunity = example("risk_matrix_opportunity") as RiskMatrix;
    project(opportunity);
    const counts = screen.getByRole("table", {
      name: "Count of the risks identified by cell of the matrix",
      hidden: true,
    });
    const heads = within(counts).getAllByRole("columnheader", { hidden: true });
    // The group head, then the four levels of severity: the first is open below, the last above.
    expect(heads.map((head) => head.textContent)).toEqual([
      "Probability",
      "Severity, as a share of the base of the project",
      "Less than 1%",
      "1% to under 5%",
      "5% to under 10%",
      "10% and over",
    ]);
    // The opportunity (probability 50 %, level 3) is in the cell of the lowest level of severity,
    // the first of its row, as the screen shows the count the server gave; and its bubble is drawn
    // in the band of the opportunities, under the matrix (US-4350).
    const row = within(counts).getByRole("row", { name: /30% to under 60%/, hidden: true });
    expect(within(row).getAllByRole("cell", { hidden: true })[0]).toHaveTextContent(/^1$/);
    const bubbles = drawn().bubbles.flatMap(
      (each) => each.data as { id: string; value: number[] }[],
    );
    const risk = opportunity.points.find((point) => point.severity_ratio.value?.startsWith("-"));
    expect(bubbles.find((each) => each.id === risk?.risk_id)?.value[1]).toBe(-0.5);
  });

  it("keeps the bounds of the lowest level of severity when the matrix counts no opportunity [US-3140] [WF-RIS-0040-A]", () => {
    project();
    const counts = screen.getByRole("table", {
      name: "Count of the risks identified by cell of the matrix",
      hidden: true,
    });
    const heads = within(counts).getAllByRole("columnheader", { hidden: true });
    expect(heads.map((head) => head.textContent)).toContain("0% to under 1%");
    expect(heads.map((head) => head.textContent)).not.toContain("Less than 1%");
  });

  it("counts the cells as the server gave them, the risks identified alone, and says so in the name of the table [WF-RIS-0040-A]", () => {
    project();
    const counts = screen.getByRole("table", {
      name: "Count of the risks identified by cell of the matrix",
      hidden: true,
    });
    // One risk identified in the example, in the cell of the server's count: the front adds none.
    const total = within(counts)
      .getAllByRole("cell")
      .reduce((sum, cell) => sum + Number(cell.textContent), 0);
    expect(total).toBe(MATRIX.cells.reduce((sum, cell) => sum + cell.count, 0));
    expect(total).toBe(1);
  });

  /** The ordinate a bubble is drawn at, by the risk it stands for. */
  function heightOf(id: string): number | undefined {
    const bubbles = drawn().bubbles.flatMap(
      (each) => each.data as { id: string; value: number[] }[],
    );
    return bubbles.find((each) => each.id === id)?.value[1];
  }

  it("does not let a risk dismissed, of a ratio above the identified one, raise the end of the last level [WF-RIS-0040-A] [US-4350]", () => {
    // The risk identified at 12 %, in the last level: alone, it ends the level at 15 % — the level
    // as tall as the one before it, 5 points —, two fifths of the way. The dismissed risk, at
    // 17.07 %, would end it at 18.13 % were it counted.
    project({
      ...MATRIX,
      points: MATRIX.points.map((point) =>
        point.risk_id === CABLING
          ? { ...point, severity_ratio: { ...point.severity_ratio, value: "0.12" } }
          : point,
      ),
    });
    expect(heightOf(CABLING)).toBeCloseTo(3.4, 10);
    expect((drawn().option?.yAxis as { max: number }).max).toBe(4);
  });

  it("ends the last level a little above the highest value drawn, a ratio it cannot read left out [US-4350]", () => {
    // The automation engineer, at 17.07 %, the highest of the three: the last level ends 15 % of
    // its height above it, and it sits at 1 / 1.15 of the level.
    project(THREE);
    expect(heightOf(AUTOMATON)).toBeCloseTo(3 + 1 / 1.15, 10);
    project({
      ...THREE,
      points: THREE.points.map((point) =>
        point.risk_id === CABLING
          ? { ...point, severity_ratio: { is_computable: true, value: "n/a", reason: null } }
          : point,
      ),
    });
    expect(heightOf(AUTOMATON)).toBeCloseTo(3 + 1 / 1.15, 10);
    expect(heightOf(CABLING)).toBe(0);
  });

  /**
   * The count the table of the counts gives at a level of probability and the first of severity.
   */
  function countAtLowestSeverity(probabilityLevel: number): string {
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    // Two rows of heads, then the levels of probability from the highest down to the first.
    const row = rows.at(2 + (MATRIX.probability_levels.length - probabilityLevel));
    if (row === undefined) {
      throw new Error("no such row in the table of the counts");
    }
    const [first] = within(row).getAllByRole("cell");
    return (first?.textContent ?? "").trim();
  }

  it("draws no bubble for a risk whose ratio the server could not compute, its cell counting it only if identified [WF-RIS-0040-A]", () => {
    // #1240: on a base of nought, the ratio is not computable and the risk is at the lowest level
    // of severity; the chart has no ordinate for it, and computes none.
    const noBasis = example("risk_matrix_no_basis") as RiskMatrix;
    project(noBasis);
    const { bubbles, option, zones } = drawn();
    expect(bubbles.map((each) => each.data)).toEqual([[], [], []]);
    expect(zones?.markArea?.data).toHaveLength(16);
    // The lowest level of severity holds the risks at probabilities 0.4 and 0.3 (level 3), and 0.05
    // (level 1); a cell counts only the identified ones (#1395): one at level 3, none at level 1.
    expect(countAtLowestSeverity(3)).toBe("1");
    expect(countAtLowestSeverity(1)).toBe("0");
    // No ratio to lay out: the axis still runs over its four levels.
    expect((option?.yAxis as { max: number }).max).toBe(4);
  });

  it("says how many risks have no bubble, and why, and no more once every risk has a share [WF-RIS-0040-A]", () => {
    project(example("risk_matrix_no_basis") as RiskMatrix);
    expect(
      screen.getByText(
        "1 risk is not drawn: its severity cannot be set as a share of the base of the project — No reference budget.",
      ),
    ).toBeInTheDocument();
    cleanup();
    project();
    expect(screen.queryByText(/are not drawn|is not drawn/)).not.toBeInTheDocument();
  });

  it("keeps the bubble of a risk with a share beside a risk without one, which it counts apart [WF-RIS-0040-A]", () => {
    const top = THREE.points.reduce((a, b) => (Number(ratioOf(b)) > Number(ratioOf(a)) ? b : a));
    project({
      ...THREE,
      points: THREE.points.map((point) =>
        point === top
          ? {
              ...point,
              severity_ratio: {
                is_computable: false,
                value: null,
                reason: "no_reference_budget",
              },
            }
          : point,
      ),
    });
    const ids = drawn().bubbles.flatMap((each) =>
      (each.data as { id: string }[]).map(({ id }) => id),
    );
    expect(ids.sort()).toEqual(
      THREE.points
        .filter((point) => point !== top)
        .map((point) => point.risk_id)
        .sort(),
    );
    expect(
      screen.getByText(
        "1 risk is not drawn: its severity cannot be set as a share of the base of the project — No reference budget.",
      ),
    ).toBeInTheDocument();
    // The tooltip of the risk without a bubble says nothing.
    const tooltip = drawn().option?.tooltip as { formatter: (params: unknown) => string };
    expect(tooltip.formatter({ data: { id: top.risk_id } })).toBe("");
  });

  it("says so when no risk is identified, and still draws the zones [WF-RIS-0040-A]", () => {
    project({
      ...MATRIX,
      points: MATRIX.points.filter((p) => p.state !== "identified"),
    });
    expect(screen.getByText("No risk identified to draw.")).toBeInTheDocument();
    const { zones, bubbles } = drawn();
    // The three series of the zones stay, without a bubble, so that the legend names them.
    expect(bubbles.map((each) => [each.name, each.data])).toEqual([
      ["Nominal", []],
      ["Watch", []],
      ["Alert", []],
    ]);
    expect(zones?.markArea?.data).toHaveLength(16);
  });

  it("tells a bubble in a tooltip, its label escaped, its figures as the server gave them", () => {
    const tricky: RiskMatrix = {
      ...MATRIX,
      points: MATRIX.points.map((point, rank) =>
        rank === 0 ? { ...point, label: "Câblage <b>& co</b>" } : point,
      ),
    };
    project(tricky);
    const { option } = drawn();
    const tooltip = option?.tooltip as { formatter: (params: unknown) => string };
    expect(tooltip.formatter({ data: { id: CABLING } })).toBe(
      [
        "<b>Câblage &lt;b&gt;&amp; co&lt;/b&gt;</b>",
        "Probability : 40%",
        "Severity : 1,250,000.00 (1.78%)",
        "Provision : 500,000.00",
        "Zone : Watch",
      ].join("<br/>"),
    );
    // No bubble, no tooltip.
    expect(tooltip.formatter({ data: { id: "other" } })).toBe("");
  });

  it("leads a click on a bubble to the detail of its risk, from the address asked [WF-RIS-0040-A]", () => {
    project();
    const { onPoint } = charts.props.at(-1) ?? {};
    act(() => {
      onPoint?.(CABLING);
    });
    expect(router.push).toHaveBeenCalledExactlyOnceWith(
      `${PATHNAME}?sort_by=provision_amount&sort_order=asc&risk=${CABLING}`,
      { scroll: false },
    );
  });

  it("exports a PNG image that names the project, the revision and the date of calculation [WF-IHM-0130-A]", () => {
    project();
    expect(screen.getByRole("button", { name: "Export as PNG" })).toBeInTheDocument();
    expect(charts.props.at(-1)?.exported?.()).toEqual({
      title: "Risk matrix — Modernisation du poste de commande",
      subtitle: expect.stringMatching(/^Revision: V1 · Computed on .*2026/) as string,
      fileName: "risk-matrix-PRJ-001.png",
    });
  });

  it("is always drawn, with no command to fold it, and releases its instance with the screen [US-3810]", () => {
    instances.made = 0;
    instances.disposed = 0;
    const { unmount } = project();
    expect(
      screen.getByRole("img", { name: /^Bubble chart of the risks: the probability across/ }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Chart" })).not.toBeInTheDocument();
    expect(instances.made).toBe(1);
    unmount();
    expect(instances.disposed).toBe(1);
  });

  it("exports a PNG image, the instance of the screen kept (WF-IHM-0130-A)", () => {
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => undefined);
    project();
    instances.images = [];
    fireEvent.click(screen.getByRole("button", { name: "Export as PNG" }));
    expect(instances.images).toHaveLength(1);
    expect(click).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("img", { name: /^Bubble chart of the risks/ })).toBeInTheDocument();
  });

  it("describes its drawing in a sentence and breaks no rule of accessibility [WF-IHM-0100-A]", async () => {
    const { container } = project();
    expect(
      screen.getByRole("img", { name: /^Bubble chart of the risks: the probability across/ }),
    ).toBeInTheDocument();
    await expectAccessible(container);
  });
});

describe("the labels of the severity of a risk", () => {
  it("say the base of the project, not the reference budget, in both languages: the severity is a share of the base the server sets (WF-REF-0160) [WF-REF-0160-A]", () => {
    for (const [language, base, budget] of [
      ["en", /base of the project/, /reference budget/i],
      ["fr", /assiette du projet/, /budget de référence/i],
    ] as const) {
      const catalogue = CATALOGUES[language];
      const labels = [
        catalogue.reference.riskMatrix.severity,
        catalogue.reference.riskForm.severity,
        catalogue.risks.matrix.axisSeverity,
        catalogue.risks.matrix.severity,
        catalogue.risks.matrix.description,
        catalogue.risks.matrix.unplotted,
      ];
      for (const label of labels) {
        expect(label).toMatch(base);
        expect(label).not.toMatch(budget);
      }
    }
  });
});

describe("the risk matrix of the portfolio", () => {
  /** The matrix of the portfolio, in English. */
  function portfolio() {
    charts.props = [];
    return render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <PortfolioRiskMatrix matrix={RISKS.matrix} scope={RISKS.scope} />
      </NextIntlClientProvider>,
    );
  }

  it("draws every risk of the points the server rendered, and counts the cells as it gave them", () => {
    portfolio();
    const { bubbles } = drawn();
    expect(bubbles.map((each) => each.name)).toEqual(["Nominal", "Watch", "Alert"]);
    const drawnCount = bubbles.reduce((sum, each) => sum + (each.data as unknown[]).length, 0);
    expect(drawnCount).toBe(
      RISKS.matrix.points.filter(({ state }) => state === "identified").length,
    );
    expect(screen.getByRole("figure", { name: "Risk matrix" })).toBeInTheDocument();
  });

  it("tells the project of a bubble in its tooltip", () => {
    portfolio();
    const tooltip = drawn().option?.tooltip as { formatter: (params: unknown) => string };
    expect(tooltip.formatter({ data: { id: CABLING } })).toContain(
      "Project : Modernisation du poste de commande",
    );
  });

  it("opens the project of a bubble the caller can open, and only that one [WF-PTF-0030-A]", () => {
    portfolio();
    const open = RISKS.matrix.points.find((point) => point.can_open === true);
    const closed = RISKS.matrix.points.find((point) => point.can_open === false);
    const onPoint = charts.props.at(-1)?.onPoint;
    act(() => {
      onPoint?.(closed?.risk_id ?? "");
    });
    expect(router.push).not.toHaveBeenCalled();
    act(() => {
      onPoint?.(open?.risk_id ?? "");
    });
    expect(router.push).toHaveBeenCalledExactlyOnceWith(`/projects/${open?.project_id ?? ""}`);
  });

  it("tells in its tooltip a project that cannot be opened, and only that one", () => {
    portfolio();
    const tooltip = drawn().option?.tooltip as { formatter: (params: unknown) => string };
    const closed = RISKS.matrix.points.find((point) => point.can_open === false);
    const open = RISKS.matrix.points.find((point) => point.can_open === true);
    expect(tooltip.formatter({ data: { id: closed?.risk_id } })).toContain(
      "Project cannot be opened",
    );
    expect(tooltip.formatter({ data: { id: open?.risk_id } })).not.toContain("cannot be opened");
  });

  it("makes one instance of the chart, a render with the same props making no other", () => {
    instances.made = 0;
    const view = () => (
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <PortfolioRiskMatrix matrix={RISKS.matrix} scope={RISKS.scope} />
      </NextIntlClientProvider>
    );
    const { rerender } = render(view());
    expect(instances.made).toBe(1);
    const renders = charts.props.length;
    // A new element, so that React renders the chart again: the states handed down are the same
    // array, the option is the same function, and no other instance is made.
    rerender(view());
    expect(charts.props.length).toBeGreaterThan(renders);
    expect(instances.made).toBe(1);
  });

  it("exports a PNG image that names the perimeter the server retained and its date of calculation [WF-IHM-0130-A]", () => {
    portfolio();
    expect(charts.props.at(-1)?.exported?.()).toEqual({
      title: "Risk matrix",
      subtitle: expect.stringContaining("calculated on 3 Jun 2026") as string,
      fileName: "risk-matrix-portfolio-2026-06-03.png",
    });
  });
});
