// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The one envelope of the charts of the application (PBS-1.3, EP-02 « Courbes »): Apache
 * ECharts, imported piece by piece and drawn in SVG, its option `aria` on. A chart is a
 * figure: its caption names it; the drawing is an image whose name says what it shows, in a
 * sentence of the catalogue; and its values are a table under it — the text alternative a
 * reader of the screen, a keyboard, a printed page can read (§3.6). Whatever a chart shows is
 * the API's: the series it is handed are drawn as they come, nothing summed, averaged nor
 * ordered here (WF-ARC-0020).
 *
 * ECharts writes its colours into the attributes of its SVG, where a variable of CSS does not
 * reach: the colours of a chart are those of the tokens of the charter (`--chart-1`…), read
 * from the document as it shows them — each token is the colour of a hidden probe, which the
 * browser resolves in the mode the page is in. A change of mode — the workstation's, or the
 * one the account forces (`data-theme`) — draws the chart again in the colours of the new one.
 *
 * The presentation is common to every chart (EP-25, US-2160, after the mock-up the author validated
 * on the workload, #3097): plain colours; slim bars, each part rounded and parted from the next by
 * a thread of the colour of the page (`bars`); an axis of values without its line nor its ticks,
 * read by a grid of light dashes (`valueAxis`), and no vertical line on a chart (`timeAxis`); the
 * legend at the top left, an entry a dot of its colour; the tooltip a card; the series under the
 * pointer stands out while the others fade (`presented`). The scale is never broken nor zoomed: the
 * tooltip and the table give the values a tall month crushes.
 *
 * The series are told apart without their colour when the account asks for it (`useChartPatterns`,
 * WF-IHM-0070): the bars then bear the pattern of the symbol of their rank, its texture changing
 * once the symbols are taken (`bars`), the points of a curve the symbol of its rank, and the legend
 * shows them; the exported image follows the preference of who exports, as it draws the same
 * option. Without it, the tooltip and the table of the values name each series, and a curve is
 * named at its end whatever the preference (`curve`).
 *
 * A chart may be exported as a PNG image (WF-IHM-0130): drawn anew by an instance out of the
 * screen, on a canvas — an SVG is no PNG —, at a size of its own, with its title and the
 * provenance its caller names, on the background of the charter.
 */
"use client";

import {
  BarChart,
  type BarSeriesOption,
  CustomChart,
  type CustomSeriesOption,
  LineChart,
  type LineSeriesOption,
  ScatterChart,
  type ScatterSeriesOption,
} from "echarts/charts";
import {
  AriaComponent,
  type AriaComponentOption,
  GridComponent,
  type GridComponentOption,
  LegendComponent,
  type LegendComponentOption,
  MarkAreaComponent,
  type MarkAreaComponentOption,
  MarkLineComponent,
  type MarkLineComponentOption,
  TitleComponent,
  type TitleComponentOption,
  TooltipComponent,
  type TooltipComponentOption,
} from "echarts/components";
import { type ComposeOption, init, use as register } from "echarts/core";
import { LabelLayout } from "echarts/features";
import { CanvasRenderer, SVGRenderer } from "echarts/renderers";
import { ImageDown } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { type AlertZone, ZoneProbes } from "@/components/signal/signal";
import { Button } from "@/components/ui/button";
import { scrollingList } from "@/components/ui/table";
import { cn } from "@/components/ui/utils";
import { formatTimestamp } from "@/i18n/format";

import { boundedEndLabels, END_LABEL_HEIGHT, namedAtItsEnd } from "./end-labels";
import {
  BAR_DECALS,
  legendLook,
  legendRoom,
  type Measure,
  measureIn,
  plotUnderLegend,
} from "./legend";
import { useChartPatterns } from "./patterns";
import { BAR_MAX_WIDTH, BAR_SHARE, thinnedBars } from "./thin-bars";
import { monthTicks } from "./ticks";

export { monthTicks, planningInstant } from "./ticks";

register([
  LabelLayout,
  LineChart,
  BarChart,
  ScatterChart,
  CustomChart,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TitleComponent,
  TooltipComponent,
  AriaComponent,
  SVGRenderer,
  CanvasRenderer,
]);

/**
 * What a chart of the application may draw: lines, bars and points on a grid, a legend, marked
 * lines and areas, a tooltip; and the shapes of a drawing of its own — the rectangles of a
 * timeline.
 */
export type ChartOption = ComposeOption<
  | LineSeriesOption
  | BarSeriesOption
  | ScatterSeriesOption
  | CustomSeriesOption
  | GridComponentOption
  | LegendComponentOption
  | MarkAreaComponentOption
  | MarkLineComponentOption
  | TitleComponentOption
  | TooltipComponentOption
  | AriaComponentOption
> & {
  /**
   * The pixels of the margin above the plot that are a band of its own under the legend, kept when
   * the legend of the patterns moves the plot (`plotUnderLegend`); ECharts does not read it.
   */
  readonly plotBand?: number;
  /** The pixels the exported image grows by, for what the chart writes under its plot. */
  readonly imageFoot?: number;
};

/** The colours and the font of a chart, as the document shows the tokens of the charter. */
export interface ChartPalette {
  /** The colours of the series, in their order: `--chart-1` to `--chart-4`. */
  readonly series: readonly string[];
  /** The text of the axes and of the legend: `--muted-foreground`. */
  readonly text: string;
  /** What a chart marks: a threshold, a diagonal — `--foreground`. */
  readonly mark: string;
  /** The lines of the axes, which show where a value is read: `--input`, at 3:1. */
  readonly axis: string;
  /** The lines that only separate: `--border`. */
  readonly grid: string;
  /**
   * The background of the page, which an exported image is drawn on, and the thread that parts
   * the bars of a stack: `--background`.
   */
  readonly background: string;
  /** The surface of a card, which the tooltip floats on: `--card`. */
  readonly card: string;
  /** The colour of each zone of a signal (`--signal-*`), for the area a zone fills. */
  readonly zones: Readonly<Record<AlertZone, string>>;
  /** The font of the page. */
  readonly font: string;
  /**
   * Whether the series are told apart without their colour — the patterns of the bars, the
   * symbols of the points —, as the account asks (`useChartPatterns`).
   */
  readonly patterns: boolean;
}

/** The token of each colour of the palette, as the class that paints a probe with it. */
const PROBES = {
  series: ["text-chart-1", "text-chart-2", "text-chart-3", "text-chart-4"],
  text: "text-muted-foreground",
  mark: "text-foreground",
  axis: "text-input",
  grid: "text-border",
  background: "text-background",
  card: "text-card",
} as const;

/**
 * The symbols of the series, in their order, when the account asks for them: a series is told apart
 * without its colour.
 */
const SERIES_SYMBOLS = ["circle", "triangle", "rect", "diamond"] as const;

/**
 * The strokes of the series, once their symbols — or, without them, their colours — have all been
 * taken: the fifth curve is not the first, whatever the preference.
 */
const SERIES_STROKES = ["solid", "dashed", "dotted"] as const;

/** How much a series fades while another is under the pointer: it stays readable. */
export const FADED = 0.3;

/** The radius of the corners of each part of a bar, in pixels. */
const BAR_RADIUS = 3;

/** The width the name at the end of a curve takes at most, beyond which it is cut short. */
export const END_LABEL_WIDTH = 128;

/** A point a curve leaves out: a value the API could not compute is a gap, never a zero. */
export const GAP = "-";

/** The points of a curve: the instant or the category, and the value as the API wrote it. */
export type CurvePoints = readonly (readonly [string, string])[];

/**
 * A curve of a rank, its points and how it is drawn: named at the end of its curve — its last drawn
 * point —, by its own name, which tells any number of series apart where a legend of one entry per
 * series or a palette of four colours could not, the names of curves that end close moved apart;
 * then its colour and its stroke, in turn, which help the eye from one point to the next — and the
 * symbol of its rank when the account asks for the patterns, a small dot otherwise. A curve without
 * a drawn point bears no name — ECharts would place it nowhere, and stop moving the others apart
 * —: its table of values still lists it. Under the pointer, it stands out and the others fade.
 */
export function curve(palette: ChartPalette, rank: number, points: CurvePoints) {
  const turn = palette.patterns ? SERIES_SYMBOLS.length : Math.max(palette.series.length, 1);
  const drawn = points.some(([, value]) => value !== GAP);
  return {
    type: "line" as const,
    data: points.map((point) => [...point]),
    color: palette.series[rank % palette.series.length] ?? palette.mark,
    symbol: palette.patterns
      ? (SERIES_SYMBOLS[rank % SERIES_SYMBOLS.length] ?? "circle")
      : "circle",
    symbolSize: palette.patterns ? 8 : 5,
    lineStyle: {
      width: 2,
      type: SERIES_STROKES[Math.floor(rank / turn) % SERIES_STROKES.length] ?? "solid",
    },
    emphasis: { focus: "series" as const },
    blur: { lineStyle: { opacity: FADED }, itemStyle: { opacity: FADED } },
    endLabel: {
      show: drawn,
      formatter: "{a}",
      width: END_LABEL_WIDTH,
      overflow: "truncate" as const,
      // The height of a line of the page's font, which ECharts would measure shorter: two names
      // moved apart would still touch.
      lineHeight: END_LABEL_HEIGHT,
    },
    labelLayout: { moveOverlap: "shiftY" as const },
  };
}

/**
 * The bars of a series of a rank: slim — half the room of their month, never wider than
 * `barMaxWidth` —, in the plain colour of its rank, each part rounded and parted from its
 * neighbours by a thread of the colour of the page, which thin bars leave out (`thinnedBars`);
 * under the pointer, the series stands out and the others fade. When the account asks for the
 * patterns, the bars bear the pattern of their rank, drawn in the colour of the page, which the
 * legend shows too: the symbol of the curve of that rank for three ranks in four, a hatching for
 * the fourth (`BAR_DECALS`), so that the bars of twelve series are told apart in grey, after which
 * the patterns start again. Without the preference, the bars are plain at every rank.
 */
export function bars(palette: ChartPalette, rank: number) {
  const pattern = palette.patterns
    ? { decal: { ...BAR_DECALS[rank % BAR_DECALS.length], color: palette.background } }
    : {};
  return {
    type: "bar" as const,
    color: palette.series[rank % palette.series.length] ?? palette.mark,
    barWidth: `${String(BAR_SHARE * 100)}%`,
    barMaxWidth: BAR_MAX_WIDTH,
    itemStyle: {
      borderRadius: BAR_RADIUS,
      borderColor: palette.background,
      borderWidth: 1,
      ...pattern,
    },
    emphasis: { focus: "series" as const },
    blur: { itemStyle: { opacity: FADED } },
  };
}

/**
 * An axis of values: no line nor tick of its own, its values written in the colour of the text by
 * the format given, and read across the plot by a grid of light dashes.
 */
export function valueAxis(palette: ChartPalette, format: (value: number) => string) {
  return {
    type: "value" as const,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: palette.text, formatter: format },
    splitLine: { lineStyle: { color: palette.grid, type: "dashed" as const } },
  };
}

