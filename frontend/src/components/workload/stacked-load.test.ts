// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it, vi } from "vitest";

import type { ChartPalette } from "@/components/chart/chart";
import { example } from "@/test/fixtures";

import {
  alignedLoad,
  type LoadRole,
  monthTooltip,
  monthTotals,
  stackedRoles,
  totalsLayout,
} from "./stacked-load";

const PALETTE: ChartPalette = {
  series: ["rgb(1, 1, 1)", "rgb(2, 2, 2)", "rgb(3, 3, 3)"],
  text: "rgb(3, 3, 3)",
  mark: "rgb(4, 4, 4)",
  axis: "rgb(5, 5, 5)",
  grid: "rgb(6, 6, 6)",
  background: "rgb(7, 7, 7)",
  card: "rgb(8, 8, 8)",
  zones: { nominal: "nominal", watch: "watch", alert: "alert" },
  font: "sans-serif",
  patterns: false,
};

/** The roles of the witness project, as the service gives them: the third is loaded on 8 months. */
const ROLES: LoadRole[] = alignedLoad(
  (
    example("workload") as {
      roles: { label: string; months: { month: string; hours: string }[] }[];
    }
  ).roles,
  "hours",
);

/** The `[instant, value]` points of each series. */
function points(roles: readonly LoadRole[]) {
  return stackedRoles(PALETTE, roles).map((series) => series.data);
}

describe("the load aligned for the stack", () => {
  it("renames the hours or the amounts of the API as values, the strings as they are [WF-ARC-0020-A]", () => {
    expect(
      alignedLoad([{ label: "Câblage", months: [{ month: "2027-09", hours: "12.50" }] }], "hours"),
    ).toEqual([{ label: "Câblage", months: [{ month: "2027-09", value: "12.50" }] }]);
    expect(
      alignedLoad([{ label: "Achats", months: [{ month: "2027-09", amount: "0.10" }] }], "amount"),
    ).toEqual([{ label: "Achats", months: [{ month: "2027-09", value: "0.10" }] }]);
  });
});

describe("the series of the roles of a stack of bars", () => {
  it("ranks the points of a role loaded on fewer months at the ranks of the others, the months it lacks left empty [WF-DEV-0070-A]", () => {
    const [electrician, technician, wirer] = points(ROLES);
    expect(ROLES.map((role) => role.months.length)).toEqual([38, 38, 8]);
    // Every series holds the same months, in the same order: ECharts stacks by rank.
    const instants = (data: typeof electrician) => data?.map(([instant]) => instant);
    expect(instants(technician)).toEqual(instants(electrician));
    expect(instants(wirer)).toEqual(instants(electrician));
    // The 38 months of the first two roles lack December 2027, which the third carries: 39.
    expect(electrician).toHaveLength(39);
    const rank = (month: string) => instants(electrician)?.indexOf(`${month}-01T00:00:00Z`) ?? -1;
    expect(instants(electrician)).toEqual([...(instants(electrician) ?? [])].sort());
    // The wirer is on its own months, at the rank of those months — September 2027, not June 2026.
    expect(wirer?.[rank("2027-09")]).toEqual(["2027-09-01T00:00:00Z", ROLES[2]?.months[0]?.value]);
    expect(wirer?.[rank("2026-06")]?.[1]).toBe("-");
    expect(wirer?.[rank("2029-08")]?.[1]).toBe("-");
    // And the others are empty in December 2027, where only the wirer is loaded.
    expect(electrician?.[rank("2027-12")]?.[1]).toBe("-");
    expect(wirer?.[rank("2027-12")]?.[1]).not.toBe("-");
  });

  it("keeps the values of the API as they are: nothing is summed, nothing is rounded [WF-ARC-0020-A]", () => {
    const [electrician] = points(ROLES);
    const given = new Map(
      ROLES[0]?.months.map((each) => [`${each.month}-01T00:00:00Z`, each.value]),
    );
    for (const [instant, hours] of electrician ?? []) {
      if (hours !== "-") {
        expect(hours).toBe(given.get(String(instant)));
      }
    }
  });
});

