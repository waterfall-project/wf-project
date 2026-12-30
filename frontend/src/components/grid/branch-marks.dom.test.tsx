// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatPlanningDate } from "@/i18n/format";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { Node, NodeList, NodeSortColumn, NodesWritten } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// The grids of a branch (US-4920): the cell that differs marked with the value of the base, as in
// the comparison of two revisions, the row marked only where a value the grid shows differs, and
// the marks a write answers laid on the rows without the branch read anew.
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
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const DELETE =
  "DELETE /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}";
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo";
const NODES = "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
// The amendment 2 of the current revision of the witness project, as the examples name it.
const AMENDMENT = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000203",
};
// The own estimate of « Risque de reprise du câblage », a branch too.
const OWN = { ...AMENDMENT, structure_id: "01926f3a-7c00-7000-8000-000000000209" };
// The installation on site read on the amendment: « Mise en service » modified — moved, its dates,
// its duration and a predecessor —, « Montage des armoires sur site » by its amounts alone,
// « Reprise des essais de câblage » added.
const amendment = example("nodes_amendment") as NodeList;
const amendmentTasks: NodeList = {
  ...amendment,
  items: amendment.items.filter((node) => node.kind === "task"),
};
// The own estimate: « Poste de commande » modified by its dates, its duration and its amounts,
// « Raccordement des borniers » by its hours and its amounts.
const ownEstimate = example("nodes_risk_estimate") as NodeList;

// Every column of the planning but the timelines and the Gantt, which no test here reads: drawn at
// each render an entry makes, the Gantt doubles the time of a test (#1474).
const PLANNING_SHOWN = {
  hidden_columns: ["timelines", "gantt"],
  known_columns: PLANNING_GRID.columns.map((column) => column.key),
};

/** The index of a row of a list, by its label. */
function rowOf(list: NodeList, label: string): number {
  return list.items.findIndex((node) => (node.task?.label ?? node.estimate_line?.label) === label);
}

/** The cell of a row, by its index, and of a column, by its key. */
function cellAt(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** A date of planning in the short form a cell shows it in. */
function short(date: string): string {
  return formatPlanningDate(date, "fr", "short");
}

/** The grid of the planning over the tasks of a branch, entered. */
function planning(nodes: NodeList, structure = AMENDMENT, preferences = PLANNING_SHOWN) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={structure}
        structureVersion={5}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={preferences}
        undoable
        editable
        differential
      />
    </NextIntlClientProvider>
  );
}

/** The grid of the estimate over a branch, read only, with the columns an account keeps. */
function estimate(nodes: NodeList, preferences?: { readonly hidden_columns: string[] }) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={OWN}
        structureVersion={1}
        reference={estimateReference()}
        editable={false}
        tasksEditable={false}
        query={NO_QUERY}
        filters={{}}
        preferences={preferences}
        differential
      />
    </NextIntlClientProvider>
  );
}

/** The grid of the estimate over a branch, open to entry and to undo. */
function entered(nodes: NodeList) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={AMENDMENT}
        structureVersion={5}
        reference={estimateReference()}
        editable
        tasksEditable
        query={NO_QUERY}
        filters={{}}
        preferences={undefined}
        differential
      />
    </NextIntlClientProvider>
  );
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: Parameters<typeof fakeClient>[0]): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  router.refresh.mockClear();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
  server.client = undefined;
});

/** The own estimate, « Poste de commande » modified by its finish alone, pushed back. */
function finishPushedBack(): NodeList {
  return {
    ...ownEstimate,
    items: ownEstimate.items.map((node): Node => {
      const finish = node.base?.task?.finish;
      return node.task?.label === "Poste de commande" && finish !== undefined
        ? { ...node, base: { task: { finish } } }
        : node;
    }),
  };
}

