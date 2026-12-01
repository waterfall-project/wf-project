// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import { endBeside, placed, rankOf } from "./breakdown-moves";
import { type BreakdownRow, breakdownRows, type WorkBreakdown } from "./settings-grids";

// The moves of an element of the work breakdown (US-3700, WF-PLA-0170-A): the witness holds a work
// package, two order items — the first with a deliverable, the second with another — and a second
// work package with one order item.
const SAVED = example("work_breakdown_saved") as WorkBreakdown;
const FROM: WorkBreakdown = {
  ...SAVED,
  work_packages: [
    ...SAVED.work_packages,
    {
      work_package_id: "01926f3a-7c00-7000-8000-000000000721",
      label: "Lot 2",
      is_match: true,
      attached_task: null,
      order_items: [
        {
          order_item_id: "01926f3a-7c00-7000-8000-000000000722",
          label: "Poste 2.1",
          is_match: true,
          attached_task: null,
          deliverables: [],
        },
      ],
    },
  ],
};
/** A value the witness holds, or the failure of the test. */
function defined<T>(value: T | undefined): T {
  if (value === undefined) {
    throw new Error("the witness lacks it");
  }
  return value;
}
const ROWS = breakdownRows(FROM);

/** An order item that the grid hides, as a reading holds it. */
function hiddenItem() {
  return {
    order_item_id: "",
    label: "Poste caché",
    is_match: false,
    attached_task: null,
    deliverables: [],
  };
}

/** The row of the witness with a label. */
function rowNamed(label: string): BreakdownRow {
  const found = ROWS.find((row) => row.label === label);
  if (found === undefined) {
    throw new Error(`no row ${label}`);
  }
  return found;
}
const LOT_1 = rowNamed("Lot 1");
const LOT_2 = rowNamed("Lot 2");
const ITEM_1 = rowNamed("Poste 1.1");
const ITEM_2 = rowNamed("Poste 1.2");
const OTHER_ITEM = rowNamed("Poste 2.1");
const DELIVERABLE = rowNamed("Procès-verbal de réception usine des armoires");

/** The labels of an order of what is sent: each work package, with its order items under it. */
function order(sent: ReturnType<typeof placed>): string[][] {
  return (sent?.work_packages ?? []).map((lot) => [
    lot.label,
    ...lot.order_items.map((item) => `${item.label}:${String(item.deliverables.length)}`),
  ]);
}

