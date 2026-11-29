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
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { entryReference, estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn, NodesWritten } from "./nodes";
import type { GridQuery } from "./query";
import { RemainingGrid } from "./remaining-grid";
import { forgetEntry } from "./structure-entry";

// The dialog « Insérer une ligne » of the estimate and of the remaining to commit (US-3650): what it
// sends to `createNode` line after line, what it keeps open, and where the focus goes when it closes.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const CREATE =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes" as const;
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
const TASK = estimate.items.findIndex((each) => each.task?.label === "Câblage des armoires");
const entry = entryReference();
const EXPENSE = entry.categories.find(
  (each) => each.is_active && each.cost_type_kind === "non_labor",
);
const ROLE = entry.roles.find((each) => each.is_active);
// Three lines the fake back says it created, one after the other: their identifiers differ.
const CREATED = [
  "estimate_line_created",
  "estimate_line_created_after_subtask",
  "estimate_line_created_labelled",
] as const;
const ids = CREATED.map((name) => (example(name) as NodesWritten).nodes[0]?.node_id);

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** The bodies of the nodes created, in the order they were sent. */
function sent(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === CREATE).map((call) => call.body);
}

/** The grid of the estimate, over the rows given. */
function estimateGrid(nodes: NodeList = estimate) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={NO_QUERY}
        filters={{}}
        preferences={undefined}
      />
    </NextIntlClientProvider>
  );
}

/** The grid of the remaining to commit, entered, which shares the dialog. */
function remainingGrid() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <RemainingGrid
        nodes={estimate}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ progress: ["started"] }}
        editable
        entry={entryReference()}
        query={NO_QUERY}
        preferences={undefined}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of the label of the row at an index. */
