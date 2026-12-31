// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { type FakeClient, fakeClient, held } from "@/test/fixtures";
import { menuItemIn, spokenText } from "@/test/menu";
import { browserOffline } from "@/test/offline";
import {
  APPLY,
  bodies,
  cell,
  FIRST,
  gridOf,
  LINE,
  LINE_4,
  nodes,
  PREVIEW,
  renderGrid,
  STRUCTURE,
} from "@/test/paste-grid";

import { ROW_NUMBER_KEY } from "./columns";

// [US-4000]: « Dupliquer » is the paste of the rows acted on in inserting, after the last of them,
// asked and confirmed in one gesture; the clipboard is not touched.

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

/** Serve the fake back, its plan the example named, and give it back to read its calls. */
function serve(
  plan:
    | "paste_plan_inserting_reordered"
    | "paste_plan_unknown_category" = "paste_plan_inserting_reordered",
): FakeClient {
  const client = fakeClient({ [PREVIEW]: plan, [APPLY]: "paste_applied" });
  server.client = client;
  return client;
}

/** The clipboard of the browser, which a duplication must not read nor write. */
function watchClipboard() {
  const clipboard = {
    read: vi.fn(() => Promise.resolve([])),
    readText: vi.fn(() => Promise.resolve("")),
    write: vi.fn(() => Promise.resolve()),
    writeText: vi.fn(() => Promise.resolve()),
  };
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: clipboard });
  return clipboard;
}

/** The identifier of the node of a row of the page. */
function nodeAt(row: number): string {
  return nodes.items[row]?.node_id ?? "";
}

/** Open the menu of the cell of a row, and give it. */
async function menuAt(row: number): Promise<HTMLElement> {
  fireEvent.contextMenu(cell(row, "label"), { clientX: 300, clientY: 200 });
  return screen.findByRole("menu", { name: "Menu de la cellule" });
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});
beforeEach(browserOffline);

afterEach(() => {
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, "clipboard");
  window.sessionStorage.clear();
});

