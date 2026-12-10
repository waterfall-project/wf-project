// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import type { NodeList, NodeSortColumn } from "./nodes";
import { breakdownItems, type WorkBreakdownReading } from "./planning-attachment";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// The mode of a task flipped in its cell, and the list of a cell wide enough to be read
// (US-4290, #5680): what each gesture sends to `updateTaskFacet`, which cells refuse it.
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
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// « Mise en service » is automatic and its mode editable; « Études », a summary, has its mode
// computed; « Pupitres opérateurs » is manual.
const nested = example("nodes_nested") as NodeList;
const planning = example("nodes_planning") as NodeList;
const breakdown = breakdownItems(example("work_breakdown") as WorkBreakdownReading);
const PREFERENCES = {
  hidden_columns: ["timelines", "gantt"],
  known_columns: PLANNING_GRID.columns.map((column) => column.key),
};

/** The index of a row of a list, by the label of its task. */
function rowOf(list: NodeList, label: string): number {
  return list.items.findIndex((node) => node.task?.label === label);
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** The grid of the planning over the nodes given, entered, with its undo. */
function grid(nodes: NodeList) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={PREFERENCES}
        undoable
        editable
        breakdown={breakdown}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index, and of a column, by its key. */
function cellAt(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** Give the focus to a cell of a column, as the cursor lands on it. */
async function focusCell(row: number, column: string): Promise<HTMLElement> {
  const cell = cellAt(row, column);
  await act(async () => {
    cell.focus();
    await Promise.resolve();
  });
  return cell;
}

/** The bodies of the writes of a task the grid sent. */
function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === TASK).map((call) => call.body);
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the mode of a task flipped in its cell", () => {
  it.each(["{Enter}", " ", "{F2}", "double click"])(
    "passes to the other mode on %s, opens no list, and the icon changes [US-4290]",
    async (gesture) => {
      const client = serve({ [TASK]: "task_mode_changed" });
      render(grid(nested));
      const cell = await focusCell(rowOf(nested, "Mise en service"), "scheduling_mode");
      expect(within(cell).getByRole("img", { name: "Automatique" })).toBeInTheDocument();
      if (gesture === "double click") {
        await userEvent.dblClick(cell);
      } else {
        await userEvent.keyboard(gesture);
      }
      expect(screen.queryByRole("combobox")).toBeNull();
      expect(await within(cell).findByRole("img", { name: "Manuel" })).toBeInTheDocument();
      expect(written(client)).toEqual([{ scheduling_mode: "manual", lock_version: 1 }]);
    },
  );

  it("names its mode by the tooltip and the accessible name of its icon [US-4290]", () => {
    serve({});
    render(grid(nested));
    const cell = cellAt(rowOf(nested, "Mise en service"), "scheduling_mode");
    const icon = within(cell).getByRole("img", { name: "Automatique" });
    expect(icon.querySelector("title")).toHaveTextContent("Automatique");
  });

  it("only selects the cell on a single click, writing nothing [US-4290]", async () => {
    const client = serve({ [TASK]: "task_mode_changed" });
    render(grid(nested));
    const cell = cellAt(rowOf(nested, "Mise en service"), "scheduling_mode");
    await userEvent.click(cell);
    expect(cell).toHaveFocus();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(written(client)).toEqual([]);
    expect(within(cell).getByRole("img", { name: "Automatique" })).toBeInTheDocument();
  });

  it("poses the manual mode on M and the automatic one on A, the mode it has already sending nothing [US-4290]", async () => {
    const client = serve({ [TASK]: ["task_mode_changed", "task_mode_changed"] });
    render(grid(planning));
    await focusCell(rowOf(planning, "Pupitres opérateurs"), "scheduling_mode");
    await userEvent.keyboard("m");
    expect(written(client)).toEqual([]);
    await userEvent.keyboard("A");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]).toMatchObject({ scheduling_mode: "automatic" });
    await focusCell(rowOf(planning, "Revue de conception"), "scheduling_mode");
    await userEvent.keyboard("M");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)[1]).toMatchObject({ scheduling_mode: "manual" });
  });

  it("does not flip a mode the server computes, which refuses it as an entry [US-4290]", async () => {
    const client = serve({ [TASK]: "task_mode_changed" });
    render(grid(planning));
    const cell = await focusCell(rowOf(planning, "Études"), "scheduling_mode");
    await userEvent.keyboard("{Enter}");
    await userEvent.dblClick(cell);
    await userEvent.keyboard("m");
    expect(written(client)).toEqual([]);
    expect(cell).toHaveAttribute("aria-readonly", "true");
  });

  it("is undone by the undo of the grid, which asks the server for the change it wrote [US-4290]", async () => {
    const client = serve({ [TASK]: "task_mode_changed", [UNDO]: "undo_task_renamed" });
    render(grid(nested));
    const cell = await focusCell(rowOf(nested, "Mise en service"), "scheduling_mode");
    await userEvent.keyboard("{Enter}");
    expect(await within(cell).findByRole("img", { name: "Manuel" })).toBeInTheDocument();
    await userEvent.keyboard("{Control>}z{/Control}");
    await vi.waitFor(() => {
      expect(client.calls.filter((call) => call.route === UNDO)).toHaveLength(1);
    });
  });

  it("opens the list of another column over the cells around it, wide enough to be read [US-4290]", async () => {
    serve({});
    render(grid(nested));
    await focusCell(rowOf(nested, "Mise en service"), "work_breakdown");
    await userEvent.keyboard("{F2}");
    const list = screen.getByRole("combobox");
    const box = list.closest("[data-slot='native-select-wrapper']")?.parentElement;
    expect(box).toHaveClass("absolute", "min-w-[max(100%,12rem)]");
    expect(list.closest("td")).toHaveClass("z-20", "overflow-visible");
  });
});
