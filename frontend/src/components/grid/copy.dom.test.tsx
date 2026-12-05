// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { expectAccessible } from "@/test/axe";
import { type FakeClient, fakeClient } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";
import {
  APPLY,
  bodies,
  cell,
  FIRST,
  nodes,
  pasteOn,
  PREVIEW,
  READ,
  renderGrid,
  STRUCTURE,
} from "@/test/paste-grid";
import { browserOffline } from "@/test/offline";

import { ROW_NUMBER_KEY } from "./columns";
import { readSource, SOURCE_ATTRIBUTE, tableOf } from "./copy";
import { readBlock } from "./paste";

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
  const client = fakeClient({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
  server.client = client;
  return client;
}

/**
 * The headers of the columns the estimate shows that the contract names, in their order on the
 * screen: neither the handles nor the mark of a deactivated object.
 */
const HEADERS = [
  "Libellé",
  "Catégorie",
  "Rôle",
  "Qté",
  "Charge (h)",
  "Débours unit.",
  "Sous-projet",
  "Délai de paiement (j)",
  "Montant (année de réf.)",
  "Montant réestimé",
];

/** The three lines from the first, as the structure names them. */
const COPIED = nodes.items.slice(FIRST, FIRST + 3).map((node) => node.node_id);

/** What Ctrl+C on the cell that has the focus writes to the clipboard, as the browser hands it. */
function copyOn(target: HTMLElement): { readonly data: DataTransfer; readonly taken: boolean } {
  target.focus();
  const data = new DataTransfer();
  const taken = !fireEvent.copy(target, { clipboardData: data });
  return { data, taken };
}

/** Select the rows from the first line to the third by their handles, as a click and Shift do. */
function selectLines() {
  fireEvent.click(cell(FIRST, ROW_NUMBER_KEY));
  fireEvent.click(cell(FIRST + 2, ROW_NUMBER_KEY), { shiftKey: true });
}

/** The clipboard of the browser, as the menu writes it: the forms of each item written. */
function clipboardOf(): { readonly written: Record<string, Blob>[] } {
  const written: Record<string, Blob>[] = [];
  vi.stubGlobal(
    "ClipboardItem",
    class {
      constructor(readonly types: Record<string, Blob>) {}
    },
  );
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: {
      write: (items: readonly { readonly types: Record<string, Blob> }[]) => {
        written.push(...items.map((item) => item.types));
        return Promise.resolve();
      },
    },
  });
  return { written };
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
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, "clipboard");
  window.sessionStorage.clear();
});

describe("rows copied from a grid by Ctrl+C", () => {
  it("carry the columns shown under their headers, for a spreadsheet [WF-IHM-0180-A]", () => {
    serve();
    renderGrid();
    selectLines();
    const { data, taken } = copyOn(cell(FIRST, "label"));
    expect(taken).toBe(true);
    const block = readBlock(data.getData("text/plain"));
    // The headers, then the rows selected in the order shown, their cells under those headers.
    expect(block[0]).toEqual(HEADERS);
    expect(block.slice(1).map((row) => row[0])).toEqual(READ);
    expect(block.slice(1).every((row) => row.length === HEADERS.length)).toBe(true);
  });

  it("write the values the grid shows, a number with the separator of the language, without currency nor separator of thousands [US-3980]", () => {
    serve();
    renderGrid();
    selectLines();
    const [, ...rows] = readBlock(copyOn(cell(FIRST, "label")).data.getData("text/plain"));
    const amount = HEADERS.indexOf("Montant (année de réf.)");
    for (const row of rows) {
      expect(row[amount]).toMatch(/^-?\d+,\d{2}$/);
    }
    // The category and the role by their names, as the cells show them.
    const category = HEADERS.indexOf("Catégorie");
    expect(rows[0]?.[category]).toBe(
      cell(FIRST, "cost_category").textContent.replace(/^Calculé/, ""),
    );
  });

  it("carry, in a table a spreadsheet takes, their source for a grid: the project, the revision, the structure and the nodes copied [US-3980]", () => {
    serve();
    renderGrid();
    selectLines();
    const html = copyOn(cell(FIRST + 1, "quantity")).data.getData("text/html");
    expect(html).toContain(`<th>${HEADERS[0] ?? ""}</th>`);
    expect(readSource(html)).toEqual({
      project: STRUCTURE.project_id,
      source: {
        revision_id: STRUCTURE.revision_id,
        structure_id: STRUCTURE.structure_id,
        node_ids: COPIED,
      },
    });
  });

  it("without a row selected, copy the value of the active cell alone, without its header, as MS Project [US-3980]", () => {
    serve();
    renderGrid();
    const { data, taken } = copyOn(cell(FIRST + 1, "label"));
    expect(taken).toBe(true);
    expect(data.getData("text/plain")).toBe(READ[1]);
    expect(data.getData("text/html")).toBe("");
  });

  it("leave Ctrl+C to the field of a cell being entered [US-3980]", async () => {
    serve();
    renderGrid();
    selectLines();
    cell(FIRST, "label").focus();
    await userEvent.keyboard("{Enter}");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    const { data, taken } = copyOn(field);
    expect(taken).toBe(false);
    expect(data.getData("text/html")).toBe("");
  });

  it("are recollected in replacing on the same rows as they were copied: their headers first, from the first row copied [US-3980]", async () => {
    const client = serve();
    renderGrid();
    selectLines();
    const text = copyOn(cell(FIRST, "label")).data.getData("text/plain");
    await pasteOn(cell(FIRST, "label"), text);
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    // The service reads the first row as headers, sets the computed columns aside and names them
    // (US-3970); the grid sends the block as copied, from the first row copied.
    const [asked] = bodies(client, PREVIEW) as { rows: string[][]; target_rows: string[] }[];
    expect(asked?.rows).toEqual(readBlock(text));
    expect(asked?.target_rows.slice(0, 3)).toEqual(COPIED);
  });
});

