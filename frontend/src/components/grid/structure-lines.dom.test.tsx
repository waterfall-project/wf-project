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
import { GridReading } from "./grid-reading";
import { type NodeList, type NodeSortColumn, type NodesWritten, projectNodes } from "./nodes";
import type { GridQuery } from "./query";
import { REMAINING_FIELDS } from "./remaining";
import { RemainingGrid } from "./remaining-grid";
import { forgetEntry } from "./structure-entry";

// The dialog « Insérer une ligne » of the estimate and of the remaining to commit (US-3650): what
// it sends to `createNode` line after line, what it keeps open, and where the focus goes when it
// closes.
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
const NODES =
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes" as const;
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
/**
 * The node the lines the fake back says it created are under (`estimate_line_created`): the task
 * of the rows below carries it, the answer of a creation being found under the parent asked.
 */
const PARENT = (example("estimate_line_created") as NodesWritten).nodes[0]?.parent_id ?? "";
const read = example("nodes_estimate") as NodeList;
const CARRIER = read.items.find((each) => each.task?.label === "Câblage des armoires");
const estimate: NodeList = {
  ...read,
  items: read.items.map((each) =>
    each.node_id === CARRIER?.node_id
      ? { ...each, node_id: PARENT }
      : each.parent_id === CARRIER?.node_id
        ? { ...each, parent_id: PARENT }
        : each,
  ),
};
const TASK = estimate.items.findIndex((each) => each.task?.label === "Câblage des armoires");
const entry = entryReference();
const EXPENSE = entry.categories.find(
  (each) => each.is_active && each.cost_type_kind === "non_labor",
);
const ROLE = entry.roles.find((each) => each.is_active);
/** The category of the first line of expense of the rows. */
const EXPENSE_LINE = estimate.items.find(
  (each) => each.estimate_line != null && each.estimate_line.resource_role_id == null,
)?.estimate_line?.cost_category_id;
// Three lines the fake back says it created under that task, one after the other: the identifiers
// of the first two differ, which the order the lines are chained in is read from.
const CREATED = [
  "estimate_line_created",
  "estimate_line_created_labelled",
  "estimate_line_created",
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

/** Pick a role of labour in the dialog, by its code, typed in the search. */
async function pickRole(dialog: HTMLElement) {
  await userEvent.click(within(dialog).getByRole("button", { name: "Main-d'œuvre" }));
  await userEvent.type(within(dialog).getByRole("combobox", { name: "Rôle" }), ROLE?.code ?? "");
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
    // The first reading ends, the grid unchanged; the one the closing asks is the one that brings
    // the line.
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

  it("reads the nodes alone, never the page, after each line of a chain and again as its dialog closes [US-5740]", async () => {
    const client = serve({
      [CREATE]: CREATED.map((name) => ({ example: name, status: 201 as const })),
      [NODES]: "nodes_estimate",
    });
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <GridReading>
          <EstimateGrid
            page="page-1"
            nodes={estimate}
            structure={STRUCTURE}
            structureVersion={1}
            reference={estimateReference()}
            editable
            tasksEditable
            query={NO_QUERY}
            filters={{}}
            preferences={undefined}
          />
        </GridReading>
      </NextIntlClientProvider>,
    );
    const readings = () => client.calls.filter((call) => call.route === NODES).length;
    const dialog = await openDialog(TASK);
    for (const line of [1, 2]) {
      await pickExpense(dialog);
      await userEvent.click(
        within(dialog).getByRole("button", { name: "Insérer, puis une autre" }),
      );
      await waitFor(() => {
        expect(readings()).toBe(line);
      });
      await waitFor(() => {
        expect(within(dialog).getByRole("button", { name: "Insérer" })).not.toHaveAttribute(
          "aria-busy",
          "true",
        );
      });
    }
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => {
      expect(readings()).toBe(3);
    });
    expect(client.calls.map((call) => call.route)).toEqual([CREATE, NODES, CREATE, NODES, NODES]);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("closes on a refusal, told above the grid, the lines before it staying created and the focus following the last of them [US-3650]", async () => {
    holdReading(router.refresh);
    const client = serve({
      [CREATE]: [
        { example: CREATED[1], status: 201 },
        { problem: example("estimate_line_completed_refused") as Problem & { status: 409 } },
      ],
    });
    const view = render(estimateGrid(), { wrapper: Reading });
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Condition non remplie");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(sent(client)).toHaveLength(2);
    // The grid is read anew, which brings the line created before the refusal: the cell follows it.
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    const line = (example(CREATED[1]) as NodesWritten).nodes[0];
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

  it("ignores what is validated while a line is being written, says so, and empties nothing before the answer [US-3650]", async () => {
    let answer: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      answer = resolve;
    });
    const client = fakeClient(
      { [CREATE]: CREATED.map((name) => ({ example: name, status: 201 as const })) },
      { hold: (route, index) => (route === CREATE && index === 0 ? gate : undefined) },
    );
    server.client = client;
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    const another = within(dialog).getByRole("button", { name: "Insérer, puis une autre" });
    const insert = within(dialog).getByRole("button", { name: "Insérer" });
    await userEvent.click(another);
    await waitFor(() => {
      expect(another).toHaveAttribute("aria-busy", "true");
    });
    expect(another).toHaveAttribute("aria-disabled", "true");
    expect(insert).toHaveAttribute("aria-busy", "true");
    expect(insert).toHaveAttribute("aria-disabled", "true");
    // What is said, and what is kept: the entry stays in the form until the answer.
    expect(within(dialog).getByText(/une saisie validée maintenant/)).toBeVisible();
    const search = within(dialog).getByRole("combobox", { name: "Catégorie" });
    expect(search).not.toHaveValue("");
    // Enter, and the button again, send nothing more.
    await userEvent.click(search);
    await userEvent.keyboard("{Enter}");
    await userEvent.click(another);
    expect(sent(client)).toHaveLength(1);
    expect(within(dialog).getByRole("combobox", { name: "Catégorie" })).not.toHaveValue("");
    await act(async () => {
      answer();
      await gate;
    });
    // The answer empties the form, which starts over on the search.
    await waitFor(() => {
      expect(within(dialog).getByRole("combobox", { name: "Catégorie" })).toHaveValue("");
    });
    expect(within(dialog).getByRole("combobox", { name: "Catégorie" })).toHaveFocus();
    expect(within(dialog).queryByText(/une saisie validée maintenant/)).not.toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Insérer, puis une autre" })).toHaveAttribute(
      "aria-busy",
      "false",
    );
    expect(sent(client)).toHaveLength(1);
  });

  it("does not chain a line after an answer that holds no line under the parent asked, and closes [US-3650]", async () => {
    // The answer of a line created under another task: it is not the line asked, and never the one
    // the next goes after.
    const client = serve({
      [CREATE]: { example: "estimate_line_created_after_subtask", status: 201 },
    });
    render(estimateGrid());
    const dialog = await openDialog(TASK);
    await pickExpense(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer, puis une autre" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    expect(sent(client)).toHaveLength(1);
  });

  it("remembers the nature of a line once it is written, not before nor when it is refused [US-3650]", async () => {
    serve({
      [CREATE]: [
        { problem: example("estimate_line_completed_refused") as Problem & { status: 409 } },
        { example: CREATED[0], status: 201 },
      ],
    });
    render(estimateGrid());
    let dialog = await openDialog(TASK);
    await pickRole(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Condition non remplie");
    // A refused line leaves nothing in the session: the next dialog proposes no nature.
    dialog = await openDialog(TASK);
    expect(within(dialog).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    await pickRole(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    dialog = await openDialog(TASK);
    expect(within(dialog).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("remembers no nature from an answer that holds no line under the parent asked [US-3670]", async () => {
    // Done, but the line it names is under another task: nothing the session could pick again.
    serve({ [CREATE]: { example: "estimate_line_created_after_subtask", status: 201 } });
    render(estimateGrid());
    let dialog = await openDialog(TASK);
    await pickRole(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Insérer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    dialog = await openDialog(TASK);
    expect(within(dialog).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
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

  it("proposes, from a line of expense of the remaining to commit, the nature of its category, and lists its category among those already employed [US-3650]", async () => {
    serve({});
    // The rows as the page hands them: projected on what the remaining to commit reads.
    const projected = projectNodes(estimate, REMAINING_FIELDS);
    const expense = projected.items.findIndex(
      (each) => each.estimate_line?.cost_category_id === EXPENSE_LINE,
    );
    expect(expense).toBeGreaterThanOrEqual(0);
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <RemainingGrid
          nodes={projected}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{ progress: ["started"] }}
          editable
          entry={entryReference()}
          query={NO_QUERY}
          preferences={undefined}
        />
      </NextIntlClientProvider>,
    );
    const dialog = await openDialog(expense);
    expect(within(dialog).getByRole("button", { name: "Débours" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    within(dialog).getByRole("combobox", { name: "Catégorie" }).focus();
    await userEvent.keyboard("{ArrowDown}");
    const groups = within(await screen.findByRole("listbox")).getAllByRole("group");
    expect(groups[0]).toHaveAccessibleName("Déjà employés dans cette révision");
    const employed = entry.categories.find((each) => each.cost_category_id === EXPENSE_LINE);
    expect(
      within(groups[0] ?? dialog)
        .getAllByRole("option")
        .map((each) => each.textContent),
    ).toContain(`${employed?.code ?? ""} · ${employed?.label ?? ""}`);
  });
});
