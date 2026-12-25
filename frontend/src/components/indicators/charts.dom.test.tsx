// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import type { LineSeriesOption } from "echarts/charts";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ChartOption, ChartPalette } from "@/components/chart/chart";
import { CATALOGUES } from "@/i18n/catalogues";
import { CurrencyProvider } from "@/currency/context";
import { formatMoney, formatPlanningDate, formatTimestamp } from "@/i18n/format";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { type CurveSeries, CurveSeriesChart } from "./curve-series-chart";
import { IndexChart, type IndexChartProps, type IndexHistory } from "./index-chart";
import { MilestoneChart, type MilestoneTracking } from "./milestone-chart";

const drawn = vi.hoisted(() => ({ options: [] as ((palette: ChartPalette) => ChartOption)[] }));

// The envelope is tested on its own (chart.dom.test.tsx): here, what a chart is handed to draw.
vi.mock("@/components/chart/chart", async (actual) => ({
  ...(await actual<typeof import("@/components/chart/chart")>()),
  Chart: ({
    title,
    description,
    note,
    option,
    children,
  }: {
    title: string;
    description: string;
    note?: ReactNode;
    option: (palette: ChartPalette) => ChartOption;
    children: ReactNode;
  }) => {
    drawn.options.push(option);
    return (
      <figure aria-label={title}>
        {note}
        <p>{description}</p>
        {children}
      </figure>
    );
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
const WITHOUT_CURRENT = example("index_history_without_current_revision") as IndexHistory;

/** Render in English. */
function english(node: ReactNode) {
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      {node}
    </NextIntlClientProvider>,
  );
}

/** The last option a chart was handed, drawn in the palette of the test. */
function lastOption() {
  return drawn.options.at(-1)?.(PALETTE);
}

/** The series of the last option a chart was handed. */
function lastSeries() {
  const series = lastOption()?.series;
  // These charts draw lines alone.
  return (Array.isArray(series) ? series : []) as LineSeriesOption[];
}

beforeEach(() => {
  drawn.options = [];
});

const CURVES = example("earned_value_curves") as CurveSeries;

/** The chart of an index with the provenance its image names. */
function Indexed(props: Omit<IndexChartProps, "provenance">) {
  return (
    <IndexChart
      provenance={{ project: "Poste", code: "PRJ-001", revision: "Current revision" }}
      {...props}
    />
  );
}
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";

/** The earned value curves of the example, for a sub-project, or with another set of indices. */
function withIndices(indices: CurveSeries["indices"], scope = "project"): CurveSeries {
  return { ...CURVES, indices, context: { ...CURVES.context, scope } };
}

/** The first series of the last option, the curve of the index: its points as [instant, value]. */
function drawnIndex() {
  const [first] = lastSeries();
  return first?.data as { value: [string, string]; itemStyle?: { color: string } }[];
}

describe("the evolution of an index", () => {
  it("draws one curve, a point per month and the last at the date of calculation, from the strings of the API, a month it could not compute a gap and never a zero [WF-IND-0130-A][US-4700]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    expect(lastSeries().map((each) => each.name)).toEqual([
      "Whole project",
      "Thresholds",
      "Marked revisions",
    ]);
    // No legend, which would overflow onto the plot: the curve is named at its end.
    expect(lastOption()?.legend).toBeUndefined();
    expect(lastSeries()[0]?.endLabel?.show).toBe(true);
    // The first month has no actual cost: a gap. The second, an index of nought the service
    // computed, is a point at zero.
    expect(drawnIndex().map((point) => point.value)).toEqual([
      ["2026-02-28T00:00:00Z", "-"],
      ["2026-03-31T00:00:00Z", "0"],
      ["2026-04-30T00:00:00Z", "1"],
      ["2026-05-31T00:00:00Z", "1.0305"],
      ["2026-06-03T00:00:00Z", "1.0324"],
    ]);
    // The axis of dates of planning is in UTC.
    expect(lastOption()?.useUTC).toBe(true);
  });

  it("draws the schedule index of each month from the schedule field of the API [WF-IND-0130-A]", () => {
    english(<Indexed kind="schedule" curves={CURVES} history={HISTORY} />);
    expect(drawnIndex().map((point) => point.value[1])).toEqual([
      "-",
      "0",
      "0.4042",
      "0.8935",
      "0.8674",
    ]);
  });

  it("classes each point in the colour of its zone, none for a point without one [WF-IND-0130-A][US-4700]", () => {
    english(<Indexed kind="schedule" curves={CURVES} history={HISTORY} />);
    expect(drawnIndex().map((point) => point.itemStyle?.color)).toEqual([
      undefined,
      "alert",
      "alert",
      "watch",
      "watch",
    ]);
  });

  it("draws the thresholds of its index from the reference, as the API gave them, on a series of their own [WF-IND-0130-A]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const series = lastSeries();
    // No curve carries them: a curve the reader could no longer see would take them away.
    expect(series[0]?.markLine).toBeUndefined();
    const thresholds = series[1];
    expect(thresholds?.data).toEqual([]);
    // In the colour of the marks of the charter, not the default of ECharts.
    expect(thresholds?.color).toBe("mark");
    const marks = thresholds?.markLine?.data as { yAxis: string; name: string }[] | undefined;
    expect(marks?.map(({ yAxis, name }) => [name, yAxis])).toEqual([
      ["Watch threshold", "0.9"],
      ["Alert threshold", "0.8"],
    ]);
    expect(
      screen.getByText(/the watch threshold at 0\.9 and the alert threshold at 0\.8/),
    ).toBeInTheDocument();
  });

  it("reaches the highest threshold when every point is under it, ECharts counting no marked line in its axis [WF-IND-0130-A]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const { max } = lastOption()?.yAxis as { max: (range: { max: number }) => number };
    // Indices at 0.6 before thresholds at 0.9 and 0.8: the axis goes to 0.9, both are drawn.
    expect(max({ max: 0.6 })).toBe(0.9);
    expect(max({ max: 1.4 })).toBe(1.4);
  });

  it("marks each marked revision across the chart at its marking, named by its version name and dated, the point of the day left out [WF-IND-0130-A][US-4700]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const marks = lastSeries().at(-1)?.markLine?.data as
      { xAxis: string; name: string; label: { formatter: () => string } }[] | undefined;
    expect(marks?.map(({ xAxis }) => xAxis)).toEqual(["2026-02-01T09:00:00Z"]);
    expect(marks?.[0]?.label.formatter()).toMatch(/^Référence .*2026/);
    // Nor the current revision nor the day is a mark: only the revisions that were marked.
    expect(marks).toHaveLength(1);
  });

  it("gives the label of a mark as a function, so that a version name such as v{b} is written as typed and never read as a template of ECharts [WF-IND-0130-A][US-4700]", () => {
    const [project, ...others] = HISTORY.scopes;
    const first = project?.points[0];
    if (project === undefined || first === undefined) {
      throw new Error("the example has no point");
    }
    const history = {
      ...HISTORY,
      scopes: [{ ...project, points: [{ ...first, version_name: "v{b}" }] }, ...others],
    };
    english(<Indexed kind="cost" curves={CURVES} history={history} />);
    const marks = lastSeries().at(-1)?.markLine?.data as
      { label: { formatter: unknown } }[] | undefined;
    const formatter = marks?.[0]?.label.formatter;
    expect(typeof formatter).toBe("function");
    expect((formatter as () => string)()).toMatch(/^v\{b\} .*2026/);
  });

  it("writes the name of a mark on the right of its line, at its foot, and the names of the thresholds at their left end, clear of the ordinate and of the name of the curve [US-4850]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const positions = lastSeries().flatMap((each) =>
      each.markLine === undefined ? [] : [(each.markLine.label as { position?: string }).position],
    );
    // The thresholds, then the marks.
    expect(positions).toEqual(["insideStartTop", "insideStartBottom"]);
  });

  it("cuts a version name by the width of its letters, not by their number, on its mark, and names it whole in the table [US-4850] [US-5540]", () => {
    // A canvas that measures an « i » 2 px wide and any other letter 7.
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      measureText: (text: string) => ({
        width: Array.from(text).reduce((sum, letter) => sum + (letter === "i" ? 2 : 7), 0),
      }),
    } as unknown as CanvasRenderingContext2D);
    const [project, ...others] = HISTORY.scopes;
    const first = project?.points[0];
    if (project === undefined || first === undefined) {
      throw new Error("the example has no point");
    }
    const written = (name: string) => {
      const points = [{ ...first, version_name: name }];
      const history = { ...HISTORY, scopes: [{ ...project, points }, ...others] };
      const drawn = english(<Indexed kind="cost" curves={CURVES} history={history} />);
      const marks = lastSeries().at(-1)?.markLine?.data as
        { label: { formatter: () => string } }[] | undefined;
      expect(screen.getByRole("rowheader", { name, hidden: true })).toBeInTheDocument();
      drawn.unmount();
      return marks?.[0]?.label.formatter() ?? "";
    };
    // Thirty narrow letters fit with their date; sixteen wide ones do not.
    const narrow = "i".repeat(30);
    expect(written(narrow)).toMatch(new RegExp(`^${narrow} .*2026$`));
    expect(written("W".repeat(16))).toMatch(/^W{1,13}… .*2026$/);
  });

  it("leaves out a marking that falls off the axis drawn, in the chart and in the table [WF-IND-0130-A][US-4700]", () => {
    const [project, ...others] = HISTORY.scopes;
    const day = project?.points.at(-1);
    const first = project?.points[0];
    if (project === undefined || day === undefined || first === undefined) {
      throw new Error("the example has no point");
    }
    const history = {
      ...HISTORY,
      scopes: [
        {
          ...project,
          points: [
            { ...first, at: "2025-01-10T09:00:00Z", version_name: "Avant" },
            first,
            { ...first, at: "2027-03-10T09:00:00Z", version_name: "Après", revision_id: "z" },
            day,
          ],
        },
        ...others,
      ],
    };
    english(<Indexed kind="cost" curves={CURVES} history={history} />);
    const marks = lastSeries().at(-1)?.markLine?.data as { xAxis: string }[] | undefined;
    expect(marks?.map(({ xAxis }) => xAxis)).toEqual(["2026-02-01T09:00:00Z"]);
    expect(screen.queryByText("Avant")).toBeNull();
    expect(screen.queryByText("Après")).toBeNull();
  });

  it("draws no mark and lists no table of them when no revision was marked from the state In progress [WF-IND-0130-A]", () => {
    const [project, ...others] = HISTORY.scopes;
    const day = project?.points.at(-1);
    if (project === undefined || day === undefined) {
      throw new Error("the example has no point");
    }
    english(
      <Indexed
        kind="cost"
        curves={CURVES}
        history={{ ...HISTORY, scopes: [{ ...project, points: [day] }, ...others] }}
      />,
    );
    expect(lastSeries().map((each) => each.name)).toEqual(["Whole project", "Thresholds"]);
    expect(screen.queryByRole("table", { name: "Marked revisions" })).toBeNull();
  });

  it("reads the marks and the name of the sub-project of the context of the curves [WF-IND-0130-A]", () => {
    english(
      <Indexed kind="cost" curves={withIndices(CURVES.indices, SUBPROJECT)} history={HISTORY} />,
    );
    expect(lastSeries()[0]?.name).toBe("Poste de commande");
    const marked = screen.getByRole("table", { name: "Marked revisions" });
    // The mark of the sub-project: an index of nought the marking kept, not the whole project's.
    expect(within(marked).getByText("Référence")).toBeInTheDocument();
  });

  it("says there is nothing to draw, and draws nothing, when the curves carry no index [WF-IND-0130-A][US-4700]", () => {
    english(<Indexed kind="cost" curves={withIndices(null)} history={HISTORY} />);
    expect(screen.getByText(/Nothing to draw/)).toBeInTheDocument();
    expect(screen.queryByRole("figure")).toBeNull();
    expect(drawn.options).toHaveLength(0);
  });

  it("bears the date its evolution is computed at, under its caption [WF-IHM-0020-A]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const figure = screen.getByRole("figure", { name: "Evolution of the cost index" });
    expect(within(figure).getByText(/^Computed on/)).toBeInTheDocument();
    expect(figure.querySelector("time")).toHaveAttribute("datetime", CURVES.context.computed_at);
  });

  it("lists each month, its index or why it has none — never a zero —, and its zone by the one signal [WF-IND-0130-A][WF-IHM-0070-A]", async () => {
    const { container } = english(<Indexed kind="schedule" curves={CURVES} history={HISTORY} />);
    const [evolution] = screen.getAllByRole("table", { hidden: true });
    if (evolution === undefined) {
      throw new Error("The table lists no point");
    }
    const rows = within(evolution).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(5);
    const [first, second, , , last] = rows;
    if (first === undefined || second === undefined || last === undefined) {
      throw new Error("The table lists too few rows");
    }
    expect(within(first).getByText(/^Not computable — No planned value/)).toBeInTheDocument();
    expect(within(first).queryByText(/Nominal|Watch|Alert/)).toBeNull();
    expect(within(first).queryByText("0")).toBeNull();
    // An index of nought that the service computed is written, with its zone.
    expect(within(second).getByText("0")).toBeInTheDocument();
    expect(within(second).getByText("Alert")).toBeInTheDocument();
    expect(within(last).getByText("0.8674")).toBeInTheDocument();
    expect(within(last).getByText("Watch")).toBeInTheDocument();
    await expectAccessible(container);
  });

  it("lists the marked revisions with the indices their marking kept, by name and date [WF-IND-0130-A][US-4700]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    const marked = screen.getByRole("table", { name: "Marked revisions", hidden: true });
    const [mark] = within(marked).getAllByRole("row", { hidden: true }).slice(1);
    if (mark === undefined) {
      throw new Error("The table lists no mark");
    }
    expect(within(mark).getByRole("rowheader", { hidden: true })).toHaveTextContent("Référence");
    expect(mark.querySelector("time")).toHaveAttribute("datetime", "2026-02-01T09:00:00Z");
    expect(within(mark).getByText(/^Not computable — /)).toBeInTheDocument();
  });

  it("gives every row a key of its own, whichever points the API gives [WF-IND-0130-A]", () => {
    const errors = vi.spyOn(console, "error").mockImplementation(() => undefined);
    english(<Indexed kind="cost" curves={CURVES} history={WITHOUT_CURRENT} />);
    // React warns of two rows of a key.
    expect(errors).not.toHaveBeenCalled();
    errors.mockRestore();
  });
});

