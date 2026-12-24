// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the two workload charts share (WF-DEV-0070, WF-PTF-0060): the load of each role in a stack
 * of bars, one bar per month divided by role, in the look of the charts (`bars`) — told apart
 * without its colour when the account asks for the patterns —, the tooltip of a month that names
 * the roles and their values — hours, or amounts —, and the total of a month that labels the top
 * of its bar. The values are the strings of the API, which ECharts reads a position from, and the
 * total of a month is the server's (`monthly_totals`): nothing is summed here (WF-ARC-0020).
 */
"use client";

import type { LineSeriesOption } from "echarts/charts";
import type { TooltipComponentOption } from "echarts/components";

import { bars, type ChartPalette, escapeHtml, planningInstant } from "@/components/chart/chart";
import { formatDecimal, formatMonth } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

/** A role and its load by month, as the contract names them. */
export interface LoadRole {
  readonly label: string;
  readonly months: readonly { readonly month: string; readonly value: string }[];
}

/**
 * A load of the API aligned for the stack: the contract names its values `hours`, or `amount`,
 * where the stack reads a `value` — the same strings, only renamed (WF-ARC-0020).
 */
export function alignedLoad<K extends string>(
  series: readonly {
    readonly label: string;
    readonly months: readonly ({ readonly month: string } & Readonly<Record<K, string>>)[];
  }[],
  key: K,
): LoadRole[] {
  return series.map(({ label, months }) => ({
    label,
    months: months.map((each) => ({ month: each.month, value: each[key] })),
  }));
}

/** The name of the stack all the roles share. */
const STACK = "load";

/** What ECharts reads as no value at a point: a month a role carries no load on. */
const EMPTY = "-";

/**
 * The series of the roles, stacked: a bar a month, divided by role, in the order of the API.
 * ECharts stacks the bars of a time axis by the rank of their points, not by their instant
 * (WF-DEV-0070-A): the service gives a role only the months it is loaded on, so each role is given
 * the months at least one role carries, in order, and a month without load is left empty. Nothing
 * is summed (WF-ARC-0020): the points are only aligned.
 */
export function stackedRoles(palette: ChartPalette, roles: readonly LoadRole[]) {
  const months = [
    ...new Set(roles.flatMap((role) => role.months.map((each) => each.month))),
  ].sort();
  return roles.map((role, rank) => {
    const values = new Map(role.months.map((each) => [each.month, each.value]));
    return {
      ...bars(palette, rank),
      name: role.label,
      stack: STACK,
      data: months.map((month) => [planningInstant(month), values.get(month) ?? EMPTY]),
    };
  });
}

/** The band the legend takes at the top of a stack of bars, in pixels. */
export const LEGEND_BAND = 40;

/**
 * The plot of a chart 320 px wide, the narrowest the totals are laid out for: less the margins of
 * the widest grid, that of the spending projection, 80 px on its left and 24 px on its right.
 */
const NARROWEST_PLOT = 320 - 80 - 24;

/**
 * How the totals of the months are written, and the room they take above the plot when the tallest
 * bar reaches its top. Level while they fit side by side in the plot of a chart 320 px wide,
 * whatever the width the chart has; upright and smaller beyond. Where upright totals of many months
 * would still cover one another, on a narrow chart, `monthTotals` leaves some out.
 */
export function totalsLayout(
  totals: readonly { readonly value: string }[],
  amount: (value: string) => string,
): { readonly upright: boolean; readonly room: number } {
  const longest = Math.max(0, ...totals.map((total) => amount(total.value).length));
  // 8.5 px a character level, more than a figure of 12 px takes: what stays level leaves a space
  // between two neighbours. 5.8 px a character of the smaller size.
  const upright = totals.length * longest * 8.5 > NARROWEST_PLOT;
  return { upright, room: upright ? Math.ceil(longest * 5.8) + 8 : 18 };
}

/**
 * The total of each month, as the server gives it, at the top of its bar: a series of its own,
 * without a line, its symbol of no size — ECharts draws no label on a point without a symbol —,
 * whose only mark is the label of its points — out of the legend, which names the roles alone —,
 * and listed last by the tooltip of the month. An upright total that would cover another is not
 * drawn — the tooltip still gives it —: a matter of a narrow chart of many months, none at 600 px
 * for 39. Level totals are all drawn, however close they come.
 */