/**
 * Read the palette from the probes, as the document shows them now, with the preference of the
 * patterns of the account (`useChartPatterns`) — none for a drawing that has marks of its own, a
 * Gantt or a frieze.
 */
export function readPalette(probes: HTMLElement, patterns: boolean): ChartPalette {
  const colour = (name: string) => {
    const probe = probes.querySelector(`[data-probe="${name}"]`);
    return probe === null ? "" : getComputedStyle(probe).color;
  };
  return {
    series: PROBES.series.map((_, index) => colour(`series-${index.toString()}`)),
    text: colour("text"),
    mark: colour("mark"),
    axis: colour("axis"),
    grid: colour("grid"),
    background: colour("background"),
    card: colour("card"),
    zones: {
      nominal: colour("zone-nominal"),
      watch: colour("zone-watch"),
      alert: colour("zone-alert"),
    },
    font: getComputedStyle(probes).fontFamily,
    patterns,
  };
}

/** How the ticks of an axis of time are written: the month and the year, in the language given. */
const MONTH: Intl.DateTimeFormatOptions = { month: "short", year: "numeric" };

/** How the ticks of an axis of time are written over a long range: the year alone. */
const YEAR: Intl.DateTimeFormatOptions = { year: "numeric" };

/**
 * An axis of time over the instants it shows, its ticks on the first of the months `monthTicks`
 * gives, written in the language of the interface — the month and the year, the year alone when
 * the step is a year or more —, in UTC for an axis of dates of planning, which have no time zone
 * (`utc`), in the local time of the workstation otherwise; the axis runs from the first tick to
 * the last, and a tick that would overlap another is left out. A chart with an axis in UTC says
 * `useUTC` too, so that ECharts reads its points in the same zone. A chart reads across its plot,
 * by the grid of its axis of values, and has no vertical line; the frieze of a timeline keeps its
 * own, one a month or a year (`vertical`).
 */
