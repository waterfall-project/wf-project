// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The evolution of an index — the index of cost (FBS-4.8.4) or of schedule (FBS-4.8.5) — for the
 * scope the screen reads, the project or a sub-project (WF-IND-0130, WF-IND-0020): one curve, a
 * point at the end of each month and the last at the date of calculation, which the service
 * computes with the earned value curves (`CurveSeries.indices`, read once by the page for the
 * revision, the date and the scope of the reading), with the thresholds of watch and alert of the
 * reference drawn across (WF-REF-0170). Each point is drawn in the colour of its zone, which the
 * table says by `Signal` (WF-IHM-0070). A month the API could not compute is a gap in the curve,
 * and a row of the table that says why — never a zero (WF-IND-0010). The front divides nothing
 * (WF-ARC-0020): it reads the indices the service rendered.
 *
 * The revisions marked from the state In progress are marks across the chart at their marking,
 * numbered at the foot of their line (`getIndexHistory`, WF-DAT-0040), those that fall on the
 * axis drawn; a second table names them, by the same numbers, with their date and the indices
 * their marking kept. The point of the day that `getIndexHistory` still returns is not drawn: the
 * curve ends on the date of calculation. The chart is offered for export as a PNG image
 * (WF-IHM-0130), which has no table: it lists the numbered names whole under the plot, the image
 * growing by the height of the list (`mark-labels.ts`, #7239).
 *
 * The axis of values starts at zero and ends on a graduation that reaches the highest point and
 * both thresholds (#7387). The names of the thresholds are written on the surface of the chart,
 * over the lines of the marks (#7389), and under the curve, which stays seen; two names whose
 * lines are too close stand one under its line, or side by side when the foot of the plot leaves
 * no room under. On the screen, the numbers stand clear of the lines of the thresholds and of
 * their names (#7393); in the image, of their names only, a number there crossing a line.
 *
 * The chart carries the date the evolution is computed at (WF-IHM-0020), which is not that of the
 * marks when the address asks a date (`as_of`): the marks always run to the current day. The tables
 * of the values are the text alternative of the chart. The chart draws the values as the API wrote
 * them, the strings themselves: ECharts reads a position from them, and the figures shown are
 * formatted from the same strings (`formatDecimal`).
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useMemo } from "react";

import { topped } from "@/components/chart/capacity-axis";
import {
  Chart,
  type ChartOption,
  type ChartPalette,
  type ChartProvenance,
  END_LABEL_WIDTH,
  GAP,
  curve,
  planningInstant,
  timeAxis,
  useProvenance,
  valueAxis,
} from "@/components/chart/chart";
import { type Measure, measureIn } from "@/components/chart/legend";
import { monthTicks } from "@/components/chart/ticks";
import { CalculationDate } from "@/components/context/indicator";
import { LocalTime } from "@/components/local-time";
import { Signal } from "@/components/signal/signal";
import { formatDecimal, formatLocale, formatPlanningDate } from "@/i18n/format";

import type { CurveSeries } from "./curve-series-chart";
import { type IndexHistory, type IndexHistoryScope, marksOn, scopeOf } from "./index-marks";
import { IndexFigure, type IndexValue } from "./index-figure";
import {
  markNotes,
  markNumbers,
  type MarkText,
  NOTE_LINE_HEIGHT,
  type Obstacle,
} from "./mark-labels";

export type { IndexHistory };

/** Which index a chart follows. */
export type IndexKind = "cost" | "schedule";

/** The field of a point and the thresholds of each index, as the contract names them. */
const FIELDS = {
  cost: { point: "cost_index", watch: "cost_watch", alert: "cost_alert" },
  schedule: { point: "schedule_index", watch: "schedule_watch", alert: "schedule_alert" },
} as const;

/**
 * The name of a scope: the project and « unassigned » by the catalogue, a sub-project by its label.
 */
function useScopeName() {
  const t = useTranslations();
  return useCallback(
    (scope: IndexHistoryScope) => {
      if (scope.scope === "project" || scope.scope === "unassigned") {
        return t(`enums.Scope.${scope.scope}`);
      }
      return scope.label ?? t("projectIndicators.unnamedSubproject");
    },
    [t],
  );
}

/** The margins above and below the plot, and on its left, in pixels. */
const MARGINS = { left: 48, right: END_LABEL_WIDTH + 16, top: 24, bottom: 32 } as const;

/** The height of the plot on the screen, a drawing 288 px tall (`h-72`). */
const SCREEN_PLOT = 288 - MARGINS.top - MARGINS.bottom;

/** The width of the exported image, that of bars and curves (`exportPng`). */
const IMAGE_WIDTH = 1280;

/** The height of the plot of the image, its head of a line of title and of provenance. */
const IMAGE_PLOT = 592;

/** The room the name of a threshold takes above its line, its padding included. */
const NAME_ROOM = NOTE_LINE_HEIGHT + 4;

/**
 * The distance of a name written under its line, and the room it takes there: close enough to the
 * line that a number of the first row fits below it on an index of 6 (#7393).
 */
const UNDER_DISTANCE = 2;
const UNDER_ROOM = NOTE_LINE_HEIGHT + UNDER_DISTANCE;

/**
 * The distance of the name of a threshold from the start of its line, and from the line it is
 * written above; its side padding, and the height of its letters.
 */
const NAME_INSET = 5;
const NAME_PADDING = 4;
const NAME_HEIGHT = 12;
/** The space between two names side by side. */
const NAME_GAP = 4;

/**
 * The levels of the drawing: the names of the thresholds over the lines of the marks (z 5), the
 * curve over the names, its points never hidden under their surface, and the numbers on top.
 */
const THRESHOLDS_Z = 8;
const CURVE_Z = 9;
const NUMBERS_Z = 10;

/** A threshold on the plot: where its line is, and whether its name is written under it. */
interface DrawnThreshold {
  readonly name: string;
  readonly value: string;
  readonly type: "dashed" | "dotted";
  /** The height of its line above the foot of the plot, in pixels. */
  readonly height: number;
  readonly under: boolean;
  /** How far its name stands from the start of its line, past the name of the other. */
  readonly shift: number;
}

/**
 * The two thresholds on a plot of the height and the top of axis given. Their names are written
 * above their lines; when the two lines are too close for that, the name of the lower goes under
 * its line, and, when the foot of the plot leaves it no room there, the name of the upper stands
 * beside it, further along its own line.
 */
function drawnThresholds(
  thresholds: readonly Pick<DrawnThreshold, "name" | "value" | "type">[],
  plot: number,
  top: number,
  measure: Measure,
): readonly DrawnThreshold[] {
  const heights = thresholds.map(({ value }) => (plot * Number(value)) / top);
  const low = Math.min(...heights);
  const high = Math.max(...heights);
  const close = high - low < NAME_ROOM;
  // The last of the two when they are equal, so that one name alone goes under, or stays first.
  const lower = heights.lastIndexOf(low);
  const under = close && low >= UNDER_ROOM ? lower : -1;
  const beside = close && low < UNDER_ROOM ? heights.indexOf(high) : -1;
  const past = measure(thresholds[lower]?.name ?? "") + 2 * NAME_PADDING + NAME_GAP;
  return thresholds.map((threshold, rank) => ({
    ...threshold,
    height: heights[rank] ?? 0,
    under: rank === under,
    shift: rank === beside ? past : 0,
  }));
}

/** The room the names of the thresholds take, which the numbers stay out of. */
function nameBoxes(thresholds: readonly DrawnThreshold[], measure: Measure): Obstacle[] {
  return thresholds.map(({ name, height, under, shift }) => {
    const bottom = under ? height - UNDER_DISTANCE - NAME_HEIGHT : height + NAME_INSET;
    return {
      left: shift + NAME_INSET,
      right: shift + NAME_INSET + measure(name) + 2 * NAME_PADDING,
      bottom,
      top: bottom + NAME_HEIGHT,
    };
  });
}

/** The room the lines of the thresholds take, across the whole plot. */
function lineBoxes(thresholds: readonly DrawnThreshold[]): Obstacle[] {
  return thresholds.map(({ height }) => ({
    left: -Infinity,
    right: Infinity,
    bottom: height - 2,
    top: height + 2,
  }));
}

/** The evolution of one index, its marks and its thresholds, for the scope read. */
export interface IndexChartProps {
  readonly kind: IndexKind;
  /** The earned value curves, which carry the index of each month (`indices`). */
  readonly curves: CurveSeries;
  /** The marks of the marked revisions, for the scope read. */
  readonly history: IndexHistory;
  /** The project, the revision of the curves and the sub-project, which the image names. */
  readonly provenance: ChartProvenance;
}

/** Render the chart of the evolution of one index, and the tables of its values. */
export function IndexChart({ curves, ...rest }: IndexChartProps) {
  const t = useTranslations("projectIndicators.history");
  if (curves.indices === null || curves.indices.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("empty")}</p>;
  }
  return <IndexEvolution curves={curves} indices={curves.indices} {...rest} />;
}

/** The chart of an evolution that has points. */
function IndexEvolution({
  kind,
  curves,
  indices,
  history,
  provenance,
}: IndexChartProps & {
  readonly indices: NonNullable<CurveSeries["indices"]>;
}) {
  const t = useTranslations("projectIndicators.history");
  const locale = useLocale();
  const scopeName = useScopeName();
  const fields = FIELDS[kind];
  const scope = scopeOf(curves, history);
  // Stable while the props are: they are dependencies of the option, and an option that changes
  // every render has the chart destroyed and drawn again.
  const instants = useMemo(() => indices.map((point) => planningInstant(point.date)), [indices]);
  const marks = useMemo(() => marksOn(scope, instants), [scope, instants]);
  const watch = history.thresholds[fields.watch];
  const alert = history.thresholds[fields.alert];
  const name = scope === undefined ? t("whole") : scopeName(scope);
  const exported = useProvenance(
    provenance,
    t(`${kind}Title`),
    curves.context.computed_at,
    t(`${kind}File`),
  );

  const option = useCallback(
    (palette: ChartPalette, image = false, width = IMAGE_WIDTH): ChartOption => {
      const tick = new Intl.NumberFormat(formatLocale(locale));
      const day = new Intl.DateTimeFormat(formatLocale(locale), { dateStyle: "medium" });
      const thresholds = [
        { name: t("watch"), value: watch, type: "dashed" as const },
        { name: t("alert"), value: alert, type: "dotted" as const },
      ];
      const line = curve(
        palette,
        0,
        indices.map((point) => {
          const { value } = point[fields.point];
          return [planningInstant(point.date), value.is_computable ? (value.value ?? GAP) : GAP];
        }),
      );
      const measure = measureIn(palette.font, 12);
      const axis = topped(
        Math.max(
          Number(watch),
          Number(alert),
          ...indices.map((point) => Number(point[fields.point].value.value ?? 0)),
        ),
      );
      const marked = drawnThresholds(
        thresholds,
        image ? IMAGE_PLOT : SCREEN_PLOT,
        // Without a top, both thresholds at zero: their lines are the foot of the plot.
        axis.max ?? 1,
        measure,
      );
      const dated: MarkText[] = marks.map((mark) => ({
        at: Date.parse(mark.at),
        text: `${mark.version_name ?? ""} ${day.format(new Date(mark.at))}`,
      }));
      const ticks = monthTicks(instants, true);
      const frame = {
        ...MARGINS,
        low: ticks[0] ?? 0,
        high: ticks.at(-1) ?? 0,
        // A drawing not laid out yet has no width: the rows are those of the image until it has.
        width: image || width <= 0 ? IMAGE_WIDTH : width,
      };
      // The image keeps the numbers low and lists the names; the screen has its table for them.
      const names = nameBoxes(marked, measure);
      const listed = image
        ? markNotes(dated, frame, measure, names)
        : { notes: markNumbers(dated, frame, measure, [...lineBoxes(marked), ...names]), foot: 0 };
      // What a text is written on: the card on the screen, the page in the image.
      const surface = image ? palette.background : palette.card;
      return {
        // Its axis of time is in UTC, the dates of its points having no time zone (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // No legend: the curve is named at its end (`curve`).
        grid: { ...MARGINS, bottom: MARGINS.bottom + listed.foot },
        imageFoot: listed.foot,
        // The rows of the numbers depend on the width.
        followsWidth: marks.length > 0,
        xAxis: timeAxis(palette, formatLocale(locale), instants, true),
        yAxis: {
          ...valueAxis(palette, (value) => tick.format(value)),
          // An index is never negative: its axis starts at zero, drawn even when no point is. It
          // ends on a graduation (#7387) which reaches the highest threshold too, what ECharts does
          // not do for a marked line: both thresholds would be cut when every point is under them
          // (WF-IND-0130).
          min: 0,
          ...axis,
        },
        series: [
          {
            ...line,
            z: CURVE_Z,
            name,
            // Each point in the colour of its zone, which the table says in words.
            data: indices.map((point, rank) => {
              const { zone } = point[fields.point];
              return {
                value: line.data[rank] ?? [],
                ...(zone === null ? {} : { itemStyle: { color: palette.zones[zone] } }),
              };
            }),
          },
          // The thresholds are a series of their own, without a point and out of the legend:
          // no curve shown or not carries them.
          {
            type: "line" as const,
            name: t("thresholds"),
            // In the colour of the marks, not the default of ECharts, though nothing of it is drawn
            // but its marked lines.
            color: palette.mark,
            data: [],
            markLine: {
              symbol: "none",
              silent: true,
              // Over the lines of the marks, which would cross the names (#7389).
              z: THRESHOLDS_Z,
              // At their left end: the name of the curve is written at its right (#7203).
              label: {
                color: palette.mark,
                position: "insideStartTop" as const,
                backgroundColor: surface,
                padding: [0, NAME_PADDING],
              },
              data: marked.map((threshold) => ({
                yAxis: threshold.value,
                name: threshold.name,
                label: {
                  formatter: () => threshold.name,
                  ...(threshold.under
                    ? {
                        position: "insideStartBottom" as const,
                        distance: [NAME_INSET, UNDER_DISTANCE],
                      }
                    : {}),
                  ...(threshold.shift > 0
                    ? { distance: [NAME_INSET + threshold.shift, NAME_INSET] }
                    : {}),
                },
                lineStyle: { color: palette.mark, type: threshold.type },
              })),
            },
          },
          // The marked revisions, a line across the chart at their marking.
          ...(marks.length === 0
            ? []
            : [
                {
                  type: "line" as const,
                  name: t("marks"),
                  color: palette.mark,
                  data: [],
                  markLine: {
                    symbol: "none",
                    silent: true,
                    // Nothing is written up the line: the number at its foot names it.
                    label: { show: false },
                    data: marks.map((mark, rank) => ({
                      xAxis: mark.at,
                      name: dated[rank]?.text ?? "",
                      lineStyle: { color: palette.mark, type: "solid" as const, width: 1 },
                    })),
                  },
                },
              ]),
          // The numbers, and the list of the image: texts placed from the corner of the plot, each
          // on a point without a symbol, over the lines of the marks.
          ...(listed.notes.length === 0
            ? []
            : [
                {
                  type: "scatter" as const,
                  name: t("marks"),
                  silent: true,
                  symbolSize: 0,
                  // The texts take the opacity of the points, 0.8 by default: pale, and the line
                  // under a number would show through it.
                  itemStyle: { opacity: 1 },
                  z: NUMBERS_Z,
                  data: listed.notes.map((note) => ({
                    value: [ticks[0] ?? 0, 0],
                    label: {
                      show: true,
                      // A function, not the string: ECharts reads a string as a template (`{b}`),
                      // and a version name is typed by a user.
                      formatter: () => note.text,
                      position: "inside" as const,
                      offset: [note.x, note.y],
                      align: note.entry ? ("left" as const) : ("center" as const),
                      verticalAlign: note.entry ? ("top" as const) : ("bottom" as const),
                      color: palette.mark,
                      lineHeight: NOTE_LINE_HEIGHT,
                      ...(note.entry ? {} : { backgroundColor: surface }),
                    },
                  })),
                },
              ]),
        ],
      };
    },
    [indices, instants, marks, fields.point, watch, alert, locale, t, name],
  );

  const values = { watch: formatDecimal(watch, locale), alert: formatDecimal(alert, locale) };
  return (
    <Chart
      title={t(`${kind}Title`)}
      description={t(`${kind}Description`, values)}
      note={<CalculationDate context={curves.context} />}
      option={option}
      exported={exported}
    >
      <div className="space-y-4">
        <table className="w-full text-left">
          <caption className="text-left font-medium">{name}</caption>
          <thead className="bg-muted text-muted-foreground">
            <tr>
              <th scope="col">{t("date")}</th>
              <th scope="col">{t("value")}</th>
              <th scope="col">{t("zone")}</th>
            </tr>
          </thead>
          <tbody>
            {indices.map((point) => {
              const index: IndexValue = point[fields.point];
              return (
                <tr key={point.date}>
                  <th scope="row" className="font-normal">
                    {formatPlanningDate(point.date, locale)}
                  </th>
                  <td className="tabular-nums">
                    <IndexFigure index={index} />
                  </td>
                  <td>{index.zone === null ? null : <Signal zone={index.zone} />}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {marks.length === 0 ? null : (
          <table className="w-full text-left">
            <caption className="text-left font-medium">{t("marks")}</caption>
            <thead className="bg-muted text-muted-foreground">
              <tr>
                <th scope="col">{t("number")}</th>
                <th scope="col">{t("revision")}</th>
                <th scope="col">{t("date")}</th>
                <th scope="col">{t("value")}</th>
                <th scope="col">{t("zone")}</th>
              </tr>
            </thead>
            <tbody>
              {marks.map((mark, rank) => {
                const index: IndexValue = mark[fields.point];
                return (
                  <tr key={`${mark.revision_id}-${mark.at}`}>
                    <td className="tabular-nums">{rank + 1}</td>
                    <th scope="row" className="font-normal">
                      {mark.version_name}
                    </th>
                    <td>
                      <LocalTime value={mark.at} />
                    </td>
                    <td className="tabular-nums">
                      <IndexFigure index={index} />
                    </td>
                    <td>{index.zone === null ? null : <Signal zone={index.zone} />}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </Chart>
  );
}
