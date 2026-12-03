// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import {
  act,
  createEvent,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { findOffer } from "@/components/commands/offer";
import type { Revision } from "@/components/context/read-only";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  reached,
} from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { menuItemIn } from "@/test/menu";
import {
  APPLY,
  BLOCK,
  cell,
  copied,
  FIRST,
  LINE,
  pasteOn,
  PREVIEW,
  renderGrid,
} from "@/test/paste-grid";
import { estimateReference } from "@/test/reference";

import { ESTIMATE_GRID } from "./estimate";
import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn, NodesWritten } from "./nodes";
import { breakdownItems, type WorkBreakdownReading } from "./planning-attachment";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// The grid busy with any of its writes — a gesture, a cell entered, a paste applied —, and what an
// answer does once the grid shows another structure (decision of the author of 2026-10-21, #1224).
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
const NODES = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const MOVE = `POST ${NODES}/move` as const;
const TASK = `PATCH ${NODES}/{node_id}/task` as const;
const DELETE = `DELETE ${NODES}/{node_id}` as const;
const PREDECESSORS = `PUT ${NODES}/{node_id}/predecessors` as const;
const SKELETON = "POST /projects/{project_id}/revisions/{revision_id}/skeleton";
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo";
// The main structure of the current revision of the witness project, and the amendment 2 prepared
// beside it, as the examples name them.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const AMENDMENT = { ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000203" };
const VERSION = 1;
const nested = example("nodes_nested") as NodeList;
const breakdown = breakdownItems(example("work_breakdown") as WorkBreakdownReading);
const MOUNTING = nested.items.findIndex(
  (node) => node.task?.label === "Montage des armoires sur site",
);
const COMMISSIONING = nested.items.findIndex((node) => node.task?.label === "Mise en service");
// The nested tasks read anew without « Réception usine », a row above the mounting: the
// mounting is one row up.
const RECEPTION = nested.items.findIndex((node) => node.task?.label === "Réception usine");
const withoutReception: NodeList = {
  ...nested,
  items: nested.items.filter((_, index) => index !== RECEPTION),
};
const empty = example("nodes_empty") as NodeList;
// The skeleton the revision opened today offers, its main structure without a task.
const skeleton = findOffer(
  (example("revision_without_tasks") as Revision).available_commands,
  "generate_skeleton",
);

// The columns these tests write in — the label, the attachment, the predecessors —, the others
// hidden, the Gantt among them: each indentation renders the grid anew two or three times, and the
// whole grid, its Gantt drawn, took twice as long, near a second for the test of a late answer on
// the workstation, past its five seconds on a runner of the chain under coverage (#1474).
const WRITTEN = new Set(["label", "work_breakdown", "predecessors"]);
const PREFERENCES = {
  hidden_columns: PLANNING_GRID.columns
    .map((column) => column.key)
    .filter((key) => !WRITTEN.has(key)),
  known_columns: PLANNING_GRID.columns.map((column) => column.key),
};

/** Serve the fake back, the calls of a route held until `hold` settles, and give it back. */
function serve(answers: FakeAnswers, held?: { route: string; until: Promise<unknown> }) {
  const client = fakeClient(answers, {
    hold: (route) => (route === held?.route ? held.until : undefined),
  });
  server.client = client;
  return client;
}

/**
 * The grid of the planning of tasks — the nested ones unless told — on a structure, entered, its
 * attachment too, and the skeleton when it is offered; only the columns written are shown.
 */