export function timeAxis(
  palette: ChartPalette,
  locale: string,
  instants: readonly string[],
  utc = false,
  vertical = false,
) {
  const ticks = monthTicks(instants, utc);
  const yearly = ticks.length > 1 && (ticks[1] ?? 0) - (ticks[0] ?? 0) > 360 * 24 * 60 * 60 * 1000;
  const options = yearly ? YEAR : MONTH;
  const format = new Intl.DateTimeFormat(locale, utc ? { ...options, timeZone: "UTC" } : options);
  const [low] = ticks;
  const high = ticks.at(-1);
  const bounds = low === undefined || high === undefined ? {} : { min: low, max: high };
  return {
    type: "time" as const,
    ...bounds,
    axisLine: { show: true, lineStyle: { color: palette.axis } },
    axisTick: { customValues: ticks },
    axisLabel: {
      color: palette.text,
      hideOverlap: true,
      customValues: ticks,
      formatter: (value: number) => format.format(value),
    },
    splitLine: vertical ? { lineStyle: { color: palette.grid } } : { show: false },
  };
}

/**
 * An axis of time read on the ordinate (the forecasts of the milestones): like an axis of values,
 * no line nor tick of its own and a grid of light dashes across the plot (`valueAxis`).
 */
export function timeOrdinate(...args: Parameters<typeof timeAxis>) {
  const [palette] = args;
  return {
    ...timeAxis(...args),
    axisLine: { show: false },
    axisTick: { show: false },
    splitLine: { lineStyle: { color: palette.grid, type: "dashed" as const } },
  };
}

