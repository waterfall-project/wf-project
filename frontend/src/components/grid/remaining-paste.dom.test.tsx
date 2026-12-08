// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { menuItemIn, queryMenuItemIn } from "@/test/menu";
import { browserOffline } from "@/test/offline";
import { APPLY, bodies, PREVIEW } from "@/test/paste-grid";
import { entryReference } from "@/test/reference";

import type { NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";
import { RemainingGrid } from "./remaining-grid";

// [US-4010]: the grid of the remaining to commit pastes the remainings of the lines shown, copies
// its rows with the columns shown, and duplicates a line, by the structure and the service.

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/remaining",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
// The line of labour of the task started « Câblage des armoires ».
const LABOUR = 2;

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({
    [PREVIEW]: "paste_plan_inserting_reordered",
    [APPLY]: "paste_applied",
  });
  server.client = client;
  return client;
}

/** The grid of the remaining to commit, entered or read only, in French. */
function renderRemaining(editable = true) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <RemainingGrid
        nodes={estimate}
        structure={STRUCTURE}
        structureVersion={7}
        filters={{ progress: ["started"] }}
        editable={editable}
        entry={entryReference()}
        query={NO_QUERY}
        preferences={undefined}
      />
    </NextIntlClientProvider>,
  );
}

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

describe("a block pasted in the grid of the remaining to commit", () => {
  it("asks its plan of the service as the remaining to commit, with the columns shown under their headers, and applies it with the version of the structure [WF-IHM-0050-A] [US-4010]", async () => {
    const client = serve();
    renderRemaining();
    cell(LABOUR, "hours").focus();
    await userEvent.paste("12\t3\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const [preview] = bodies(client, PREVIEW) as {
      shown_columns: { column: string; header: string }[];
    }[];
    expect(preview).toMatchObject({
      grid: "remaining",
      mode: "replace",
      target_node_id: estimate.items[LABOUR]?.node_id,
      target_column: "hours",
    });
    expect(preview?.shown_columns).toEqual(
      expect.arrayContaining([
        { column: "hours", header: "Charge (h)" },
        { column: "quantity", header: "Qté" },
      ]),
    );
    expect(bodies(client, APPLY)).toHaveLength(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, APPLY)[0]).toMatchObject({ confirmed: true, lock_version: 7 });
  });

  it("is taken by no grid read only, which asks the service nothing [US-4010]", async () => {
    const client = serve();
    renderRemaining(false);
    cell(LABOUR, "hours").focus();
    await userEvent.paste("12\n");
    expect(screen.queryByRole("dialog", { name: "Coller depuis un tableur" })).toBeNull();
    expect(bodies(client, PREVIEW)).toHaveLength(0);
  });
});

describe("the rows of the grid of the remaining to commit", () => {
  it("are copied from the menu of a cell, read only or not [WF-IHM-0180-A] [US-4010]", async () => {
    for (const editable of [true, false]) {
      serve();
      const { unmount } = renderRemaining(editable);
      fireEvent.contextMenu(cell(LABOUR, "label"), { clientX: 300, clientY: 200 });
      const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
      expect(await queryMenuItemIn(menu, /^Copier/)).not.toBeNull();
      unmount();
    }
  });

  it("are duplicated by their menu as a paste in inserting of the line, after itself [WF-IHM-0180-A] [US-4010]", async () => {
    const client = serve();
    renderRemaining();
    fireEvent.contextMenu(cell(LABOUR, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    await userEvent.click(await menuItemIn(menu, "Dupliquer la ligne"));
    await vi.waitFor(() => {
      expect(bodies(client, PREVIEW)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      grid: "remaining",
      mode: "insert",
      target_node_id: estimate.items[LABOUR]?.node_id,
      source: {
        structure_id: STRUCTURE.structure_id,
        node_ids: [estimate.items[LABOUR]?.node_id],
      },
    });
  });

  it("are not duplicated where the remaining to commit is read only [US-4010]", async () => {
    serve();
    renderRemaining(false);
    fireEvent.contextMenu(cell(LABOUR, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).queryByRole("menuitem", { name: "Dupliquer la ligne" })).toBeNull();
    expect(fireEvent.keyDown(cell(LABOUR, "label"), { key: "d", ctrlKey: true })).toBe(true);
  });
});