function grid(
  structure = STRUCTURE,
  { nodes = nested, offer }: { readonly nodes?: NodeList; readonly offer?: typeof skeleton } = {},
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={structure}
        structureVersion={VERSION}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={PREFERENCES}
        undoable
        editable
        breakdown={breakdown}
        skeleton={offer}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row of the grid, by its index, and of a column, by its key. */
function cellAt(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** Make a cell the active one, as a click does. */
async function activate(target: HTMLElement) {
  await act(async () => {
    target.focus();
    await Promise.resolve();
  });
}

/** Indent the task of a row from the keyboard, as Alt+Shift+Right does. */
async function indent(row: number) {
  await activate(cellAt(row, "label"));
  await userEvent.keyboard("{Alt>}{Shift>}{ArrowRight}{/Shift}{/Alt}");
}

/** What a drag carries, as far as the grid reads and writes it: the types of what it was given. */
function dataTransfer(types: string[] = []) {
  return {
    types,
    setData: vi.fn((type: string) => {
      types.push(type);
    }),
    effectAllowed: "",
    dropEffect: "",
  };
}

/** Fire an event of a drag on an element, carrying what it carries, at a height. */
function drag(
  type: "dragStart" | "dragOver" | "drop",
  target: HTMLElement,
  carried: ReturnType<typeof dataTransfer>,
  clientY = 0,
): void {
  // The event of a drag in the document of the tests carries neither what is dragged nor where.
  const event = createEvent[type](target);
  Object.defineProperty(event, "dataTransfer", { value: carried });
  Object.defineProperty(event, "clientY", { value: clientY });
  fireEvent(target, event);
}

/**
 * Drag the handle of a row and drop it on the upper quarter of the label of another, rows of 28
 * points: before it.
 */
function dropBefore(from: number, over: number) {
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(
    DOMRect.fromRect({ x: 0, y: 100, width: 100, height: 28 }),
  );
  const carried = dataTransfer();
  drag("dragStart", cellAt(from, "row_number"), carried);
  const target = cellAt(over, "label");
  drag("dragOver", target, carried, 102);
  drag("drop", target, carried, 102);
}

/** The moves the fake back received, as the grid sent them. */
function moves(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === MOVE).map((call) => call.body);
}

beforeEach(async () => {
  // The test before may end with a menu open: its unmount, at the cleanup, leaves a timer of the
  // focus scope of Radix, which gives the focus back to the page when it fires. Let it fire before
  // the test begins, else it takes the focus from the first cell this one activates (#1224).
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  window.sessionStorage.clear();
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("a grid busy with any of its writes", () => {
  it("holds the gestures while a cell written is under way, and moves with the version it reached once answered (#1224)", async () => {
    // The attachment of the mounting under way: the indentation pressed meanwhile would leave with
    // the version the answer is about to move on, and be refused.
    const hold = held();
    const client = serve(
      { [TASK]: "task_attached", [MOVE]: "nodes_indented" },
      { route: TASK, until: hold.until },
    );
    render(grid());
    await activate(cellAt(MOUNTING, "work_breakdown"));
    await userEvent.keyboard("P{Enter}");
    const table = screen.getByRole("treegrid");
    await vi.waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "true");
    });
    await indent(MOUNTING);
    expect(moves(client)).toEqual([]);
    fireEvent.contextMenu(cellAt(MOUNTING, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).getByRole("menuitem", { name: "Indenter" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await userEvent.keyboard("{Escape}");
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await vi.waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "false");
    });
    await indent(MOUNTING);
    await screen.findByText(/indentée\.$/);
    expect(reached("nodes_indented")).not.toBe(VERSION);
    expect(moves(client)).toMatchObject([{ lock_version: reached("nodes_indented") }]);
  });

  it("holds the gestures while the predecessors entered are under way, and moves with the version they reached once answered (#1224)", async () => {
    // The links of the mounting under way: the indentation pressed meanwhile would leave with the
    // version the answer is about to move on, and be refused.
    const hold = held();
    const client = serve(
      { [PREDECESSORS]: "predecessor_set", [MOVE]: "nodes_indented" },
      { route: PREDECESSORS, until: hold.until },
    );
    render(grid());
    await activate(cellAt(MOUNTING, "predecessors"));
    await userEvent.keyboard("{F2}");
    const field = within(screen.getByRole("treegrid")).getByRole("textbox");
    await userEvent.clear(field);
    await userEvent.type(field, "14FD+2 j{Enter}");
    const table = screen.getByRole("treegrid");
    await vi.waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "true");
    });
    await indent(MOUNTING);
    expect(moves(client)).toEqual([]);
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await vi.waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "false");
    });
    // The answer is that of the witness at full size: the mounting in it is the first of its
    // siblings, so that the gesture is made on the task after it, « Mise en service ».
    await indent(COMMISSIONING);
    await screen.findByText(/indentée\.$/);
    expect(moves(client)).toMatchObject([{ lock_version: reached("nodes_indented") }]);
  });

  it("holds the gestures while the skeleton generated is under way (#1224)", async () => {
    // The skeleton moves the structure on: a first task inserted meanwhile would leave with the
    // version its answer is about to move on, and be refused.
    const hold = held();
    serve(
      { [SKELETON]: { example: "skeleton_generated", status: 201 } },
      { route: SKELETON, until: hold.until },
    );
    render(grid(STRUCTURE, { nodes: empty, offer: skeleton }));
    await userEvent.click(
      screen.getByRole("button", { name: "Engendrer le squelette de planning" }),
    );
    const table = screen.getByRole("treegrid");
    await vi.waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "true");
    });
    const first = screen.getByRole("button", { name: "Insérer une tâche" });
    expect(first).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(first);
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await vi.waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "false");
    });
  });

  it("holds the gestures while a paste applied is under way (#1224)", async () => {
    const hold = held();
    serve(
      { [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" },
      { route: APPLY, until: hold.until },
    );
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
    fireEvent.contextMenu(cell(FIRST - 1, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(await menuItemIn(menu, "Insérer au-dessous")).toHaveAttribute("aria-disabled", "true");
    await userEvent.keyboard("{Escape}");
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    fireEvent.contextMenu(cell(FIRST - 1, "label"), { clientX: 300, clientY: 200 });
    const after = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(await menuItemIn(after, "Insérer au-dessous")).not.toHaveAttribute("aria-disabled");
  });

  it("applies nothing of an answer once the grid shows another structure: no reading anew, nor its version (#1224)", async () => {
    // A move sent in the main structure, answered once the grid shows the amendment: the grid is
    // not read anew for it, nor waits for it, and the next move of the amendment carries its own
    // version.
    const hold = held();
    const client = serve({ [MOVE]: "nodes_indented" }, { route: MOVE, until: hold.until });
    const view = render(grid());
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(1);
    });
    view.rerender(grid(AMENDMENT));
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await screen.findByText(/indentée\.$/);
    expect(router.refresh).not.toHaveBeenCalled();
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(2);
    });
    expect(moves(client)[1]).toMatchObject({ lock_version: VERSION });
    // Its own answer, in the structure shown, reads the grid anew.
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
  });

  it("keeps the version the other structure moved on to by its own writes when a late answer of the first arrives (#1224)", async () => {
    // A move sent in the main structure, held, answered at the version of `nodes_moved`, once the
    // amendment shown moved on to that of `nodes_indented` by a move of its own: the amendment
    // keeps its own, the main structure takes the one of the late answer.
    const hold = held();
    const client = fakeClient(
      { [MOVE]: ["nodes_moved", "nodes_indented"] },
      { hold: (route, index) => (route === MOVE && index === 0 ? hold.until : undefined) },
    );
    server.client = client;
    const view = render(grid());
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(1);
    });
    view.rerender(grid(AMENDMENT));
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    await act(async () => {
      hold.release();
      await hold.until;
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    // The late answer reads nothing anew for the amendment.
    expect(router.refresh).toHaveBeenCalledTimes(1);
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(3);
    });
    // The versions read differ from each other and from the page's: else these checks would not
    // tell them apart.
    expect(new Set([VERSION, reached("nodes_indented"), reached("nodes_moved")]).size).toBe(3);
    expect(moves(client)[2]).toMatchObject({ lock_version: reached("nodes_indented") });
    // Back on the main structure, the next move carries the version its own answer reached.
    view.rerender(grid());
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(4);
    });
    expect(moves(client)[3]).toMatchObject({ lock_version: reached("nodes_moved") });
  });

  /**
   * A move sent in the main structure, answered once the grid shows the amendment, then the main
   * structure shown again, read anew with the mounting one row up. Whether the focus was left on
   * the page first.
   */
  async function movedThenReread(blurred: boolean) {
    const hold = held();
    const client = serve({ [MOVE]: "nodes_indented" }, { route: MOVE, until: hold.until });
    const view = render(grid());
    await indent(MOUNTING);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(1);
    });
    view.rerender(grid(AMENDMENT));
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await screen.findByText(/indentée\.$/);
    if (blurred) {
      act(() => {
        if (document.activeElement instanceof HTMLElement) {
          document.activeElement.blur();
        }
      });
    }
    view.rerender(grid(STRUCTURE, { nodes: withoutReception }));
    expect(cellAt(MOUNTING - 1, "label")).toHaveTextContent("Montage des armoires sur site");
  }

  it("follows no row moved in a structure left once back on it (#1224)", async () => {
    // The focus left on the page: a row focused is followed by its key whatever moved it (#5605),
    // and would say nothing of the move. The active cell stays where it is, the row the late
    // answer moved is not followed.
    await movedThenReread(true);
    expect(cellAt(MOUNTING - 1, "label")).toHaveAttribute("tabindex", "-1");
    expect(cellAt(MOUNTING, "label")).toHaveAttribute("tabindex", "0");
  });

  it("follows the row focused, once back on a structure left, when a reading moves it (#1224, #5605)", async () => {
    // The focus stayed in the grid, on the row of the move: followed by its key, the active cell
    // goes with the mounting one row up.
    await movedThenReread(false);
    expect(cellAt(MOUNTING - 1, "label")).toHaveAttribute("tabindex", "0");
    expect(cellAt(MOUNTING, "label")).toHaveAttribute("tabindex", "-1");
  });
});