export function monthTotals(
  palette: ChartPalette,
  name: string,
  totals: readonly { readonly month: string; readonly value: string }[],
  locale: Locale,
  amount: (value: string) => string = (value) => formatDecimal(value, locale),
): LineSeriesOption {
  const { upright } = totalsLayout(totals, amount);
  return {
    type: "line",
    name,
    color: palette.text,
    symbol: "circle",
    symbolSize: 0,
    // The tooltip of a month highlights its points: a size of zero cannot be scaled up.
    emphasis: { scale: false },
    lineStyle: { opacity: 0 },
    silent: true,
    // Over the line of a capacity, which its labels may cross.
    z: 10,
    // It stays as it is while a role under the pointer fades the others.
    blur: { label: { opacity: 1 } },
    data: totals.map((total) => [planningInstant(total.month), total.value]),
    // Not for level totals: the halo counts as covering, and figures that only come close would go.
    ...(upright ? { labelLayout: { hideOverlap: true } } : {}),
    label: {
      show: true,
      position: "top",
      color: palette.text,
      ...(upright
        ? {
            rotate: 90,
            align: "left" as const,
            verticalAlign: "middle" as const,
            fontSize: 10,
            // What counts as covering: across the text, its figures, 7 px wide; along the text,
            // all of it (top and bottom are the sides of an upright one). Across, ECharts takes the
            // width of « 国 », which depends on the fonts of the machine, with the halo, or the
            // line height when it is larger: 12 px is, so that the margin leaves 7 px everywhere.
            lineHeight: 12,
            textMargin: [-2.5, 0],
          }
        : {}),
      // A halo, to read across the line of a capacity.
      textBorderColor: palette.background,
      textBorderWidth: 2,
      formatter: (point) => {
        const [, value] = pointOf(point.value);
        return typeof value === "string" ? amount(value) : "";
      },
    },
  };
}

/**
 * The `[instant, value]` a point of a series holds, as ECharts hands it back; nothing otherwise.
 */
function pointOf(value: unknown): readonly unknown[] {
  return Array.isArray(value) ? value : [];
}

/**
 * The tooltip of a month: the month, then each role and its hours, in the language of the
 * interface. It lists the roles loaded that month only — each named, the dot of its colour beside
 * it: the tooltip tells the roles apart without the patterns.
 * The total of the month comes under them when the chart draws it. The month under the pointer
 * is shaded in the tone of the grid. A chart that has more to say of the month — the indices of the
 * earned value — gives `more`, which is handed the instant each series is read at and returns the
 * lines, written as HTML, that follow the others.
 */
export function monthTooltip(
  palette: ChartPalette,
  locale: Locale,
  unit: (value: string) => string,
  amount: (value: string) => string = (value) => formatDecimal(value, locale),
  more: (read: ReadonlyMap<string, string>) => readonly string[] = () => [],
): TooltipComponentOption {
  return {
    trigger: "axis",
    axisPointer: { type: "shadow", shadowStyle: { color: palette.grid, opacity: 0.5 } },
    formatter: (params) => {
      const rows = Array.isArray(params) ? params : [params];
      // The month is the instant the first point holds, `2026-06-01T00:00:00Z`.
      const [instant] = pointOf(rows[0]?.value);
      const month = typeof instant === "string" ? formatMonth(instant.slice(0, 7), locale) : "";
      // A role without load that month holds an empty point: it is not listed.
      const loaded = rows.filter((row) => pointOf(row.value)[1] !== EMPTY);
      const lines = loaded.map((row) => {
        const [, value] = pointOf(row.value);
        const marker = typeof row.marker === "string" ? row.marker : "";
        const shown = typeof value === "string" ? amount(value) : "";
        return `${marker}${escapeHtml(row.seriesName ?? "")} <b>${escapeHtml(unit(shown))}</b>`;
      });
      // The instant each series is read at, by its name: a series may stand on another point than
      // the first when its points are not those of the others.
      const read = new Map(
        rows.flatMap((row) => {
          const [at] = pointOf(row.value);
          return typeof at === "string" && row.seriesName !== undefined
            ? [[row.seriesName, at] as const]
            : [];
        }),
      );
      return [`<b>${escapeHtml(month)}</b>`, ...lines, ...more(read)].join("<br/>");
    },
  };
}
