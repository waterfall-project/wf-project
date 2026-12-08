// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { type FakeClient, fakeClient } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";
import { browserOffline } from "@/test/offline";
import {
  APPLY,
  bodies,
  cell,
  FIRST,
  nodes,
  PREVIEW,
  renderGrid,
  STRUCTURE,
} from "@/test/paste-grid";

import { type CopiedSource, tabbed, tableOf } from "./copy";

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

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({
    [PREVIEW]: "paste_plan_inserting_reordered",
    [APPLY]: "paste_applied",
  });
  server.client = client;
  return client;
}

/** Two rows copied from a grid: their headers, then their cells. */
const COPIED = [
  ["Libellé", "Qté"],
  ["Heures de câblage", "2"],
  ["Heures d'essais", "3"],
];
const NODE_IDS = nodes.items.slice(FIRST, FIRST + 2).map((node) => node.node_id);

/** The source of those rows: this project's, or another's. */
function sourceOf(project: string): CopiedSource {
  return {
    project,
    source: {
      revision_id: STRUCTURE.revision_id,
      structure_id: STRUCTURE.structure_id,
      node_ids: NODE_IDS,
    },
  };
}

/** The clipboard of a Ctrl+V of rows copied from a grid, as the browser hands it. */
function pasteCopied(target: HTMLElement, source: CopiedSource) {
  target.focus();
  const data = new DataTransfer();
  data.setData("text/plain", tabbed(COPIED));
  data.setData("text/html", tableOf(COPIED, source));
  fireEvent.paste(target, { clipboardData: data });
}

const DIALOG = { name: "Coller depuis un tableur" };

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

describe("rows copied from a grid, pasted in a grid", () => {
  it("open on inserting and send what was copied, so the service copies the nodes [WF-IHM-0180-A] [US-3990]", async () => {
    const client = serve();
    renderGrid();
    pasteCopied(cell(FIRST, "label"), sourceOf(STRUCTURE.project_id));
    const dialog = await screen.findByRole("dialog", DIALOG);
    expect(
      await screen.findByRole("radio", { name: /Insérer des lignes nouvelles/ }),
    ).toBeChecked();
    const [asked] = bodies(client, PREVIEW) as Record<string, unknown>[];
    expect(asked).toMatchObject({
      mode: "insert",
      target_node_id: nodes.items[FIRST]?.node_id,
      rows: COPIED,
      source: sourceOf(STRUCTURE.project_id).source,
    });
    expect(asked).not.toHaveProperty("target_rows");
    expect(dialog).not.toHaveTextContent("autre projet");
  });

  it("replace like a block of a spreadsheet, their displayed columns by their headers, and insert again with their source [WF-IHM-0180-A] [US-3990]", async () => {
    const client = serve();
    renderGrid();
    pasteCopied(cell(FIRST, "label"), sourceOf(STRUCTURE.project_id));
    await screen.findByRole("dialog", DIALOG);
    await userEvent.click(await screen.findByRole("radio", { name: /Remplacer les valeurs/ }));
    await vi.waitFor(() => {
      expect(bodies(client, PREVIEW)).toHaveLength(2);
    });
    const replacing = bodies(client, PREVIEW)[1] as Record<string, unknown>;
    // The service takes the first row for the headers of the columns shown: it reads the text.
    expect(replacing).toMatchObject({ mode: "replace", rows: COPIED });
    expect(replacing).not.toHaveProperty("source");
    expect((replacing.shown_columns as { header: string }[])[0]?.header).toBe("Libellé");
    await userEvent.click(
      await screen.findByRole("radio", { name: /Insérer des lignes nouvelles/ }),
    );
    await vi.waitFor(() => {
      expect(bodies(client, PREVIEW)).toHaveLength(3);
    });
    expect(bodies(client, PREVIEW)[2]).toMatchObject({
      mode: "insert",
      source: sourceOf(STRUCTURE.project_id).source,
    });
  });

  it("of another project open on replacing, say so, and are pasted as a block of a spreadsheet [WF-IHM-0180-A] [US-3990]", async () => {
    const client = serve();
    renderGrid();
    pasteCopied(cell(FIRST, "label"), sourceOf("01926f3a-7c00-7000-8000-0000000000ff"));
    const dialog = await screen.findByRole("dialog", DIALOG);
    expect(await screen.findByRole("radio", { name: /Remplacer les valeurs/ })).toBeChecked();
    expect(dialog).toHaveTextContent("Ces lignes viennent d’un autre projet");
    const [asked] = bodies(client, PREVIEW) as Record<string, unknown>[];
    expect(asked).toMatchObject({ mode: "replace", rows: COPIED });
    expect(asked).not.toHaveProperty("source");
    // Inserted, they stay a block of a spreadsheet: no source is sent for another project's nodes.
    await userEvent.click(
      await screen.findByRole("radio", { name: /Insérer des lignes nouvelles/ }),
    );
    await vi.waitFor(() => {
      expect(bodies(client, PREVIEW)).toHaveLength(2);
    });
    expect(bodies(client, PREVIEW)[1]).not.toHaveProperty("source");
  });

  it("are read from the clipboard by the menu, its table of HTML with its text, and open on the mode the entry names [WF-IHM-0180-A] [US-3990]", async () => {
    const client = serve();
    const html = tableOf(COPIED, sourceOf(STRUCTURE.project_id));
    const item = {
      types: ["text/plain", "text/html"],
      getType: (type: string) =>
        Promise.resolve(new Blob([type === "text/html" ? html : tabbed(COPIED)], { type })),
    };
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { read: () => Promise.resolve([item]), readText: () => Promise.resolve("") },
    });
    renderGrid();
    fireEvent.contextMenu(cell(FIRST, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    await userEvent.click(await menuItemIn(menu, "Coller en insérant"));
    await screen.findByRole("dialog", DIALOG);
    expect(bodies(client, PREVIEW)[0]).toMatchObject({
      mode: "insert",
      rows: COPIED,
      source: sourceOf(STRUCTURE.project_id).source,
    });
  });
});