const TRACKING = example("milestone_tracking") as MilestoneTracking;

/** The pairs [marked_at, planned on at midnight in UTC] drawn by the points of a milestone. */
const drawnBy = (points: MilestoneTracking["milestones"][number]["points"]) =>
  points.map((point) => [point.marked_at, `${point.forecast_date}T00:00:00Z`]);

/** Where the charts of the witness project come from. */
const PROVENANCE = {
  project: "Modernisation du poste de commande",
  code: "PRJ-001",
  revision: "Current revision",
};

describe("the tracking of the milestones", () => {
  it("draws each milestone by the dates its revisions forecast, at midnight in UTC, and the diagonal of equal dates up to the date of calculation [WF-IND-0090-A]", () => {
    english(<MilestoneChart tracking={TRACKING} provenance={PROVENANCE} />);
    const series = lastSeries();
    expect(series.map((each) => each.name)).toEqual([
      "Réception des études",
      "Réception usine",
      "Equal dates",
    ]);
    // A milestone that holds draws a horizontal line; one completed ends on the diagonal.
    expect(series[0]?.data).toEqual(drawnBy(TRACKING.milestones[0]?.points ?? []));
    // The contract 1.7.0 gives no point of the day [WF-IND-0090-A]: the open milestone draws the
    // points of the example alone, its marking.
    expect(series[1]?.data).toEqual(drawnBy(TRACKING.milestones[1]?.points ?? []));
    // And none of what the open milestone draws is a mark of overdue: all plain pairs.
    for (const point of series[1]?.data ?? []) expect(Array.isArray(point)).toBe(true);
    // The diagonal runs from the oldest marking of the example to the date of calculation.
    const first = TRACKING.milestones
      .flatMap((milestone) => milestone.points.map((point) => point.marked_at))
      .sort((a, b) => Date.parse(a) - Date.parse(b))[0];
    const computedAt = TRACKING.context.computed_at;
    expect(series[2]?.data).toEqual([
      [first, first],
      [computedAt, computedAt],
    ]);
    expect(series.map((each) => each.endLabel?.show)).toEqual([true, true, true]);
    // Each laid out from the first drawing on, the diagonal too: a name held above the floor of
    // the plot is then moved anew at each drawing, not further at each (US-4850).
    expect(series.map((each) => (each as { labelLayout?: unknown }).labelLayout)).toEqual(
      series.map(() => ({ moveOverlap: "shiftY" })),
    );
  });

  it("lists each forecast as a date of planning, and whether its milestone is completed [WF-IND-0090-A]", async () => {
    const { container } = english(<MilestoneChart tracking={TRACKING} provenance={PROVENANCE} />);
    const rows = screen.getAllByRole("row").slice(1);
    // The instant of a marking shows in the local time of the workstation (WF-INTF-0180), the
    // day itself moving with it: 15 December at 16:00 UTC is 16 December in Tokyo. The instants
    // are formatted as the screen formats them; the forecasts, dates of planning, are not.
    const [studies, factory] = TRACKING.milestones;
    const at = (point: { readonly marked_at: string } | undefined) =>
      formatTimestamp(point?.marked_at ?? "", "en");
    expect(rows.map((row) => row.textContent)).toEqual([
      // Completed on 24 April: its date of completion beside each forecast.
      ...(studies?.points ?? []).map(
        (point) => `Réception des études${at(point)}24 Apr 202624 Apr 2026`,
      ),
      ...(factory?.points ?? []).map(
        (point) => `Réception usine${at(point)}30 Jun 2026Not completed`,
      ),
    ]);
    expect(rows).toHaveLength(3);
    const figure = screen.getByRole("figure", { name: "Time/time diagram" });
    expect(figure.querySelector("time")).toHaveAttribute("datetime", TRACKING.context.computed_at);
    await expectAccessible(container);
  });

  it("draws the point of the forecast date passed as a cross bearing its mention, apart from the dot of the completion, and says it on the row of the table [WF-IND-0090-A][WF-IHM-0070-A][US-4690]", async () => {
    const overdue = example("milestone_tracking_overdue") as MilestoneTracking;
    const { container } = english(<MilestoneChart tracking={overdue} provenance={PROVENANCE} />);
    const [studies, factory] = lastSeries();
    const FUNCTION: unknown = expect.any(Function);
    const MENTION: unknown = expect.objectContaining({ show: true, formatter: FUNCTION });
    const OVERDUE_CROSS: unknown = expect.stringMatching(/^path:\/\//);
    // The overdue point is on the diagonal, at the forecast date, and the curve resumes after it.
    expect(studies?.data).toEqual([
      ["2026-02-01T09:00:00Z", "2026-04-24T00:00:00Z"],
      expect.objectContaining({
        value: ["2026-04-24T00:00:00Z", "2026-04-24T00:00:00Z"],
        symbol: OVERDUE_CROSS,
        label: MENTION,
      }),
      ["2026-06-01T09:00:00Z", "2026-06-12T00:00:00Z"],
    ]);
    // The label on the chart is short — the whole mention near the right edge, or beside a
    // neighbouring cross, would overflow or overlap (#6702) — and the mention entire is the
    // tooltip's, as the table's; a template of ECharts is never read from it.
    const cross = studies?.data?.[1] as { label: { formatter: () => string } };
    expect(cross.label.formatter()).toBe("Overdue");
    // The tooltip is the cross's alone: the series hides it, the cross's datum shows it.
    const tipped = (item: unknown) =>
      (item as { tooltip?: { show?: boolean; formatter?: () => string } }).tooltip;
    expect(tipped(studies)?.show).toBe(false);
    expect(tipped(cross)?.show).toBe(true);
    expect(tipped(cross)?.formatter?.()).toBe(
      "Réception des études<br/>Planned date overdue, milestone not crossed",
    );
    expect(tipped(studies?.data?.[0])).toBeUndefined();
    // The milestone that holds draws plain points, none of them a mark of overdue.
    expect(factory?.data).toHaveLength(3);
    for (const point of factory?.data ?? []) expect(Array.isArray(point)).toBe(true);
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows.map((row) => row.lastElementChild?.textContent)).toEqual([
      "",
      "Planned date overdue, milestone not crossed",
      "",
      "",
      "",
      "",
    ]);
    await expectAccessible(container);
  });

  it("draws the completion as a dot of the curve, never as the mark of overdue [WF-IND-0090-A][US-4690]", () => {
    english(<MilestoneChart tracking={TRACKING} provenance={PROVENANCE} />);
    const [studies] = lastSeries();
    expect(studies?.symbol).toBe("circle");
    for (const point of studies?.data ?? []) expect(Array.isArray(point)).toBe(true);
    expect(screen.queryByText(/overdue/i)).toBeNull();
    // The definition of done of EP-44: at the witness, "Réception usine", planned on 30 June by the
    // revision marked on 1 February and not completed, has that point alone, and no point of the
    // day nor of the overdue: it does not cross the diagonal.
    const [, factory] = TRACKING.milestones;
    expect(factory?.completed_on).toBeNull();
    expect(factory?.points).toHaveLength(1);
    expect(factory?.points.map((point) => point.kind)).toEqual(["marking"]);
    expect(factory?.points.some((point) => point.kind === "overdue")).toBe(false);
    // And the series drawn holds the points of the example alone, that one: no mark of overdue,
    // no point of the day.
    expect(lastSeries()[1]?.data).toEqual(drawnBy(factory?.points ?? []));
    expect(lastSeries()[1]?.data).toHaveLength(1);
  });

  it("lists a milestone that no marked revision forecasts yet, without a curve, and says no review forecasts it [WF-IND-0090-A][US-4690]", async () => {
    const [studies, factory] = TRACKING.milestones;
    if (studies === undefined || factory === undefined) {
      throw new Error("the example tracks two milestones");
    }
    const tracking = { ...TRACKING, milestones: [studies, { ...factory, points: [] }] };
    const { container } = english(<MilestoneChart tracking={tracking} provenance={PROVENANCE} />);
    expect(lastSeries()[1]?.data).toEqual([]);
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows.at(-1)?.textContent).toBe("Réception usineNot completedNo review forecasts it yet");
    await expectAccessible(container);
  });

  it("starts the diagonal at the earliest marking of any milestone, not at the first one listed [WF-IND-0090-A]", () => {
    // The witness tracking, its first milestone at its completion only and the points of the
    // second in reverse: the earliest marking is the last point of the second.
    const [studies, factory] = TRACKING.milestones;
    if (studies === undefined || factory === undefined) {
      throw new Error("the example tracks two milestones");
    }
    const tracking = {
      ...TRACKING,
      milestones: [
        { ...studies, points: studies.points.slice(1) },
        { ...factory, points: [...factory.points].reverse() },
      ],
    };
    english(<MilestoneChart tracking={tracking} provenance={PROVENANCE} />);
    const diagonal = lastSeries().at(-1);
    expect(diagonal?.name).toBe("Equal dates");
    expect(diagonal?.data).toEqual([
      ["2026-02-01T09:00:00Z", "2026-02-01T09:00:00Z"],
      ["2026-06-03T14:05:00Z", "2026-06-03T14:05:00Z"],
    ]);
  });

  it("places and writes the ticks of its axes in UTC, whatever the zone of the workstation", () => {
    english(<MilestoneChart tracking={TRACKING} provenance={PROVENANCE} />);
    const option = lastOption();
    expect(option?.useUTC).toBe(true);
    const yAxis = option?.yAxis as { axisLabel: { formatter: (value: number) => string } };
    expect(yAxis.axisLabel.formatter(Date.parse("2026-05-01T00:00:00Z"))).toBe("May 2026");
    // The markings run from 1 February to 3 June: a tick on the first of each month, from
    // February to July, in UTC.
    const xAxis = option?.xAxis as { axisLabel: { customValues: number[] }; min: number };
    expect(xAxis.axisLabel.customValues.map((tick) => new Date(tick).toISOString())).toEqual([
      "2026-02-01T00:00:00.000Z",
      "2026-03-01T00:00:00.000Z",
      "2026-04-01T00:00:00.000Z",
      "2026-05-01T00:00:00.000Z",
      "2026-06-01T00:00:00.000Z",
      "2026-07-01T00:00:00.000Z",
    ]);
    expect(xAxis.min).toBe(Date.parse("2026-02-01T00:00:00Z"));
  });
});