// The move of « Transport et manutention » up among the lines of « Revue 1.1.3 »
// (`nodes_reordered`): the lines it passes, « Sous-traitance » and « Heures de supervision », go
// down a rank, written by the server. The reading before it: the ancestors the answer gives, then
// the three lines in their former order, Transport last, each one version short of the answer's,
// each in the rank and the row the answer gives the line now in its place.
const reordered = example("nodes_reordered") as NodesWritten;
const [TRANSPORT, SUBCONTRACTING, SUPERVISION] = reordered.nodes;
const beforeReorder: NodeList = {
  ...nested,
  items: [
    ...reordered.ancestors,
    ...[SUBCONTRACTING, SUPERVISION, TRANSPORT].flatMap((node, at) =>
      node === undefined
        ? []
        : [
            {
              ...node,
              lock_version: node.lock_version - 1,
              row_number: reordered.nodes[at]?.row_number ?? node.row_number,
              position: reordered.nodes[at]?.position ?? node.position,
            },
          ],
    ),
  ],
};
// The estimate shows the labels and the quantities alone.
const LINES_PREFERENCES = {
  hidden_columns: ESTIMATE_GRID.columns
    .map((column) => column.key)
    .filter((key) => key !== "label" && key !== "quantity"),
  known_columns: ESTIMATE_GRID.columns.map((column) => column.key),
};

