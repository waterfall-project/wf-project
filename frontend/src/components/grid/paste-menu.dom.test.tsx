// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { expectAccessible } from "@/test/axe";
import { type FakeClient, fakeClient } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";
import { browserOffline } from "@/test/offline";
import {
  APPLY,
  BLOCK,
  bodies,
  cell,
  copied,
  FIRST,
  LINE_4,
  nodes,
  pasteOn,
  PREVIEW,
  renderGrid,
} from "@/test/paste-grid";

import { ROW_NUMBER_KEY } from "./columns";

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

const UNAVAILABLE =
  "Le collage par le menu demande une connexion sécurisée (HTTPS) et l’accès au presse-papiers : collez avec Ctrl+V ou Cmd+V.";

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
  server.client = client;
  return client;
}

/** The clipboard of the browser, as the menu reads it: it holds a text, or refuses it. */
function clipboard(read: () => Promise<string>) {
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { readText: read },
  });
}

/** Open the menu of the label of a row, by a right click. */
function openMenu(row: number): Promise<HTMLElement> {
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

describe("« Coller en insérant » and « Coller en remplaçant » in the menu of a cell", () => {
  it.each([
    ["Coller en insérant", "insert", /Insérer/],
    ["Coller en remplaçant", "replace", /Remplacer/],
  ])(
    "%s reads the clipboard and opens the preview on its mode [WF-IHM-0050-A] [US-3970]",
    async (name, mode, radio) => {
      const client = serve();
      clipboard(() => Promise.resolve(copied(BLOCK)));
      renderGrid();
      const menu = await openMenu(FIRST);
      const item = await menuItemIn(menu, name);
      expect(item).toHaveAttribute("aria-keyshortcuts", "Control+V Meta+V");
      await userEvent.click(item);
      const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
      expect(within(dialog).getByRole("radio", { name: radio })).toBeChecked();
      const [ask] = bodies(client, PREVIEW) as { mode: string; target_node_id: string }[];
      expect(ask).toMatchObject({ mode, target_node_id: LINE_4 });
      // Nothing is written by opening the preview.
      expect(client.calls.some((call) => call.route === APPLY)).toBe(false);
    },
  );

  it("says, where the browser gives it no clipboard, why they are unavailable and names Ctrl+V [US-3970]", async () => {
    serve();
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined });
    renderGrid();
    const menu = await openMenu(FIRST);
    for (const name of ["Coller en insérant", "Coller en remplaçant"]) {
      const item = await menuItemIn(menu, name);
      expect(item).toHaveAttribute("aria-disabled", "true");
      expect(item).toHaveAccessibleDescription(UNAVAILABLE);
    }
    await expectAccessible(menu);
    await userEvent.click(await menuItemIn(menu, "Coller en insérant"));
    expect(screen.getByRole("menu", { name: "Menu de la cellule" })).toBeVisible();
  });

  it("says so, and names Ctrl+V, once the browser refused the clipboard [US-3970]", async () => {
    const client = serve();
    clipboard(() => Promise.reject(new DOMException("denied", "NotAllowedError")));
    renderGrid();
    await userEvent.click(await menuItemIn(await openMenu(FIRST), "Coller en remplaçant"));
    await vi.waitFor(async () => {
      const item = await menuItemIn(await openMenu(FIRST), "Coller en remplaçant");
      expect(item).toHaveAttribute("aria-disabled", "true");
      expect(item).toHaveAccessibleDescription(UNAVAILABLE);
    });
    expect(client.calls.some((call) => call.route === PREVIEW)).toBe(false);
  });

  it("are not offered by a grid that takes no paste [US-3970]", async () => {
    serve();
    clipboard(() => Promise.resolve(copied(BLOCK)));
    renderGrid(false);
    fireEvent.contextMenu(cell(FIRST, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).queryByRole("menuitem", { name: /^Coller/ })).toBeNull();
  });

  it("opens on the row the menu opened on, in the mode asked, from a selection of rows [WF-IHM-0050-A] [US-3970]", async () => {
    const client = serve();
    clipboard(() => Promise.resolve(copied(BLOCK)));
    renderGrid();
    fireEvent.click(cell(FIRST, ROW_NUMBER_KEY));
    fireEvent.click(cell(FIRST + 1, ROW_NUMBER_KEY), { shiftKey: true });
    fireEvent.contextMenu(cell(FIRST + 1, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    await userEvent.click(await menuItemIn(menu, "Coller en remplaçant"));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const [ask] = bodies(client, PREVIEW) as { mode: string; target_node_id: string }[];
    expect(ask).toMatchObject({
      mode: "replace",
      target_node_id: nodes.items[FIRST + 1]?.node_id,
    });
    expect(ask?.target_node_id).not.toBe(LINE_4);
  });

  it("does nothing, and says nothing, of an empty clipboard [WF-IHM-0050-A] [US-3970]", async () => {
    const client = serve();
    const read = vi.fn(() => Promise.resolve(""));
    clipboard(read);
    renderGrid();
    await userEvent.click(await menuItemIn(await openMenu(FIRST), "Coller en insérant"));
    await vi.waitFor(() => {
      expect(read).toHaveBeenCalledTimes(1);
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    // The live regions of the grid are always there: none of them has a word to say.
    const statuses = screen.queryAllByRole("status");
    expect(statuses.length).toBeGreaterThan(0);
    for (const region of statuses) {
      expect(region).toBeEmptyDOMElement();
    }
    expect(screen.queryByRole("alert")).toBeNull();
    expect(client.calls.some((call) => call.route === PREVIEW || call.route === APPLY)).toBe(false);
  });

  it("drops a clipboard read that resolves after another paste started [WF-IHM-0050-A] [US-3970]", async () => {
    const client = serve();
    let resolve: (text: string) => void = () => undefined;
    clipboard(
      () =>
        new Promise<string>((done) => {
          resolve = done;
        }),
    );
    renderGrid();
    await userEvent.click(await menuItemIn(await openMenu(FIRST), "Coller en insérant"));
    // Another paste, by Ctrl+V, opens its preview while the clipboard is still being read.
    await pasteOn(cell(FIRST + 1, "label"), copied(BLOCK));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const before = bodies(client, PREVIEW).length;
    resolve(copied(BLOCK));
    await new Promise((done) => setTimeout(done, 20));
    expect(bodies(client, PREVIEW)).toHaveLength(before);
  });
});
