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
  held,
  type Problem,
} from "@/test/fixtures";
import { APPLY, PREVIEW } from "@/test/paste-grid";

import type { NodeFilters, NodeList, NodeSortColumn } from "./nodes";
import { ROW_NUMBER_KEY } from "./columns";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import { forgetEntry } from "./structure-entry";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// The note of a page read whole out of the closed list, which goes to the log of the server.
vi.mock("@/api/actions/readings", () => ({ noteUnlistedReading: vi.fn(() => Promise.resolve()) }));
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
  readonly structure?: typeof STRUCTURE;
  readonly editable?: boolean;
  readonly comparing?: boolean;
  readonly filters?: NodeFilters;
  readonly search?: string;
}

/** The grid of the planning over the rows given, entered unless said otherwise, in French. */
function grid(nodes: NodeList = planning, shown: Shown = {}) {
  const { editable = true, comparing, filters = {}, search, structure = STRUCTURE } = shown;
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={structure}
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

/**
 * The rows read anew once the labels given were created, each as the next sibling of the last row:
 * the nodes the back created, which the fake back cannot name one by one.
 */
function created(labels: readonly string[]): NodeList {
  if (LAST === undefined) {
    throw new Error("no row in the planning");
  }
  const last = LAST;
  const items = labels.map((label, index) => {
    const node = structuredClone(last);
    node.node_id = madeAs(index);
    node.row_number = last.row_number + index + 1;
    if (node.task != null) {
      node.task.label = label;
    }
    return node;
  });
  return { ...planning, items: [...planning.items, ...items] };
}

/** The identifier of the node the nth task typed was created as, once the grid read it. */
function madeAs(index: number): string {
  return `01926f3a-7c00-7000-8000-00000000090${String(index)}`;
}

/**
 * Make each reading anew the page asks (`router.refresh`) bring one more of the tasks created, as
 * Next applies the tree it reads once the write answered (défaut n° 22 of the rules).
 */
function readsAnew(
  view: { rerender: (ui: React.ReactElement) => void },
  labels: readonly string[],
) {
  let read = 0;
  router.refresh.mockImplementation(() => {
    read += 1;
    act(() => {
      view.rerender(grid(created(labels.slice(0, read))));
    });
  });
}

/** The cell of a row of the answer, by its index and the key of its column. */
function cellAt(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${String(row)}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${String(row)}`);
  }
  return found;
}

/** The rows the grid shows selected, as the elements the readers of the screen find. */
function selectedRows(): HTMLElement[] {
  return within(screen.getByRole("treegrid")).queryAllByRole("row", { selected: true });
}

/** The cell of the empty row that is not its label: its duration. */
function otherCell(): HTMLElement {
  const found = [...entryRow().querySelectorAll<HTMLElement>("td")].find(
    (cell) => cell !== entryLabel() && cell.dataset.column === "duration",
  );
  if (found === undefined) {
    throw new Error("no duration in the empty row");
  }
  return found;
}

/**
 * A fake back that refuses the first creation, answered once the labels that follow it are typed
 * (`release`), and creates the others.
 */
function refusedFirst() {
  const wait = held();
  const client = fakeClient(
    { [CREATE]: [REFUSED, { example: "node_created", status: 201 }] },
    { hold: (route, index) => (route === CREATE && index === 0 ? wait.until : undefined) },
  );
  server.client = client;
  return Object.assign(client, { release: wait.release });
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
    const view = render(grid());
    readsAnew(view, ["Note de calcul des protections"]);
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
    // The grid read anew with the task created: the empty row one position lower, the focus on it.
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("data-row", String(planning.items.length + 1));
    });
    expect(screen.getByText("Note de calcul des protections")).toBeInTheDocument();
    expect(entryLabel()).toHaveFocus();
  });

  it("creates three labels typed one after the other as three tasks, in their order, each one write [US-4450]", async () => {
    const client = serve();
    const view = render(grid());
    readsAnew(view, ["Relevé", "Réglages", "Essais"]);
    await reach();
    await userEvent.keyboard("Relevé{Enter}Réglages{Enter}Essais{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(3);
    });
    const bodies = sent(client) as {
      task: { label: string };
      parent_id: string | null;
      after_node_id: string;
    }[];
    expect(bodies.map((body) => body.task.label)).toEqual(["Relevé", "Réglages", "Essais"]);
    // Each one follows the task created before it: the grid read anew between the writes.
    expect(bodies.map((body) => body.after_node_id)).toEqual([LAST?.node_id, madeAs(0), madeAs(1)]);
    expect(bodies.map((body) => body.parent_id)).toEqual([
      LAST?.parent_id,
      LAST?.parent_id,
      LAST?.parent_id,
    ]);
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("data-row", String(planning.items.length + 3));
    });
    expect(entryLabel()).toHaveFocus();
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

  it("opens no menu of the cells where a row opens one [US-4450]", async () => {
    serve();
    render(grid());
    // The control: a row of the answer opens its menu.
    fireEvent.contextMenu(cellAt(1, "label"), { clientX: 300, clientY: 200 });
    expect(await screen.findByRole("menu", { name: "Menu de la cellule" })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("menu", { name: "Menu de la cellule" })).toBeNull();
    });
    fireEvent.contextMenu(entryLabel(), { clientX: 300, clientY: 200 });
    expect(screen.queryByRole("menu", { name: "Menu de la cellule" })).toBeNull();
  });

  it("is not selected with the rows: the selection stays as it was after Shift+Space and Ctrl+A on it [US-4450]", async () => {
    serve();
    render(grid());
    // The control: Shift and Space on the handle of a row extends the selection to it, never to
    // the empty row.
    fireEvent.click(cellAt(1, ROW_NUMBER_KEY));
    await act(async () => {
      cellAt(3, ROW_NUMBER_KEY).focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Shift>} {/Shift}");
    expect(selectedRows()).toHaveLength(3);
    expect(selectedRows()).not.toContain(entryRow());
    fireEvent.click(cellAt(1, ROW_NUMBER_KEY));
    const before = selectedRows();
    expect(before).toHaveLength(1);
    // From its label and from its handle, the empty row takes none of the keys of the selection.
    for (const at of [
      entryLabel,
      () => entryRow().querySelector<HTMLElement>(`td[data-column="${ROW_NUMBER_KEY}"]`),
    ]) {
      await act(async () => {
        at()?.focus();
        await Promise.resolve();
      });
      await userEvent.keyboard("{Shift>} {/Shift}");
      expect(selectedRows()).toEqual(before);
      await userEvent.keyboard("{Control>}a{/Control}");
      expect(selectedRows()).toEqual(before);
    }
    expect(entryRow()).not.toHaveAttribute("aria-selected", "true");
  });

  it("is not copied: Ctrl+C from it takes no cell, and the rows selected only [US-4450]", async () => {
    serve();
    render(grid());
    // The control: from a row, the copy takes the value of the cell.
    const row = cellAt(1, "label");
    row.focus();
    const control = new DataTransfer();
    expect(fireEvent.copy(row, { clipboardData: control })).toBe(false);
    expect(control.getData("text/plain")).toBe("Études de détail");
    // From the empty row, with no selection, nothing is copied.
    await reach();
    const none = new DataTransfer();
    expect(fireEvent.copy(entryLabel(), { clipboardData: none })).toBe(true);
    expect(none.getData("text/plain")).toBe("");
    // With a row selected, the copy is the selection's: the empty row is none of its rows.
    fireEvent.click(cellAt(2, ROW_NUMBER_KEY));
    await reach();
    const selected = new DataTransfer();
    fireEvent.copy(entryLabel(), { clipboardData: selected });
    const lines = selected.getData("text/plain").trimEnd().split("\n");
    expect(lines).toHaveLength(2);
    expect(lines.at(-1)).toContain("Pupitres opérateurs");
  });

  it("takes no entry in its other cells, and the Gantt draws nothing for it [US-4450]", async () => {
    serve();
    render(grid());
    // The control: a row of the answer draws its bar in the Gantt.
    expect(cellAt(1, "label").closest("tr")?.querySelector("[data-gantt] svg")).not.toBeNull();
    expect(entryRow().querySelector("[data-gantt] svg")).toBeNull();
    // The control: Enter on the duration of a row opens its editor.
    await act(async () => {
      cellAt(1, "duration").focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Enter}");
    expect(cellAt(1, "duration").querySelector("input, textarea")).not.toBeNull();
    await userEvent.keyboard("{Escape}");
    const other = otherCell();
    await act(async () => {
      other.focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("7");
    await userEvent.keyboard("{F2}");
    fireEvent.doubleClick(other);
    expect(entryRow().querySelector("input, textarea, [contenteditable]")).toBeNull();
    expect(other).toBeEmptyDOMElement();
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

  it("pastes a block on it in inserting, under the last row shown, and applies it there [US-4450]", async () => {
    const client = serve({
      [PREVIEW]: "paste_plan_inserting_headers",
      [APPLY]: "paste_applied_inserting",
    });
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
    const target = {
      mode: "insert",
      target_node_id: LAST?.node_id,
      target_column: "label",
    };
    expect(previews.map((call) => call.body)).toEqual([expect.objectContaining(target)]);
    // The dialog says the block starts at the last row shown, and the tasks it creates after it.
    expect(dialog).toHaveTextContent(`à partir de la ligne ${String(LAST?.row_number)}`);
    expect(dialog).toHaveTextContent(
      `2 tâches seront créées après la ligne ${String(LAST?.row_number)} et ses subordonnées.`,
    );
    expect(dialog).not.toHaveTextContent("la tâche active");
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === APPLY)).toHaveLength(1);
    });
    const applied = client.calls.filter((call) => call.route === APPLY).map((call) => call.body);
    // The write confirms the plan the preview made for that target: the one it judged.
    const plan = example("paste_plan_inserting_headers") as { paste_id: string };
    expect(applied).toEqual([
      expect.objectContaining({ paste_id: plan.paste_id, confirmed: true }),
    ]);
    expect(router.refresh).toHaveBeenCalled();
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

  it("is undone by the undo of the grid, one task at a time, once its write is done [US-4450] [US-5740]", async () => {
    const wait = held();
    const client = fakeClient(
      { [CREATE]: { example: "node_created", status: 201 }, [UNDO]: "undo_task_renamed" },
      { hold: (route) => (route === CREATE ? wait.until : undefined) },
    );
    server.client = client;
    render(grid());
    await reach();
    await userEvent.keyboard("Note de calcul des protections{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(1);
    });
    // Pressed while the creation is under way, the undo waits for it: it undoes nothing before it.
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    expect(client.calls.filter((call) => call.route === UNDO)).toEqual([]);
    wait.release();
    await screen.findByText("Modification annulée. Aucune autre modification à annuler.");
    const routes = client.calls.map((call) => call.route);
    expect(routes.filter((route) => route === UNDO)).toHaveLength(1);
    expect(routes.indexOf(CREATE)).toBeGreaterThanOrEqual(0);
    expect(routes.indexOf(CREATE)).toBeLessThan(routes.indexOf(UNDO));
  });

  it("is undone after the last task of a suite typed before, though the first is still written [US-5740]", async () => {
    const wait = held();
    const client = fakeClient(
      { [CREATE]: { example: "node_created", status: 201 }, [UNDO]: "undo_task_renamed" },
      { hold: (route, index) => (route === CREATE && index === 0 ? wait.until : undefined) },
    );
    server.client = client;
    render(grid());
    await reach();
    await userEvent.keyboard("Note de calcul{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(1);
    });
    await userEvent.keyboard("Plan de pose{Enter}");
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    wait.release();
    await screen.findByText("Modification annulée. Aucune autre modification à annuler.");
    const routes = client.calls.map((call) => call.route);
    expect(routes.filter((route) => route === CREATE || route === UNDO)).toEqual([
      CREATE,
      CREATE,
      UNDO,
    ]);
  });

  it("creates after a summary folded, the last row shown, at its level [US-4450]", async () => {
    const client = serve();
    render(grid());
    const summary = planning.items[0];
    // « Études » folded, its five tasks leave: it is the last row shown.
    fireEvent.keyDown(cellAt(0, "label"), {
      key: "_",
      code: "Minus",
      altKey: true,
      shiftKey: true,
    });
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("data-row", "1");
    });
    await reach();
    await userEvent.keyboard("Phase suivante{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(1);
    });
    expect(sent(client)).toEqual([
      {
        kind: "task",
        parent_id: summary?.parent_id,
        after_node_id: summary?.node_id,
        task: { label: "Phase suivante" },
      },
    ]);
  });

  it("pastes from the empty row after a summary folded, and the dialog names that row, not the active task [US-4450b]", async () => {
    serve({ [PREVIEW]: "paste_plan_inserting_headers", [APPLY]: "paste_applied_inserting" });
    render(grid());
    fireEvent.keyDown(cellAt(0, "label"), {
      key: "_",
      code: "Minus",
      altKey: true,
      shiftKey: true,
    });
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("data-row", "1");
    });
    await reach();
    await userEvent.paste("Relevé\nRéglages\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const row = String(planning.items[0]?.row_number);
    expect(dialog).toHaveTextContent(`à partir de la ligne ${row}`);
    expect(dialog).toHaveTextContent(
      `2 tâches seront créées après la ligne ${row} et ses subordonnées.`,
    );
    expect(dialog).not.toHaveTextContent("la tâche active");
  });

  it("keeps the labels typed after a label refused, says so, and sends them after it is entered again, in order [US-4450]", async () => {
    const client = refusedFirst();
    render(grid());
    await reach();
    await userEvent.keyboard("Premier{Enter}Deuxième{Enter}Troisième{Enter}");
    client.release();
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("aria-invalid", "true");
    });
    // The two typed after it wait, and the row counts them.
    expect(entryLabel()).toHaveTextContent("Premier");
    expect(entryLabel()).toHaveTextContent("2 libellés attendent la ressaisie de celui-ci.");
    expect(sent(client)).toHaveLength(1);
    // Entered again, as it stands: it leaves first, then the two after it.
    await userEvent.keyboard("{Enter}{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(4);
    });
    expect(sent(client).map((body) => (body as { task: { label: string } }).task.label)).toEqual([
      "Premier",
      "Premier",
      "Deuxième",
      "Troisième",
    ]);
    expect(entryLabel()).not.toHaveTextContent("attendent");
  });

  it("drops the label refused when it is entered again blank, and lets the others leave [US-4450]", async () => {
    const client = refusedFirst();
    render(grid());
    await reach();
    await userEvent.keyboard("Premier{Enter}Deuxième{Enter}");
    client.release();
    await waitFor(() => {
      expect(entryLabel()).toHaveAttribute("aria-invalid", "true");
    });
    expect(entryLabel()).toHaveTextContent("1 libellé attend la ressaisie de celui-ci.");
    // The count is announced: the status of the cell says it, and describes the cell (#6117).
    expect(within(entryLabel()).getByRole("status")).toHaveTextContent(
      "1 libellé attend la ressaisie de celui-ci.",
    );
    expect(entryLabel()).toHaveAccessibleDescription(
      /1 libellé attend la ressaisie de celui-ci\./u,
    );
    // Escape on the entry leaves the label kept, and what waits behind it.
    await userEvent.keyboard("{Enter}{Escape}");
    expect(entryLabel()).toHaveTextContent("Premier");
    expect(sent(client)).toHaveLength(1);
    await userEvent.keyboard("{Enter}{Control>}a{/Control}{Backspace}{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(2);
    });
    expect(sent(client).map((body) => (body as { task: { label: string } }).task.label)).toEqual([
      "Premier",
      "Deuxième",
    ]);
  });

  it("sends a label waiting to no other structure than the one it was typed for [US-4450]", async () => {
    const wait = held();
    const client = fakeClient(
      { [CREATE]: { example: "node_created", status: 201 } },
      { hold: (route) => (route === CREATE ? wait.until : undefined) },
    );
    server.client = client;
    const view = render(grid());
    await reach();
    await userEvent.keyboard("Première{Enter}En attente{Enter}");
    await waitFor(() => {
      expect(sent(client)).toHaveLength(1);
    });
    expect(entryLabel()).toHaveTextContent("Première");
    // The page shows another structure: what waited is not carried to it.
    const other = { ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000202" };
    view.rerender(grid(planning, { structure: other }));
    expect(entryLabel()).toHaveTextContent("");
    wait.release();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(sent(client)).toHaveLength(1);
  });

  it("offers no first task on the bar from the empty row of a grid with tasks, and does in a grid with none [US-4450]", async () => {
    serve();
    const view = render(grid());
    await act(async () => {
      cellAt(1, "label").focus();
      await Promise.resolve();
    });
    await reach();
    expect(screen.queryByRole("button", { name: /^Insérer une tâche/ })).toBeNull();
    view.unmount();
    serve();
    render(grid(empty));
    await reach();
    expect(screen.getByRole("button", { name: /^Insérer une tâche/ })).toBeInTheDocument();
  });

  it("is named, holds no row number, and the grid does not count it [US-4450]", () => {
    serve();
    render(grid());
    const table = screen.getByRole("treegrid", { name: "Grille de planning" });
    expect(entryRow()).toHaveAccessibleName("Nouvelle tâche");
    expect(entryRow()).not.toHaveAttribute("aria-rowindex");
    const indexes = within(table)
      .getAllByRole("row")
      .filter((row) => row !== entryRow())
      .map((row) => Number(row.getAttribute("aria-rowindex")));
    expect(Math.max(...indexes)).toBe(Number(table.getAttribute("aria-rowcount")));
    expect(entryLabel().closest("tbody")).not.toBeNull();
  });
});
