// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { allShown } from "@/test/grid-preferences";
import { menuItemIn } from "@/test/menu";
import { browserOffline } from "@/test/offline";
import { APPLY, bodies, PREVIEW } from "@/test/paste-grid";

import type { NodeList, NodeSortColumn } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// [US-4000]: « Dupliquer » in the grid of the planning, from the menu of a task and by Ctrl+D.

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

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({
    [PREVIEW]: "paste_plan_inserting_reordered",
    [APPLY]: "paste_applied",
  });
  server.client = client;
  return client;
}

/** The planning, entered, in French. */
function renderPlanning() {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={planning}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{}}
        query={NO_QUERY}
        preferences={allShown(PLANNING_GRID.columns)}
        editable
      />
    </NextIntlClientProvider>,
  );
}

/** The label cell of a row of the page. */
function labelOf(row: number): HTMLElement {
  const found = screen
    .getByRole("treegrid", { hidden: true })
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="label"]`);
  if (found === null) {
    throw new Error(`no label in the row ${row.toString()}`);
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

describe("« Dupliquer » in the planning", () => {
  it("copies a task by its menu, as a paste in inserting of its own node [US-4000]", async () => {
    const client = serve();
    renderPlanning();
    fireEvent.contextMenu(labelOf(0), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).queryByRole("menuitem", { name: "Dupliquer la ligne" })).toBeNull();
    await userEvent.click(await menuItemIn(menu, "Dupliquer"));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      mode: "insert",
      target_node_id: planning.items[0]?.node_id,
      source: { structure_id: STRUCTURE.structure_id, node_ids: [planning.items[0]?.node_id] },
    });
  });

  it("copies a task by Ctrl+D on the active cell [US-4000]", async () => {
    const client = serve();
    renderPlanning();
    await userEvent.click(labelOf(0));
    const taken = !fireEvent.keyDown(labelOf(0), { key: "d", ctrlKey: true });
    expect(taken).toBe(true);
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      target_node_id: planning.items[0]?.node_id,
    });
  });
});