/** A text as HTML: a label is typed by a person, and a tooltip is written as HTML. */
export function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

/** The identifier (`id`) of a data item of a series, as ECharts hands it back; none without one. */
export function dataId(data: unknown): string | undefined {
  return typeof data === "object" && data !== null && "id" in data && typeof data.id === "string"
    ? data.id
    : undefined;
}

/**
 * The probes of the tokens, to put in a hidden element: each takes the colour of one, which
 * `readPalette` reads.
 */
export function Probes() {
  const singles = (["text", "mark", "axis", "grid", "background", "card"] as const).map((name) => (
    <span key={name} data-probe={name} className={PROBES[name]} />
  ));
  return (
    <>
      {PROBES.series.map((tone, index) => (
        <span key={tone} data-probe={`series-${index.toString()}`} className={tone} />
      ))}
      {singles}
      <ZoneProbes />
    </>
  );
}

/**
 * The legend of an option in the look of the charts, its entries made inert: a click on one would
 * hide its series with the pointer alone, out of reach of the keyboard (WF-IHM-0100), and a reader
 * would no longer see what the API gave. What the option says of its legend overrides the look.
 */
function inertLegend(
  { legend, series }: ChartOption,
  palette: ChartPalette,
): Pick<ChartOption, "legend"> {
  if (legend === undefined) {
    return {};
  }
  const inert = (each: LegendComponentOption) => ({
    ...legendLook(palette, series),
    ...each,
    selectedMode: false,
  });
  return { legend: Array.isArray(legend) ? legend.map(inert) : inert(legend) };
}

/**
 * The tooltip of an option as a card: the surface of a card, its border, rounded corners and a
 * light shadow in the tone of the border, the text in the font and the colour of the page. What
 * the option says of its tooltip overrides the look.
 */
function cardTooltip(
  tooltip: ChartOption["tooltip"],
  palette: ChartPalette,
): Pick<ChartOption, "tooltip"> {
  if (tooltip === undefined) {
    return {};
  }
  const card = (each: TooltipComponentOption) => ({
    backgroundColor: palette.card,
    borderColor: palette.grid,
    borderWidth: 1,
    borderRadius: 8,
    padding: [8, 12],
    shadowColor: palette.grid,
    shadowBlur: 12,
    shadowOffsetX: 0,
    shadowOffsetY: 4,
    textStyle: { color: palette.mark, fontFamily: palette.font, fontSize: 12 },
    ...each,
  });
  return { tooltip: Array.isArray(tooltip) ? tooltip.map(card) : card(tooltip) };
}

/**
 * An option in the presentation common to the charts — its legend and its tooltip, and, in a
 * drawing of the width given, the plot under the legend and the outline of its bars left out when
 * they are thin —, the one point both the screen and the exported image draw it through.
 */
export function presented(option: ChartOption, palette: ChartPalette, width = 0): ChartOption {
  return {
    ...option,
    ...plotUnderLegend(option, palette, width),
    ...thinnedBars(option, width),
    ...inertLegend(option, palette),
    ...cardTooltip(option.tooltip, palette),
  };
}

