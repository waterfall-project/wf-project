// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { ComputedAmount } from "./computed-amount";
import { ComputedMark } from "./computed-mark";
import { BaseMark } from "./grid/base-mark";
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
  it("names Σ for assistive technologies, and tells it in a tooltip, not a native title [US-3780]", async () => {
    renderMark(<ComputedMark />);
    const mark = screen.getByRole("img", { name: "Computed" });
    expect(mark.parentElement).not.toHaveAttribute("title");
    await userEvent.hover(mark);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Computed");
  });

  it("marks a computed amount by the same Σ [US-3780]", async () => {
    renderMark(<ComputedAmount amount="12.50" />);
    await userEvent.hover(screen.getByRole("img", { name: "Computed" }));
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Computed");
  });

  it("names the bolt of a row a risk occurred merged, in a tooltip too [US-3780]", async () => {
    renderMark(
      <OriginRisksProvider names={{ r1: "Late delivery" }}>
        <OriginMark node={{ origin_risk_id: "r1" }} />
      </OriginRisksProvider>,
    );
    const name = "Came of the occurrence of the risk “Late delivery”";
    const mark = screen.getByRole("img", { name });
    expect(mark.parentElement).not.toHaveAttribute("title");
    await userEvent.hover(mark);
    expect(await screen.findByRole("tooltip")).toHaveTextContent(name);
  });

  it.each([
    ["Σ of a computed value", <ComputedMark key="sigma" />, "Computed"],
    [
      "the bolt of a row a risk came of",
      <OriginRisksProvider key="bolt" names={{ r1: "Late delivery" }}>
        <OriginMark node={{ origin_risk_id: "r1" }} />
      </OriginRisksProvider>,
      "Came of the occurrence of the risk “Late delivery”",
    ],
  ])(
    "tells %s in a tooltip the focus of its cell opens, and the pointer, Escape dismissing it [US-3140] [WF-IHM-0030-A] (#5561)",
    async (_name, mark, text) => {
      renderMark(
        <table>
          <tbody>
            <tr>
              <td tabIndex={-1}>{mark}</td>
              <td tabIndex={-1}>other</td>
            </tr>
          </tbody>
        </table>,
      );
      const [cell, other] = screen.getAllByRole("cell");
      expect(screen.queryByRole("tooltip")).toBeNull();
      // The keyboard reaches the cell, never the mark: its text is reached with it.
      cell?.focus();
      const tip = await screen.findByRole("tooltip");
      expect(tip).toHaveTextContent(text);
      expect(screen.getByRole("img", { name: text })).toHaveAccessibleDescription(text);
      await userEvent.keyboard("{Escape}");
      await waitFor(() => {
        expect(screen.queryByRole("tooltip")).toBeNull();
      });
      // Left, and reached again: told again.
      other?.focus();
      cell?.focus();
      expect(await screen.findByRole("tooltip")).toHaveTextContent(text);
      other?.focus();
      await waitFor(() => {
        expect(screen.queryByRole("tooltip")).toBeNull();
      });
    },
  );

  it("dismisses one tooltip of a focus at each Escape, the last opened first: Σ of a computed cell and the base of its difference [US-4370] [WF-IHM-0030-A] (#5773)", async () => {
    renderMark(
      <table>
        <tbody>
          <tr>
            <td tabIndex={-1}>
              <BaseMark base="15/04/2026">
                <ComputedMark />
              </BaseMark>
            </td>
            <td tabIndex={-1}>other</td>
          </tr>
        </tbody>
      </table>,
    );
    const [cell, other] = screen.getAllByRole("cell");
    cell?.focus();
    await waitFor(() => {
      expect(screen.getAllByRole("tooltip")).toHaveLength(2);
    });
    const texts = () => screen.queryAllByRole("tooltip").map((tip) => tip.textContent);
    expect(texts()).toEqual(expect.arrayContaining(["Computed", expect.stringMatching(/15\/04/)]));
    // The first Escape takes the last opened, and only it.
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.getAllByRole("tooltip")).toHaveLength(1);
    });
    // Σ goes first, whatever the order in which the two listeners of the cell open them.
    expect(texts()).toEqual(["Base: 15/04/2026"]);
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("tooltip")).toBeNull();
    });
    expect(cell).toHaveFocus();
    // Left and reached again: both are told again.
    other?.focus();
    cell?.focus();
    await waitFor(() => {
      expect(screen.getAllByRole("tooltip")).toHaveLength(2);
    });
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