describe("the totals of the months", () => {
  const months = (count: number) =>
    Array.from({ length: count }, (_, rank) => ({
      month: `2027-${String(rank)}`,
      value: "1650.00",
    }));
  const written = (value: string) => `${value} h`;

  it("stand level while they fit side by side, upright and in a room of their length beyond [US-5360]", () => {
    expect(totalsLayout(months(2), written)).toEqual({ upright: false, room: 18 });
    expect(totalsLayout(months(24), written)).toEqual({ upright: true, room: 61 });
    expect(totalsLayout([], written)).toEqual({ upright: false, room: 18 });
  });

  it("stand level only when the place of a month holds them in a chart 320 px wide [US-5360]", () => {
    // The plot of the widest grid, that of the spending projection; 8.5 px a character, more than
    // a figure takes, so that two neighbours do not touch.
    const plot = 320 - 80 - 24;
    let level = 0;
    for (let count = 1; count <= 40; count += 1) {
      for (const value of ["5", "1650", "12345.67", "1340000.50"]) {
        const totals = months(count).map(({ month }) => ({ month, value }));
        if (!totalsLayout(totals, written).upright) {
          level += 1;
          expect(plot / count).toBeGreaterThanOrEqual(written(value).length * 8.5);
        }
      }
    }
    expect(level).toBeGreaterThan(0);
    // The cases of the reviews: written level, they ran into each other.
    const money = (value: string) => value;
    const five = months(5).map(({ month }) => ({ month, value: "12 345,67 €" }));
    const twelve = months(12).map(({ month }) => ({ month, value: "1 650" }));
    const measured = (
      [
        [15, "80"],
        [10, "450"],
        [5, "45,000"],
      ] as const
    ).map(([count, value]) => months(count).map(({ month }) => ({ month, value })));
    expect(
      [five, twelve, ...measured].map((totals) => totalsLayout(totals, money).upright),
    ).toEqual([true, true, true, true, true]);
  });

  it("leave out one that covers another only when upright, judged on a thickness that no font of the machine changes [WF-CMP-0010-A] [US-5360]", () => {
    expect(monthTotals(PALETTE, "Total", months(3), "en")).not.toHaveProperty("labelLayout");
    // happy-dom gives « 国 » its 10 px: a machine without a font for it cannot be played here.
    expect(monthTotals(PALETTE, "Total", months(24), "en")).toMatchObject({
      labelLayout: { hideOverlap: true },
      label: { lineHeight: 12, textMargin: [-2.5, 0] },
    });
  });

  it("are the labels of a series whose symbol has no size, which ECharts needs to draw them [US-5360]", () => {
    expect(monthTotals(PALETTE, "Total", months(6), "en")).toMatchObject({
      symbol: "circle",
      symbolSize: 0,
      // Under the pointer, a size of zero scaled up would be no number: nothing is scaled.
      emphasis: { scale: false },
    });
    // The halo keeps them readable across the line of a capacity, level as upright.
    for (const count of [1, 24]) {
      expect(monthTotals(PALETTE, "Total", months(count), "en").label).toMatchObject({
        textBorderColor: PALETTE.background,
        textBorderWidth: 2,
      });
    }
  });
});

describe("the tooltip of a month", () => {
  const tooltip = monthTooltip(PALETTE, "en", (hours) => `${hours} h`) as {
    formatter: (params: unknown) => string;
  };
  const row = (name: string, hours: string) => ({
    seriesName: name,
    marker: "",
    value: ["2027-12-01T00:00:00Z", hours],
  });

  it("lists the roles loaded that month alone, then the total of the server, without error on a role that has no load [WF-DEV-0070-A]", () => {
    expect(
      tooltip.formatter([
        row("Ingénieur électricien", "-"),
        row("Technicien de mise en service", "-"),
        row("Monteur câbleur", "1650.00"),
        row("Total", "1650.00"),
      ]),
    ).toBe(
      ["<b>December 2027</b>", "Monteur câbleur <b>1,650.00 h</b>", "Total <b>1,650.00 h</b>"].join(
        "<br/>",
      ),
    );
  });

  it("appends the lines a chart adds to its month, given the instant each series is read at [US-4700]", () => {
    const more = vi.fn((read: ReadonlyMap<string, string>) => [`at ${read.get("Total") ?? "?"}`]);
    const extended = monthTooltip(PALETTE, "en", (hours) => `${hours} h`, undefined, more) as {
      formatter: (params: unknown) => string;
    };
    expect(extended.formatter([row("Total", "1650.00")])).toBe(
      ["<b>December 2027</b>", "Total <b>1,650.00 h</b>", "at 2027-12-01T00:00:00Z"].join("<br/>"),
    );
    expect(more).toHaveBeenCalledTimes(1);
  });
});
