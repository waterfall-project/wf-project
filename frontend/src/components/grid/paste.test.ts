// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { type GridConfig } from "./columns";
import { type CopiedSource } from "./copy";
import { fromProject, pasteShown, readBlock, widest } from "./paste";

describe("the block a spreadsheet copies", () => {
  it("is read as rows of cells, separated by tabs and line ends, the last one closing it", () => {
    expect(readBlock("Heures\t1\nMatériel\t24\n")).toEqual([
      ["Heures", "1"],
      ["Matériel", "24"],
    ]);
    expect(readBlock("a\tb\r\nc\td\r\n")).toEqual([
      ["a", "b"],
      ["c", "d"],
    ]);
    expect(readBlock("a\rb")).toEqual([["a"], ["b"]]);
  });

  it("keeps the empty cells, at the end of a row and on a row left blank", () => {
    expect(readBlock("Matériel\t\t24\t\n\nfin")).toEqual([
      ["Matériel", "", "24", ""],
      [""],
      ["fin"],
    ]);
  });

  it("reads a quoted cell, its tabs, line ends and doubled quotes within, as one", () => {
    expect(readBlock('"Câble ""5 m""\tgainé\nrouge"\t3\n')).toEqual([
      ['Câble "5 m"\tgainé\nrouge', "3"],
    ]);
  });

  it("keeps as it is a cell whose quotes do not enclose it", () => {
    expect(readBlock('Tube 5"\t"a"b\n')).toEqual([['Tube 5"', '"a"b']]);
  });

  it("reads a single cell copied alone", () => {
    expect(readBlock("Heures de câblage")).toEqual([["Heures de câblage"]]);
  });

  it("measures the width of a very tall block, which a spread would blow the stack on", () => {
    const tall = Array.from({ length: 200_000 }, (_, index) =>
      index === 137 ? ["a", "b"] : ["a"],
    );
    expect(widest(tall)).toBe(2);
    expect(widest([])).toBe(0);
  });
});

describe("what the grid tells the server a block is pasted on", () => {
  interface Row {
    readonly id: string;
    readonly removed?: true;
  }
  const config = {
    columns: [
      { key: "label", contract: "label" },
      { key: "mark" },
      { key: "quantity", contract: "quantity" },
    ],
    difference: (row: Row) => (row.removed === true ? "removed" : null),
  } as unknown as GridConfig<Row, string, unknown>;
  const rows: Row[] = [{ id: "a" }, { id: "b" }, { id: "c" }, { id: "d" }, { id: "e" }];
  const grid = (shown: readonly Row[], partial = false) => ({
    config,
    columns: ["label", "mark", "quantity"],
    heading: (column: { readonly key: string }) => `En-tête ${column.key}`,
    rows: shown,
    partial,
  });

  it("lists its columns in their order with their header, none for a mark [WF-IHM-0050-A]", () => {
    expect(pasteShown(grid(rows), 0, 1).columns).toEqual([
      { column: "label", header: "En-tête label" },
      { column: "quantity", header: "En-tête quantity" },
    ]);
  });

  it("lists the rows shown from the active one, as many as the block has rows [US-3950]", () => {
    expect(pasteShown(grid(rows), 1, 2).rows.map((row) => row.id)).toEqual(["b", "c"]);
    expect(pasteShown(grid(rows), 3, 5).rows.map((row) => row.id)).toEqual(["d", "e"]);
  });

  it("lists a row a differential removes without counting it in the height [#5633] [WF-IHM-0050-A]", () => {
    const removed: Row[] = [{ id: "a" }, { id: "x", removed: true }, { id: "b" }, { id: "c" }];
    expect(pasteShown(grid(removed), 0, 2).rows.map((row) => row.id)).toEqual(["a", "x", "b"]);
    expect(pasteShown(grid(removed), 0, 3).rows.map((row) => row.id)).toEqual(["a", "x", "b", "c"]);
  });

  it("says whether the reading is partial [US-3950]", () => {
    expect(pasteShown(grid(rows, true), 0, 1).partial).toBe(true);
    expect(pasteShown(grid(rows), 0, 1).partial).toBe(false);
  });
});

describe("the source of rows copied from a grid", () => {
  const copied: CopiedSource = {
    project: "p1",
    source: { revision_id: "r", structure_id: "s", node_ids: ["n"] },
  };

  it("is the project's own only when the grid names a project and it is the same [WF-IHM-0180-A] [US-3990]", () => {
    expect(fromProject(copied, "p1")).toBe(true);
    expect(fromProject(copied, "p2")).toBe(false);
    expect(fromProject(undefined, "p1")).toBe(false);
  });

  it("is not the project's own when the grid has no project to copy within, so it is foreign [WF-IHM-0180-A] [US-3990]", () => {
    expect(fromProject(copied, undefined)).toBe(false);
  });
});
