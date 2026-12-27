// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { getInstanceByDom, init } from "echarts/core";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { roomForCharts } from "@/test/chart-room";

import { Chart, type ChartOption, type ChartPalette, curve, exportPng } from "./chart";

// `init` stays ECharts', except where a test takes it over to read the option an export hands it.
vi.mock("echarts/core", async (importOriginal) => {
  const actual = await importOriginal<typeof import("echarts/core")>();
  return { ...actual, init: vi.fn(actual.init) };
});

afterEach(() => {
  vi.restoreAllMocks();
});

roomForCharts();

// aucune exigence : la place des noms en bout de courbe (US-4850e), dont aucune US n'écrit de
// critère.
describe("the names of the curves that end on the floor of the plot (#7203)", () => {
  /** Two curves that both end at zero, in a plot with its dates under it. */
  const floored = (palette: ChartPalette): ChartOption => ({
    grid: { left: 48, right: 144, top: 24, bottom: 32 },
    xAxis: { type: "category", data: ["a", "b"], boundaryGap: false },
    yAxis: { type: "value", min: 0, max: 100 },
    series: [0, 1].map((rank) =>
      curve(palette, rank, [
        ["a", "0"],
        ["b", "0"],
      ]),
    ),
  });
  /** How far each name is moved, from the option a chart was last handed. */
  const moves = (option: unknown) =>
    (option as { series: { labelLayout: { dy?: number } }[] }).series.map(
      (each) => each.labelLayout.dy,
    );

  it("holds them above that floor on the screen, one above the other", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <Chart title="Indice" description="Deux courbes à zéro." option={floored}>
          <table />
        </Chart>
      </NextIntlClientProvider>,
    );
    const shown = getInstanceByDom(screen.getByRole("img"));
    expect(moves(shown?.getOption())).toEqual([-24, -8]);
  });

  it("holds them there in the exported image too", () => {
    const setOption = vi.fn();
    const chart = {
      setOption,
      getDataURL: () => "data:,",
      dispose: vi.fn(),
      getHeight: () => 720,
      // Both curves end on the floor of the image, 32 pixels above its foot.
      convertToPixel: () => [0, 688],
    };
    vi.mocked(init).mockImplementationOnce(() => chart as unknown as ReturnType<typeof init>);
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const palette = {
      series: ["one"],
      mark: "mark",
      font: "font",
      patterns: false,
    } as unknown as ChartPalette;
    exportPng(floored(palette), palette, { title: "T", subtitle: "S", fileName: "a.png" });
    expect(moves(setOption.mock.calls.at(-1)?.[0])).toEqual([-24, -8]);
  });
});
