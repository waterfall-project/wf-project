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
import { measureIn } from "@/components/chart/legend";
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

/**
 * The example curves, every month at the index of cost given, the first dated the start of its
 * month, so that a mark can stand where the names of the thresholds are written.
 */
function indexedAt(value: string): CurveSeries {
  const indices = CURVES.indices?.map((point, rank) => ({
    ...point,
    date: rank === 0 ? "2026-02-01" : point.date,
    cost_index: {
      ...point.cost_index,
      value: { ...point.cost_index.value, is_computable: true, value },
    },
  }));
  return { ...CURVES, indices: indices ?? [] };
}

/** The example history, the project marked at each of the instants given. */
function markedAt(...instants: string[]): IndexHistory {
  const [project, ...others] = HISTORY.scopes;
  const first = project?.points[0];
  if (project === undefined || first === undefined) {
    throw new Error("the example has no point");
  }
  const points = instants.map((at) => ({ ...first, at }));
  return { ...HISTORY, scopes: [{ ...project, points }, ...others] };
}

/** As many instants of a day, a second apart: the same place on the axis. */
function sameDay(day: string, count: number) {
  return Array.from({ length: count }, (_, rank) => `${day}T09:00:0${String(rank)}Z`);
}

/** A box in pixels from the bottom left corner of the plot, upwards. */
interface Box {
  readonly left: number;
  readonly right: number;
  readonly bottom: number;
  readonly top: number;
}

const meet = (one: Box, other: Box) =>
  one.left < other.right &&
  other.left < one.right &&
  one.bottom < other.top &&
  other.bottom < one.top;

/**
 * Where ECharts draws the thresholds, their names and the numbers of an option, on a plot of the
 * height given: the lines at their values on the axis; a name of 12 px, padded by 4 px on each
 * side, 5 px along and above the start of its line, or at the distance and under as it says.
 */
function geometry(option: ChartOption | undefined, plot: number) {
  const measure = measureIn(PALETTE.font, 12);
  const series = (option?.series ?? []) as LineSeriesOption[];
  const top = (option?.yAxis as { max: number }).max;
  const lines = series[1]?.markLine?.data as unknown as {
    yAxis: string;
    name: string;
    label: { position?: string; distance?: [number, number] };
  }[];
  const thresholds = lines.map(({ yAxis, name, label }) => {
    const height = (plot * Number(yAxis)) / top;
    const [along, away] = label.distance ?? [5, 5];
    const bottom = label.position === "insideStartBottom" ? height - away - 12 : height + away;
    const box = { left: along, right: along + measure(name) + 8, bottom, top: bottom + 12 };
    return { height, box };
  });
  const notes = series.at(-1)?.data as unknown as {
    label: { formatter: () => string; offset: [number, number] };
  }[];
  const numbers = notes
    .map((note) => ({ text: note.label.formatter(), offset: note.label.offset }))
    // In the image, the entries of the list follow the numbers.
    .filter(({ text }) => /^\d+$/.test(text))
    .map(({ text, offset: [x, y] }) => {
      const half = measure(text) / 2;
      return { left: x - half, right: x + half, bottom: -y, top: -y + 14 };
    });
  return { thresholds, numbers };
}

/** A threshold on the plot: the height of its line, and the box of its name. */
type Placed = ReturnType<typeof geometry>["thresholds"][number];

/** The height of the plot on the screen, its drawing of 288 px less its margins. */
function screenPlot(option: ChartOption | undefined) {
  const { top, bottom } = option?.grid as { top: number; bottom: number };
  return 288 - top - bottom;
}

