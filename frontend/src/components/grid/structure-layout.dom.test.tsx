// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import { forgetEntry } from "./structure-entry";

// The layout of the gestures a grid gives (US-3670): the keys of Insert, the main button of the
// bar, the keys the menu shows — the estimate leads with lines, the planning with the tasks.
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
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
const planning = example("nodes_planning") as NodeList;
const TASK = estimate.items.findIndex((node) => node.task?.label === "Câblage des armoires");

/** The grid of the estimate, entered, in French. */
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

/** The grid of the planning, entered. */
function planningGrid() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={planning}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={undefined}
        undoable
        editable
      />
    </NextIntlClientProvider>
  );
}

/** The cell of the label of the row at an index. */
function labelAt(row: number): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="label"]`);
  if (found === null) {
    throw new Error(`no label for the row ${row.toString()}`);
  }
  return found;
}

/** Make a row the active one, as a click on its label does. */
async function activate(row: number): Promise<void> {
  const cell = labelAt(row);
  await act(async () => {
    cell.focus();
    await Promise.resolve();
  });
}

/** Open the menu of the cell of a row's label, by a right click. */
async function openMenu(row: number): Promise<HTMLElement> {
  fireEvent.contextMenu(labelAt(row), { clientX: 300, clientY: 200 });
  return screen.findByRole("menu", { name: "Menu de la cellule" });
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  forgetEntry();
  server.client = fakeClient({});
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

describe("the layout of the gestures a grid gives", () => {
  it("inserts a line on Insert on a task of the estimate, and the task below on Ctrl+Insert [US-3670]", async () => {
    render(estimateGrid());
    await activate(TASK);
    await userEvent.keyboard("{Insert}");
    expect(screen.getByRole("dialog", { name: "Insérer une ligne" })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    await userEvent.keyboard("{Control>}{Insert}{/Control}");
    expect(screen.getByRole("dialog", { name: "Insérer au-dessous" })).toBeInTheDocument();
  });

  it("does nothing on Insert on a summary or a milestone of the estimate, which take no line [US-3670]", async () => {
    const client = fakeClient({});
    server.client = client;
    render(estimateGrid());
    for (const label of ["Poste de commande", "Réception usine"]) {
      const at = estimate.items.findIndex((node) => node.task?.label === label);
      await activate(at);
      await userEvent.keyboard("{Insert}");
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      expect(labelAt(at)).toHaveFocus();
    }
    expect(client.calls.filter((call) => !call.route.startsWith("GET "))).toEqual([]);
  });

  it("keeps Insert for the task below in the planning [US-3670]", async () => {
    render(planningGrid());
    await activate(0);
    await userEvent.keyboard("{Insert}");
    expect(screen.getByRole("dialog", { name: "Insérer au-dessous" })).toBeInTheDocument();
  });

  it("shows the keys of the gestures as the grid gives them: Insert for the line, Ctrl+Insert for the task below [US-3670]", async () => {
    render(estimateGrid());
    const menu = await openMenu(TASK);
    expect(await menuItemIn(menu, "Insérer une ligne")).toHaveAttribute(
      "aria-keyshortcuts",
      "Insert",
    );
    expect(await menuItemIn(menu, "Insérer au-dessous")).toHaveAttribute(
      "aria-keyshortcuts",
      "Control+Insert",
    );
  });

  it("makes the main button of the bar « Insérer une ligne » on a task of the estimate, and the first task from no row [US-3670]", async () => {
    const empty = render(estimateGrid(example("nodes_empty") as NodeList));
    expect(screen.getByRole("button", { name: "Insérer une tâche" })).toBeInTheDocument();
    empty.unmount();
    render(estimateGrid());
    await activate(TASK);
    expect(screen.queryByRole("button", { name: "Insérer une tâche" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Insérer une ligne" }));
    expect(screen.getByRole("dialog", { name: "Insérer une ligne" })).toBeInTheDocument();
  });

  it("offers no line button in the bar of the planning on a row [US-3670]", async () => {
    render(planningGrid());
    await activate(0);
    expect(screen.queryByRole("button", { name: "Insérer une ligne" })).not.toBeInTheDocument();
  });
});