/** The grid of the estimate on the rows read, entered. */
function estimate(nodes: NodeList) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        filters={{}}
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={VERSION}
        reference={estimateReference()}
        editable
        tasksEditable
        query={NO_QUERY}
        preferences={LINES_PREFERENCES}
      />
    </NextIntlClientProvider>
  );
}

/** The index of the row whose label cell reads a text. */
function rowLabelled(text: string): number {
  const found = [
    ...screen.getByRole("treegrid").querySelectorAll<HTMLElement>('td[data-column="label"]'),
  ].find((each) => each.textContent.includes(text));
  if (found === undefined) {
    throw new Error(`no row labelled ${text}`);
  }
  return Number(found.dataset.row);
}

/** The bodies a route of the fake back was called with. */
function sentTo(client: FakeClient, route: string): unknown[] {
  return client.calls.filter((call) => call.route === route).map((call) => call.body);
}

describe("a cell entered after a gesture, before the reading anew (FGR-05, #4433)", () => {
  it("writes the node an indentation moved with the version the answer gave it, before the reading anew [US-3910]", async () => {
    // The reading anew is asked, and never brings its rows: the grid shows those read before the
    // gesture, as it does until the reading arrives.
    const client = serve({ [MOVE]: "nodes_indented", [TASK]: "task_attached" });
    render(grid());
    await indent(MOUNTING);
    await screen.findByText(/indentée\.$/);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    // « Installation sur site », which the answer wrote one version past the one read.
    const [moved] = (example("nodes_indented") as NodesWritten).nodes;
    const row = nested.items.findIndex((node) => node.node_id === moved?.node_id);
    expect(nested.items[row]?.lock_version).toBeLessThan(moved?.lock_version ?? 0);
    await activate(cellAt(row, "label"));
    await userEvent.keyboard("Pose{Enter}");
    await vi.waitFor(() => {
      expect(sentTo(client, TASK)).toHaveLength(1);
    });
    expect(sentTo(client, TASK)[0]).toMatchObject({ lock_version: moved?.lock_version });
  });

  it("writes a sibling a move shifted with the version the answer gave it, before the reading anew [US-3910]", async () => {
    // The reading anew is asked, and never brings its rows, as in the test above.
    const client = serve({ [MOVE]: "nodes_reordered", [LINE]: "estimate_line_updated" });
    render(estimate(beforeReorder));
    await activate(cellAt(rowLabelled("Transport et manutention"), "label"));
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    await screen.findByText(/montée d’un rang\.$/);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    // « Sous-traitance », shifted down a rank by the move: the server wrote it one version on.
    const shifted = rowLabelled("Sous-traitance");
    await activate(cellAt(shifted, "quantity"));
    await userEvent.keyboard("3{Enter}");
    await vi.waitFor(() => {
      expect(sentTo(client, LINE)).toHaveLength(1);
    });
    expect(SUBCONTRACTING?.lock_version).toBeGreaterThan(1);
    expect(sentTo(client, LINE)[0]).toMatchObject({ lock_version: SUBCONTRACTING?.lock_version });
  });

  it("writes the node an indentation from the menu of a cell moved with the version the answer gave it, before the reading anew [US-3910]", async () => {
    // The reading anew is asked, and never brings its rows, as in the tests above.
    const client = serve({ [MOVE]: "nodes_indented", [TASK]: "task_attached" });
    render(grid());
    fireEvent.contextMenu(cellAt(MOUNTING, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    await userEvent.click(await menuItemIn(menu, "Indenter"));
    await screen.findByText(/indentée\.$/);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    const [moved] = (example("nodes_indented") as NodesWritten).nodes;
    const row = nested.items.findIndex((node) => node.node_id === moved?.node_id);
    expect(nested.items[row]?.lock_version).toBeLessThan(moved?.lock_version ?? 0);
    await activate(cellAt(row, "label"));
    await userEvent.keyboard("Pose{Enter}");
    await vi.waitFor(() => {
      expect(sentTo(client, TASK)).toHaveLength(1);
    });
    expect(sentTo(client, TASK)[0]).toMatchObject({ lock_version: moved?.lock_version });
  });

  it("writes the node a drop moved with the version the answer gave it, before the reading anew [US-3910]", async () => {
    // « Mise en service » dropped before « Montage des armoires sur site », its sibling above: the
    // fake back answers the indentation's example, whose node is written one version on. The
    // reading anew is asked, and never brings its rows.
    const client = serve({ [MOVE]: "nodes_indented", [TASK]: "task_attached" });
    render(grid());
    dropBefore(COMMISSIONING, MOUNTING);
    await screen.findByText(/déplacée\.$/);
    expect(moves(client)).toHaveLength(1);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    const [moved] = (example("nodes_indented") as NodesWritten).nodes;
    const row = nested.items.findIndex((node) => node.node_id === moved?.node_id);
    expect(nested.items[row]?.lock_version).toBeLessThan(moved?.lock_version ?? 0);
    await activate(cellAt(row, "label"));
    await userEvent.keyboard("Pose{Enter}");
    await vi.waitFor(() => {
      expect(sentTo(client, TASK)).toHaveLength(1);
    });
    expect(sentTo(client, TASK)[0]).toMatchObject({ lock_version: moved?.lock_version });
  });

  it("applies nothing of the answer of a deletion to the rows: only a move does [US-3910]", async () => {
    // « Réception usine » deleted; the answer gives its ancestor « Poste de commande » at a version
    // other than the one the grid read, so that the entry that follows tells which it carries: the
    // one read, the deletion leaving its rows to the reading anew, which never comes here.
    const [ancestor] = (example("node_deleted") as NodesWritten).ancestors;
    const read = (ancestor?.lock_version ?? 0) + 2;
    const nodes: NodeList = {
      ...nested,
      items: nested.items.map((node) =>
        node.node_id === ancestor?.node_id ? { ...node, lock_version: read } : node,
      ),
    };
    const client = serve({ [DELETE]: "node_deleted", [TASK]: "task_attached" });
    render(grid(STRUCTURE, { nodes }));
    fireEvent.contextMenu(cellAt(RECEPTION, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    await userEvent.click(await menuItemIn(menu, "Supprimer"));
    await screen.findByText(/supprimée\.$/);
    expect(sentTo(client, DELETE)).toHaveLength(1);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    const row = nodes.items.findIndex((node) => node.node_id === ancestor?.node_id);
    await activate(cellAt(row, "label"));
    await userEvent.keyboard("Pose{Enter}");
    await vi.waitFor(() => {
      expect(sentTo(client, TASK)).toHaveLength(1);
    });
    expect(sentTo(client, TASK)[0]).toMatchObject({ lock_version: read });
  });

  it("keeps the active cell on the row moved by the keys while the reading anew is held, then follows it [US-3910]", async () => {
    // The answer shown before the reading leaves the mounting where it was: the active cell stays
    // on it, neither followed elsewhere nor dropped. The reading brings it one row up, without
    // « Réception usine »: the active cell follows it there. (A move of a selection from the menu,
    // whose answer the rows show while the focus is elsewhere, is played in
    // `row-selection.dom.test.tsx`.)
    serve({ [MOVE]: "nodes_indented" });
    holdReading(router.refresh);
    render(grid(), { wrapper: Reading });
    await indent(MOUNTING);
    await screen.findByText(/indentée\.$/);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "true");
    expect(cellAt(MOUNTING, "label")).toHaveTextContent("Montage des armoires sur site");
    expect(cellAt(MOUNTING, "label")).toHaveAttribute("tabindex", "0");
    await act(async () => {
      releaseReading(grid(STRUCTURE, { nodes: withoutReception }));
      await Promise.resolve();
    });
    expect(cellAt(MOUNTING - 1, "label")).toHaveTextContent("Montage des armoires sur site");
    expect(cellAt(MOUNTING - 1, "label")).toHaveAttribute("tabindex", "0");
    expect(cellAt(MOUNTING, "label")).toHaveAttribute("tabindex", "-1");
  });
});

describe("a grid busy after an undo until the tree read anew (FGR-05, #4433)", () => {
  it("stays busy once the undo answered, until the page read anew arrives, and moves from it [US-3910]", async () => {
    const client = serve({ [UNDO]: "undo_task_renamed", [MOVE]: "nodes_indented" });
    holdReading(router.refresh);
    render(grid(), { wrapper: Reading });
    const table = screen.getByRole("treegrid");
    await activate(cellAt(MOUNTING, "label"));
    await userEvent.keyboard("{Control>}z{/Control}");
    // The action answered: the undo is said done, the page read anew is held.
    await screen.findByText(/^Modification annulée\./);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(table).toHaveAttribute("aria-busy", "true");
    // A gesture asked there leaves from no neighbour of before the undo: it is not sent. It is said
    // refused, which renders while the reading suspends: it is awaited.
    await act(async () => {
      await indent(MOUNTING);
    });
    expect(moves(client)).toEqual([]);
    // The tree read anew arrives, without « Réception usine »: the grid is no longer busy, and the
    // next move goes from it, with the version the undo moved the structure on to.
    act(() => {
      releaseReading(grid(STRUCTURE, { nodes: withoutReception }));
    });
    await waitFor(() => {
      expect(table).toHaveAttribute("aria-busy", "false");
    });
    await indent(MOUNTING - 1);
    await vi.waitFor(() => {
      expect(moves(client)).toHaveLength(1);
    });
    const undone = example("undo_task_renamed") as {
      readonly written: { readonly structure_lock_version: number };
    };
    expect(moves(client)[0]).toMatchObject({
      lock_version: undone.written.structure_lock_version,
    });
  });
});
