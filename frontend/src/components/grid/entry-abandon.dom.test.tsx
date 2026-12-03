// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { SHOWN } from "@/test/grid-preferences";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList } from "./nodes";

// The entry of a cell left, or composed (US-3930): the server of Next, as far as the grid needs
// it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
const rowOf = (label: string) =>
  estimate.items.findIndex((node) => (node.task?.label ?? node.estimate_line?.label) === label);
// The line of labour « Raccordement des borniers », and the disbursement « Borniers ».
const LABOUR = rowOf("Raccordement des borniers");
const DISBURSEMENT = rowOf("Borniers");

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({ [LINE]: "estimate_line_updated", [TASK]: "task_renamed" });
  server.client = client;
  return client;
}

/** The grid of the estimate, open to entry, in French. */
function grid() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={estimate}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={{ sort: undefined, search: undefined, size: undefined }}
        filters={{}}
        preferences={SHOWN}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** The writes of a line the grid sent. */
function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === LINE);
}

beforeEach(() => {
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("an entry left or composed", () => {
  it("leaves a cell at its value when an invalid entry is left by a click, and notes the abandon with the text typed [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    const before = cell(LABOUR, "hours").textContent;
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12.5");
    // A click elsewhere: the focus is not held.
    await userEvent.click(cell(0, "label"));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(LABOUR, "hours")).toHaveTextContent(before);
    expect(written(client)).toEqual([]);
    const [message, ...others] = readMessages().messages;
    expect(others).toEqual([]);
    expect(message?.tone).toBe("refusal");
    expect(message?.sentence).toContain("« 12.5 »");
    expect(message?.sentence).toContain("Charge (h)");
    expect(message?.detail).toMatch(/Ce n’est pas un nombre/u);
  });

  it("notes the abandon of an amount of three decimals left elsewhere, and writes nothing [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    cell(DISBURSEMENT, "unit_disbursement").focus();
    await userEvent.keyboard("3,456");
    await userEvent.click(cell(0, "label"));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(written(client)).toEqual([]);
    expect(readMessages().messages.map((message) => message.sentence)).toEqual([
      expect.stringContaining("« 3,456 »"),
    ]);
  });

  it("notes no abandon of an entry validated by a click, nor of one abandoned by Escape [WF-IHM-0040-A] [US-3930]", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{F2}{Escape}");
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    await userEvent.click(cell(0, "label"));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(readMessages().messages).toEqual([]);
  });

  it("opens an entry on a dead key without a character, and goes on with the character composed [US-3930]", async () => {
    serve();
    render(grid());
    cell(LABOUR, "label").focus();
    // The browser composes « ê » from « ^ » and « e » in the field the dead key opened.
    expect(fireEvent.keyDown(cell(LABOUR, "label"), { key: "Dead" })).toBe(true);
    const field = screen.getByRole("textbox", { name: "Libellé" });
    expect(field).toHaveFocus();
    expect(field).toHaveValue("");
    await userEvent.keyboard("ê");
    expect(field).toHaveValue("ê");
  });

  it("does not validate an entry on the Enter of a composition [US-3930]", async () => {
    const client = serve();
    render(grid());
    cell(LABOUR, "label").focus();
    await userEvent.keyboard("a");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    fireEvent.keyDown(field, { key: "Enter", isComposing: true });
    expect(screen.getByRole("textbox", { name: "Libellé" })).toBe(field);
    expect(written(client)).toEqual([]);
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
  });
});