/** Render cumulative curves under a caption of the test. */
function curves(
  name: string,
  variant: (data: CurveSeries) => CurveSeries = (data) => data,
  currency?: string,
) {
  const data = variant(example(name) as CurveSeries);
  return {
    data,
    ...english(
      <CurrencyProvider currency={currency}>
        <CurveSeriesChart
          curves={data}
          title="Curves"
          description="Drawn."
          file="curves"
          provenance={PROVENANCE}
        />
      </CurrencyProvider>,
    ),
  };
}

// These tests carry the criteria of US-2160 on the presentation of the charts (axes, symbols of the
// preference).
describe("the presentation common to the charts (#3097)", () => {
  const ordinate = {
    axisLine: { show: false },
    axisTick: { show: false },
    splitLine: { lineStyle: { color: "grid", type: "dashed" } },
  };

  it("reads the evolution of an index across the plot by light dashes, its ordinate without line nor tick, from zero [US-2160]", () => {
    english(<Indexed kind="cost" curves={CURVES} history={HISTORY} />);
    expect(lastOption()?.yAxis).toMatchObject({ ...ordinate, min: 0 });
  });

  it("reads the forecasts of the milestones by the same dashes, its ordinate in time without line nor tick [US-2160]", () => {
    english(<MilestoneChart tracking={TRACKING} provenance={PROVENANCE} />);
    expect(lastOption()?.yAxis).toMatchObject({ ...ordinate, type: "time" });
    // Its curves bear the symbols of the preference, like the others: the legend follows.
    const [first] = lastSeries();
    expect(first?.symbol).toBe("circle");
  });

  it("draws the symbols of its points when the account asks for the patterns, and none of the diagonal [US-2160]", () => {
    english(<MilestoneChart tracking={TRACKING} provenance={PROVENANCE} />);
    const series = drawn.options.at(-1)?.({ ...PALETTE, patterns: true })
      .series as LineSeriesOption[];
    expect(series.map((each) => each.symbol)).toEqual(["circle", "triangle", "none"]);
  });

  it("reads the cumulative curves by the same dashes, the currency still the title of the axis [US-2160]", () => {
    curves("cost_curve", (data) => data, "EUR");
    expect(lastOption()?.yAxis).toMatchObject({ ...ordinate, name: "EUR" });
  });
});