/** What an exported image says of itself, and the name of its file. */
export interface ChartExport {
  /** The title drawn at the head of the image. */
  readonly title: string;
  /** What the image says under its title: where it comes from, the date it is computed at. */
  readonly subtitle: string;
  /** The name of the file, its extension `.png` included. */
  readonly fileName: string;
}

/** Where a chart comes from, which its exported image names (WF-IHM-0130). */
export interface ChartProvenance {
  /** The name of the project. */
  readonly project: string;
  /** The code of the project, which names the file; its identifier when it has none. */
  readonly code: string;
  /** The name of the revision the chart is computed on. */
  readonly revision: string;
  /**
   * What else the chart is computed on, which the image names after the revision — a basis, a
   * filter —, in a phrase of the catalogue; none for a chart computed on its revision alone.
   */
  readonly detail?: string;
}

/**
 * What the exported image of a chart says of itself: its title and the project, then the
 * revision, what else it is computed on if its provenance says it, and the date of calculation —
 * the instant of calculation, `computedAt`, written in the local time of the workstation —, and
 * the name of its file, `file` followed by the code of the project.
 */
export function useProvenance(
  provenance: ChartProvenance,
  title: string,
  computedAt: string,
  file: string,
): () => ChartExport {
  const t = useTranslations("chart");
  const locale = useLocale();
  return () => ({
    title: t("exportTitle", { title, project: provenance.project }),
    subtitle:
      provenance.detail === undefined
        ? t("exportSubtitle", {
            revision: provenance.revision,
            date: formatTimestamp(computedAt, locale),
          })
        : t("exportSubtitleWith", {
            revision: provenance.revision,
            detail: provenance.detail,
            date: formatTimestamp(computedAt, locale),
          }),
    fileName: t("fileName", { file, code: provenance.code }),
  });
}

/** The size of an image, in pixels. */
export interface ExportSize {
  readonly width: number;
  readonly height: number;
}

/**
 * The longest side of an image, in pixels (US-4640): the bound of a canvas in the browsers of
 * WF-CMP-0010. An image that would pass it is not drawn, never shrunk to fit.
 */
export const EXPORT_SIDE_LIMIT = 16_384;

/** The room the title and the provenance leave, on each side of an image, in pixels. */
const EXPORT_SIDE_MARGIN = 16;

/** The side of an image that passes `EXPORT_SIDE_LIMIT`, if any: its width first. */
export function overSide(size: ExportSize): "width" | "height" | undefined {
  if (size.width > EXPORT_SIDE_LIMIT) {
    return "width";
  }
  return size.height > EXPORT_SIDE_LIMIT ? "height" : undefined;
}

/**
 * The size an image is drawn at: given, or by the height of its head — its width does not depend
 * on it — when the height of the image is that of its drawing under the head.
 */
export type ExportSizing = ExportSize | ((head: number) => ExportSize);

/** The size of the letters of the title and of the provenance, and the height of their lines. */
export const EXPORT_TITLE = { size: 18, line: 24 } as const;
export const EXPORT_SUBTITLE = { size: 12, line: 16 } as const;

/** The space above the title, between the title and the provenance, and below the provenance. */
export const EXPORT_MARGINS = { top: 12, gap: 6, bottom: 14 } as const;

/**
 * A text cut into lines no wider than the width given: at its spaces, and within a word that
 * alone would be wider, so that nothing of it goes beyond the image.
 */
export function wrapLines(text: string, width: number, measure: Measure): string[] {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(" ")) {
    const joined = line === "" ? word : `${line} ${word}`;
    if (measure(joined) <= width) {
      line = joined;
      continue;
    }
    if (line !== "") {
      lines.push(line);
    }
    line = "";
    for (const letter of word) {
      if (line !== "" && measure(line + letter) > width) {
        lines.push(line);
        line = "";
      }
      line += letter;
    }
  }
  lines.push(line);
  return lines;
}

/** A component of an option moved down by the height of the head, if it says where its top is. */
function below<T>(component: T, header: number): T {
  if (typeof component !== "object" || component === null || Array.isArray(component)) {
    return component;
  }
  const top = "top" in component && typeof component.top === "number" ? component.top : 0;
  return { ...component, top: top + header };
}

/**
 * The head of an exported image: its title and its provenance cut into lines within the width of
 * the image, and the height they take, which the chart is moved down by — the provenance stays
 * whole whatever the length of the name of the project.
 */
