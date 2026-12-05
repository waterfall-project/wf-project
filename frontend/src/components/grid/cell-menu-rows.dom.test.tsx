// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";
import { forgetEntry } from "./structure-entry";

// The menu of a cell of the estimate when a reading anew moves its rows, as `structure-gestures`
// does for the gestures themselves (kept apart: that file is at the limit of a source).
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const DELETE =
  "DELETE /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}" as const;
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
const LINE = estimate.items.findIndex(
  (each) => (each.task?.label ?? each.estimate_line?.label) === "Raccordement des borniers",
);

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** The grid of the estimate, entered, in French, over some nodes. */
function estimateGrid(nodes: NodeList = estimate) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={NO_QUERY}
        filters={{}}
        preferences={undefined}
      />
    </NextIntlClientProvider>
  );
}

/** The estimate without a row, as a reading anew that removed it answers. */
function without(row: number) {
  return estimateGrid({ ...estimate, items: estimate.items.filter((_, index) => index !== row) });
}

/** The cell of a row and a column. */
function cellOf(row: number, column: string): HTMLElement {
  const cell = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (cell === null) {
    throw new Error(`no ${column} for the row ${row.toString()}`);
  }
  return cell;
}

/** Open the menu of the cell of a row's label, by a right click. */
async function openMenu(row: number): Promise<HTMLElement> {
  const cell = cellOf(row, "label");
  fireEvent.contextMenu(cell, { clientX: 300, clientY: 200 });
  return screen.findByRole("menu", { name: "Menu de la cellule" });
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  forgetEntry();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the menu of a cell, read anew while it is open", () => {
  it("acts on the row it opened on, not on the one that took its index, when a row above it is gone [US-3910]", async () => {
    const client = serve({ [DELETE]: "node_deleted" });
    const view = render(estimateGrid());
    const menu = await openMenu(LINE);
    // The row before the line goes, as a reading anew answers while the menu stays open: the index
    // the menu opened on is now that of the row after the line.
    await act(async () => {
      view.rerender(without(LINE - 1));
      await Promise.resolve();
    });
    expect(menu).toBeVisible();
    await userEvent.click(await menuItemIn(menu, "Supprimer"));
    expect(client.calls.map((call) => [call.route, call.path.split("/").at(-1)])).toEqual([
      [DELETE, estimate.items[LINE]?.node_id],
    ]);
  });

  it("closes when the row it opened on is gone, and stays closed when a row comes back [US-3910]", async () => {
    const client = serve({ [DELETE]: "node_deleted" });
    const view = render(estimateGrid());
    await openMenu(LINE);
    await act(async () => {
      view.rerender(without(LINE));
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    });
    await act(async () => {
      view.rerender(estimateGrid());
      await Promise.resolve();
    });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(client.calls).toEqual([]);
  });

  it("stays open on a reading anew that keeps its row [US-3910]", async () => {
    serve({});
    const view = render(estimateGrid());
    await openMenu(LINE);
    await act(async () => {
      view.rerender(estimateGrid());
      await Promise.resolve();
    });
    expect(screen.getByRole("menu", { name: "Menu de la cellule" })).toBeVisible();
  });

  it("acts on the row it opened on from another column, opened by Shift+F10, when a row above it is gone [US-3910]", async () => {
    const client = serve({ [DELETE]: "node_deleted" });
    const view = render(estimateGrid());
    const column = [
      ...screen
        .getByRole("treegrid")
        .querySelectorAll<HTMLElement>(`td[data-row="${LINE.toString()}"]`),
    ]
      .map((each) => each.dataset.column)
      .find((each) => each !== undefined && each !== "label");
    expect(column).toBeDefined();
    await userEvent.click(cellOf(LINE, column ?? ""));
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
    await act(async () => {
      view.rerender(without(LINE - 1));
      await Promise.resolve();
    });
    expect(menu).toBeVisible();
    await userEvent.click(await menuItemIn(menu, "Supprimer"));
    expect(client.calls.map((call) => [call.route, call.path.split("/").at(-1)])).toEqual([
      [DELETE, estimate.items[LINE]?.node_id],
    ]);
  });
});
