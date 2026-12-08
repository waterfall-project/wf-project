// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";
import { allShown } from "@/test/grid-preferences";
import { browserOffline } from "@/test/offline";

import { ROW_NUMBER_KEY } from "./columns";
import type { NodeList, NodeSortColumn } from "./nodes";
import { readBlock } from "./paste";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const planning = example("nodes_planning") as NodeList;
// The columns of the planning, all shown but the timelines, hidden by default as the others are.
const SHOWN_NOW = { ...allShown(PLANNING_GRID.columns), hidden_columns: ["timelines"] };

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid", { hidden: true })
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});
beforeEach(browserOffline);

afterEach(() => {
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

describe("rows copied from the grid of the planning by Ctrl+C", () => {
  it("carry the columns shown under their headers, the mode and the duration with its unit, for a spreadsheet [WF-IHM-0180-A]", () => {
    server.client = fakeClient({});
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PlanningGrid
          nodes={planning}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{}}
          query={NO_QUERY}
          preferences={SHOWN_NOW}
        />
      </NextIntlClientProvider>,
    );
    fireEvent.click(cell(0, ROW_NUMBER_KEY));
    fireEvent.click(cell(1, ROW_NUMBER_KEY), { shiftKey: true });
    const target = cell(0, "label");
    target.focus();
    const data = new DataTransfer();
    const taken = !fireEvent.copy(target, { clipboardData: data });
    expect(taken).toBe(true);
    const block = readBlock(data.getData("text/plain"));
    // The headers, then the rows selected in the order shown: the mode written in words, the
    // duration with the suffix of its unit, as a spreadsheet set to the language reads them.
    const [headers = [], ...rows] = block;
    expect(headers.slice(0, 3)).toEqual(["Mode de planification", "Libellé", "Durée"]);
    expect(rows.map((row) => row.slice(0, 3))).toEqual([
      ["Automatique", "Études", "40\u00A0j"],
      ["Automatique", "Études de détail", "30\u00A0j"],
    ]);
    expect(rows.every((row) => row.length === headers.length)).toBe(true);
  });
});