function exportHead(image: ChartExport, palette: ChartPalette, width: number) {
  const textWidth = width - 2 * EXPORT_SIDE_MARGIN;
  const title = wrapLines(image.title, textWidth, measureIn(palette.font, EXPORT_TITLE.size));
  const subtitle = wrapLines(
    image.subtitle,
    textWidth,
    measureIn(palette.font, EXPORT_SUBTITLE.size),
  );
  const height =
    EXPORT_MARGINS.top +
    title.length * EXPORT_TITLE.line +
    EXPORT_MARGINS.gap +
    subtitle.length * EXPORT_SUBTITLE.line +
    EXPORT_MARGINS.bottom;
  return {
    height,
    title: {
      text: title.join("\n"),
      subtext: subtitle.join("\n"),
      left: 16,
      top: EXPORT_MARGINS.top,
      itemGap: EXPORT_MARGINS.gap,
      textStyle: {
        color: palette.mark,
        fontFamily: palette.font,
        fontSize: EXPORT_TITLE.size,
        lineHeight: EXPORT_TITLE.line,
      },
      subtextStyle: {
        color: palette.text,
        fontFamily: palette.font,
        fontSize: EXPORT_SUBTITLE.size,
        lineHeight: EXPORT_SUBTITLE.line,
      },
    },
  };
}

/**
 * Whether the drawing of an option depends on its size: its legend wraps on other lines, unless
 * the chart sized its marks and its margin itself, its bars may be thin, and the names of its
 * curves are held above the floor of its plot.
 */
function followsSize({ legend, series }: ChartOption): boolean {
  const wraps = legend !== undefined && !Array.isArray(legend) && legend.itemHeight === undefined;
  return wraps || [series ?? []].flat().some((each) => each.type === "bar" || namedAtItsEnd(each));
}

/**
 * Draw an option, then again when a name at the end of a curve would leave the plot: where each
 * point is, only the chart that drew it says.
 */
function setBounded(chart: ReturnType<typeof init>, option: ChartOption): void {
  chart.setOption(option, true);
  const bounded = boundedEndLabels(
    option,
    () => chart.getHeight(),
    (point) => chart.convertToPixel({ xAxisIndex: 0, yAxisIndex: 0 }, point),
  );
  if (bounded !== option) {
    chart.setOption(bounded, true);
  }
}

/** Whether an option draws bars or curves, which the presentation common to the charts is for. */
function drawsCharts(option: ChartOption): boolean {
  const series = [option.series ?? []].flat();
  return series.some((each) => each.type === "bar" || each.type === "line");
}

/**
 * Export a chart as a PNG image, whose file the browser saves: drawn by an instance out of the
 * screen, on a canvas, at the size of an image rather than of the screen, its title and its
 * provenance at its head, its legend and its series as on the screen — their patterns when the
 * palette says the account of who exports asks for them —, on the background of the charter; the
 * instance is released once the image is taken. The image is 1280 × 720, and `imageFoot` more
 * in height, unless the chart gives its size (`size`: the timeline, whose image is the width and
 * the height it takes); one that passes `EXPORT_SIDE_LIMIT` is not drawn, and the side that
 * passes it is returned.
 */
export function exportPng(
  option: ChartOption,
  palette: ChartPalette,
  image: ChartExport,
  size: ExportSizing = { width: 1280, height: 720 + (option.imageFoot ?? 0) },
): "width" | "height" | undefined {
  const width = typeof size === "function" ? size(0).width : size.width;
  const head = exportHead(image, palette, width);
  const { height } = typeof size === "function" ? size(head.height) : size;
  const passed = overSide({ width, height });
  if (passed !== undefined) {
    return passed;
  }
  const host = document.createElement("div");
  host.style.position = "fixed";
  host.style.left = `-${String(width * 2)}px`;
  host.style.top = "0";
  host.style.width = `${String(width)}px`;
  host.style.height = `${String(height)}px`;
  document.body.append(host);
  const chart = init(host, null, { renderer: "canvas", width, height });
  // As dense as the screen asks (twice) when the canvas holds it, as the screen otherwise.
  const ratio = overSide({ width: width * 2, height: height * 2 }) === undefined ? 2 : 1;
  // A drawing of its own marks — the frieze of a timeline — is exported as it is: the look of the
  // charts is that of bars and curves.
  const shown = drawsCharts(option) ? presented(option, palette, width) : option;
  try {
    const drawn: ChartOption = {
      ...shown,
      ...(shown.legend === undefined ? {} : { legend: below(shown.legend, head.height) }),
      ...(shown.grid === undefined ? {} : { grid: below(shown.grid, head.height) }),
      title: head.title,
      backgroundColor: palette.background,
      animation: false,
    };
    if (drawsCharts(option)) {
      setBounded(chart, drawn);
    } else {
      chart.setOption(drawn);
    }
    const link = document.createElement("a");
    link.href = chart.getDataURL({
      type: "png",
      pixelRatio: ratio,
      backgroundColor: palette.background,
    });
    link.download = image.fileName;
    link.click();
  } finally {
    chart.dispose();
    host.remove();
  }
  return undefined;
}

