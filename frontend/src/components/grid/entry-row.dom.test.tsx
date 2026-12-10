// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
} from "@/test/fixtures";
import { APPLY, PREVIEW } from "@/test/paste-grid";

import type { NodeFilters, NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import { forgetEntry } from "./structure-entry";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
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
const CREATE =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo";
// The main structure of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// The planning of the examples: the summary « Études » and its five tasks, « Dossier de
// conception » last; the task the examples create follows it (`node_created`).
const planning = example("nodes_planning") as NodeList;
const empty = example("nodes_empty") as NodeList;
const LAST = planning.items.at(-1);
/** The refusal of a task placed after a node that is no sibling, as the fake back gives it. */
const REFUSED = {
  problem: example("node_create_after_not_sibling") as Problem & { status: 422 },
};

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = { [CREATE]: { example: "node_created", status: 201 } }) {
  const client: FakeClient = fakeClient(answers);
  server.client = client;
  return client;
}

/** What a grid of the planning is rendered with, besides its rows. */
interface Shown {
  readonly editable?: boolean;
  readonly comparing?: boolean;
  readonly filters?: NodeFilters;
  readonly search?: string;
}

/** The grid of the planning over the rows given, entered unless said otherwise, in French. */
function grid(nodes: NodeList = planning, shown: Shown = {}) {
  const { editable = true, comparing, filters = {}, search } = shown;
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ kinds: ["task"], ...filters, ...(search === undefined ? {} : { search }) }}
        query={{ ...NO_QUERY, search }}
        preferences={undefined}
        undoable={editable}
        editable={editable}
        {...(comparing === undefined ? {} : { comparing })}
      />
    </NextIntlClientProvider>
  );
}

/** The empty row at the end of the grid. */
function entryRow(): HTMLElement {
  return screen.getByRole("row", { name: "Nouvelle tâche" });
}

/** The cell of the label of the empty row. */
function entryLabel(): HTMLElement {
  const found = entryRow().querySelector<HTMLElement>('td[data-column="label"]');
  if (found === null) {
    throw new Error("no label in the empty row");
  }
  return found;
}

/** Focus the label of the empty row, as a click on it does. */
async function reach() {
  await act(async () => {
    entryLabel().focus();
    await Promise.resolve();
  });
}