function labelAt(row: number): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="label"]`);
  if (found === null) {
    throw new Error(`no label for the row ${row.toString()}`);
  }
  return found;
}

/** Open the dialog « Insérer une ligne » from the menu of the label of a row, which is active. */
async function openDialog(row: number): Promise<HTMLElement> {
  const cell = labelAt(row);
  await act(async () => {
    cell.focus();
    await Promise.resolve();
  });
  fireEvent.contextMenu(cell, { clientX: 300, clientY: 200 });
  const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(within(menu).getByRole("menuitem", { name: "Insérer une ligne" }));
  return screen.getByRole("dialog", { name: "Insérer une ligne" });
}

/** Pick a category of expense in the dialog, by its code, typed in the search. */
async function pickExpense(dialog: HTMLElement, code = EXPENSE?.code ?? "") {
  await userEvent.click(within(dialog).getByRole("button", { name: "Débours" }));
  await userEvent.type(within(dialog).getByRole("combobox", { name: "Catégorie" }), code);
  await userEvent.keyboard("{Enter}");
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
  releaseReading();
  vi.restoreAllMocks();
});

describe("the list of the dialog « Insérer une ligne »", () => {
  it("offers the active roles of labour, or the categories of expense by nature, and neither labour nor provision categories [WF-DEV-0020-A]", async () => {
    serve({});
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    const listed = async (kind: "category" | "role") => {
      await userEvent.click(
        within(dialog).getByRole("button", { name: kind === "role" ? "Main-d'œuvre" : "Débours" }),
      );
      const search = within(dialog).getByRole("combobox", {
        name: kind === "role" ? "Rôle" : "Catégorie",
      });
      search.focus();
      await userEvent.keyboard("{ArrowDown}");
      const options = within(await screen.findByRole("listbox")).getAllByRole("option");
      await userEvent.keyboard("{Escape}");
      return options.map((option) => option.textContent);
    };
    const roleCodes = entry.roles.filter((each) => each.is_active).map((each) => each.code);
    const rolesListed = await listed("role");
    expect(rolesListed).toHaveLength(roleCodes.length);
    for (const code of roleCodes) {
      expect(rolesListed.some((text) => text.startsWith(`${code} · `))).toBe(true);
    }
    const expenses = entry.categories.filter(
      (each) => each.is_active && each.cost_type_kind === "non_labor",
    );
    const expensesListed = await listed("category");
    expect(expensesListed).toHaveLength(expenses.length);
    for (const each of expenses) {
      expect(expensesListed).toContain(`${each.code} · ${each.label}`);
    }
    const hidden = entry.categories
      .filter((each) => each.cost_type_kind !== "non_labor")
      .map((each) => `${each.code} · ${each.label}`);
    expect(hidden.length).toBeGreaterThan(0);
    expect(expensesListed.filter((text) => hidden.includes(text))).toEqual([]);
  });

  it("lists first what the lines of the revision already employ, under its own heading [US-3650]", async () => {
    serve({});
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    await userEvent.click(within(dialog).getByRole("button", { name: "Main-d'œuvre" }));
    within(dialog).getByRole("combobox", { name: "Rôle" }).focus();
    await userEvent.keyboard("{ArrowDown}");
    const list = await screen.findByRole("listbox");
    const groups = within(list).getAllByRole("group");
    expect(groups[0]).toHaveAccessibleName("Déjà employés dans cette révision");
    const employed = estimate.items
      .map((each) => each.estimate_line?.resource_role_id)
      .filter((each) => each !== undefined && each !== null);
    expect(employed.length).toBeGreaterThan(0);
    expect(within(groups[0] ?? list).getAllByRole("option").length).toBeLessThanOrEqual(
      new Set(employed).size,
    );
  });
});

describe("« Insérer, puis une autre » [US-3650]", () => {
  it("creates the lines one after the other, each after the one just created, the dialog open between them, and the last by « Insérer », one write each", async () => {
    const client = serve({
      [CREATE]: CREATED.map((name) => ({ example: name, status: 201 as const })),
    });
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    expect(await screen.findByText("Ligne créée.")).toBeVisible();
    // The dialog stays open on the search, emptied, the nature kept.
    const search = within(dialog).getByRole("combobox", { name: "Catégorie" });
    await waitFor(() => {
      expect(sent(client)).toHaveLength(1);
    });
    expect(screen.getByRole("dialog", { name: "Insérer une ligne" })).toBe(dialog);
    expect(search).toHaveValue("");
    expect(search).toHaveFocus();
    expect(within(dialog).getByRole("button", { name: "Débours" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(sent(client)).toHaveLength(2);
    });
    // The second answer is awaited before the third line goes: the last by « Insérer ».
    await waitFor(() => {
      expect(within(dialog).getByRole("button", { name: "Insérer" })).not.toHaveAttribute(
        "aria-busy",
        "true",
      );
    });
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    const bodies = sent(client);
    expect(bodies).toHaveLength(3);
    const task = estimate.items[TASK];
    expect(bodies[0]).toMatchObject({ kind: "estimate_line", parent_id: task?.node_id });
    expect(bodies[0]).not.toHaveProperty("after_node_id");
    expect(bodies[1]).toMatchObject({ parent_id: task?.node_id, after_node_id: ids[0] });
    expect(bodies[2]).toMatchObject({ parent_id: task?.node_id, after_node_id: ids[1] });
  });

  it("gives the focus, once the dialog is closed, to the last line created, in the grid read anew [WF-IHM-0040-A]", async () => {
    holdReading(router.refresh);
    serve({ [CREATE]: CREATED.map((name) => ({ example: name, status: 201 as const })) });
    const view = render(estimateGrid(), { wrapper: Reading });
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    // The first reading ends, the grid unchanged; the one the closing asks is the one that brings the line.
    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    // The grid is read anew, which brings the line created last: the active cell follows it.
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    const line = (example(CREATED[1]) as NodesWritten).nodes[0];
    expect(line).toBeDefined();
    const items = [...estimate.items];
    items.splice(TASK + 1, 0, { ...line, row_number: 9000 } as NodeList["items"][number]);
    await act(async () => {
      view.rerender(estimateGrid({ ...estimate, items }));
      releaseReading();
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(labelAt(TASK + 1)).toHaveFocus();
    });
  });

  it("reads the grid anew when the dialog of a chain is cancelled, for the focus to go to the last line created [WF-IHM-0040-A]", async () => {
    serve({ [CREATE]: CREATED.map((name) => ({ example: name, status: 201 as const })) });
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(router.refresh).toHaveBeenCalledTimes(2);
  });

  it("closes on a refusal, told above the grid, the lines before it staying created [US-3650]", async () => {
    const client = serve({
      [CREATE]: [
        { example: CREATED[0], status: 201 },
        { problem: example("estimate_line_completed_refused") as Problem & { status: 409 } },
      ],
    });
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Condition non remplie");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(sent(client)).toHaveLength(2);
  });

  it("serves the remaining to commit too, which shares the dialog [US-3650]", async () => {
    const client = serve({ [CREATE]: { example: CREATED[0], status: 201 } });
    render(remainingGrid());
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(sent(client)).toHaveLength(1);
    });
    expect(screen.getByRole("dialog", { name: "Insérer une ligne" })).toBeInTheDocument();
    expect(sent(client)[0]).toMatchObject({
      kind: "estimate_line",
      estimate_line: { cost_category_id: EXPENSE?.cost_category_id },
    });
    expect(ROLE).toBeDefined();
  });
});