/** The height of the plot of the image, 720 px less its head and margins. */
const IMAGE_PLOT = 592;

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
    const [low, above] = rows(200);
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

  it("writes the names of the thresholds at their left end on the surface of the card, on the background of the image, over the lines of the marks, the lower one under its line when the two are too close [US-4850][US-5540]", () => {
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
    // The image writes on the page, not on a card, and over the lines of the marks too.
    const image = drawn.options.at(-1)?.(PALETTE, true).series as LineSeriesOption[];
    const imageThresholds = image[1]?.markLine as ReturnType<typeof drawnThresholds>;
    expect(imageThresholds.label.backgroundColor).toBe("background");
    expect(imageThresholds.z).toBeGreaterThan(5);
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

  it("keeps every number of marks at the same date out of the lines of the thresholds and of their names on the screen [US-5540]", () => {
    const history = markedAt(...sameDay("2026-02-10", 6));
    english(<Indexed kind="cost" curves={indexedAt("6")} history={history} />);
    // A narrow drawing: the marks stand where the names are written.
    const option = drawn.options.at(-1)?.(PALETTE, false, 500);
    const { thresholds, numbers } = geometry(option, screenPlot(option));
    expect(numbers).toHaveLength(6);
    expect(thresholds.some(({ box }) => numbers.some((n) => n.left < box.right))).toBe(true);
    for (const number of numbers) {
      for (const { height, box } of thresholds) {
        expect(number.bottom < height && height < number.top).toBe(false);
        expect(meet(number, box)).toBe(false);
      }
    }
  });

  it("keeps the numbers of the image out of the names of the thresholds, and of them only [US-5540]", () => {
    const history = markedAt(...sameDay("2026-02-10", 9));
    english(<Indexed kind="cost" curves={indexedAt("6")} history={history} />);
    const option = drawn.options.at(-1)?.(PALETTE, true, 500);
    const { thresholds, numbers } = geometry(option, IMAGE_PLOT);
    expect(numbers).toHaveLength(9);
    expect(thresholds.some(({ box }) => numbers.some((n) => n.left < box.right))).toBe(true);
    for (const number of numbers) {
      for (const { box } of thresholds) {
        expect(meet(number, box)).toBe(false);
      }
    }
    // Away from the names, the numbers stand one above the other, the lines notwithstanding.
    english(
      <Indexed
        kind="cost"
        curves={indexedAt("6")}
        history={markedAt(...sameDay("2026-05-31", 9))}
      />,
    );
    const away = geometry(drawn.options.at(-1)?.(PALETTE, true, 500), IMAGE_PLOT);
    expect(away.numbers.map(({ bottom }) => Math.abs(bottom))).toEqual([
      0, 14, 28, 42, 56, 70, 84, 98, 112,
    ]);
  });

  it.each([
    ["on the screen", "12", false],
    ["in the image", "30", true],
  ])(
    "stands the two names side by side %s when the foot of the plot leaves no room under, both read and clear of the numbers [US-5540]",
    (_, value, image) => {
      // Where the lower name is written, and where the upper one stands past it, on either drawing.
      const history = markedAt(
        ...sameDay("2026-02-10", 3),
        ...sameDay("2026-03-01", 3),
        ...sameDay("2026-04-15", 3),
      );
      english(<Indexed kind="cost" curves={indexedAt(value)} history={history} />);
      const option = drawn.options.at(-1)?.(PALETTE, image, 500);
      const { thresholds, numbers } = geometry(option, image ? IMAGE_PLOT : screenPlot(option));
      const [watch, alert] = thresholds;
      expect(watch && alert && meet(watch.box, alert.box)).toBe(false);
      for (const number of numbers) {
        for (const { box } of thresholds) {
          expect(meet(number, box)).toBe(false);
        }
      }
    },
  );

  it.each([
    ["on the screen", "8", false],
    // Higher, so that the lines are as close on the taller plot of the image.
    ["in the image", "20", true],
  ])(
    "writes both names above the higher line %s when they have no room under their lines, no line across them [US-5540]",
    (_, value, image) => {
      // At 8 on the screen, lines at 26 and 14.5 px of the foot of the plot: the higher would
      // cross the name of the lower, written above its own line (#7442).
      const thresholds = { ...HISTORY.thresholds, cost_watch: "0.9", cost_alert: "0.5" };
      const history = { ...markedAt(...sameDay("2026-02-10", 3)), thresholds };
      english(<Indexed kind="cost" curves={indexedAt(value)} history={history} />);
      const option = drawn.options.at(-1)?.(PALETTE, image, 1280);
      const geometries = geometry(option, image ? IMAGE_PLOT : screenPlot(option));
      const [watch, alert] = geometries.thresholds;
      const highest = Math.max(watch?.height ?? 0, alert?.height ?? 0);
      expect(watch?.box.bottom).toBeGreaterThan(highest);
      expect(alert?.box.bottom).toBeGreaterThan(highest);
      expect(watch && alert && meet(watch.box, alert.box)).toBe(false);
      for (const number of geometries.numbers) {
        for (const { box } of geometries.thresholds) {
          expect(meet(number, box)).toBe(false);
        }
      }
    },
  );

  // A window of 320 px leaves a drawing of about 232 to 259 px.
  it.each([
    ["12", "0.9", "0.8"],
    ["8", "0.9", "0.5"],
  ])(
    "stands the name of watch above that of alert on a drawing 240 px wide, the highest index %s and the thresholds %s and %s, both above the higher line, within the plot and clear of the numbers [US-5540]",
    (value, watchAt, alertAt) => {
      const thresholds = { ...HISTORY.thresholds, cost_watch: watchAt, cost_alert: alertAt };
      const history = { ...markedAt(...sameDay("2026-02-10", 3)), thresholds };
      english(<Indexed kind="cost" curves={indexedAt(value)} history={history} />);
      const option = drawn.options.at(-1)?.(PALETTE, false, 240);
      const geometries = geometry(option, screenPlot(option));
      // The two thresholds of an index, which the option always draws.
      const [watch, alert] = geometries.thresholds as [Placed, Placed];
      expect(alert.box.bottom).toBeGreaterThan(Math.max(watch.height, alert.height));
      expect(watch.box.bottom).toBeGreaterThan(alert.box.top);
      expect(watch.box.left).toBe(alert.box.left);
      expect(watch.box.top).toBeLessThan(screenPlot(option));
      // The plot of this drawing: 240 px less its margins of 48 on the left and 16 on the right.
      expect(Math.max(watch.box.right, alert.box.right)).toBeLessThanOrEqual(240 - 48 - 16);
      expect(geometries.numbers).toHaveLength(3);
      for (const number of geometries.numbers) {
        for (const { box } of geometries.thresholds) {
          expect(meet(number, box)).toBe(false);
        }
      }
    },
  );

  it("stands the two names one above the other where side by side they would reach the name of the curve, which starts at its last point [US-5540]", () => {
    const thresholds = { ...HISTORY.thresholds, cost_watch: "0.9", cost_alert: "0.5" };
    english(<Indexed kind="cost" curves={indexedAt("8")} history={{ ...HISTORY, thresholds }} />);
    const drawnAt = (width: number) => {
      const option = drawn.options.at(-1)?.(PALETTE, false, width);
      const [curve] = (option?.series ?? []) as LineSeriesOption[];
      const [watch, alert] = geometry(option, screenPlot(option)).thresholds;
      return { named: curve?.endLabel?.show, watch: watch?.box, alert: alert?.box };
    };
    // A plot wider than the two names side by side, its last point before their end.
    const near = drawnAt(460);
    expect(near.named).toBe(true);
    expect(near.watch?.bottom).toBeGreaterThan(near.alert?.top ?? Infinity);
    const wide = drawnAt(1280);
    expect(wide.watch?.bottom).toBe(wide.alert?.bottom);
    expect(wide.watch?.left).toBeGreaterThan(wide.alert?.right ?? Infinity);
  });

  it.each(["6", "12"])(
    "names no curve at its end on a drawing 240 px wide, the highest index %s, both names of the thresholds within its plot; wider, and in the image, it does [US-5540]",
    (value) => {
      const history = markedAt(...sameDay("2026-02-10", 3));
      english(<Indexed kind="cost" curves={indexedAt(value)} history={history} />);
      const drawnAt = (width: number, image = false) => {
        const option = drawn.options.at(-1)?.(PALETTE, image, width);
        const [curve] = (option?.series ?? []) as LineSeriesOption[];
        const { left, right } = option?.grid as { left: number; right: number };
        return { option, named: curve?.endLabel?.show, plot: width - left - right, right };
      };
      const narrow = drawnAt(240);
      expect(narrow).toMatchObject({ named: false, right: 16 });
      expect(narrow.option?.followsWidth).toBe(true);
      const { thresholds, numbers } = geometry(narrow.option, screenPlot(narrow.option));
      const [watch, alert] = thresholds;
      expect(watch && alert && meet(watch.box, alert.box)).toBe(false);
      for (const { box } of thresholds) {
        expect(box.right).toBeLessThanOrEqual(narrow.plot);
        expect(numbers.some((number) => meet(number, box))).toBe(false);
      }
      expect(drawnAt(1280)).toMatchObject({ named: true, right: 144 });
      expect(drawnAt(240)).toMatchObject({ named: false, right: 16 });
      expect(drawnAt(240, true)).toMatchObject({ named: true, right: 144 });
    },
  );

  // A month's first days: the last point falls where the names of the thresholds are written.
  it.each([
    ["at the height of the name of watch", "0.95", 500, false, false],
    ["at the height of that of alert", "0.85", 500, false, false],
    ["above both names", "1.1", 500, false, true],
    ["under both names", "0.5", 500, false, true],
    // The foot of the plot holds the name of the curve up, onto that of a threshold near it.
    ["on the foot of the plot, a threshold just over it", "0", 500, false, false, "0.02"],
    ["at the height of the name of watch, in the image", "0.92", 1280, true, false],
    ["above both names, in the image", "1.1", 1280, true, true],
  ])(
    "on a history of two days, its last point %s, names the curve at its end only when it covers no name of a threshold [US-5640] (#7447)",
    (_, value, width, image, named, alert = "0.8") => {
      const thresholds = { ...HISTORY.thresholds, cost_watch: "0.9", cost_alert: alert };
      const curves = indexedAt(value);
      const [first, second] = curves.indices ?? [];
      if (first === undefined || second === undefined) {
        throw new Error("the example has no two points");
      }
      const indices = [
        {
          ...first,
          cost_index: { ...first.cost_index, value: { ...first.cost_index.value, value: "1" } },
        },
        { ...second, date: "2026-02-03" },
      ];
      const history = { ...HISTORY, thresholds };
      english(<Indexed kind="cost" curves={{ ...curves, indices }} history={history} />);
      const option = drawn.options.at(-1)?.(PALETTE, image, width);
      const [curve] = (option?.series ?? []) as LineSeriesOption[];
      expect(curve?.endLabel?.show).toBe(named);
      // Unnamed, as on a narrow drawing, the margin of the name goes to the plot.
      expect(option?.grid).toMatchObject({ right: named ? 144 : 16 });
      // Where ECharts writes the name: 8 px past the last point of a February of 28 days, half a
      // line of 16 px over the foot of the plot at least.
      const plot = image ? IMAGE_PLOT : screenPlot(option);
      const { max } = option?.yAxis as { max: number };
      const middle = Math.max((plot * Number(value)) / max, 8);
      const left = ((width - 48 - 144) * 2) / 28 + 8;
      const name = { left, right: left + 128, bottom: middle - 6, top: middle + 6 };
      const covers = geometry(option, plot).thresholds.some(({ box }) => meet(name, box));
      expect(covers).toBe(!named);
    },
  );

  it("names the curve at its end when its last point, at the height of a threshold's name, is past it [US-5640] (#7447)", () => {
    english(<Indexed kind="cost" curves={indexedAt("0.95")} history={HISTORY} />);
    const [curve] = (drawn.options.at(-1)?.(PALETTE, false, 500).series ??
      []) as LineSeriesOption[];
    expect(curve?.endLabel?.show).toBe(true);
  });

  it("draws the curve over the names of the thresholds and under the numbers [US-5540]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const series = lastSeries() as unknown as { z?: number; markLine?: { z?: number } }[];
    const [curve, thresholds] = series;
    expect(curve?.z).toBeGreaterThan(thresholds?.markLine?.z ?? Infinity);
    expect(curve?.z).toBeLessThan(series.at(-1)?.z ?? 0);
  });
});
