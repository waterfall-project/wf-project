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
 * named by their version name and dated (`getIndexHistory`, WF-DAT-0040), those that fall on the
 * axis drawn; a second table names them with the indices their marking kept. The point of the day
 * that `getIndexHistory` still returns is not drawn: the curve ends on the date of calculation.
 * The chart is offered for export as a PNG image (WF-IHM-0130): a name is cut to its width on the
 * screen; the image numbers each mark and lists the names whole under the plot, the image growing
 * by the height of the list (`mark-labels.ts`, #7239).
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
import { measureIn } from "@/components/chart/legend";
import { monthTicks } from "@/components/chart/ticks";
import { CalculationDate } from "@/components/context/indicator";
import { LocalTime } from "@/components/local-time";
import { Signal } from "@/components/signal/signal";
import { compareDecimals, formatDecimal, formatLocale, formatPlanningDate } from "@/i18n/format";

import type { CurveSeries } from "./curve-series-chart";
import { type IndexHistory, type IndexHistoryScope, marksOn, scopeOf } from "./index-marks";
import { IndexFigure, type IndexValue } from "./index-figure";
import { cutMark, markNotes, NOTE_LINE_HEIGHT } from "./mark-labels";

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

/** The plot a mark writes its text in on the screen, a drawing 288 px tall (`h-72`). */
const SCREEN_PLOT = 288 - MARGINS.top - MARGINS.bottom;

/** The width of the exported image, that of bars and curves (`exportPng`). */
const IMAGE_WIDTH = 1280;

/** The least room a mark has to write its name and date up its line, thresholds very low. */
const LEAST_ROOM = 80;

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
    (palette: ChartPalette, image = false): ChartOption => {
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
      // A mark writes up its line, from the foot of the plot to the lowest threshold.
      const low = Math.min(Number(watch), Number(alert));
      const top = Math.max(
        Number(watch),
        Number(alert),
        ...indices.map((point) => Number(point[fields.point].value.value ?? 0)),
      );
      const room = Math.max((SCREEN_PLOT * low) / top - 10, LEAST_ROOM);
      const measure = measureIn(palette.font, 12);
      const dated = marks.map((mark) => ({
        at: Date.parse(mark.at),
        name: mark.version_name ?? "",
        date: day.format(new Date(mark.at)),
      }));
      const ticks = monthTicks(instants, true);
      const listed = image
        ? markNotes(
            dated.map((mark) => ({ at: mark.at, text: `${mark.name} ${mark.date}` })),
            { ...MARGINS, low: ticks[0] ?? 0, high: ticks.at(-1) ?? 0, width: IMAGE_WIDTH },
            measure,
          )
        : { notes: [], foot: 0 };
      return {
        // Its axis of time is in UTC, the dates of its points having no time zone (`timeAxis`).
        useUTC: true,
        textStyle: { fontFamily: palette.font, color: palette.text },
        // No legend: the curve is named at its end (`curve`).
        grid: { ...MARGINS, bottom: MARGINS.bottom + listed.foot },
        imageFoot: listed.foot,
        xAxis: timeAxis(palette, formatLocale(locale), instants, true),
        yAxis: {
          ...valueAxis(palette, (value) => tick.format(value)),
          // An index is never negative: its axis starts at zero, drawn even when no point is. It
          // reaches the highest threshold too, which ECharts does not do for a marked line: both
          // thresholds would be cut when every point is under them (WF-IND-0130).
          min: 0,
          max: ({ max }: { readonly max: number }) =>
            Math.max(max, Number(compareDecimals(watch, alert) < 0 ? alert : watch)),
        },
        series: [
          {
            ...line,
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
              // At their left end: the name of the curve is written at its right (#7203).
              label: { color: palette.mark, position: "insideStartTop" as const },
              data: thresholds.map((threshold) => ({
                yAxis: threshold.value,
                name: threshold.name,
                label: { formatter: () => threshold.name },
                lineStyle: { color: palette.mark, type: threshold.type },
              })),
            },
          },
          // The marked revisions, a line across the chart at their marking, named and dated.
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
                    // At the foot of its line, on its right: on its left, the name of a mark at
                    // the start of the axis is written over the ticks of the ordinate (#7203).
                    label: { color: palette.mark, position: "insideStartBottom" as const },
                    data: marks.map((mark, rank) => {
                      const { name: version = "", date = "" } = dated[rank] ?? {};
                      const written = cutMark(version, date, room, measure);
                      return {
                        xAxis: mark.at,
                        name: `${version} ${date}`,
                        // A function, not the string: ECharts reads a string as a template (`{b}`),
                        // and a version name is typed by a user. The image writes its own
                        // numbers and list instead.
                        label: image ? { show: false } : { formatter: () => written },
                        lineStyle: { color: palette.mark, type: "solid" as const, width: 1 },
                      };
                    }),
                  },
                },
              ]),
          // The numbers and the list of the image: texts placed from the corner of the plot, each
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
                  z: 10,
                  data: listed.notes.map((note) => ({
                    value: [ticks[0] ?? 0, 0],
                    label: {
                      show: true,
                      // A function, as for the mark: a name is never a template.
                      formatter: () => note.text,
                      position: "inside" as const,
                      offset: [note.x, note.y],
                      align: note.entry ? ("left" as const) : ("center" as const),
                      verticalAlign: note.entry ? ("top" as const) : ("bottom" as const),
                      color: palette.mark,
                      lineHeight: NOTE_LINE_HEIGHT,
                      ...(note.entry ? {} : { backgroundColor: palette.background }),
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
                <th scope="col">{t("revision")}</th>
                <th scope="col">{t("date")}</th>
                <th scope="col">{t("value")}</th>
                <th scope="col">{t("zone")}</th>
              </tr>
            </thead>
            <tbody>
              {marks.map((mark) => {
                const index: IndexValue = mark[fields.point];
                return (
                  <tr key={`${mark.revision_id}-${mark.at}`}>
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