describe("the grids of a branch", () => {
  it("present a task whose finish is pushed back modified in the planning, with the finish of the base, and not in the estimate [WF-RIS-0030-A] [WF-REV-0110-A]", () => {
    // Une tâche dont la fin est repoussée de cinq jours est présentée modifiée dans la grille de
    // planning, avec la date de fin de la structure principale, et ne l'est pas dans la grille de
    // devis.
    const pushed = finishPushedBack();
    const tasks = { ...pushed, items: pushed.items.filter((node) => node.kind === "task") };
    const post = rowOf(tasks, "Poste de commande");
    const base = tasks.items[post]?.base?.task?.finish?.date ?? "";
    const { unmount } = render(planning(tasks, OWN));
    expect(cellAt(post, "diff_mark")).toHaveTextContent("MModifié");
    expect(cellAt(post, "finish")).toHaveTextContent(`Base : ${short(base)}`);
    expect(cellAt(post, "start")).not.toHaveTextContent("Base");
    unmount();
    render(estimate(pushed));
    const row = rowOf(pushed, "Poste de commande");
    expect(cellAt(row, "diff_mark").textContent).toBe("");
    expect(cellAt(row, "label").closest("tr")?.className).not.toContain("bg-diff-modified");
  });

  it("draw the bar of a task modified in the Gantt, which the grid shows explicitly: shown, with the timelines hidden [WF-REV-0110-A] [US-4920]", () => {
    // The Gantt is drawn only when `timelines` is hidden and `gantt` shown (#7043): the other tests
    // of this file hide it, to keep their time.
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1400);
    const pushed = finishPushedBack();
    const tasks = { ...pushed, items: pushed.items.filter((node) => node.kind === "task") };
    const post = rowOf(tasks, "Poste de commande");
    const shown = { ...PLANNING_SHOWN, hidden_columns: ["timelines"] };
    render(planning(tasks, OWN, shown));
    expect(within(cellAt(post, "gantt")).getByRole("img", { name: /^(Du|Jalon) / })).toBeVisible();
  });

  it("present a line whose hours change modified in the estimate, with the hours of the base, and its task not in the planning [WF-RIS-0030-A] [WF-REV-0110-A]", () => {
    // Une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec les
    // 100 heures de la structure principale, et sa tâche ne l'est pas dans la grille de planning.
    const { unmount } = render(estimate(ownEstimate));
    const line = rowOf(ownEstimate, "Raccordement des borniers");
    expect(cellAt(line, "diff_mark")).toHaveTextContent("MModifié");
    expect(cellAt(line, "hours")).toHaveTextContent("Base : 12,5");
    unmount();
    const tasks = { ...ownEstimate, items: ownEstimate.items.filter((n) => n.kind === "task") };
    render(planning(tasks, OWN));
    expect(cellAt(rowOf(tasks, "Câblage des armoires"), "diff_mark").textContent).toBe("");
  });

  it("present an own estimate just created with no row and no cell marked [WF-RIS-0030-A]", () => {
    // La grille d'un devis propre qui vient d'être créé présente les tâches et les lignes de la
    // structure principale, aucune n'étant présentée ajoutée, modifiée ou retirée: the server marks
    // each node unchanged, with no base, as the read of a branch identical to its base does.
    const created = example("comparison_identical") as NodeList;
    render(estimate(created));
    const grid = screen.getByRole("treegrid");
    expect(created.items.every((node) => node.difference === "unchanged" && !node.base)).toBe(true);
    expect(created.items.map((_, row) => cellAt(row, "diff_mark").textContent)).toEqual(
      created.items.map(() => ""),
    );
    expect(grid.textContent).not.toContain("Δ");
    expect(grid.textContent).not.toContain("Base :");
    expect(grid.querySelector("tr[class*='bg-diff-']")).toBeNull();
  });

  it("mark a row modified only by the columns the account shows [US-4920]", () => {
    // The hours and the amounts of « Raccordement des borniers » hidden, nothing the estimate shows
    // of it differs: the row bears no mark, and no tint.
    render(
      estimate(ownEstimate, { hidden_columns: ["hours", "base_amount", "reestimated_amount"] }),
    );
    const line = rowOf(ownEstimate, "Raccordement des borniers");
    expect(cellAt(line, "diff_mark").textContent).toBe("");
    expect(cellAt(line, "label").closest("tr")?.className).not.toContain("bg-diff-");
    expect(cellAt(rowOf(ownEstimate, "Recâblage des armoires"), "diff_mark")).toHaveTextContent(
      "+Ajouté",
    );
  });

  it("keep under « Écarts seulement » every row the branch designates, folded by no run and marked by no cell the grid does not show [US-4920]", () => {
    // The server retains the nodes the amendment designates (`nodes_amendment_differences`):
    // « Montage des armoires sur site », modified by its amounts, stays in the planning, unmarked
    // and unfolded: the fold of the rows without difference is the one of a comparison, which a
    // branch does not read (`difference-fold` applies to `comparing` alone).
    const only = example("nodes_amendment_differences") as NodeList;
    const tasks = { ...only, items: only.items.filter((node) => node.kind === "task") };
    render(planning(tasks));
    expect(tasks.items.map((_, row) => cellAt(row, "label").textContent)).toEqual(
      tasks.items.map((node) => node.task?.label),
    );
    expect(screen.queryByRole("button", { name: /sans écart repliées?/ })).toBeNull();
    expect(screen.getByRole("treegrid").textContent).not.toContain("repliée");
    const mounting = rowOf(tasks, "Montage des armoires sur site");
    expect(tasks.items[mounting]?.difference).toBe("modified");
    expect(cellAt(mounting, "label")).toHaveTextContent("Montage des armoires sur site");
    expect(cellAt(mounting, "diff_mark").textContent).toBe("");
  });

  it("keep their marks after an entry, take those of the tasks it redates, and read nothing anew [US-4920]", async () => {
    // The tasks an entry redates take their mark and the dates of their base (#6985): the duration
    // of « Reprise des essais de câblage », added, entered, the row keeps its `+`;
    // « Mise en service », which it redates, keeps its `M` and shows the start and the finish of
    // the base the answer gives, its duration of the base kept; neither `listNodes` nor a refresh
    // of the page follows.
    const client = serve({ [TASK]: "task_duration_entered_amendment" });
    render(planning(amendmentTasks));
    const added = rowOf(amendmentTasks, "Reprise des essais de câblage");
    const redated = rowOf(amendmentTasks, "Mise en service");
    const amounts = rowOf(amendmentTasks, "Montage des armoires sur site");
    expect(cellAt(redated, "start")).toHaveTextContent(`Base : ${short("2026-12-21")}`);
    await act(async () => {
      cellAt(added, "duration").focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{F2}");
    const field = within(screen.getByRole("treegrid")).getByRole("textbox");
    await userEvent.clear(field);
    await userEvent.type(field, "8{Enter}");
    await vi.waitFor(() => {
      expect(cellAt(redated, "finish")).toHaveTextContent(short("2027-01-20"));
    });
    expect(cellAt(added, "diff_mark")).toHaveTextContent("+Ajouté");
    expect(cellAt(added, "duration")).toHaveTextContent("8");
    expect(cellAt(redated, "diff_mark")).toHaveTextContent("MModifié");
    expect(cellAt(redated, "start")).toHaveTextContent(`Base : ${short("2026-12-21")}`);
    expect(cellAt(redated, "finish")).toHaveTextContent(`Base : ${short("2027-01-01")}`);
    expect(cellAt(redated, "duration")).toHaveTextContent("Base : 10");
    // The summary above, recalculated, keeps the mark of its own dates.
    expect(cellAt(rowOf(amendmentTasks, "Installation sur site"), "diff_mark")).toHaveTextContent(
      "MModifié",
    );
    // Modified by its amounts alone, which the planning does not show: no mark, before or after.
    expect(cellAt(amounts, "diff_mark").textContent).toBe("");
    expect(cellAt(amounts, "finish")).not.toHaveTextContent("Base");
    expect(client.calls.map((call) => call.route)).toEqual([TASK]);
    expect(client.calls.filter((call) => call.route === NODES)).toEqual([]);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("present modified a task moved, by its label, which no cell gives a value of the base for [US-4920]", () => {
    // « Mise en service », moved under « Installation sur site » and its predecessor changed, with
    // the columns that give a value of its base hidden — its amounts, its dates, its duration and
    // its predecessors —: its row bears `M` through the column of its label, which carries the tree
    // (`base.parent_id`), and no cell of it says a value of the base.
    render(
      estimate(amendment, {
        hidden_columns: [
          "hours",
          "base_amount",
          "budgeted_amount",
          "reestimated_amount",
          "duration",
          "start",
          "finish",
          "predecessors",
        ],
      }),
    );
    const moved = rowOf(amendment, "Mise en service");
    expect(amendment.items[moved]?.base?.parent_id).toBeDefined();
    expect(cellAt(moved, "diff_mark")).toHaveTextContent("MModifié");
    expect(cellAt(moved, "label").closest("tr")?.className).toContain("bg-diff-modified");
    expect(cellAt(moved, "label").closest("tr")?.textContent).not.toContain("Base :");
  });

  it("keep a row modified, with the values of its base, after the entry of one of its cells, and read nothing anew [WF-RIS-0030-A] [WF-REV-0110-A]", async () => {
    // Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée:
    // the hours of « Mise en service sur site », already modified by its hours, entered, the row
    // keeps its `M`, the hours their base and another cell of the row its own; neither `listNodes`
    // nor a refresh of the page follows.
    const client = serve({ [LINE]: "estimate_line_hours_amendment" });
    render(entered(amendment));
    const line = rowOf(amendment, "Mise en service sur site");
    expect(cellAt(line, "diff_mark")).toHaveTextContent("MModifié");
    expect(cellAt(line, "hours")).toHaveTextContent("Base : 80");
    expect(cellAt(line, "base_amount")).toHaveTextContent(/Base : 6\s000,00/);
    await act(async () => {
      cellAt(line, "hours").focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("130{Enter}");
    await vi.waitFor(() => {
      expect(cellAt(line, "hours")).toHaveTextContent("130");
    });
    expect(cellAt(line, "base_amount")).toHaveTextContent(/9\s750,00/);
    expect(cellAt(line, "diff_mark")).toHaveTextContent("MModifié");
    expect(cellAt(line, "hours")).toHaveTextContent("Base : 80");
    expect(cellAt(line, "base_amount")).toHaveTextContent(/Base : 6\s000,00/);
    expect(client.calls.map((call) => call.route)).toEqual([LINE]);
    expect(client.calls.filter((call) => call.route === NODES)).toEqual([]);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("show a line deleted as the node of the base it removes, and no more once the undo is read anew under the identifier of the branch [US-4920] [WF-REV-0110-A]", async () => {
    // The deletion is read anew, the page showing the line `removed` under the identifier of the
    // base (`node_deleted_amendment`); the undo answers under that of the branch and reads the page
    // anew, which holds the line once and no row `removed`: nothing of the rows answered by the
    // deletion is kept for the identifier the page no longer holds, so the grid has no need to
    // match the two by their lineage.
    const deleted = example("node_deleted_amendment") as NodesWritten;
    const [removed] = deleted.nodes;
    if (removed === undefined) {
      throw new Error("the deletion answers no node");
    }
    const whole = (node: Node): Node => ({
      ...node,
      difference: "unchanged",
      changes: [],
      base: null,
    });
    const pages = (items: Node[]): NodeList => ({ ...amendment, items });
    const before = pages([...deleted.ancestors.map(whole), whole(removed)]);
    const gone = pages([...deleted.ancestors, removed]);
    const restored: Node = { ...whole(removed), node_id: "01926f3a-7c00-7000-8000-000000009254" };
    const after = pages([...deleted.ancestors.map(whole), restored]);
    const client = serve({ [DELETE]: "node_deleted_amendment", [UNDO]: "undo_task_renamed" });
    const view = render(entered(before));
    const line = rowOf(before, "Borniers");
    await act(async () => {
      cellAt(line, "label").focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Control>}{Delete}{/Control}");
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    view.rerender(entered(gone));
    expect(cellAt(rowOf(gone, "Borniers"), "diff_mark")).toHaveTextContent("Retiré");
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    view.rerender(entered(after));
    const grid = screen.getByRole("treegrid");
    expect(
      [...grid.querySelectorAll("td[data-column='label']")].filter(
        (cell) => cell.textContent === "Borniers",
      ),
    ).toHaveLength(1);
    expect(cellAt(rowOf(after, "Borniers"), "diff_mark").textContent).toBe("");
    expect(grid.textContent).not.toContain("Retiré");
    expect(client.calls.map((call) => call.route)).toEqual([DELETE, UNDO]);
  });
});