describe("the moves of the work breakdown", () => {
  it("takes a rank among the siblings shown, passing the hidden ones, which keep their places [US-3700]", () => {
    // Lot 1 holds Poste 1.1, Poste 1.2; Lot 2 hides nothing. Hide Poste 1.1 from the grid.
    const shown = new Map(ROWS.filter((row) => row !== ITEM_1).map((row) => [row.id, row]));
    expect(rankOf(FROM, ITEM_2, shown)).toEqual({ first: true, last: true });
    expect(placed(FROM, 2, ITEM_2, { kind: "rank", by: -1 }, shown)).toBeUndefined();
    // Poste 1.1 hidden between two shown siblings: the rank passes it.
    const lot = defined(FROM.work_packages[0]);
    const hidden = { ...hiddenItem(), order_item_id: "01926f3a-7c00-7000-8000-000000000730" };
    const whole: WorkBreakdown = {
      ...FROM,
      work_packages: [
        {
          ...lot,
          order_items: [defined(lot.order_items[0]), hidden, defined(lot.order_items[1])],
        },
        ...FROM.work_packages.slice(1),
      ],
    };
    const visible = new Map(ROWS.map((row) => [row.id, row]));
    expect(rankOf(whole, ITEM_1, visible)).toEqual({ first: true, last: false });
    const down = placed(whole, 2, ITEM_1, { kind: "rank", by: 1 }, visible);
    expect(order(down)[0]).toEqual(["Lot 1", "Poste caché:0", "Poste 1.2:1", "Poste 1.1:1"]);
    const up = placed(whole, 2, ITEM_2, { kind: "rank", by: -1 }, visible);
    expect(order(up)[0]).toEqual(["Lot 1", "Poste 1.2:1", "Poste 1.1:1", "Poste caché:0"]);
  });

  it("moves an element by a rank among its siblings, keeping the identifiers and carrying the counter read [US-3700]", () => {
    const sent = placed(FROM, 7, ITEM_2, { kind: "rank", by: -1 });
    expect(order(sent)).toEqual([
      ["Lot 1", "Poste 1.2:1", "Poste 1.1:1"],
      ["Lot 2", "Poste 2.1:0"],
    ]);
    expect(sent?.lock_version).toBe(7);
    expect(sent?.work_packages[0]?.work_package_id).toBe(LOT_1.id);
    expect(sent?.work_packages[0]?.order_items[0]?.order_item_id).toBe(ITEM_2.id);
    // The marks of the reading are not written.
    expect(JSON.stringify(sent)).not.toContain("is_match");
    expect(JSON.stringify(sent)).not.toContain("attached_task");
  });

  it("moves nothing past the end of its siblings [US-3700]", () => {
    expect(placed(FROM, 2, ITEM_1, { kind: "rank", by: -1 })).toBeUndefined();
    expect(placed(FROM, 2, ITEM_2, { kind: "rank", by: 1 })).toBeUndefined();
    expect(rankOf(FROM, ITEM_1)).toEqual({ first: true, last: false });
    expect(rankOf(FROM, ITEM_2)).toEqual({ first: false, last: true });
    expect(rankOf(FROM, OTHER_ITEM)).toEqual({ first: true, last: true });
  });

  it("puts an element before or after a sibling of its own parent, and leaves the order alone where nothing changes [US-3700]", () => {
    const before = placed(FROM, 2, LOT_2, { kind: "beside", target: LOT_1, place: "before" });
    expect(order(before)).toEqual([
      ["Lot 2", "Poste 2.1:0"],
      ["Lot 1", "Poste 1.1:1", "Poste 1.2:1"],
    ]);
    const after = placed(FROM, 2, ITEM_1, { kind: "beside", target: ITEM_2, place: "after" });
    expect(order(after)[0]).toEqual(["Lot 1", "Poste 1.2:1", "Poste 1.1:1"]);
    expect(
      placed(FROM, 2, ITEM_1, { kind: "beside", target: ITEM_2, place: "before" }),
    ).toBeUndefined();
    expect(
      placed(FROM, 2, ITEM_1, { kind: "beside", target: ITEM_1, place: "after" }),
    ).toBeUndefined();
  });

  it("puts an element under one of the level just above, with what it holds, last — never beside another level [WF-PLA-0170-A]", () => {
    const under = placed(FROM, 2, ITEM_2, { kind: "under", target: LOT_2 });
    expect(order(under)).toEqual([
      ["Lot 1", "Poste 1.1:1"],
      ["Lot 2", "Poste 2.1:0", "Poste 1.2:1"],
    ]);
    expect(under?.work_packages[1]?.order_items[1]?.order_item_id).toBe(ITEM_2.id);
    const deliverable = placed(FROM, 2, DELIVERABLE, { kind: "under", target: ITEM_2 });
    expect(order(deliverable)[0]).toEqual(["Lot 1", "Poste 1.1:0", "Poste 1.2:2"]);
    // A level apart: a lot under a lot, an order item under an order item, a deliverable under a
    // lot, a lot beside an order item.
    expect(placed(FROM, 2, LOT_1, { kind: "under", target: LOT_2 })).toBeUndefined();
    expect(placed(FROM, 2, ITEM_1, { kind: "under", target: ITEM_2 })).toBeUndefined();
    expect(placed(FROM, 2, DELIVERABLE, { kind: "under", target: LOT_2 })).toBeUndefined();
    expect(
      placed(FROM, 2, LOT_1, { kind: "beside", target: ITEM_1, place: "before" }),
    ).toBeUndefined();
    expect(
      placed(FROM, 2, ITEM_1, { kind: "beside", target: OTHER_ITEM, place: "before" }),
    ).toBeUndefined();
  });

  it("goes last among its siblings under its own parent, nothing where it already is [US-3700]", () => {
    expect(order(placed(FROM, 2, ITEM_1, { kind: "under", target: LOT_1 }))[0]).toEqual([
      "Lot 1",
      "Poste 1.2:1",
      "Poste 1.1:1",
    ]);
    expect(placed(FROM, 2, ITEM_2, { kind: "under", target: LOT_1 })).toBeUndefined();
  });

  it("sends nothing for an element the reading does not hold [US-3700]", () => {
    const gone: BreakdownRow = { ...ITEM_1, id: "01926f3a-7c00-7000-8000-000000000999" };
    expect(placed(FROM, 2, gone, { kind: "rank", by: 1 })).toBeUndefined();
    expect(placed(FROM, 2, ITEM_1, { kind: "under", target: { ...LOT_2, id: gone.id } })).toBe(
      undefined,
    );
    expect(rankOf(FROM, gone)).toBeUndefined();
  });

  it("names the row the grid shows as the sibling a drop at the foot of a list goes after [US-3700]", () => {
    // The rows shown are copies, with a mark the target does not carry: the sibling is theirs.
    const shown = new Map(
      ROWS.map((row) => [row.id, { ...row, label: `${row.label} (affichée)` }]),
    );
    const beside = endBeside(FROM, ITEM_1, LOT_2, "before", shown);
    expect(beside).toBe(shown.get(ITEM_2.id));
    expect(beside?.label).toBe("Poste 1.2 (affichée)");
  });
});
