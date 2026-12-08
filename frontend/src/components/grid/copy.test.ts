// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import { type GridColumn, type GridConfig } from "./columns";
import { cellText, copiedBlock, tabbed } from "./copy";
import type { NodeList, NodeSortColumn, NodeTotals } from "./nodes";
import { type PlanningNode, planningGrid } from "./planning";
import { readBlock } from "./paste";

/** A row of a grid, one value by column. */
type Row = Readonly<Record<string, string | null>>;

/** A column of a format, reading the value of its key. */
function column(
  key: string,
  format: GridColumn<Row, string, unknown>["format"],
): GridColumn<Row, string, unknown> {
  return {
    key,
    label: "label",
    format,
    width: 80,
    contract: key,
    value: (row: Row) => row[key] ?? null,
  };
}

describe("the text a copy writes of a cell", () => {
  it("is the value as the cell shows it and one types it, without the symbol of a currency [US-3980]", () => {
    const row: Row = {
      amount: "1234567.50",
      quantity: "-2.5",
      share: "0.125",
      day: "2026-12-05",
      label: "Câblage",
      none: null,
    };
    // A number with the separator of the language and none of thousands: a spreadsheet set to the
    // language reads it as a number, and a paste as the same text typed.
    expect(cellText(column("amount", "money"), row, "fr")).toBe("1234567,50");
    expect(cellText(column("amount", "money"), row, "en")).toBe("1234567.50");
    expect(cellText(column("quantity", "decimal"), row, "fr")).toBe("-2,5");
    expect(cellText(column("share", "percent"), row, "fr")).toBe("12,5%");
    expect(cellText(column("day", "date"), row, "fr")).toBe("05/12/2026");
    expect(cellText(column("label", "text"), row, "fr")).toBe("Câblage");
    expect(cellText(column("none", "money"), row, "fr")).toBe("");
  });

  it("is the column's own where it renders more than its value [US-3980]", () => {
    const own = { ...column("mode", "text"), text: () => "Automatique" };
    expect(cellText(own, { mode: "automatic" }, "fr")).toBe("Automatique");
  });
});

describe("the block of rows copied", () => {
  const config = {
    columns: [column("label", "text"), { ...column("mark", "text"), contract: undefined }],
  } as unknown as GridConfig<Row, string, unknown>;
  const grid = {
    config: {
      ...config,
      columns: [...config.columns, column("quantity", "decimal")],
    },
    columns: ["quantity", "mark", "label"],
    heading: (shown: { readonly key: string }) => `En-tête ${shown.key}`,
    locale: "fr" as const,
  };

  it("holds the columns shown the contract names, in their order on the screen, under their headers, then the rows in the order given [WF-IHM-0180-A]", () => {
    const rows: Row[] = [
      { label: "B", quantity: "2" },
      { label: "A", quantity: "1.5" },
    ];
    expect(copiedBlock(grid, rows)).toEqual([
      ["En-tête quantity", "En-tête label"],
      ["2", "B"],
      ["1,5", "A"],
    ]);
  });

  it("is read back as it was written, its cells with tabs, line ends and quotes kept whole [US-3980]", () => {
    const block = [
      ["Libellé", "Qté"],
      ['Câble "5 m"\tgainé\nrouge', "3"],
      ["", "1,5"],
    ];
    expect(tabbed(block)).toBe('Libellé\tQté\n"Câble ""5 m""\tgainé\nrouge"\t3\n\t1,5\n');
    expect(readBlock(tabbed(block))).toEqual(block);
  });
});

describe("the cells of a task a copy writes as the planning shows them", () => {
  const nodes = (example("nodes") as NodeList).items as PlanningNode[];
  const texted = planningGrid(undefined, [], {
    mode: (mode) => (mode === "automatic" ? "Automatique" : "Manuel"),
    duration: ({ value, unit }) => `${value} ${unit}`,
    predecessors: (value) => `liens ${value}`,
  });
  /** A column of the planning, by its key. */
  const at = (key: string): GridColumn<PlanningNode, NodeSortColumn, NodeTotals> => {
    const found = texted.columns.find((each) => each.key === key);
    if (found === undefined) {
      throw new Error(`no column ${key}`);
    }
    return found;
  };
  const task = nodes.find((node) => node.task != null);

  it("names the mode, writes the duration with its unit, and leaves the other columns as they are [US-3980]", () => {
    expect(task).toBeDefined();
    if (task?.task == null) {
      return;
    }
    expect(cellText(at("scheduling_mode"), task, "fr")).toBe(
      task.task.scheduling_mode === "automatic" ? "Automatique" : "Manuel",
    );
    expect(cellText(at("duration"), task, "fr")).toBe(
      `${task.task.duration.value} ${task.task.duration.unit}`,
    );
    expect(at("label").text).toBeUndefined();
  });

  it("writes nothing of a task for a row that has none [US-3980]", () => {
    const line = { ...task, task: null } as unknown as PlanningNode;
    expect(cellText(at("duration"), line, "fr")).toBe("");
    expect(cellText(at("predecessors"), line, "fr")).toBe("");
  });
});