/** The labels of the tasks created, in the order sent. */
function sent(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === CREATE).map((call) => call.body);
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  forgetEntry();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the empty row at the end of the grid of the planning [US-4450]", () => {
  it("ends the grid under its last row, its label alone entered, named, with no row number, out of the rows counted [US-4450]", () => {
    serve();
    render(grid());
    const table = screen.getByRole("treegrid", { name: "Grille de planning" });
    const rows = within(table).getAllByRole("row");
    // The header, the six rows of the answer, the empty row, then the totals.
    expect(rows.at(-2)).toBe(entryRow());
    expect(entryRow()).not.toHaveAttribute("aria-rowindex");
    expect(entryRow()).not.toHaveAttribute("aria-selected");
    expect(table.getAttribute("aria-rowcount")).toBe(
      String(planning.items.length + 2 /* header and totals */),
    );
    expect(entryLabel()).toHaveTextContent("");
    const others = [...entryRow().querySelectorAll("td")].filter((cell) => cell !== entryLabel());
    expect(others.length).toBeGreaterThan(0);
    for (const other of others) {
      expect(other).toHaveAttribute("aria-readonly", "true");
      expect(other).toBeEmptyDOMElement();
    }
  });

  it("creates the task typed with no dialog, after the last row under its parent, and stays on the empty row [US-4450]", async () => {
    const client = serve();
    render(grid());
    await reach();
    await userEvent.keyboard("Note de calcul des protections{Enter}");
    expect(await screen.findByText("« Note de calcul des protections » créée.")).toBeVisible();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sent(client)).toEqual([
      {
        kind: "task",
        parent_id: LAST?.parent_id,
        after_node_id: LAST?.node_id,
        task: { label: "Note de calcul des protections" },
      },
    ]);
    expect(router.refresh).toHaveBeenCalled();
    expect(entryLabel()).toHaveFocus();
  });

  it("creates three labels typed one after the other as three tasks, in their order, each one write [US-4450]", async () => {
    const client = serve();
    render(grid());
    await reach();
    await userEvent.keyboard("Relevé{Enter}Réglages{Enter}Essais{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(3);
    });
    expect(sent(client).map((body) => (body as { task: { label: string } }).task.label)).toEqual([
      "Relevé",
      "Réglages",
      "Essais",
    ]);
  });

  it("creates nothing for an entry abandoned by Escape, nor for a label left blank [US-4450]", async () => {
    const client = serve();
    render(grid());
    await reach();
    await userEvent.keyboard("Abandonnée{Escape}");
    expect(entryLabel()).toHaveTextContent("");
    await userEvent.keyboard("{Enter}   {Enter}");
    await act(async () => {
      await Promise.resolve();
    });
    expect(sent(client)).toEqual([]);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("tells a creation refused at the empty row, which keeps the label typed [US-4450]", async () => {
    serve({ [CREATE]: REFUSED });
    render(grid());
    await reach();
    await userEvent.keyboard("Note de calcul des protections{Enter}");
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("aria-invalid", "true");
    });
    expect(entryLabel()).toHaveTextContent("Note de calcul des protections");
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(entryLabel()).toHaveAttribute("aria-describedby");
  });

  it("is reached by the down arrow from the last row, not by Page Down [US-4450]", async () => {
    serve();
    render(grid());
    const last = screen
      .getByRole("treegrid")
      .querySelector<HTMLElement>(
        `td[data-row="${String(planning.items.length - 1)}"][data-column="label"]`,
      );
    await act(async () => {
      last?.focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{PageDown}");
    expect(last).toHaveFocus();
    await userEvent.keyboard("{ArrowDown}");
    expect(entryLabel()).toHaveFocus();
    await userEvent.keyboard("{ArrowUp}");
    expect(last).toHaveFocus();
  });

  it("opens no menu of the cells, and is not selected with the rows [US-4450]", async () => {
    serve();
    render(grid());
    fireEvent.contextMenu(entryLabel(), { clientX: 300, clientY: 200 });
    expect(screen.queryByRole("menu", { name: "Menu de la cellule" })).toBeNull();
    await reach();
    await userEvent.keyboard("{Control>}a{/Control}");
    expect(entryRow()).not.toHaveAttribute("aria-selected", "true");
  });

  it.each<[string, NodeList, Shown]>([
    ["under a comparison", planning, { comparing: true }],
    ["read only, as on a revision marked", planning, { editable: false }],
    ["under a filter", planning, { filters: { progress: ["started"] } }],
    ["under a search", planning, { search: "Études" }],
  ])("is absent %s [US-4450]", (_, nodes, shown) => {
    serve();
    render(grid(nodes, shown));
    expect(screen.queryByRole("row", { name: "Nouvelle tâche" })).toBeNull();
  });

  it("keeps Insert and its dialog on a row [US-4450]", async () => {
    const client = serve();
    render(grid());
    const first = screen
      .getByRole("treegrid")
      .querySelector<HTMLElement>('td[data-row="1"][data-column="label"]');
    await act(async () => {
      first?.focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Insert}");
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    expect(sent(client)).toEqual([]);
  });

  it("pastes a block on it in inserting, under the last row shown [US-4450]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    render(grid());
    await reach();
    await userEvent.paste("Relevé\nRéglages\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(
      within(dialog).getByRole("radio", {
        name: "Insérer des lignes nouvelles sous la ligne active",
      }),
    ).toBeChecked();
    const previews = client.calls.filter((call) => call.route === PREVIEW);
    expect(previews.map((call) => call.body)).toEqual([
      expect.objectContaining({
        mode: "insert",
        target_node_id: LAST?.node_id,
        target_column: "label",
      }),
    ]);
  });

  it("in a grid with no task, creates the first at the root, and a paste opens nothing but says it waits for one [US-4450]", async () => {
    const client = serve();
    render(grid(empty));
    await reach();
    await userEvent.paste("Relevé\n");
    expect(
      await within(entryRow()).findByText(
        "Le collage attend une première tâche : tapez son libellé dans cette ligne, puis collez à nouveau.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(client.calls.filter((call) => call.route === PREVIEW)).toEqual([]);
    await userEvent.keyboard("Études{Enter}");
    await waitFor(() => {
      expect(sent(client)).toEqual([{ kind: "task", parent_id: null, task: { label: "Études" } }]);
    });
  });

  it("is undone by the undo of the grid, one task at a time [US-4450]", async () => {
    const client = serve({
      [CREATE]: { example: "node_created", status: 201 },
      [UNDO]: "undo_task_renamed",
    });
    render(grid());
    await reach();
    await userEvent.keyboard("Note de calcul des protections{Enter}");
    await screen.findByText("« Note de calcul des protections » créée.");
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    await screen.findByText("Modification annulée. Aucune autre modification à annuler.");
    expect(client.calls.filter((call) => call.route === UNDO)).toHaveLength(1);
  });
});
