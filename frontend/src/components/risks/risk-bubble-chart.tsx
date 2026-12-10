// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The risk matrix as a bubble chart (WF-RIS-0040, US-0550), shared by the screen of the risks of a
 * project and by the risks of the portfolio: the probability across, the severity — in percent of
 * the assessed base of the project — up, each risk a bubble as large as its severity in amount
 * (bounded), on the sixteen zones of the matrix. Both axes are scales by levels (US-4350,
 * `level-scale.ts`): each of the four levels takes a quarter of the axis whatever its bounds, so
 * the sixteen cells are the same size, and a bubble is placed in proportion between the two bounds
 * of its cell; the ticks bear the bounds, and the last level, open above, ends a little over the
 * highest value drawn. The opportunities, of negative severity (WF-RIS-0080), are in a band of
 * their own under the matrix. Bubbles that would cover one another are moved apart
 * (`bubble-spread.ts`), a thin line leading each one moved to its exact value. Every number is the
 * server's: the tooltip and the table of the counts give the exact values, the zone of a bubble is
 * the one the server classes (`zone`), the count of the cells the server's (`cells`); the front
 * only lays out, it computes and classes nothing (WF-ARC-0020). The sixteen areas are on the white
 * of the page, a colour over them burying the bubbles (#1395): the colour is the bubble's, the one
 * of its zone, and every bubble is round. Only the risks identified are drawn, whatever the filter
 * of the grid on the same screen, as the cells count only them. A zone is told apart without its
 * colour (WF-IHM-0100, WF-IHM-0070): it is named in its area, and its sides have a stroke of its
 * own, which the legend shows with its colour, beside what the size of a bubble measures and where
 * an opportunity is; the legend is in the drawing, and the exported PNG image (WF-IHM-0130) bears
 * it. A tooltip tells a bubble in words; a click leads to the risk, or to its project in the
 * portfolio. Each bubble bears an accessible name, its risk and its zone, which the tests of the
 * screen read, and not an attribute of the drawing (#4633); no bubble is reached from the
 * keyboard: the grid of the risks, on the same screen, gives the keyboard the same data (#1253).
 * The chart is always drawn (US-3810): the page scrolls to reach the grid under it.
 */
"use client";

import type {
  LegendComponentOption,
  MarkAreaComponentOption,
  MarkLineComponentOption,
} from "echarts/components";
import { usePathname, useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useCallback, useMemo } from "react";

import type { components } from "@/api/generated/schema";
import {
  Chart,
  type ChartExport,
  type ChartMark,
  type ChartOption,
  type ChartPalette,
  type ChartProvenance,
  dataId,
  escapeHtml,
  FADED,
  useProvenance,
} from "@/components/chart/chart";
import { usePendingAddress } from "@/components/grid/pending-address";
import { useCurrency } from "@/currency/context";
import { formatMoney, formatPercent } from "@/i18n/format";
import type { PortfolioScope } from "@/components/portfolio/address";
import { usePortfolioExport } from "@/components/portfolio/provenance";

import { riskHref } from "./address";
import { type Bounds, spreadBubbles } from "./bubble-spread";
import { type Level, levelPosition, levelTop } from "./level-scale";
import { isOpportunity } from "./opportunity";
import { type RiskMatrix, RiskCountsTable } from "./risk-matrix";

type Point = components["schemas"]["RiskMatrixPoint"];
type Reason = NonNullable<Point["severity_ratio"]["reason"]>;
type AlertZone = components["schemas"]["AlertZone"];

/** A zone of the matrix: the corner it starts at, with its look, and the corner it ends at. */
type Area = Extract<NonNullable<MarkAreaComponentOption["data"]>[number], readonly unknown[]>;

/** A side of a zone: the corner it starts at, with its stroke, and the corner it ends at. */
type Edge = Extract<NonNullable<MarkLineComponentOption["data"]>[number], readonly unknown[]>;

/** An entry of the legend. */
type Entry = Exclude<NonNullable<LegendComponentOption["data"]>[number], string>;

/** The zones in the order their bubbles are drawn: the series of the chart. */
const ZONES: readonly AlertZone[] = ["nominal", "watch", "alert"];

/** The stroke of the sides of each zone, a second mark of the zone beside its name. */
const ZONE_STROKE: Readonly<Record<AlertZone, "solid" | "dashed" | "dotted">> = {
  nominal: "solid",
  watch: "dashed",
  alert: "dotted",
};

/**
 * The diameter of the bubble of the heaviest risk, and the least a bubble measures, in pixels: the
 * diameter is proportional to the severity in amount, never under what leaves a bubble visible and
 * a target a pointer reaches.
 */
const BUBBLE = { smallest: 12, largest: 40 } as const;

/** The margins of the plot in the drawing, in pixels: the legend above, in two lines at most. */
const GRID = { left: 76, right: 24, top: 60, bottom: 44 } as const;

/**
 * The room the bubbles are moved apart in, in pixels: the height of the drawing (`tall` of
 * `Chart`, 24 rem), and the narrowest width it is shown at, the window of 911 points with the
 * navigation open. A wider drawing, or the exported image, only sets them further apart: the room
 * is the least, so no two bubbles moved apart cover each other at any width above it.
 */
const ROOM = { width: 560, height: 384 } as const;

/**
 * The band of the opportunities, in the units of the axis of severity: under the matrix — which
 * runs from 0 to the number of its levels —, apart from it by a fifth of a level.
 */
const BAND = { bottom: -0.8, top: -0.2 } as const;

/** The ordinate of an opportunity: the middle of its band. */
const IN_BAND = (BAND.bottom + BAND.top) / 2;

/** Whether a number laid out is one that can be read (neither `NaN` nor infinite). */
function isReadable(value: number): boolean {
  return Number.isFinite(value);
}

/**
 * The diameter of the bubble of a severity in amount: proportional to it, the largest shown being
 * the largest bubble, and no less than the smallest.
 */
function bubbleSize(amount: string, largest: number): number {
  if (largest <= 0) {
    return BUBBLE.smallest;
  }
  // Layout: a size in pixels, not a figure; an amount that cannot be read draws the smallest. An
  // opportunity, of negative severity, is drawn by the absolute value of its severity.
  const ratio = Math.abs(Number(amount)) / largest;
  const share = Number.isFinite(ratio) ? Math.min(1, Math.max(0, ratio)) : 0;
  return Math.max(BUBBLE.smallest, BUBBLE.largest * share);
}

/** The levels of an axis in their order, the first at the foot of the axis. */
function inOrder(levels: readonly Level[]): readonly Level[] {
  return [...levels].sort((a, b) => a.level - b.level);
}

/**
 * The severity ratio of a point, as the server gives it; none when it cannot be computed — a
 * project whose base is nought (#1240) —, and the chart has no ordinate to draw its bubble at.
 */
function ratioOf({ severity_ratio: ratio }: Point): string | undefined {
  return ratio.is_computable ? (ratio.value ?? undefined) : undefined;
}

/**
 * The risks without a bubble, counted by the reason their ratio is missing — none when the server
 * gave no reason — in the order the points come: the chart says how many, and why, and computes
 * nothing of them.
 */
function unplotted(points: readonly Point[]): readonly (readonly [Reason | null, number])[] {
  const counts = new Map<Reason | null, number>();
  for (const point of points) {
    if (ratioOf(point) === undefined) {
      const reason = point.severity_ratio.reason ?? null;
      counts.set(reason, (counts.get(reason) ?? 0) + 1);
    }
  }
  return [...counts];
}

/**
 * The largest severity in amount, by its absolute value, of the risks drawn: the bubble of the
 * heaviest — an opportunity weighs by what it saves — is the largest.
 */
function largestOf(points: readonly Point[]): number {
  // Layout: a size in pixels, not a figure; an amount that cannot be read counts for nothing.
  return Math.max(
    0,
    ...points.map((point) => Math.abs(Number(point.severity_amount))).filter(isReadable),
  );
}

/** The risks the chart draws: the identified ones alone, whatever the filter of the grid. */
function shownPoints(points: readonly Point[]): readonly Point[] {
  return points.filter(({ state }) => state === "identified");
}

/** A bubble laid out: its point, its exact position, where it is drawn, and its diameter. */
interface Bubble {
  readonly point: Point;
  readonly exact: readonly [number, number];
  readonly at: readonly [number, number];
  readonly size: number;
}

/** The matrix laid out on its scales by levels. */
interface Layout {
  readonly probability: readonly Level[];
  readonly severity: readonly Level[];
  readonly bubbles: readonly Bubble[];
}

/**
 * The matrix laid out: each risk with a share placed on the two scales by levels — an opportunity
 * in its band —, then the bubbles that would cover one another moved apart, in the least room the
 * drawing has.
 */
function layOut(matrix: RiskMatrix, points: readonly Point[]): Layout {
  const probability = inOrder(matrix.probability_levels);
  const severity = inOrder(matrix.severity_levels);
  const shares = points.flatMap((point) => {
    const ratio = ratioOf(point);
    return ratio === undefined ? [] : [[point, ratio] as const];
  });
  // Layout: the highest share drawn — an opportunity is in its band — sets where the last level
  // ends; one that cannot be read leaves it.
  const highest = Math.max(
    ...shares
      .filter(([, ratio]) => !isOpportunity(ratio))
      .map(([, ratio]) => Number(ratio))
      .filter(isReadable),
  );
  const probabilityTop = levelTop(probability, undefined, 1);
  const severityTop = levelTop(severity, isReadable(highest) ? highest : undefined);
  const across = probability.length;
  const up = severity.length;
  const largest = largestOf(points);
  const matrixRegion: Bounds = { left: 0, right: across, bottom: 0, top: up };
  const bandRegion: Bounds = { left: 0, right: across, bottom: BAND.bottom, top: BAND.top };
  const exact = shares.map(([point, ratio]) => {
    const x = levelPosition(Number(point.probability), probability, probabilityTop);
    const opportunity = isOpportunity(ratio);
    const y = opportunity ? IN_BAND : levelPosition(Number(ratio), severity, severityTop);
    const column = Math.min(Math.floor(x), across - 1);
    const row = Math.min(Math.floor(y), up - 1);
    return {
      point,
      x,
      y,
      size: bubbleSize(point.severity_amount, largest),
      region: opportunity ? bandRegion : matrixRegion,
      cell: opportunity
        ? { ...bandRegion, left: column, right: column + 1 }
        : { left: column, right: column + 1, bottom: row, top: row + 1 },
    };
  });
  const places = spreadBubbles(
    exact.map(({ point, x, y, size, region, cell }) => ({
      id: point.risk_id,
      x,
      y,
      diameter: size,
      region,
      cell,
    })),
    {
      x: (ROOM.width - GRID.left - GRID.right) / across,
      y: (ROOM.height - GRID.top - GRID.bottom) / (up - BAND.bottom),
    },
  );
  return {
    probability,
    severity,
    bubbles: exact.map(({ point, x, y, size }) => {
      const place = places.get(point.risk_id) ?? { x, y };
      return { point, exact: [x, y], at: [place.x, place.y], size };
    }),
  };
}

/**
 * The labels of an axis by levels, by their position: the lower bound of each level at its foot,
 * and at the end of the axis the upper bound of the last level when it has one, or the ceiling of
 * the axis — the end of an open last level, which is no bound, bears none.
 */
function boundLabels(
  levels: readonly Level[],
  format: (value: string) => string,
  ceiling?: string,
): ReadonlyMap<number, string> {
  const labels = new Map(levels.map(({ lower }, rank) => [rank, format(lower)] as const));
  const end = levels.at(-1)?.upper ?? ceiling;
  if (end !== undefined) {
    labels.set(levels.length, format(end));
  }
  return labels;
}

/** Whether a bubble is drawn away from its exact value, which a thin line then leads to. */
function moved({ exact, at }: Bubble): boolean {
  return exact[0] !== at[0] || exact[1] !== at[1];
}

/** What the bubble chart draws, and what a click on a bubble does. */
export interface RiskBubbleChartProps {
  /** The matrix, as the contract gives it: its levels, its cells and its points. */
  readonly matrix: RiskMatrix;
  /** What the exported image says of itself. */
  readonly exported: () => ChartExport;
  /** Called with the point of the bubble clicked. */
  readonly onOpen: (point: Point) => void;
}

/** Render the bubble chart of the matrix, and under it the count of its cells. */
export function RiskBubbleChart({ matrix, exported, onOpen }: RiskBubbleChartProps) {
  const t = useTranslations();
  const locale = useLocale();
  const currency = useCurrency();
  const points = useMemo(() => shownPoints(matrix.points), [matrix.points]);
  const missing = useMemo(() => unplotted(points), [points]);
  const layout = useMemo(() => layOut(matrix, points), [matrix, points]);
  // The bubbles drawn, each named by its risk and its zone, where it is drawn: what the screen
  // offers to a reader of the screen and to the tests, over the drawing (#4633).
  const marks = useMemo(
    (): readonly ChartMark[] =>
      layout.bubbles.map(({ point, at, size }) => ({
        name: t("risks.matrix.bubble", {
          label: point.label,
          zone: t(`enums.AlertZone.${point.zone}`),
        }),
        value: at,
        size,
      })),
    [layout, t],
  );
  const open = useCallback(
    (id: string) => {
      const point = points.find((each) => each.risk_id === id);
      if (point !== undefined) {
        onOpen(point);
      }
    },
    [points, onOpen],
  );

  const option = useCallback(
    (palette: ChartPalette): ChartOption => {
      const percent = (value: string) => formatPercent(value, locale);
      const right = layout.probability.length;
      const top = layout.severity.length;
      const zones = matrix.cells.flatMap((cell) => {
        const column = layout.probability.findIndex(
          ({ level }) => level === cell.probability_level,
        );
        const row = layout.severity.findIndex(({ level }) => level === cell.severity_level);
        if (column < 0 || row < 0) {
          return [];
        }
        const [left, over, bottom, high] = [column, column + 1, row, row + 1];
        const colour = palette.zones[cell.zone];
        const name = t(`enums.AlertZone.${cell.zone}`);
        const area: Area = [
          {
            name,
            xAxis: left,
            yAxis: bottom,
            // The white of the page: the area is not coloured, the zone is told by its stroke,
            // its name and the shape of its bubbles.
            itemStyle: { color: palette.background, opacity: 1 },
            label: {
              show: true,
              color: palette.text,
              fontFamily: palette.font,
              fontSize: 11,
              position: "insideTopLeft" as const,
            },
          },
          { xAxis: over, yAxis: high },
        ];
        // The stroke of a zone is drawn on its left side and its lower side: a side shared by two
        // zones is drawn once, by the zone it is the left or the lower side of, and never as the
        // superposition of two strokes. The zones of the last column and of the last row also draw
        // their right side and their upper side, which are the outer ones of the matrix.
        const style = { color: colour, width: 1, type: ZONE_STROKE[cell.zone] };
        const edges: Edge[] = [
          [{ name, coord: [left, bottom], lineStyle: style }, { coord: [left, high] }],
          [{ name, coord: [left, bottom], lineStyle: style }, { coord: [over, bottom] }],
          ...(over === right
            ? [[{ name, coord: [over, bottom], lineStyle: style }, { coord: [over, high] }] as Edge]
            : []),
          ...(high === top
            ? [[{ name, coord: [left, high], lineStyle: style }, { coord: [over, high] }] as Edge]
            : []),
        ];
        return [{ area, edges }];
      });
      const areas = zones.map(({ area }) => area);
      const edges = zones.flatMap((zone) => zone.edges);
      const across = boundLabels(layout.probability, percent, "1");
      const upward = boundLabels(layout.severity, percent);
      const sizeName = t("risks.matrix.legend.size");
      const opportunityName = t("risks.matrix.legend.opportunity");
      // The band of the opportunities: like the zones, not coloured, its border a light dash.
      const bandLook = {
        color: palette.background,
        borderColor: palette.axis,
        borderWidth: 1,
        borderType: "dashed" as const,
      };
      const legend: Entry[] = [
        // A zone: a frame in its colour and its stroke, as its sides are drawn.
        ...ZONES.map((zone): Entry => ({
          name: t(`enums.AlertZone.${zone}`),
          icon: "rect",
          itemStyle: {
            color: palette.background,
            borderColor: palette.zones[zone],
            borderWidth: 2,
            borderType: ZONE_STROKE[zone],
            opacity: 1,
          },
        })),
        {
          name: sizeName,
          icon: "circle",
          itemStyle: {
            color: palette.background,
            borderColor: palette.mark,
            borderWidth: 1,
            opacity: 1,
          },
        },
        { name: opportunityName, icon: "rect", itemStyle: { ...bandLook, opacity: 1 } },
      ];
      return {
        textStyle: { fontFamily: palette.font, color: palette.text },
        grid: { ...GRID },
        // In the drawing, so that the exported image bears it; inert, as every legend (`Chart`),
        // the exported image drawing the option as it is.
        legend: {
          top: 0,
          left: 0,
          itemGap: 16,
          itemWidth: 22,
          itemHeight: 14,
          selectedMode: false,
          textStyle: { color: palette.text, fontFamily: palette.font },
          data: legend,
        },
        xAxis: {
          type: "value",
          min: 0,
          max: right,
          name: t("risks.matrix.probability"),
          nameLocation: "middle",
          nameGap: 28,
          nameTextStyle: { color: palette.text },
          // At the foot of the drawing, under the band of the opportunities, not at nought.
          axisLine: { show: true, onZero: false, lineStyle: { color: palette.axis } },
          axisTick: { customValues: [...across.keys()] },
          axisLabel: {
            color: palette.text,
            hideOverlap: true,
            customValues: [...across.keys()],
            formatter: (value: number) => across.get(value) ?? "",
          },
          splitLine: { show: false },
        },
        yAxis: {
          type: "value",
          min: BAND.bottom,
          max: top,
          name: t("risks.matrix.axisSeverity"),
          nameLocation: "middle",
          nameGap: 54,
          nameTextStyle: { color: palette.text },
          // The ordinate has no line nor tick, and is read across the plot by a grid of light
          // dashes, as every chart (#3097); its values are the bounds of the levels, and so are
          // the dashes (the series of the grid below: the grid of an axis follows its own
          // intervals, not the levels).
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: {
            color: palette.text,
            hideOverlap: true,
            customValues: [...upward.keys()],
            formatter: (value: number) => upward.get(value) ?? "",
          },
          splitLine: { show: false },
        },
        tooltip: {
          trigger: "item",
          confine: true,
          formatter: (params) => {
            const each = Array.isArray(params) ? params[0] : params;
            const point = points.find(({ risk_id: id }) => id === dataId(each?.data));
            // No bubble for a risk without a ratio, hence no tooltip for it.
            const ratio = point === undefined ? undefined : ratioOf(point);
            if (point === undefined || ratio === undefined) {
              return "";
            }
            const line = (name: string, value: string) =>
              `${escapeHtml(name)} : ${escapeHtml(value)}`;
            return [
              `<b>${escapeHtml(point.label)}</b>`,
              ...(point.project_label === undefined
                ? []
                : [line(t("risks.matrix.tooltip.project"), point.project_label)]),
              line(t("risks.matrix.tooltip.probability"), formatPercent(point.probability, locale)),
              line(
                t("risks.matrix.tooltip.severity"),
                `${formatMoney(point.severity_amount, locale, currency)} (${formatPercent(ratio, locale)})`,
              ),
              line(
                t("risks.matrix.tooltip.provision"),
                formatMoney(point.provision_amount, locale, currency),
              ),
              line(t("risks.matrix.tooltip.zone"), t(`enums.AlertZone.${point.zone}`)),
              ...(point.can_open === false ? [escapeHtml(t("risks.matrix.tooltip.closed"))] : []),
            ].join("<br/>");
          },
        },
        series: [
          {
            // The sixteen zones are the marked areas of a series of their own, without a point and
            // out of the legend: only its areas are drawn, under the bubbles.
            type: "scatter" as const,
            silent: true,
            data: [],
            markArea: { silent: true, data: areas },
            markLine: { silent: true, symbol: "none", label: { show: false }, data: edges },
          },
          {
            // The grid of the ordinate: a dash across the plot at each bound, where its labels are.
            type: "scatter" as const,
            silent: true,
            data: [],
            // A marked line draws at its own z (5 by default), not its series': under the bubbles
            // (3).
            markLine: {
              silent: true,
              z: 2,
              symbol: "none",
              label: { show: false },
              lineStyle: { color: palette.grid, type: "dashed" as const },
              data: layout.severity.map((_, rank) => ({ yAxis: rank })),
            },
          },
          ...ZONES.map((zone) => {
            const own = layout.bubbles.filter(({ point }) => point.zone === zone);
            return {
              // Every zone has its series, bubbles or none, so that the legend names the three.
              type: "scatter" as const,
              name: t(`enums.AlertZone.${zone}`),
              color: palette.zones[zone],
              symbol: "circle",
              itemStyle: { borderColor: palette.mark, borderWidth: 1, opacity: 0.85 },
              z: 3,
              // Under the pointer, the zone stands out and the others fade.
              emphasis: { focus: "series" as const },
              blur: { itemStyle: { opacity: FADED } },
              data: own.map(({ point, at, size }) => ({
                id: point.risk_id,
                name: point.label,
                value: [...at],
                symbolSize: size,
              })),
              // A bubble moved apart from the others is led to its exact value by a thin line, a
              // dot at the value, under the bubbles.
              markLine: {
                silent: true,
                z: 2,
                symbol: ["circle", "none"],
                symbolSize: 4,
                label: { show: false },
                lineStyle: { color: palette.text, width: 1, type: "solid" as const },
                data: own
                  .filter(moved)
                  .map(({ exact, at }): Edge => [{ coord: [...exact] }, { coord: [...at] }]),
              },
            };
          }),
          {
            // What the size of a bubble measures: an entry of the legend, nothing drawn.
            type: "scatter" as const,
            name: sizeName,
            silent: true,
            data: [],
          },
          {
            // The band of the opportunities, under the matrix, named in its area, and its entry of
            // the legend.
            type: "scatter" as const,
            name: opportunityName,
            silent: true,
            data: [],
            markArea: {
              silent: true,
              data: [
                [
                  {
                    name: t("risks.matrix.opportunities"),
                    xAxis: 0,
                    yAxis: BAND.bottom,
                    itemStyle: { ...bandLook, opacity: 1 },
                    label: {
                      show: true,
                      color: palette.text,
                      fontFamily: palette.font,
                      fontSize: 11,
                      position: "insideLeft" as const,
                    },
                  },
                  { xAxis: right, yAxis: BAND.top },
                ],
              ],
            },
          },
        ],
      };
    },
    [matrix, layout, points, locale, currency, t],
  );

  return (
    <Chart
      title={t("risks.matrix.title")}
      description={t("risks.matrix.description")}
      note={
        points.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("risks.matrix.none")}</p>
        ) : missing.length === 0 ? undefined : (
          <>
            {missing.map(([reason, count]) => (
              <p key={reason ?? ""} className="text-sm text-muted-foreground">
                {t("risks.matrix.unplotted", {
                  count,
                  reason:
                    reason === null
                      ? t("indicator.notComputable")
                      : t(`enums.NotComputableReason.${reason}`),
                })}
              </p>
            ))}
          </>
        )
      }
      option={option}
      exported={exported}
      onPoint={open}
      marks={marks}
      tall
    >
      <RiskCountsTable matrix={matrix} />
    </Chart>
  );
}

/** What the matrix of a project draws and says of itself. */
export interface ProjectRiskMatrixProps {
  readonly matrix: RiskMatrix;
  /** The project and the revision the matrix is computed on, which the exported image names. */
  readonly provenance: ChartProvenance;
  /** The instant the revision is computed at (`context.computed_at`). */
  readonly computedAt: string;
}

/** Render the matrix of the risks of a project: a bubble opens the detail of its risk. */
export function ProjectRiskMatrix({ matrix, provenance, computedAt }: ProjectRiskMatrixProps) {
  const t = useTranslations("risks.matrix");
  const pathname = usePathname();
  const { request } = usePendingAddress();
  const exported = useProvenance(provenance, t("title"), computedAt, t("file"));
  return (
    <RiskBubbleChart
      matrix={matrix}
      exported={exported}
      onOpen={(point) => {
        request((query) => riskHref(pathname, query, point.risk_id));
      }}
    />
  );
}

/** Render the matrix of the risks of the portfolio: a bubble opens the project of its risk. */
export function PortfolioRiskMatrix({
  matrix,
  scope,
}: {
  readonly matrix: RiskMatrix;
  readonly scope: PortfolioScope;
}) {
  const t = useTranslations("risks.matrix");
  const router = useRouter();
  const exported = usePortfolioExport(scope, t("title"), t("file"));
  return (
    <RiskBubbleChart
      matrix={matrix}
      exported={exported}
      onOpen={(point) => {
        // A project the caller cannot open is named by the bubble, and not opened (WF-PTF-0030).
        if (point.can_open === true && point.project_id !== undefined) {
          router.push(`/projects/${point.project_id}`);
        }
      }}
    />
  );
}