describe("« Dupliquer la ligne »", () => {
  it("is in the menu of a row, right after « Insérer une ligne » [US-4000]", async () => {
    serve();
    renderGrid();
    const menu = await menuAt(FIRST);
    const names = within(menu)
      .getAllByRole("menuitem")
      .map((item) => spokenText(item));
    const line = names.indexOf("Insérer une ligne");
    expect(line).toBeGreaterThanOrEqual(0);
    expect(names[line + 1]).toBe("Dupliquer la ligne");
  });

  it("is not offered where the grid is read only [US-4000]", async () => {
    serve();
    renderGrid(false);
    fireEvent.contextMenu(cell(FIRST, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).queryByRole("menuitem", { name: "Dupliquer la ligne" })).toBeNull();
  });

  it("asks the plan of the row pasted in inserting after itself, and applies it with no dialog, the clipboard untouched [US-4000]", async () => {
    const client = serve();
    const clipboard = watchClipboard();
    renderGrid();
    await userEvent.click(await menuItemIn(await menuAt(FIRST), "Dupliquer la ligne"));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)).toHaveLength(1);
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      mode: "insert",
      target_node_id: nodeAt(FIRST),
      source: {
        revision_id: STRUCTURE.revision_id,
        structure_id: STRUCTURE.structure_id,
        node_ids: [nodeAt(FIRST)],
      },
    });
    expect(bodies(client, APPLY)[0]).toMatchObject({ confirmed: true });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(clipboard.read).not.toHaveBeenCalled();
    expect(clipboard.readText).not.toHaveBeenCalled();
    expect(clipboard.write).not.toHaveBeenCalled();
    expect(clipboard.writeText).not.toHaveBeenCalled();
  });

  it("is asked by Ctrl+D on the active cell, which the browser does not take for a bookmark [US-4000]", async () => {
    const client = serve();
    renderGrid();
    await userEvent.click(cell(FIRST, "label"));
    const taken = !fireEvent.keyDown(cell(FIRST, "label"), { key: "d", ctrlKey: true });
    expect(taken).toBe(true);
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      mode: "insert",
      target_node_id: nodeAt(FIRST),
    });
  });

  it("takes the selection whole as the source, after its last row, in one paste [US-4000]", async () => {
    const client = serve();
    renderGrid();
    fireEvent.click(cell(FIRST, ROW_NUMBER_KEY));
    fireEvent.click(cell(FIRST + 1, ROW_NUMBER_KEY), { shiftKey: true });
    await userEvent.click(await menuItemIn(await menuAt(FIRST + 1), "Dupliquer la ligne"));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)).toHaveLength(1);
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      mode: "insert",
      target_node_id: nodeAt(FIRST + 1),
      source: { node_ids: [nodeAt(FIRST), nodeAt(FIRST + 1)] },
    });
  });

  it("opens the preview of the paste, and writes nothing, where a copy would be refused [US-4000]", async () => {
    const client = serve("paste_plan_unknown_category");
    renderGrid();
    await userEvent.click(await menuItemIn(await menuAt(FIRST), "Dupliquer la ligne"));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(dialog).toBeVisible();
    expect(bodies(client, PREVIEW)).toHaveLength(1);
    expect(bodies(client, APPLY)).toHaveLength(0);
  });

  it("gives the focus to the copy, in the cell of its quantity, right after the original, once the grid shows it [US-4000]", async () => {
    const client = serve();
    // The page before the copy lacks the row the answer writes; the original is the line after it.
    const before = { ...nodes, items: nodes.items.filter((node) => node.node_id !== LINE_4) };
    const original = before.items[FIRST];
    const written = nodes.items[FIRST];
    // The page read anew holds the copy at the index of the original plus one.
    const after = {
      ...nodes,
      items: [...before.items.slice(0, FIRST + 1), written, ...before.items.slice(FIRST + 1)],
    } as typeof nodes;
    const { rerender } = renderGrid(true, undefined, { nodes: before });
    await userEvent.click(await menuItemIn(await menuAt(FIRST), "Dupliquer la ligne"));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    expect(bodies(client, PREVIEW)[0]).toMatchObject({ target_node_id: original?.node_id });
    rerender(gridOf(true, undefined, { nodes: after }));
    await vi.waitFor(() => {
      expect(cell(FIRST + 1, "quantity")).toHaveFocus();
    });
  });

  it("does not take the focus later for a copy the grid did not show once read anew [US-4000]", async () => {
    const client = serve();
    const before = { ...nodes, items: nodes.items.filter((node) => node.node_id !== LINE_4) };
    const { rerender } = renderGrid(true, undefined, { nodes: before });
    await userEvent.click(await menuItemIn(await menuAt(FIRST), "Dupliquer la ligne"));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    // The page read anew does not show the copy (a task folded, a filter).
    rerender(gridOf(true, undefined, { nodes: { ...before, items: before.items.slice(0, -1) } }));
    await act(async () => {
      await Promise.resolve();
    });
    // The page that shows it comes later, from another action: the focus is not taken.
    cell(FIRST, "label").focus();
    rerender(gridOf());
    await act(async () => {
      await Promise.resolve();
    });
    expect(cell(FIRST, "quantity")).not.toHaveFocus();
  });

  it("asks the second paste once the first is applied, where Ctrl+D is struck twice, and repeats none while the key is held [US-4000] [US-5740]", async () => {
    const preview = held();
    const client = fakeClient(
      { [PREVIEW]: "paste_plan_inserting_reordered", [APPLY]: "paste_applied" },
      { hold: (route) => (route === PREVIEW ? preview.until : undefined) },
    );
    server.client = client;
    renderGrid();
    await userEvent.click(cell(FIRST, "label"));
    fireEvent.keyDown(cell(FIRST, "label"), { key: "d", ctrlKey: true });
    fireEvent.keyDown(cell(FIRST, "label"), { key: "d", ctrlKey: true });
    fireEvent.keyDown(cell(FIRST, "label"), { key: "d", ctrlKey: true, repeat: true });
    expect(await screen.findByText("Attend la fin de l’écriture en cours.")).toBeVisible();
    expect(bodies(client, PREVIEW)).toHaveLength(1);
    await act(async () => {
      preview.release();
      await preview.until;
    });
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(2);
    });
    // Each plan is judged once the paste before it is written: judged before, it would be refused.
    const written = client.calls.map((call) => call.route);
    expect(written.filter((route) => route === PREVIEW || route === APPLY)).toEqual([
      PREVIEW,
      APPLY,
      PREVIEW,
      APPLY,
    ]);
  });

  it("holds the confirmation while a cell is written, and shows the preview that waits for it [US-4000]", async () => {
    const preview = held();
    const line = held();
    const client = fakeClient(
      {
        [PREVIEW]: "paste_plan_inserting_reordered",
        [APPLY]: "paste_applied",
        [LINE]: "estimate_line_entered",
      },
      {
        hold: (route) =>
          route === PREVIEW ? preview.until : route === LINE ? line.until : undefined,
      },
    );
    server.client = client;
    renderGrid();
    await userEvent.click(cell(FIRST, "label"));
    fireEvent.keyDown(cell(FIRST, "label"), { key: "d", ctrlKey: true });
    cell(FIRST, "label").focus();
    await userEvent.keyboard("X{Enter}");
    await act(async () => {
      preview.release();
      await preview.until;
    });
    // The plan came while the cell is under way: nothing is applied, the preview waits.
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    ).toHaveAttribute("aria-disabled", "true");
    expect(bodies(client, APPLY)).toHaveLength(0);
  });

  it("gives the focus to the copy too when the confirmation was held and is applied from the preview [US-4000]", async () => {
    const preview = held();
    const line = held();
    const client = fakeClient(
      {
        [PREVIEW]: "paste_plan_inserting_reordered",
        [APPLY]: "paste_applied",
        [LINE]: "estimate_line_entered",
      },
      {
        hold: (route) =>
          route === PREVIEW ? preview.until : route === LINE ? line.until : undefined,
      },
    );
    server.client = client;
    const before = { ...nodes, items: nodes.items.filter((node) => node.node_id !== LINE_4) };
    const written = nodes.items[FIRST];
    const after = {
      ...nodes,
      items: [...before.items.slice(0, FIRST + 1), written, ...before.items.slice(FIRST + 1)],
    } as typeof nodes;
    const { rerender } = renderGrid(true, undefined, { nodes: before });
    await userEvent.click(cell(FIRST, "label"));
    fireEvent.keyDown(cell(FIRST, "label"), { key: "d", ctrlKey: true });
    // A cell written and not yet answered holds the confirmation of the duplication.
    cell(FIRST, "label").focus();
    await userEvent.keyboard("X{Enter}");
    await act(async () => {
      preview.release();
      await preview.until;
    });
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const apply = await within(dialog).findByRole("button", { name: "Appliquer le collage" });
    expect(apply).toHaveAttribute("aria-disabled", "true");
    await act(async () => {
      line.release();
      await line.until;
    });
    await vi.waitFor(() => {
      expect(apply).not.toHaveAttribute("aria-disabled", "true");
    });
    await userEvent.click(apply);
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    rerender(gridOf(true, undefined, { nodes: after }));
    await vi.waitFor(() => {
      expect(cell(FIRST + 1, "quantity")).toHaveFocus();
    });
  });
});