/**
 * A point of a scatter that the screen names: the drawing of a point is no element a reader of the
 * screen or a test reaches, so an element of the page stands over it, of its size, named.
 */
export interface ChartMark {
  /** What the point is called: the name of the element over it. */
  readonly name: string;
  /** Where the point is, on the first axes of the chart, as the series is given. */
  readonly value: readonly [string | number, string | number];
  /** The diameter of its drawing, in pixels. */
  readonly size: number;
}

/** A mark laid out: the pixel of its centre in the drawing, and its diameter. */
interface PlacedMark {
  readonly name: string;
  readonly x: number;
  readonly y: number;
  readonly size: number;
}

/** A chart: its name, what it shows in a sentence, how it is drawn, and its values. */
export interface ChartProps {
  /** The name of the chart, the caption of its figure. */
  readonly title: string;
  /** What the chart shows, in a sentence: the name of its image (text alternative). */
  readonly description: string;
  /** What the figure says under its caption: the date its values are computed at. */
  readonly note?: ReactNode;
  /**
   * The option of the chart in a palette — memoised by the caller: a new function draws the
   * chart anew; `exported` when it draws the image.
   */
  readonly option: (palette: ChartPalette, exported?: boolean) => ChartOption;
  /** The values of the chart, as a table: shown on demand under the drawing. */
  readonly children: ReactNode;
  /**
   * What the image of the chart says of itself, read when it is exported — in the browser, so
   * that a date is written in the local time of the workstation —; without it, the chart is not
   * offered for export.
   */
  readonly exported?: () => ChartExport;
  /**
   * Called with the identifier (`id`) of the data item a click reaches, when it has one — a point
   * of a scatter.
   */
  readonly onPoint?: (id: string) => void;
  /**
   * The points of a scatter that bear a name of their own: each is laid over its drawing by an
   * element named for it, which the pointer goes through. Memoised by the caller.
   */
  readonly marks?: readonly ChartMark[];
}

/**
 * The pixel of each named point, on the axes the chart has just drawn. The previous state is kept
 * when nothing moved, so that a notification of the size that changes nothing renders nothing.
 */
function laidOut(
  chart: ReturnType<typeof init>,
  marks: readonly ChartMark[] | undefined,
): (previous: readonly PlacedMark[]) => readonly PlacedMark[] {
  const next = (marks ?? []).flatMap(({ name, value, size }) => {
    const at: unknown = chart.convertToPixel({ xAxisIndex: 0, yAxisIndex: 0 }, [
      Number(value[0]),
      Number(value[1]),
    ]);
    return Array.isArray(at) && at.every((each) => typeof each === "number" && isFinite(each))
      ? [{ name, x: Number(at[0]), y: Number(at[1]), size }]
      : [];
  });
  return (previous) =>
    previous.length === next.length &&
    previous.every(
      (each, rank) =>
        each.name === next[rank]?.name &&
        each.x === next[rank].x &&
        each.y === next[rank].y &&
        each.size === next[rank].size,
    )
      ? previous
      : next;
}

/** The property of the drawing of a chart that its height adds to its own, for its legend. */
const LEGEND_ROOM = "--legend-room";

/**
 * Make a drawing taller by the room its legend takes (`legendRoom`), and have its chart take the
 * new size. The room depends on the width of the drawing, never on its height.
 */
function makeRoom(element: HTMLElement, chart: ReturnType<typeof init>, room: number): void {
  const asked = room > 0 ? `${String(room)}px` : "";
  if (element.style.getPropertyValue(LEGEND_ROOM) !== asked) {
    element.style.setProperty(LEGEND_ROOM, asked);
    chart.resize();
  }
}

