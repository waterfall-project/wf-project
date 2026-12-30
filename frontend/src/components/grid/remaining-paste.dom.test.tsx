// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
  type Problem,
  reshaped,
} from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { menuItemIn, queryMenuItemIn } from "@/test/menu";
import { browserOffline } from "@/test/offline";
import { APPLY, bodies, PREVIEW } from "@/test/paste-grid";
import { entryReference } from "@/test/reference";

import type { NodeList, NodeSortColumn, NodesWritten } from "./nodes";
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
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(
    { [PREVIEW]: "paste_plan_inserting_reordered", [APPLY]: "paste_applied", ...answers },
    timing,
  );
  server.client = client;
  return client;
}

/** The grid of the remaining to commit, on a structure, entered or read only. */
function remaining(editable = true, nodes = estimate, structure = STRUCTURE) {
  return (
    <RemainingGrid
      nodes={nodes}
      structure={structure}
      structureVersion={7}
      filters={{ progress: ["started"] }}
      editable={editable}
      entry={entryReference()}
      query={NO_QUERY}
      preferences={undefined}
    />
  );
}

/** The grid of the remaining to commit, in French, its reading anew held as Next holds it. */
function renderRemaining(editable = true, nodes = estimate) {
  return render(remaining(editable, nodes), {
    wrapper: ({ children }) => (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <Reading>{children}</Reading>
      </NextIntlClientProvider>
    ),
  });
}

/** Paste a figure on the hours of the line of labour, and confirm the plan the server answered. */
async function pasteAndApply(): Promise<void> {
  cell(LABOUR, "hours").focus();
  await userEvent.paste("16,5\n");
  const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
  await userEvent.click(
    await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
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
  router.refresh.mockReset();
});

