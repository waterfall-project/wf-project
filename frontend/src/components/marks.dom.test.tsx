// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { ComputedAmount } from "./computed-amount";
import { ComputedMark } from "./computed-mark";
import { ConflictMark, SchedulingModeCell } from "./grid/planning-cells";
import type { PlanningNode } from "./grid/planning";
import { OriginMark, OriginRisksProvider } from "./grid/origin-mark";
import { Signal } from "./signal/signal";

/** Render a mark in the English interface. */
function renderMark(mark: React.ReactNode) {
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      {mark}
    </NextIntlClientProvider>,
  );
}

describe("the marks and icons of state of the screens", () => {
  it("names Σ for assistive technologies and for the pointer [US-3780]", () => {
    renderMark(<ComputedMark />);
    const mark = screen.getByRole("img", { name: "Computed" });
    expect(mark.parentElement?.getAttribute("title")).toBe("Computed");
  });

  it("marks a computed amount by the same Σ [US-3780]", () => {
    renderMark(<ComputedAmount amount="12.50" />);
    expect(screen.getByRole("img", { name: "Computed" }).parentElement?.title).toBe("Computed");
  });

  it("names the bolt of a row a risk occurred merged, in a tooltip too [US-3780]", () => {
    renderMark(
      <OriginRisksProvider names={{ r1: "Late delivery" }}>
        <OriginMark node={{ origin_risk_id: "r1" }} />
      </OriginRisksProvider>,
    );
    const name = "Came of the occurrence of the risk “Late delivery”";
    expect(screen.getByRole("img", { name }).parentElement?.title).toBe(name);
  });

  it.each(["nominal", "watch", "alert"] as const)(
    "names the icon of the zone %s, for the pointer too [US-3780]",
    (zone) => {
      renderMark(<Signal zone={zone} variant="icon" />);
      const mark = screen.getByRole("img");
      expect(mark.getAttribute("aria-label")).not.toBe("");
      expect(mark.getAttribute("title")).toBe(mark.getAttribute("aria-label"));
    },
  );

  it.each([
    ["automatic", "Automatic"],
    ["manual", "Manual"],
  ] as const)(
    "names the icon of the scheduling mode %s, for the pointer too [US-3780]",
    (mode, name) => {
      renderMark(<SchedulingModeCell node={{ task: { scheduling_mode: mode } } as PlanningNode} />);
      const mark = screen.getByRole("img", { name });
      expect(mark.querySelector("title")?.textContent).toBe(name);
    },
  );

  it("names the triangle of a link in conflict, for the pointer too [US-3780]", () => {
    const [a, b] = ["a", "b"];
    renderMark(
      <ConflictMark
        node={
          {
            node_id: b,
            row_number: 5,
            predecessors: [{ predecessor_node_id: a, predecessor_row_number: 4 }],
            task: {
              link_conflicts: [
                {
                  predecessor_node_id: a,
                  successor_node_id: b,
                  manual_node_id: b,
                  link_type: "finish_to_start",
                },
              ],
            },
          } as unknown as PlanningNode
        }
      />,
    );
    const mark = screen.getByRole("img");
    const name = mark.getAttribute("aria-label") ?? "";
    expect(name).not.toBe("");
    expect(mark.querySelector("title")?.textContent).toBe(name);
  });
});
