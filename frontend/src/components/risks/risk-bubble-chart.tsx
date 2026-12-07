// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The risk matrix as a bubble chart (WF-RIS-0040, US-0550), shared by the screen of the risks of a
 * project and by the risks of the portfolio: the probability across, the severity — in percent of
 * the assessed base of the project — up, each risk a bubble at its exact values, as large as its
 * severity in amount (bounded), on the sixteen zones of the matrix. Every number is the server's:
 * the position of a bubble is the probability and the severity ratio of its point, its zone the one
 * the server classes (`zone`), the count of the cells the server's (`cells`, the table under the
 * chart); the front only lays out, it computes and classes nothing (WF-ARC-0020). The sixteen
 * areas are on the white of the page, a colour over them burying the bubbles (#1395): the colour is
 * the bubble's, the one of its zone, and every bubble is round. Only the risks identified are
 * drawn, whatever the filter of the grid on the same screen, as the cells count only them. A zone
 * is told apart without its colour (WF-IHM-0100, WF-IHM-0070): it is named in its area, and its
 * sides have a stroke of its own, so that a copy of the screen in greys tells the zone of each
 * bubble. A tooltip tells a bubble in words; a click leads to the risk, or to its project in the
 * portfolio. The chart is exported as a PNG image with its provenance (WF-IHM-0130). Each bubble
 * bears an accessible name, its risk and its zone, which the tests of the screen read, and not an
 * attribute of the drawing (#4633); no bubble is reached from the keyboard: the grid of the
 * risks, on the same screen, gives the keyboard the same data, and the axes stay linear, at the
 * exact values (#1253). The chart is always drawn (US-3810): the page scrolls to reach the grid
 * under it.
 */
"use client";

import type { MarkAreaComponentOption, MarkLineComponentOption } from "echarts/components";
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
import { formatMoney, formatPercent, formatLocale } from "@/i18n/format";
import type { PortfolioScope } from "@/components/portfolio/address";
import { usePortfolioExport } from "@/components/portfolio/provenance";

import { riskHref } from "./address";
import { isOpportunity } from "./opportunity";
import { type RiskMatrix, RiskCountsTable } from "./risk-matrix";

type Point = components["schemas"]["RiskMatrixPoint"];
type Reason = NonNullable<Point["severity_ratio"]["reason"]>;
type Level = components["schemas"]["RiskMatrixLevel"];
type AlertZone = components["schemas"]["AlertZone"];

/** A zone of the matrix: the corner it starts at, with its look, and the corner it ends at. */
type Area = Extract<NonNullable<MarkAreaComponentOption["data"]>[number], readonly unknown[]>;

/** A side of a zone: the corner it starts at, with its stroke, and the corner it ends at. */
type Edge = Extract<NonNullable<MarkLineComponentOption["data"]>[number], readonly unknown[]>;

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

/**
 * The least share of the height of the chart a zone takes to be named in its area: a thinner band
 * has no room for a line of text, and its stroke and its signal in the table still tell it.
 */
const LABELLED = 0.08;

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

/**
 * The ordinate of a bubble: the severity share of its point as the server gives it, and for an
 * opportunity, whose share is negative, the lower bound of the lowest level of severity, where the
 * matrix classes it (WF-RIS-0080) — the axis starts there.
 */
function ordinateOf(ratio: string, lowest: Level | undefined): string {
  // « -0.0000 » is nought, not an opportunity.
  return isOpportunity(ratio) ? (lowest?.lower ?? "0") : ratio;
}

/**
 * The ordinate a point is drawn at, for the series and for the marks that name its bubble alike;
 * none when its share cannot be computed.
 */
function plottedAt(point: Point, lowest: Level | undefined): string | undefined {
  const ratio = ratioOf(point);
  return ratio === undefined ? undefined : ordinateOf(ratio, lowest);
}

/** The bounds of a level on an axis that ends at `top`: its lower bound, its upper one or `top`. */
function span({ lower, upper }: Level, top: number): readonly [number, number] {
  return [Number(lower), upper === null ? top : Number(upper)];
}

/** The ticks of an axis: the lower bound of each level. */
function ticks(levels: readonly Level[]): number[] {
  return levels.map(({ lower }) => Number(lower));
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
  // The bubbles drawn, each named by its risk and its zone: what the screen offers to a reader of
  // the screen and to the tests, over the drawing (#4633).
  const marks = useMemo((): readonly ChartMark[] => {
    const largest = largestOf(points);
    return points.flatMap((point) => {
      const ordinate = plottedAt(point, matrix.severity_levels[0]);
      return ordinate === undefined
        ? []
        : [
            {
              name: t("risks.matrix.bubble", {
                label: point.label,
                zone: t(`enums.AlertZone.${point.zone}`),
              }),
              value: [point.probability, ordinate] as const,
              size: bubbleSize(point.severity_amount, largest),
            },
          ];
    });
  }, [points, matrix.severity_levels, t]);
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
      const percent = new Intl.NumberFormat(formatLocale(locale), {
        style: "percent",
        maximumFractionDigits: 2,
      });
      const lastSeverity = matrix.severity_levels.at(-1);
      // The axes reach the end of the last level, which ECharts does not do for an area: the last
      // level is unbounded, and is drawn up to a bit above the highest bubble drawn.
      // `Number` is for this layout alone, never for a value drawn; a ratio that cannot be read
      // leaves the axis alone.
      const top = Math.max(
        Number(lastSeverity?.lower ?? 0) * 1.5,
        ...points.map((point) => Number(ratioOf(point)) * 1.15).filter(isReadable),
      );
      const right = 1;
      const zones = matrix.cells.flatMap((cell) => {
        const across = matrix.probability_levels.find(
          ({ level }) => level === cell.probability_level,
        );
        const up = matrix.severity_levels.find(({ level }) => level === cell.severity_level);
        if (across === undefined || up === undefined) {
          return [];
        }
        const [left, over] = span(across, right);
        const [bottom, high] = span(up, top);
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
              show: (high - bottom) / top >= LABELLED,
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
      const largest = largestOf(points);
      const present = ZONES.filter((zone) => points.some((point) => point.zone === zone));
      return {
        textStyle: { fontFamily: palette.font, color: palette.text },
        grid: { left: 76, right: 24, top: 36, bottom: 44 },
        xAxis: {
          type: "value",
          min: 0,
          max: right,
          name: t("risks.matrix.probability"),
          nameLocation: "middle",
          nameGap: 28,
          nameTextStyle: { color: palette.text },
          axisLine: { show: true, lineStyle: { color: palette.axis } },
          axisTick: { customValues: ticks(matrix.probability_levels) },
          axisLabel: {
            color: palette.text,
            hideOverlap: true,
            customValues: ticks(matrix.probability_levels),
            formatter: (value: number) => percent.format(value),
          },
          splitLine: { show: false },
        },
        yAxis: {
          type: "value",
          min: 0,
          max: top,
          name: t("risks.matrix.axisSeverity"),
          nameLocation: "middle",
          nameGap: 54,
          nameTextStyle: { color: palette.text },
          // The ordinate has no line nor tick, and is read across the plot by a grid of light
          // dashes, as every chart (#3097); its values stay on the levels of the matrix, and so
          // do the dashes (the series of the grid below: the grid of an axis follows its own
          // intervals, not the levels).
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: {
            color: palette.text,
            hideOverlap: true,
            customValues: ticks(matrix.severity_levels),
            formatter: (value: number) => percent.format(value),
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
            // The grid of the ordinate: a dash across the plot at each level, where its labels are.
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
              data: ticks(matrix.severity_levels).map((level) => ({ yAxis: level })),
            },
          },
          ...present.map((zone) => ({
            type: "scatter" as const,
            name: t(`enums.AlertZone.${zone}`),
            color: palette.zones[zone],
            symbol: "circle",
            itemStyle: { borderColor: palette.mark, borderWidth: 1, opacity: 0.85 },
            z: 3,
            // Under the pointer, the zone stands out and the others fade.
            emphasis: { focus: "series" as const },
            blur: { itemStyle: { opacity: FADED } },
            data: points
              .filter((point) => point.zone === zone)
              .flatMap((point) => {
                const ordinate = plottedAt(point, matrix.severity_levels[0]);
                // A risk without a ratio has no ordinate: no bubble, its cell still counting it.
                return ordinate === undefined
                  ? []
                  : [
                      {
                        id: point.risk_id,
                        name: point.label,
                        // The strings of the API as they are: ECharts reads the position from them.
                        value: [point.probability, ordinate],
                        symbolSize: bubbleSize(point.severity_amount, largest),
                      },
                    ];
              }),
          })),
        ],
      };
    },
    [matrix, points, locale, currency, t],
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