describe("the cumulative curves", () => {
  it("draws the reference budget, the actual cost to the date of calculation and the projection from it, as the API gave them [WF-IND-0100-A]", () => {
    // The two ends of each series, where the test reads: a window of the 1 500 points of the
    // example, whose every point is a row of the table (docs/dev/typescript.md, defect 23).
    curves("cost_curve", (data) => ({
      ...data,
      series: data.series.map((series) => ({
        ...series,
        points: [...series.points.slice(0, 2), ...series.points.slice(-2)],
      })),
    }));
    const series = lastSeries();
    expect(series.map((each) => each.name)).toEqual([
      "Reference budget",
      "Actual cost",
      "Project manager’s projection",
      // The amendment 1 of the example, which made the revision « Référence » the reference, is a
      // nil step: no mark, so no series of marks (US-4680).
    ]);
    expect(series[1]?.data?.slice(-2)).toEqual([
      ["2026-05-31T00:00:00Z", "1316334.96"],
      ["2026-06-03T00:00:00Z", "1446508.58"],
    ]);
    expect(series[2]?.data?.[0]).toEqual(["2026-06-03T00:00:00Z", "1446508.58"]);
    expect(series[2]?.data?.at(-1)).toEqual(["2029-08-31T00:00:00Z", "70673144.83"]);
    expect(series[0]?.data?.at(-1)).toEqual(["2029-08-31T00:00:00Z", "70316396.56"]);
    // The actual cost cumulates dated documents: by steps; the budget and the projection, spread
    // over durations, by lines.
    expect(series.slice(0, 3).map((each) => each.step)).toEqual([undefined, "end", undefined]);
    // Dates of planning: the ticks are placed at midnight in UTC, as the points.
    expect(lastOption()?.useUTC).toBe(true);
  });

  it.each([
    ["titles the axis of amounts with the currency of the installation", "EUR"],
    ["leaves the axis of amounts untitled when the currency is unknown", undefined],
  ] as const)("%s [WF-REF-0140-A]", (_, currency) => {
    // Two points a series: the axis, not the values, is read (docs/dev/typescript.md, defect 23).
    curves(
      "cost_curve",
      (data) => ({
        ...data,
        series: data.series.map((series) => ({ ...series, points: series.points.slice(0, 2) })),
      }),
      currency,
    );
    const axis = lastOption()?.yAxis as { name?: string; nameLocation?: string };
    if (currency === undefined) {
      expect(axis).not.toHaveProperty("name");
    } else {
      expect(axis).toMatchObject({ name: currency, nameLocation: "end" });
    }
  });

  it("marks the step of the earned value at the date of an occurrence, named by the risk it is attributed to, with its signed amount, and lists it [US-3140] [WF-IND-0140-A]", () => {
    const { data } = curves("earned_value_curves_occurrence", (each) => ({
      ...each,
      series: each.series.map((series) => ({ ...series, points: series.points.slice(0, 4) })),
    }));
    const [step] = data.steps;
    expect(step?.cause).toBe("risk_occurrence");
    const named = `Occurrence of the risk “${step?.risk_label ?? ""}”`;
    const marks = lastSeries().at(-1)?.markLine?.data as { name: string }[] | undefined;
    expect(marks?.map(({ name }) => name)).toEqual([named]);
    expect(lastSeries().at(-1)?.name).toBe("Risk occurrence");
    const table = screen.getByRole("table", { name: "Steps of the earned value" });
    const row = within(table).getByRole("row", { name: /Occurrence of the risk/ });
    expect(row).toHaveTextContent(named);
    expect(row).toHaveTextContent(/6,074\.57/);
    expect(screen.queryByRole("table", { name: "Steps of the reference budget" })).toBeNull();
  });

  it("gives the label of the line of an occurrence as a function, so that a risk named R{b} is written as typed [US-3140][US-4700]", () => {
    const { data } = curves("earned_value_curves_occurrence", (each) => ({
      ...each,
      steps: each.steps.map((step) => ({ ...step, risk_label: "R{b}" })),
    }));
    const marks = lastSeries().at(-1)?.markLine?.data as
      { name: string; label: { formatter: unknown } }[] | undefined;
    const formatter = marks?.[0]?.label.formatter;
    expect(data.steps[0]?.risk_label).toBe("R{b}");
    expect(typeof formatter).toBe("function");
    expect((formatter as () => string)()).toBe("Occurrence of the risk “R{b}”");
  });

  it("hands the chart the same option on a second render with the same props, which draws it once [US-3140]", () => {
    const { data, rerender } = curves("earned_value_curves_occurrence");
    const first = drawn.options.at(-1);
    rerender(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <CurrencyProvider currency={undefined}>
          <CurveSeriesChart
            curves={data}
            title="Curves"
            description="Drawn."
            file="curves"
            provenance={PROVENANCE}
          />
        </CurrencyProvider>
      </NextIntlClientProvider>,
    );
    expect(drawn.options.length).toBeGreaterThan(1);
    // The same function: the envelope draws again only when its option changes (`chart.tsx`).
    expect(drawn.options.at(-1)).toBe(first);
  });

  it("marks a step of the reference budget at its date, named by its cause, and lists it [WF-IND-0100-A]", () => {
    // The points of the budget up to the last step, which hold the dates of the steps, and the
    // first of the other series: a window of the 1 500 rows the example makes, on which a row is
    // found by its name (docs/dev/typescript.md, defect 23).
    const { data } = curves("cost_curve_amendment", (data) => {
      const lastStep =
        data.steps
          .map((step) => step.date)
          .sort()
          .at(-1) ?? "";
      return {
        ...data,
        series: data.series.map((series) => ({
          ...series,
          points:
            series.name === "reference_budget"
              ? series.points.filter((point) => point.date <= lastStep)
              : series.points.slice(0, 2),
        })),
      };
    });
    const series = lastSeries();
    // The mark is a point of the budget at the month of the step, with its signed amount: no line
    // across the chart (US-4680, WF-IND-0100-A). The nil step has none, the other has.
    expect(data.steps.length).toBeGreaterThan(1);
    expect(series.some((each) => each.markLine !== undefined)).toBe(false);
    const budgetMarks = series[0]?.markPoint?.data as
      { name: string; coord: string[]; label: { formatter: () => string } }[] | undefined;
    const budget = data.series.find((each) => each.name === "reference_budget");
    const marked = data.steps.filter((step) => step.amount !== "0.00");
    expect(marked).toHaveLength(1);
    expect(budgetMarks?.map(({ name, coord }) => [name, coord[0]])).toEqual(
      marked.map((step) => ["Amendment", `${step.date}T00:00:00Z`]),
    );
    expect(budgetMarks?.[0]?.coord[1]).toBe(
      budget?.points.find((point) => point.date === marked[0]?.date)?.amount,
    );
    // Named, not only coloured (WF-IHM-0070-A): the label says what it is and its signed amount.
    expect(budgetMarks?.[0]?.label.formatter()).toBe(`Amendment +${formatMoney("11000.00", "en")}`);
    // The legend names it, as a series of its own without a point (US-4680).
    expect(series.at(-1)).toMatchObject({ name: "Amendment", data: [] });
    expect(lastOption()?.legend).toMatchObject({
      data: ["Reference budget", "Actual cost", "Project manager’s projection", "Amendment"],
    });
    // The step is a point of the series, at the end of its month: the curve bears no second point
    // at the date of the step.
    for (const step of data.steps) {
      expect(budget?.points.filter((point) => point.date === step.date)).toHaveLength(1);
      // Nor does the table of the values: the budget is listed once at the date of the step.
      expect(
        screen.getAllByRole("row", {
          name: new RegExp(`^Reference budget ${formatPlanningDate(step.date, "en")}`),
        }),
      ).toHaveLength(1);
    }
    const table = screen.getByRole("table", { name: "Steps of the reference budget" });
    // The amount of the step, not the budget after it.
    expect(within(table).getByRole("columnheader", { name: "Amount of the step" })).toBeVisible();
    const stepRows = within(table).getAllByRole("row").slice(1);
    expect(stepRows.map((row) => row.textContent)).toEqual(
      data.steps.map(
        (step) =>
          `${formatPlanningDate(step.date, "en")}Amendment${formatMoney(step.amount, "en")}`,
      ),
    );
  });

  it("names every series in a legend at the head of the chart, and no mark when the curve draws none [US-4680] [WF-IHM-0070-A]", () => {
    // The nil step of the example draws no mark, which the legend does not name either.
    curves("cost_curve", (data) => ({
      ...data,
      series: data.series.map((series) => ({ ...series, points: series.points.slice(0, 2) })),
    }));
    expect(lastOption()?.legend).toMatchObject({
      top: 0,
      data: ["Reference budget", "Actual cost", "Project manager’s projection"],
    });
  });

  it("names a series without a point in the legend, drawn at no zero [US-4680]", () => {
    curves("cost_curve", (data) => ({
      ...data,
      series: data.series.map((series, index) => ({
        ...series,
        points: index === 1 ? [] : series.points.slice(0, 2),
      })),
    }));
    expect(lastOption()?.legend).toMatchObject({
      data: ["Reference budget", "Actual cost", "Project manager’s projection"],
    });
    expect(lastSeries()[1]?.data).toEqual([]);
  });

  it("names the occurrences of the earned value in the legend, and the three series [US-4680] [WF-IND-0110-A]", () => {
    curves("earned_value_curves_occurrence", (each) => ({
      ...each,
      series: each.series.map((series) => ({ ...series, points: series.points.slice(0, 4) })),
    }));
    expect(lastOption()?.legend).toMatchObject({
      data: ["Planned value", "Earned value", "Actual cost", "Risk occurrence"],
    });
  });

  it("lists the cash out by month the API gives with the payment delays, the shifted points as given [WF-IND-0100-A]", () => {
    // The first six points of each series, the months of the cash out entire: the two thousand
    // points of the example are as many rows of the table of the values, which this test does not
    // read (docs/dev/typescript.md, defect 23).
    const { data } = curves("cost_curve_payment_delays", (data) => ({
      ...data,
      series: data.series.map((series) => ({ ...series, points: series.points.slice(0, 6) })),
    }));
    // The studies, paid a month after their work: nothing paid out by the end of March.
    expect(lastSeries()[0]?.data).toContainEqual(["2026-03-31T00:00:00Z", "0.00"]);
    const table = screen.getByRole("table", { name: "Cash-out by month" });
    expect(
      within(table)
        .getAllByRole("row")
        .map((row) => row.textContent)
        .slice(0, 5),
    ).toEqual([
      "MonthPaid outTo pay out",
      "March 20261,400.000.00",
      "April 2026101,600.000.00",
      "May 20261,213,334.960.00",
      "June 2026130,173.62675,312.56",
    ]);
    expect(data.cash_out_by_month).toHaveLength(43);
  });

  it("lists the cash out in a table a screen reader reads as such", async () => {
    // The check of the axis on its own, on a window of the rows — three points of each series,
    // three of the forty-three months — rather than on the whole of the example
    // (docs/dev/typescript.md, defect 23): the rows of a table are alike.
    const { container } = curves("cost_curve_payment_delays", (data) => ({
      ...data,
      series: data.series.map((series) => ({ ...series, points: series.points.slice(0, 3) })),
      cash_out_by_month: (data.cash_out_by_month ?? []).slice(0, 3),
    }));
    expect(
      within(screen.getByRole("table", { name: "Cash-out by month" })).getAllByRole("row"),
    ).toHaveLength(4);
    await expectAccessible(container);
  });

  it("draws the planned value to the end of the reference, the earned value and the actual cost to the date of calculation [WF-IND-0110-A]", () => {
    curves("earned_value_curves");
    const series = lastSeries();
    expect(series.map((each) => each.name)).toEqual([
      "Planned value",
      "Earned value",
      "Actual cost",
    ]);
    expect(series[0]?.data?.at(-1)).toEqual(["2029-08-31T00:00:00Z", "70316396.56"]);
    expect(series[1]?.data?.at(-1)).toEqual(["2026-06-03T00:00:00Z", "1493354.19"]);
    // A task completed makes a step in the earned value at its date, as the actual cost at the
    // date of a document: both by steps, the planned value by a line.
    expect(series.map((each) => each.step)).toEqual([undefined, "end", "end"]);
    // No step, no cash out: neither a mark nor a table of them.
    expect(series).toHaveLength(3);
    expect(screen.queryByRole("table", { name: "Cash-out by month" })).toBeNull();
    expect(screen.getByText(/^Computed on/)).toBeInTheDocument();
  });

  /** The reading cursor of the last option: the text it writes for the rows of a month. */
  function cursor(rows: readonly { seriesName: string; value: [string, string] }[]) {
    const tooltip = lastOption()?.tooltip as { formatter: (params: unknown) => string } | undefined;
    if (tooltip === undefined) {
      throw new Error("The chart has no reading cursor");
    }
    return tooltip.formatter(rows.map((row) => ({ ...row, marker: "" })));
  }

  it("reads a month at the cursor: the planned value, the earned value, the actual cost, the cost index and the schedule index the service rendered for it [WF-IND-0110-A][WF-IND-0130-A][US-4700]", () => {
    curves("earned_value_curves");
    expect(
      cursor([
        { seriesName: "Planned value", value: ["2026-05-31T00:00:00Z", "1518112.49"] },
        { seriesName: "Earned value", value: ["2026-05-31T00:00:00Z", "1356481.44"] },
        { seriesName: "Actual cost", value: ["2026-05-31T00:00:00Z", "1316334.96"] },
      ]),
    ).toBe(
      [
        "<b>May 2026</b>",
        "Planned value <b>1,518,112.49</b>",
        "Earned value <b>1,356,481.44</b>",
        "Actual cost <b>1,316,334.96</b>",
        "Cost index <b>1.0305</b>",
        "Schedule index <b>0.8935</b>",
      ].join("<br/>"),
    );
  });

  it("says an index of the month not computable at the cursor, never a zero [WF-IND-0010-A][WF-IND-0130-A][US-4700]", () => {
    curves("earned_value_curves");
    const text = cursor([{ seriesName: "Earned value", value: ["2026-02-28T00:00:00Z", "0.00"] }]);
    expect(text).toContain(
      "Cost index <b>Not computable — No actual cost at the calculation date.</b>",
    );
    expect(text).toContain("Schedule index <b>Not computable — No planned value");
  });

  it("reads the earned value of the month, though another series stands on another point, the last point being the date of calculation [WF-IND-0130-A][US-4700]", () => {
    curves("earned_value_curves");
    const text = cursor([
      { seriesName: "Planned value", value: ["2026-05-31T00:00:00Z", "100.00"] },
      { seriesName: "Earned value", value: ["2026-06-03T00:00:00Z", "1493354.19"] },
    ]);
    expect(text).toContain("Schedule index <b>0.8674</b>");
  });

  it("gives the cost curve no reading cursor, which has no index [US-4700]", () => {
    curves("cost_curve", (data) => ({
      ...data,
      series: data.series.map((series) => ({ ...series, points: series.points.slice(0, 2) })),
    }));
    expect(lastOption()?.tooltip).toBeUndefined();
  });

  it("says the planned value not provided at the date of calculation, which no point of that series stands on, never an empty cell [WF-IND-0110-A][US-4700]", () => {
    curves("earned_value_curves");
    const table = screen.getByRole("table", { name: "Values by month" });
    const last = within(table).getAllByRole("row").at(-1);
    if (last === undefined) {
      throw new Error("The table lists no month");
    }
    const cells = within(last).getAllByRole("cell");
    expect(cells.map((cell) => cell.textContent)).toEqual([
      "Not provided at this date",
      "1,493,354.19",
      "1,446,508.58",
      "1.0324",
      "0.8674",
    ]);
  });

  it("lists the five values of each month under the curve, an index not computable said so and never zero [WF-IND-0110-A][WF-IND-0130-A][US-4700]", async () => {
    const { container } = curves("earned_value_curves", (data) => ({
      ...data,
      series: data.series.map((series) => ({ ...series, points: series.points.slice(0, 6) })),
    }));
    const table = screen.getByRole("table", { name: "Values by month" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
    ).toEqual([
      "Date",
      "Planned value",
      "Earned value",
      "Actual cost",
      "Cost index",
      "Schedule index",
    ]);
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(5);
    const [february, , , mayRow] = rows;
    if (february === undefined || mayRow === undefined) {
      throw new Error("The table lists too few months");
    }
    const first = within(february).getAllByRole("cell");
    expect(first.slice(-2).map((cell) => cell.textContent)).toEqual([
      "Not computable — No actual cost at the calculation date.",
      "Not computable — No planned value at the calculation date.",
    ]);
    const may = within(mayRow).getAllByRole("cell");
    expect(may.slice(-2).map((cell) => cell.textContent)).toEqual(["1.0305", "0.8935"]);
    // The first table stays the list of the points of the series.
    expect(screen.getAllByRole("table")[0]).not.toBe(table);
    await expectAccessible(container);
  });
});
