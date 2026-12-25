// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The axis, the marks and the thresholds of the evolution of an index (`index-chart.tsx`), from the
 * option it hands the chart; its curve and its tables are tested with the other charts
 * (`charts.dom.test.tsx`).
 */
import { render, screen, within } from "@testing-library/react";
import type { LineSeriesOption } from "echarts/charts";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ChartOption, ChartPalette } from "@/components/chart/chart";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import type { CurveSeries } from "./curve-series-chart";
import { IndexChart, type IndexChartProps, type IndexHistory } from "./index-chart";

const drawn = vi.hoisted(() => ({
  options: [] as ((palette: ChartPalette, image?: boolean, width?: number) => ChartOption)[],
}));

// The envelope is tested on its own (chart.dom.test.tsx): here, what the chart is handed to draw.
vi.mock("@/components/chart/chart", async (actual) => ({
  ...(await actual<typeof import("@/components/chart/chart")>()),
  Chart: ({
    option,
    children,
  }: {
    option: (palette: ChartPalette, image?: boolean, width?: number) => ChartOption;
    children: ReactNode;
  }) => {
    drawn.options.push(option);
    return <figure>{children}</figure>;
  },
}));

const PALETTE: ChartPalette = {
  series: ["s1", "s2", "s3", "s4"],
  text: "text",
  mark: "mark",
  axis: "axis",
  grid: "grid",
  background: "background",
  card: "card",
  zones: { nominal: "nominal", watch: "watch", alert: "alert" },
  font: "font",
  patterns: false,
};

const HISTORY = example("index_history") as IndexHistory;
const CURVES = example("earned_value_curves") as CurveSeries;

/** Render in English. */
function english(node: ReactNode) {
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      {node}
    </NextIntlClientProvider>,
  );
}

/** The chart of an index with the provenance its image names. */
function Indexed(props: Omit<IndexChartProps, "provenance">) {
  return (
    <IndexChart
      provenance={{ project: "Poste", code: "PRJ-001", revision: "Current revision" }}
      {...props}
    />
  );
}

/** The last option the chart was handed, drawn in the palette of the test. */
function lastOption() {
  return drawn.options.at(-1)?.(PALETTE);
}

/** The series of the last option. */
function lastSeries() {
  const series = lastOption()?.series;
  return (Array.isArray(series) ? series : []) as LineSeriesOption[];
}

/** The numbers written at the feet of the marks, the texts of the last series. */
function numbers() {
  const notes = lastSeries().at(-1)?.data as unknown as { label: { formatter: () => string } }[];
  return notes.map((note) => note.label.formatter());
}

beforeEach(() => {
  drawn.options = [];
});

describe("the evolution of an index", () => {
  it("ends its axis on a graduation that reaches the highest point and the highest threshold, ECharts counting no marked line in it [WF-IND-0130-A][US-5540]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    // The highest index of the example is 1.0324: no top written as it comes (#7387).
    expect(lastOption()?.yAxis).toMatchObject({ min: 0, max: 1.2, interval: 0.2 });
    const [project] = HISTORY.scopes;
    const thresholds = { ...HISTORY.thresholds, cost_watch: "1.45", cost_alert: "1.4" };
    english(
      <Indexed
        kind="cost"
        curves={CURVES}
        history={{ ...HISTORY, thresholds, scopes: project === undefined ? [] : [project] }}
      />,
    );
    expect(lastOption()?.yAxis).toMatchObject({ max: 1.5, interval: 0.3 });
  });

  it("marks each marked revision across the chart at its marking by a number, which the table gives with its name, the point of the day left out [WF-IND-0130-A][US-4700][US-5540]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const lines = lastSeries().at(-2)?.markLine;
    expect((lines?.data as { xAxis: string }[]).map(({ xAxis }) => xAxis)).toEqual([
      "2026-02-01T09:00:00Z",
    ]);
    // Nothing written up the line: no name of a mark over another or across a threshold.
    expect(lines?.label).toEqual({ show: false });
    expect(numbers()).toEqual(["1"]);
    const marked = screen.getByRole("table", { name: "Marked revisions", hidden: true });
    const [mark] = within(marked).getAllByRole("row", { hidden: true }).slice(1);
    expect(mark).toHaveTextContent(/^1Référence/);
  });

  it("places the numbers for the width of the drawing, which it asks to be asked anew at each size [US-5540]", () => {
    const [project, ...others] = HISTORY.scopes;
    const first = project?.points[0];
    if (project === undefined || first === undefined) {
      throw new Error("the example has no point");
    }
    // Two marks a week apart: side by side on a wide drawing, one above the other on a narrow one.
    const points = ["2026-03-01T09:00:00Z", "2026-03-08T09:00:00Z"].map((at) => ({ ...first, at }));
    const history = { ...HISTORY, scopes: [{ ...project, points }, ...others] };
    english(<Indexed kind="cost" curves={CURVES} history={history} />);
    const rows = (width: number) => {
      const option = drawn.options.at(-1)?.(PALETTE, false, width);
      expect(option?.followsWidth).toBe(true);
      const notes = (option?.series as { data?: unknown }[]).at(-1)?.data as {
        label: { offset: [number, number] };
      }[];
      return notes.map((note) => note.label.offset[1]);
    };
    const [wide, wideToo] = rows(1280);
    expect(wideToo).toBe(wide);
    const [low, above] = rows(320);
    expect(above).toBeLessThan(low ?? 0);
  });

  it("never reads a version name as a template of ECharts: it is written in the table as typed, and the chart writes its number by a function [WF-IND-0130-A][US-4700]", () => {
    const [project, ...others] = HISTORY.scopes;
    const first = project?.points[0];
    if (project === undefined || first === undefined) {
      throw new Error("the example has no point");
    }
    const points = [{ ...first, version_name: "v{b}" }];
    const history = { ...HISTORY, scopes: [{ ...project, points }, ...others] };
    english(<Indexed kind="cost" curves={CURVES} history={history} />);
    expect(screen.getByRole("rowheader", { name: "v{b}", hidden: true })).toBeInTheDocument();
    expect(numbers()).toEqual(["1"]);
  });

  it("writes the names of the thresholds at their left end on the surface of the card, over the lines of the marks, the lower one under its line when the two are too close [US-4850][US-5540]", () => {
    const drawnThresholds = () =>
      lastSeries()[1]?.markLine as unknown as {
        z: number;
        label: { position: string; backgroundColor: string };
        data: { label: { position?: string } }[];
      };
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    expect(drawnThresholds().label).toMatchObject({
      position: "insideStartTop",
      backgroundColor: "card",
    });
    // Over the lines of the marks, drawn at the level of a marked line by default.
    expect(drawnThresholds().z).toBeGreaterThan(5);
    expect(drawnThresholds().data.map((each) => each.label.position)).toEqual([
      undefined,
      undefined,
    ]);
    // An index of 6: the lines of 0.9 and 0.8 are a few pixels apart.
    const high = CURVES.indices?.map((point) => ({
      ...point,
      cost_index: {
        ...point.cost_index,
        value: { ...point.cost_index.value, is_computable: true, value: "6" },
      },
    }));
    english(<Indexed kind="cost" curves={{ ...CURVES, indices: high ?? [] }} history={HISTORY} />);
    expect(drawnThresholds().data.map((each) => each.label.position)).toEqual([
      undefined,
      "insideStartBottom",
    ]);
  });
});