/** Render a chart: a figure, its caption, its drawing named by a sentence, its values. */
export function Chart({
  title,
  description,
  note,
  option,
  children,
  exported,
  onPoint,
  marks,
}: ChartProps) {
  const t = useTranslations("chart");
  const drawing = useRef<HTMLDivElement>(null);
  const probes = useRef<HTMLSpanElement>(null);
  const caption = useId();
  const [placed, setPlaced] = useState<readonly PlacedMark[]>([]);
  // The preference of the account: the one point every chart reads it at.
  const patterns = useChartPatterns();
  // The latest handler of a click, which the event reads: the chart is not drawn anew for it.
  const clicked = useRef(onPoint);
  const named = useRef(marks);
  const instance = useRef<ReturnType<typeof init> | null>(null);
  useLayoutEffect(() => {
    clicked.current = onPoint;
    named.current = marks;
  });

  useEffect(() => {
    const element = drawing.current;
    const tokens = probes.current;
    if (element === null || tokens === null) {
      return undefined;
    }
    const chart = init(element, null, { renderer: "svg" });
    instance.current = chart;
    // Layout only: the pixel of each named point, on the axes the chart has just drawn.
    const place = () => {
      setPlaced(laidOut(chart, named.current));
    };
    let sized = false;
    const draw = () => {
      const palette = readPalette(tokens, patterns);
      const declared = option(palette);
      sized = followsSize(declared);
      const shown = presented(declared, palette, sized ? chart.getWidth() : 0);
      makeRoom(element, chart, legendRoom(declared, shown));
      setBounded(chart, {
        ...shown,
        // The charter has no animation: a chart is drawn at once, in its final state.
        animation: false,
        aria: { enabled: true, label: { description } },
      });
      place();
    };
    draw();
    chart.on("click", (event) => {
      const id = dataId(event.data);
      if (id !== undefined) {
        clicked.current?.(id);
      }
    });
    const scheme = window.matchMedia("(prefers-color-scheme: dark)");
    scheme.addEventListener("change", draw);
    const theme = new MutationObserver(draw);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    let frame = 0;
    const size = new ResizeObserver(() => {
      chart.resize();
      // Another size may wrap the legend on other lines, thin the bars or move the names of the
      // curves: the drawing and its height follow. In the next frame: a size changed while its
      // observers are told of it is an error of the browser.
      if (sized) {
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(draw);
      } else {
        place();
      }
    });
    size.observe(element);
    return () => {
      cancelAnimationFrame(frame);
      size.disconnect();
      theme.disconnect();
      scheme.removeEventListener("change", draw);
      instance.current = null;
      chart.dispose();
    };
  }, [option, description, patterns]);

  // The names alone change, the drawing not: they are laid again on the axes it has.
  useEffect(() => {
    if (instance.current !== null) {
      setPlaced(laidOut(instance.current, marks));
    }
  }, [marks]);

  const exportImage = () => {
    const tokens = probes.current;
    if (exported !== undefined && tokens !== null) {
      const palette = readPalette(tokens, patterns);
      exportPng(option(palette, true), palette, exported());
    }
  };

  // The table of the values, wider than the figure in a narrow window, scrolls by the keyboard.
  const values = scrollingList(t("values"));
  return (
    <figure aria-labelledby={caption} className="space-y-2">
      {/* The figure is named by its title alone, not by the command beside it. */}
      <figcaption className="flex flex-wrap items-start justify-between gap-2">
        <span id={caption} className="font-medium">
          {title}
        </span>
        <span className="flex flex-wrap gap-2">
          {exported === undefined ? null : (
            <Button type="button" variant="outline" size="sm" onClick={exportImage}>
              <ImageDown aria-hidden="true" />
              {t("exportPng")}
            </Button>
          )}
        </span>
      </figcaption>
      {note}
      <span ref={probes} hidden>
        <Probes />
      </span>
      <div className="relative">
        <div
          ref={drawing}
          role="img"
          aria-label={description}
          className="h-[calc(var(--spacing)*72+var(--legend-room,0px))] w-full"
        />
        {/* Over the drawing, never in its way: the pointer reaches the points under them. */}
        {placed.length > 0 ? (
          <div role="group" aria-label={t("marks")}>
            {placed.map(({ name, x, y, size }, rank) => (
              <span
                key={rank}
                role="img"
                aria-label={name}
                data-slot="chart-mark"
                className="pointer-events-none absolute"
                style={{ left: x - size / 2, top: y - size / 2, width: size, height: size }}
              />
            ))}
          </div>
        ) : null}
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer text-muted-foreground">{t("values")}</summary>
        <div {...values} className={cn("mt-2 overflow-x-auto", values.className)}>
          {children}
        </div>
      </details>
    </figure>
  );
}