describe("a block pasted in the grid of the remaining to commit", () => {
  it("asks its plan of the service as the remaining to commit, with the columns shown under their headers, applies it with the version of the structure, and shows the figure written [WF-IHM-0050-A] [US-4010]", async () => {
    // The service writes the lines of `paste_applied`: the grid reads the first of them, with its
    // identifier, in the row of labour, and its hours become the 74,5 the service answers.
    const written = (example("paste_applied") as NodesWritten).nodes[0];
    const labour = estimate.items[LABOUR];
    if (written === undefined || labour === undefined) {
      throw new Error("no line of labour");
    }
    const read: NodeList = {
      ...estimate,
      items: estimate.items.map((item) =>
        item === labour ? { ...labour, node_id: written.node_id } : item,
      ),
    };
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    renderRemaining(true, read);
    cell(LABOUR, "hours").focus();
    expect(cell(LABOUR, "hours")).not.toHaveTextContent(/^74,5$/);
    await userEvent.paste("16,5\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const [preview] = bodies(client, PREVIEW) as {
      shown_columns: { column: string; header: string }[];
    }[];
    expect(preview).toMatchObject({
      grid: "remaining",
      mode: "replace",
      target_node_id: written.node_id,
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
    await waitFor(() => {
      expect(cell(LABOUR, "hours")).toHaveTextContent(/^74,5$/);
    });
  });

  it("tells the cells the service refuses, with their motive, in the dialog of the plan [WF-IHM-0050-A] [US-4010]", async () => {
    // `paste_plan_refused_motive`: a quantity that is not a number, an amount of three decimals.
    serve({ [PREVIEW]: "paste_plan_refused_motive" });
    renderRemaining();
    cell(LABOUR, "hours").focus();
    await userEvent.paste("abc\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const items = within(dialog).getAllByRole("listitem");
    expect(items[0]?.textContent.toLowerCase()).toContain("pas un nombre");
    expect(items[1]?.textContent.toLowerCase()).toContain("deux décimales au plus");
  });

  it("told stale by the service leaves the grid as it was and tells it [WF-IHM-0050-A] [WF-IHM-0110-A] [US-4010]", async () => {
    serve({
      [PREVIEW]: "paste_plan",
      [APPLY]: { problem: example("paste_stale") as Problem & { status: 412 } },
    });
    renderRemaining();
    const before = cell(LABOUR, "hours").textContent;
    await pasteAndApply();
    expect(await screen.findByRole("alert")).toHaveTextContent(/modifié cette donnée/);
    expect(cell(LABOUR, "hours").textContent).toBe(before);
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

describe("the reading anew that follows a block pasted on the remaining to commit", () => {
  it("is asked once when the plan applied creates rows, and keeps the grid busy until it arrives [WF-DEV-0050-A] [US-4010]", async () => {
    serve({ [PREVIEW]: "paste_plan_creating", [APPLY]: "paste_applied_creating" });
    holdReading(router.refresh);
    renderRemaining();
    await pasteAndApply();
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByRole("treegrid", { hidden: true })).toHaveAttribute("aria-busy", "true");
    act(() => {
      releaseReading();
    });
    await waitFor(() => {
      expect(screen.getByRole("treegrid", { hidden: true })).not.toHaveAttribute(
        "aria-busy",
        "true",
      );
    });
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("is not asked when the plan applied creates no row [WF-DEV-0050-A] [US-4010]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    renderRemaining();
    await pasteAndApply();
    await waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Coller depuis un tableur" })).toBeNull();
    });
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("is not asked when the grid shows another structure by the time the answer comes [WF-DEV-0050-A] [US-4010]", async () => {
    const hold = held();
    const client = serve(
      { [PREVIEW]: "paste_plan_creating", [APPLY]: "paste_applied_creating" },
      { hold: (route) => (route === APPLY ? hold.until : undefined) },
    );
    const view = renderRemaining();
    await pasteAndApply();
    await waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    view.rerender(
      remaining(true, estimate, {
        ...STRUCTURE,
        structure_id: "01926f3a-7c00-7000-8000-000000000203",
      }),
    );
    hold.release();
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Coller depuis un tableur" })).toBeNull();
    });
    expect(router.refresh).not.toHaveBeenCalled();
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

describe("what is half typed in the remaining to commit while a line is duplicated [US-5740]", () => {
  const DISBURSEMENT = 3;
  const copy = {
    ...estimate.items[DISBURSEMENT],
    node_id: "01926f3a-7c00-7000-8000-000000009999",
  } as NodeList["items"][number];

  /**
   * Duplicate a line, its answer held on `route`, type hours in another line without validating,
   * then let the answer come.
   */
  async function typedWhileDuplicating(route: string, answers: FakeAnswers = {}) {
    const hold = held();
    const client = serve(answers, {
      hold: (called) => (called === route ? hold.until : undefined),
    });
    reshaped(client, APPLY, (answer) => ({ ...answer, nodes: [copy] }));
    const view = renderRemaining();
    fireEvent.keyDown(cell(DISBURSEMENT, "label"), { key: "d", ctrlKey: true });
    await vi.waitFor(() => {
      expect(bodies(client, route)).toHaveLength(1);
    });
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12");
    await act(async () => {
      hold.release();
      await hold.until;
    });
    return { client, view };
  }

  it("keeps the field, what is typed and the focus when the copy shows, writes nothing of it, and does not go to the copy later [US-5740]", async () => {
    const { client, view } = await typedWhileDuplicating(APPLY);
    const read = { ...estimate, items: [...estimate.items, copy] };
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalled();
    });
    view.rerender(remaining(true, read));
    expect(screen.getByDisplayValue("12")).toHaveFocus();
    expect(client.calls.map((call) => call.route)).toEqual([PREVIEW, APPLY]);
    // Abandoned, not put off: the entry closed, the rows read anew do not take the focus there.
    fireEvent.keyDown(screen.getByDisplayValue("12"), { key: "Escape" });
    view.rerender(remaining(true, { ...read }));
    expect(cell(LABOUR, "hours")).toHaveFocus();
  });

  it("shows the preview of a duplication refused in part once the entry is closed, not over it [US-5740]", async () => {
    const { client } = await typedWhileDuplicating(PREVIEW, {
      [PREVIEW]: "paste_plan_unknown_category",
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByDisplayValue("12")).toHaveFocus();
    expect(client.calls.map((call) => call.route)).toEqual([PREVIEW]);
    fireEvent.keyDown(screen.getByDisplayValue("12"), { key: "Escape" });
    expect(await screen.findByRole("dialog", { name: "Coller depuis un tableur" })).toBeVisible();
  });
});