describe("a grid read only", () => {
  it("selects its rows by their handles, which drag nothing, and copies them [US-3980]", () => {
    serve();
    renderGrid(false);
    const handle = cell(FIRST, ROW_NUMBER_KEY);
    expect(handle).not.toHaveAttribute("draggable", "true");
    expect(handle).toHaveAccessibleDescription(/Ctrl\+C ou Cmd\+C copie la sélection/);
    expect(handle.getAttribute("aria-keyshortcuts")).toContain("Control+C");
    selectLines();
    expect(screen.getByText("3 lignes sélectionnées")).toHaveAttribute("role", "status");
    const block = readBlock(copyOn(cell(FIRST, "label")).data.getData("text/plain"));
    expect(block.slice(1).map((row) => row[0])).toEqual(READ);
  });
});

describe("« Copier » in the menu of a cell", () => {
  it("copies the selection the row stands in, in both forms [US-3980]", async () => {
    serve();
    const clipboard = clipboardOf();
    renderGrid();
    selectLines();
    const menu = await openMenu(FIRST + 1);
    const item = await menuItemIn(menu, /^Copier/);
    expect(item).toHaveAttribute("aria-keyshortcuts", "Control+C Meta+C");
    await userEvent.click(item);
    const [forms] = clipboard.written;
    const text = (await forms?.["text/plain"]?.text()) ?? "";
    expect(
      readBlock(text)
        .slice(1)
        .map((row) => row[0]),
    ).toEqual(READ);
    expect(readSource((await forms?.["text/html"]?.text()) ?? "")?.source.node_ids).toEqual(COPIED);
  });

  it("copies the row alone, not selected [US-3980]", async () => {
    serve();
    const clipboard = clipboardOf();
    renderGrid(false);
    selectLines();
    await userEvent.click(await menuItemIn(await openMenu(FIRST + 4), /^Copier/));
    const text = (await clipboard.written[0]?.["text/plain"]?.text()) ?? "";
    expect(readBlock(text)).toHaveLength(2);
    expect(readBlock(text)[1]?.[0]).toBe(cell(FIRST + 4, "label").textContent);
  });

  it("says, where the browser gives it no clipboard, why it is unavailable and names Ctrl+C [US-3980]", async () => {
    serve();
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined });
    renderGrid();
    const menu = await openMenu(FIRST);
    const item = await menuItemIn(menu, /^Copier/);
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(item).toHaveAccessibleDescription(
      "La copie par le menu demande une connexion sécurisée (HTTPS) : copiez avec Ctrl+C ou Cmd+C.",
    );
    await expectAccessible(menu);
    // Pressed, it does nothing: the menu stays open.
    await userEvent.click(item);
    expect(screen.getByRole("menu", { name: "Menu de la cellule" })).toBeVisible();
  });
});

describe("the source a clipboard carries", () => {
  const source = {
    project: STRUCTURE.project_id,
    source: {
      revision_id: STRUCTURE.revision_id,
      structure_id: STRUCTURE.structure_id,
      node_ids: COPIED,
    },
  };

  it("is read back from the table a grid copied, whatever the page wraps it in [US-3980]", () => {
    const html = `<html><body><!--StartFragment-->${tableOf([["Libellé"], ['<a> & "b"']], source)}<!--EndFragment--></body></html>`;
    expect(readSource(html)).toEqual(source);
  });

  it("is none for the HTML of a spreadsheet, or a source altered [US-3980]", () => {
    expect(readSource("<table><tr><td>1</td></tr></table>")).toBeUndefined();
    expect(readSource(`<table ${SOURCE_ATTRIBUTE}="{not json"></table>`)).toBeUndefined();
    const altered = tableOf([["a"]], { ...source, source: { ...source.source, node_ids: ["x"] } });
    expect(readSource(altered)).toBeUndefined();
    expect(readSource(tableOf([["a"]], { ...source, project: "p" }))).toBeUndefined();
  });
});
