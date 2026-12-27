// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The height of the drawing of a chart under a legend (`chart.tsx`): what
 * ECharts is handed and what the drawing adds to its height, at a width and after a resize.
 */
import { render, screen, waitFor } from "@testing-library/react";
import { init } from "echarts/core";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { bars, Chart, type ChartOption, type ChartPalette } from "./chart";
import { ChartPatternsProvider } from "./patterns";

// `init` stays ECharts', except where a test takes it over to read the option it is handed.
vi.mock("echarts/core", async (importOriginal) => {
  const actual = await importOriginal<typeof import("echarts/core")>();
  return { ...actual, init: vi.fn(actual.init) };
});

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The height of `h-72`, which the drawing of a chart has without a legend of the patterns. */
const HEIGHT = 288;

/** The first instant of a month from January 2026. */
const MONTH = (rank: number) => Date.UTC(2026, rank, 1);

/**
 * A chart of five roles, in bars or in curves, a band of its own under its legend, drawn at a
 * width: what it hands to ECharts, the height it gives its drawing, and a resize of its width.
 */
async function drawnAt(width: number, patterns: boolean, type: "bar" | "line" = "bar") {
  const size = { width };
  const setOption = vi.fn();
  const chart = {
    setOption,
    on: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    getWidth: () => size.width,
  };
  vi.mocked(init).mockImplementationOnce(() => chart as unknown as ReturnType<typeof init>);
  const observers: (() => void)[] = [];
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(private readonly callback: () => void) {}
      observe = () => {
        observers.push(this.callback);
      };
      unobserve = () => undefined;
      disconnect = () => undefined;
    },
  );
  const roles = [
    "Ingénieur électricien",
    "Technicien de mise en service",
    "Monteur câbleur",
    "Ingénieur mécanicien",
    "Dessinateur projeteur",
  ];
  const option = (palette: ChartPalette): ChartOption => ({
    legend: { data: roles },
    grid: { left: 56, right: 24, top: 48 + 24, bottom: 32 },
    plotBand: 24,
    // Forty months of axis, two of them drawn: thin bars in a narrow drawing.
    xAxis: { type: "time", min: MONTH(0), max: MONTH(40) },
    series: roles.map((name, rank) => ({
      name,
      ...(type === "bar" ? bars(palette, rank) : { type }),
      data: [
        [MONTH(0), "1"],
        [MONTH(1), "1"],
      ],
    })),
  });
  const { unmount } = render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <ChartPatternsProvider patterns={patterns}>
        <Chart title="Charge" description="Cinq rôles." option={option}>
          <p>1</p>
        </Chart>
      </ChartPatternsProvider>
    </NextIntlClientProvider>,
  );
  await waitFor(() => {
    expect(setOption).toHaveBeenCalled();
  });
  const drawing = screen.getByRole("img", { name: "Cinq rôles." });
  return {
    resizes: chart.resize,
    /** The width of the outline of the bars last handed to ECharts. */
    outline: () => {
      const { series } = setOption.mock.lastCall?.[0] as {
        series: { itemStyle: { borderWidth: number } }[];
      };
      return series[0]?.itemStyle.borderWidth;
    },
    drawings: setOption,
    unmount,
    /** What the drawing adds to its height, the margin above its plot and the height of it. */
    laid: () => {
      const added = Number.parseFloat(drawing.style.getPropertyValue("--legend-room") || "0");
      const { grid } = setOption.mock.lastCall?.[0] as { grid: { top: number; bottom: number } };
      return { added, top: grid.top, plot: HEIGHT + added - grid.top - grid.bottom };
    },
    resize: (next: number) => {
      size.width = next;
      observers.forEach((notify) => {
        notify();
      });
    },
  };
}

describe("the room of the legend in the drawing of a chart", () => {
  it("makes its drawing taller by what the legend of the patterns takes, so that the plot keeps its height, and gives it back as it widens [WF-CMP-0010-A]", async () => {
    const without = HEIGHT - (48 + 24) - 32;
    const chart = await drawnAt(294, true);
    const narrow = chart.laid();
    // The legend takes more than the drawing had left to the plot.
    expect(narrow.top).toBeGreaterThan(HEIGHT - 32 - without);
    expect(narrow.added).toBe(narrow.top - (48 + 24));
    expect(narrow.plot).toBeGreaterThanOrEqual(without);
    expect(chart.resizes).toHaveBeenCalled();
    chart.resize(1200);
    await waitFor(() => {
      expect(chart.laid().added).toBeLessThan(narrow.added);
    });
    expect(chart.laid().plot).toBeGreaterThanOrEqual(without);
  });

  // aucune exigence : le moment du redessin, détail de réalisation.
  it("draws again in the frame after a resize, not while its observers are told of it, and cancels the frame still pending as it unmounts", async () => {
    const chart = await drawnAt(294, true);
    const frames = new Map<number, FrameRequestCallback>();
    let last = 0;
    vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
      frames.set(++last, callback);
      return last;
    });
    vi.stubGlobal("cancelAnimationFrame", (frame: number) => {
      frames.delete(frame);
    });
    chart.resize(1200);
    expect(chart.drawings).toHaveBeenCalledTimes(1);
    expect([...frames.keys()]).toEqual([1]);
    frames.get(1)?.(0);
    frames.delete(1);
    expect(chart.drawings).toHaveBeenCalledTimes(2);
    chart.resize(294);
    expect([...frames.keys()]).toEqual([2]);
    chart.unmount();
    expect([...frames.keys()]).toEqual([]);
  });

  it.each(["bar", "line"] as const)(
    "makes its drawing taller without the patterns too, by what a legend of dots takes beyond its margin, and draws again as it widens, series: %s (#7200) [WF-CMP-0010-A]",
    async (type) => {
      const without = HEIGHT - (48 + 24) - 32;
      const chart = await drawnAt(294, false, type);
      const narrow = chart.laid();
      expect(narrow.added).toBeGreaterThan(0);
      expect(narrow.top).toBe(48 + 24 + narrow.added);
      expect(narrow.plot).toBe(without);
      // Wide, the legend takes one line, which the margin of the chart holds.
      chart.resize(1200);
      await waitFor(() => {
        expect(chart.laid()).toEqual({ added: 0, top: 72, plot: without });
      });
    },
  );

  it.each([false, true])(
    "leaves out the outline of its thin bars, and draws them with it again once wide, patterns: %s (#7202) [WF-CMP-0010-A]",
    async (patterns) => {
      const chart = await drawnAt(294, patterns);
      expect(chart.outline()).toBe(0);
      chart.resize(1200);
      await waitFor(() => {
        expect(chart.outline()).toBe(1);
      });
    },
  );
});
