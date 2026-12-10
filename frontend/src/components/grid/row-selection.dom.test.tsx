// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, expectTypeOf, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient, held } from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";

import type { GridNode, NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import type { RowDrag } from "./row-selection";
import type { RowCommands } from "./undo-commands";

// The selection of contiguous rows by their handles, and their moves — by the keys, by the menu of
// a cell (US-0460/L5) and by a drag (US-0460/L5b) —, through the grid of the planning: rows 1 to 5
// of the example are the five sub-tasks of « Études », ranks 1 to 5, the fourth a milestone.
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
const MOVE =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/move" as const;
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const planning = example("nodes_planning") as NodeList;
const id = (index: number) => planning.items[index]?.node_id;
const [STUDIES, DETAIL, DESKS, REVIEW, MILESTONE, FILE] = [0, 1, 2, 3, 4, 5];
const movedAnswer = example("nodes_moved") as { structure_lock_version: number };
/** The counter of the structure the first move answers, which the next move sends. */
const MOVED_VERSION = movedAnswer.structure_lock_version;

/** Serve the fake back, its answers held until `hold` settles if one is given. */
function serve(hold?: Promise<unknown>): FakeClient {
  const client = fakeClient({ [MOVE]: "nodes_moved" }, { hold: () => hold });
  server.client = client;
  return client;
}

/**
 * The example read anew: the sub-tasks of « Études », by their index, in the order given and ranked
 * again, under the parent given or under « Études ».
 */
function readAnew(
  order: readonly number[],
  parents: Readonly<Record<number, number>> = {},
): NodeList {
  const children = order.map((index) => {
    const node = planning.items[index];
    const parent = parents[index] ?? STUDIES;
    const siblings = order.filter((each) => (parents[each] ?? STUDIES) === parent);
    return {
      ...node,
      parent_id: id(parent),
      level: parent === STUDIES ? node?.level : (node?.level ?? 0) + 1,
      position: siblings.indexOf(index) + 1,
    };
  });
  return { ...planning, items: [planning.items[STUDIES], ...children] } as NodeList;
}

/**
 * Read the grid anew, as Next commits the reading held: the rows and the end of the transition in
 * one commit (`releaseReading`).
 */
async function reread(nodes: NodeList) {
  await act(async () => {
    releaseReading(planningGrid(nodes));
    await Promise.resolve();
  });
}

const UP = "{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}";
const DOWN = "{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}";

/** The grid of the planning, its tasks entered, over the nodes given. */
function planningGrid(nodes: NodeList = planning, editable = true) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={undefined}
        undoable={editable}
        editable={editable}
      />
    </NextIntlClientProvider>
  );
}

/** A cell of the row at an index, by its column. */
function cellAt(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}
const handleAt = (row: number) => cellAt(row, "row_number");
const rowAt = (row: number) => handleAt(row).closest("tr");

/** The rows the grid says are selected, by their index. */
function selectedRows(): number[] {
  return planning.items.flatMap((_, index) =>
    rowAt(index)?.getAttribute("aria-selected") === "true" ? [index] : [],
  );
}

/** Give a cell the focus, as the arrows of the grid would. */
async function focus(cell: HTMLElement) {
  await act(async () => {
    cell.focus();
    await Promise.resolve();
  });
}

/** Press keys while a reading anew suspends the grid, awaited as it is. */
async function keyDuringReading(keys: string) {
  await act(async () => {
    await userEvent.keyboard(keys);
  });
}

/** The moves the fake back received. */
function moved(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === MOVE).map((call) => call.body);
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
  type: "dragStart" | "dragOver" | "drop" | "dragEnd",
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

/** Drag the handle of a row over the cell of another, at a height of its row of 28 points. */
function dragOver(from: number, over: number, offset: number) {
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(
    DOMRect.fromRect({ x: 0, y: 100, width: 100, height: 28 }),
  );
  const carried = dataTransfer();
  drag("dragStart", handleAt(from), carried);
  const target = cellAt(over, "label");
  drag("dragOver", target, carried, 100 + offset);
  return { carried, target };
}

/** Fold or unfold a row by the button of its label. */
async function toggleFold(row: number) {
  await userEvent.click(within(cellAt(row, "label")).getByRole("button"));
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
});

afterEach(() => {
  releaseReading();
  vi.restoreAllMocks();
});

describe("the selection of rows by their handles", () => {
  it("selects a row by a click on its handle, extends it by Shift and a click, and says how many", () => {
    serve();
    render(planningGrid());
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-multiselectable", "true");
    expect(selectedRows()).toEqual([]);
    expect(rowAt(DESKS)).toHaveAttribute("aria-selected", "false");
    fireEvent.click(handleAt(DESKS));
    expect(selectedRows()).toEqual([DESKS]);
    fireEvent.click(handleAt(MILESTONE), { shiftKey: true });
    expect(selectedRows()).toEqual([DESKS, REVIEW, MILESTONE]);
    expect(screen.getByText("3 lignes sélectionnées")).toHaveAttribute("role", "status");
    // A click without Shift starts it anew; a click on another cell leaves it.
    fireEvent.click(handleAt(DETAIL));
    fireEvent.click(cellAt(REVIEW, "label"));
    expect(selectedRows()).toEqual([DETAIL]);
  });

  it("selects from the keyboard on the column of the handles: Space, Shift and the arrows as the active cell moves, Escape lifts it [WF-IHM-0100-A]", async () => {
    // Chaque écran se parcourt entièrement au clavier et le focus reste visible : the selection a
    // click makes is made from the keys, on the handles, the focus moving with it and ringed.
    serve();
    render(planningGrid());
    await focus(handleAt(DESKS));
    await userEvent.keyboard(" ");
    expect(selectedRows()).toEqual([DESKS]);
    await userEvent.keyboard("{Shift>}{ArrowDown}{ArrowDown}{/Shift}");
    expect(selectedRows()).toEqual([DESKS, REVIEW, MILESTONE]);
    expect(handleAt(MILESTONE)).toHaveFocus();
    expect(handleAt(MILESTONE)).toHaveClass("focus-visible:ring-2");
    await userEvent.keyboard("{Shift>}{ArrowUp}{/Shift}");
    expect(selectedRows()).toEqual([DESKS, REVIEW]);
    await userEvent.keyboard("{Escape}");
    expect(selectedRows()).toEqual([]);
  });

  it("extends the selection to the row of the active cell by Shift and Space, the key the register declares with the arrows [US-4340]", async () => {
    serve();
    render(planningGrid());
    await focus(handleAt(DESKS));
    await userEvent.keyboard(" ");
    await userEvent.keyboard("{ArrowDown}{ArrowDown}");
    expect(selectedRows()).toEqual([DESKS]);
    await userEvent.keyboard("{Shift>} {/Shift}");
    expect(selectedRows()).toEqual([DESKS, REVIEW, MILESTONE]);
    expect(handleAt(DESKS).getAttribute("aria-keyshortcuts")).toContain("Shift+Space");
  });

  it("names each handle by the number of its row, describes how it selects and moves, and passes axe [WF-IHM-0100-A]", async () => {
    serve();
    const { container } = render(planningGrid());
    const handle = handleAt(DESKS);
    expect(handle).toHaveAccessibleName("4 — poignée de la ligne");
    expect(handle).toHaveAccessibleDescription(/Alt\+Maj\+↑ et Alt\+Maj\+↓ d’un rang/);
    expect(handle.getAttribute("aria-keyshortcuts")).toContain("Shift+ArrowDown");
    expect(handle).toHaveAttribute("draggable", "true");
    await expectAccessible(container);
  });

  it("selects in a grid read only, which copies its rows, by handles that drag nothing [US-3980]", () => {
    serve();
    render(planningGrid(planning, false));
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-multiselectable", "true");
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(MILESTONE), { shiftKey: true });
    expect(selectedRows()).toEqual([DESKS, REVIEW, MILESTONE]);
    expect(handleAt(DESKS)).not.toHaveAttribute("draggable", "true");
    // The hint says how they select and copy, never how they move.
    expect(handleAt(DESKS)).toHaveAccessibleDescription(/copie la sélection/);
    expect(handleAt(DESKS)).not.toHaveAccessibleDescription(/Alt\+Maj/);
  });

  it("keeps the active cell on its row, selected, when a reading anew moves it", async () => {
    serve();
    const view = render(planningGrid());
    await focus(handleAt(DESKS));
    await userEvent.keyboard(" ");
    const [first, second, desks, review, ...rest] = planning.items;
    const reordered = { ...planning, items: [first, second, review, desks, ...rest] };
    view.rerender(planningGrid(reordered as NodeList));
    expect(handleAt(REVIEW)).toHaveAttribute("tabindex", "0");
    expect(rowAt(REVIEW)).toHaveAttribute("aria-selected", "true");
  });

  it("keeps the active cell on the row that has the focus when a reading anew moves it, unselected, and the next key acts on that row [US-3910]", async () => {
    // #5605: an undo read anew put the row focused one rank lower; the focus went with its row, the
    // active cell stayed at the index of before, and the next move took the row above it.
    const client = serve();
    const view = render(planningGrid());
    await focus(cellAt(REVIEW, "label"));
    view.rerender(planningGrid(readAnew([DETAIL, REVIEW, DESKS, MILESTONE, FILE])));
    expect(cellAt(DESKS, "label")).toHaveTextContent("Revue de conception");
    expect(cellAt(DESKS, "label")).toHaveFocus();
    expect(cellAt(DESKS, "label")).toHaveAttribute("tabindex", "0");
    expect(cellAt(REVIEW, "label")).toHaveAttribute("tabindex", "-1");
    await userEvent.keyboard(DOWN);
    expect(moved(client)).toEqual([
      { node_ids: [id(REVIEW)], parent_id: id(STUDIES), after_node_id: id(DESKS), lock_version: 1 },
    ]);
  });

  it("leaves the active cell where it was when a reading anew moves its row while the focus is out of the grid", async () => {
    serve();
    const view = render(
      <>
        <input aria-label="Champ" />
        {planningGrid()}
      </>,
    );
    await focus(cellAt(REVIEW, "label"));
    await focus(screen.getByRole("textbox", { name: "Champ" }));
    view.rerender(
      <>
        <input aria-label="Champ" />
        {planningGrid(readAnew([DETAIL, REVIEW, DESKS, MILESTONE, FILE]))}
      </>,
    );
    expect(cellAt(REVIEW, "label")).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("textbox", { name: "Champ" })).toHaveFocus();
  });

  it("lifts a selection whose end a reading anew no longer shows, rather than bring it back with it", () => {
    serve();
    const view = render(planningGrid());
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    // A filter leaves the anchor out, and is lifted.
    view.rerender(
      planningGrid({ ...planning, items: planning.items.filter((_, index) => index !== DESKS) }),
    );
    view.rerender(planningGrid());
    expect(selectedRows()).toEqual([]);
    expect(screen.queryByText(/sélectionnée/)).toBeNull();
  });

  it("lifts the selection the folding of a row that bears it takes out, and keeps it when its ends stay shown", async () => {
    serve();
    render(planningGrid());
    // « Études » selected and folded: its ends stay shown, its subordinates go with it uncounted.
    fireEvent.click(handleAt(STUDIES));
    await toggleFold(STUDIES);
    expect(rowAt(STUDIES)).toHaveAttribute("aria-expanded", "false");
    expect(rowAt(STUDIES)).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("1 ligne sélectionnée")).toBeInTheDocument();
    // Its sub-tasks selected, then folded away: lifted, and not brought back by the unfolding.
    await toggleFold(STUDIES);
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    await toggleFold(STUDIES);
    await toggleFold(STUDIES);
    expect(selectedRows()).toEqual([]);
    expect(screen.queryByText(/sélectionnée/)).toBeNull();
  });

  it("keeps the shade of a computed cell in a row selected", () => {
    serve();
    render(planningGrid());
    fireEvent.click(handleAt(STUDIES));
    const computed = rowAt(STUDIES)?.querySelector('td[aria-haspopup="dialog"]');
    expect(computed).toHaveClass("bg-muted");
    expect(rowAt(STUDIES)?.className).toContain(":not([aria-haspopup=dialog])");
  });
});

describe("the moves of a selection", () => {
  it("indents the group of tasks selected under the task above the first one, from the keys [WF-PLA-0080-A]", async () => {
    // L'indentation d'un groupe de tâches déplace le groupe entier sous la tâche précédente : the
    // selection of « Pupitres opérateurs » and « Revue de conception » goes under « Études de
    // détail ».
    const client = serve();
    render(planningGrid());
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowRight}{/Shift}{/Alt}");
    expect(moved(client)).toEqual([
      { node_ids: [id(DESKS), id(REVIEW)], parent_id: id(DETAIL), lock_version: 1 },
    ]);
    expect(
      await screen.findByText("« Pupitres opérateurs » et la ligne suivante indentées."),
    ).toBeVisible();
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("keeps the group indented selected through the reading anew that shows it under the task above [WF-PLA-0080-A]", async () => {
    // L'indentation d'un groupe de tâches déplace le groupe entier sous la tâche précédente : read
    // anew, « Pupitres opérateurs » and « Revue de conception » stand under « Études de détail »,
    // and are still the rows selected.
    holdReading(router.refresh);
    serve();
    render(planningGrid(), { wrapper: Reading });
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowRight}{/Shift}{/Alt}");
    await screen.findByText("« Pupitres opérateurs » et la ligne suivante indentées.");
    await reread(
      readAnew([DETAIL, DESKS, REVIEW, MILESTONE, FILE], { [DESKS]: DETAIL, [REVIEW]: DETAIL }),
    );
    expect(rowAt(DESKS)).toHaveAttribute("aria-level", "3");
    expect(rowAt(REVIEW)).toHaveAttribute("aria-level", "3");
    expect(selectedRows()).toEqual([DESKS, REVIEW]);
    expect(cellAt(REVIEW, "label")).toHaveFocus();
  });

  it("moves the selection down after the sibling below it, from the menu of a cell, and up by the sibling above it going after it", async () => {
    holdReading(router.refresh);
    const client = serve();
    render(planningGrid(), { wrapper: Reading });
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    fireEvent.contextMenu(cellAt(DESKS, "label"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    const items = within(menu)
      .getAllByRole("menuitem")
      .map((item) => item.textContent);
    // The deletion is that of a row alone: not offered on a selection of several.
    expect(items).toEqual(
      expect.arrayContaining(["IndenterAlt+Maj+→", "MonterAlt+Maj+↑", "DescendreAlt+Maj+↓"]),
    );
    expect(items.filter((item) => item.startsWith("Supprimer"))).toEqual([]);
    expect(within(menu).getByRole("menuitem", { name: "Descendre" })).toHaveAttribute(
      "aria-keyshortcuts",
      "Alt+Shift+ArrowDown",
    );
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Descendre" }));
    await screen.findByText("« Pupitres opérateurs » et la ligne suivante descendues d’un rang.");
    // Read anew, the selection is below « Réception des études », at the fourth and the fifth rows,
    // and the active cell with it: the keys go on from there, with no click.
    await reread(readAnew([DETAIL, MILESTONE, DESKS, REVIEW, FILE]));
    expect(selectedRows()).toEqual([3, 4]);
    await userEvent.keyboard(UP);
    expect(moved(client)).toEqual([
      {
        node_ids: [id(DESKS), id(REVIEW)],
        parent_id: id(STUDIES),
        after_node_id: id(MILESTONE),
        lock_version: 1,
      },
      {
        node_ids: [id(MILESTONE)],
        parent_id: id(STUDIES),
        after_node_id: id(REVIEW),
        lock_version: MOVED_VERSION,
      },
    ]);
  });

  it("acts on the row alone from a row out of the selection", async () => {
    const client = serve();
    render(planningGrid());
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    await focus(cellAt(MILESTONE, "label"));
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    expect(moved(client)).toEqual([
      {
        node_ids: [id(REVIEW)],
        parent_id: id(STUDIES),
        after_node_id: id(MILESTONE),
        lock_version: 1,
      },
    ]);
  });
});

describe("the moves through the reading anew they ask", () => {
  it("holds the next move until the reading anew is over, then starts it from the neighbours read", async () => {
    // A B C D, C up, then down before the reading: sent at once, the second would go from the
    // neighbours of before with the version already moved on, and leave A B D C.
    holdReading(router.refresh);
    const client = serve();
    render(planningGrid(), { wrapper: Reading });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard(UP);
    await screen.findByText("« Revue de conception » montée d’un rang.");
    // The key is said refused (US-3700), which renders while the reading suspends: it is awaited.
    await act(async () => {
      await userEvent.keyboard(DOWN);
    });
    expect(moved(client)).toHaveLength(1);
    // The key is taken, and the active cell stays where it was; the grid says it is busy.
    expect(cellAt(REVIEW, "label")).toHaveFocus();
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "true");
    await reread(readAnew([DETAIL, REVIEW, DESKS, MILESTONE, FILE]));
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    await userEvent.keyboard(DOWN);
    expect(moved(client)).toEqual([
      { node_ids: [id(DESKS)], parent_id: id(STUDIES), after_node_id: id(REVIEW), lock_version: 1 },
      {
        node_ids: [id(REVIEW)],
        parent_id: id(STUDIES),
        after_node_id: id(DESKS),
        lock_version: MOVED_VERSION,
      },
    ]);
  });

  it("holds the menu of a cell while the reading anew is under way", async () => {
    holdReading(router.refresh);
    serve();
    render(planningGrid(), { wrapper: Reading });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard(UP);
    await screen.findByText("« Revue de conception » montée d’un rang.");
    // The reading suspends: the opening is awaited as it is.
    await act(async () => {
      fireEvent.contextMenu(cellAt(DESKS, "label"), { clientX: 300, clientY: 200 });
      await Promise.resolve();
    });
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    expect(within(menu).getByRole("menuitem", { name: "Descendre" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("keeps the active cell and the focus on a row moved out of the selection, which the next move takes [WF-IHM-0100-A]", async () => {
    // Chaque écran se parcourt entièrement au clavier et le focus reste visible : the row moved up
    // keeps the focus once read anew, and moves on from the keys alone.
    holdReading(router.refresh);
    const client = serve();
    render(planningGrid(), { wrapper: Reading });
    await focus(cellAt(MILESTONE, "label"));
    await userEvent.keyboard(UP);
    await screen.findByText("« Réception des études » montée d’un rang.");
    // « Réception des études » is now the fourth row, where « Revue de conception » was.
    await reread(readAnew([DETAIL, DESKS, MILESTONE, REVIEW, FILE]));
    expect(cellAt(REVIEW, "label")).toHaveAttribute("tabindex", "0");
    expect(cellAt(REVIEW, "label")).toHaveTextContent("Réception des études");
    expect(cellAt(REVIEW, "label")).toHaveFocus();
    await userEvent.keyboard(UP);
    expect(moved(client)).toEqual([
      {
        node_ids: [id(REVIEW)],
        parent_id: id(STUDIES),
        after_node_id: id(MILESTONE),
        lock_version: 1,
      },
      {
        node_ids: [id(DESKS)],
        parent_id: id(STUDIES),
        after_node_id: id(MILESTONE),
        lock_version: MOVED_VERSION,
      },
    ]);
  });

  it("leaves the active cell and the focus on the row the arrows went to while the reading anew was under way [WF-IHM-0100-A]", async () => {
    // Chaque écran se parcourt entièrement au clavier et le focus reste visible : « Revue de
    // conception » moved up, the user goes on down with the arrows before the reading comes, and
    // the reading does not take them back to the row moved.
    holdReading(router.refresh);
    serve();
    render(planningGrid(), { wrapper: Reading });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard(UP);
    await screen.findByText("« Revue de conception » montée d’un rang.");
    await keyDuringReading("{ArrowDown}");
    expect(cellAt(MILESTONE, "label")).toHaveFocus();
    await reread(readAnew([DETAIL, REVIEW, DESKS, MILESTONE, FILE]));
    expect(cellAt(MILESTONE, "label")).toHaveAttribute("tabindex", "0");
    expect(cellAt(MILESTONE, "label")).toHaveFocus();
    expect(cellAt(DESKS, "label")).toHaveAttribute("tabindex", "-1");
  });

  it("leaves AltGr, Shift and an arrow to the grid, which moves the active cell and nothing else [WF-IHM-0100-A]", async () => {
    // Chaque écran se parcourt entièrement au clavier et le focus reste visible : AltGr and an
    // arrow go on through the grid, as the arrows do. AltGr is Ctrl and Alt together, which the
    // document of the tests says held as a browser does.
    const client = serve();
    render(planningGrid());
    await focus(cellAt(DESKS, "label"));
    await userEvent.keyboard("{Control>}{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}{/Control}");
    expect(cellAt(REVIEW, "label")).toHaveFocus();
    expect(moved(client)).toEqual([]);
  });

  it("gives the focus back to the row moved only within the grid: a field that took it as the reading came keeps it [WF-IHM-0100-A]", async () => {
    // Chaque écran se parcourt entièrement au clavier et le focus reste visible : the focus gone
    // out of the grid is not taken back from where the user went.
    holdReading(router.refresh);
    serve();
    const field = (shown: boolean) => (shown ? <input aria-label="Champ" autoFocus /> : null);
    const view = render(
      <>
        {field(false)}
        {planningGrid()}
      </>,
      { wrapper: Reading },
    );
    await focus(cellAt(MILESTONE, "label"));
    await userEvent.keyboard(UP);
    await screen.findByText("« Réception des études » montée d’un rang.");
    // The field is mounted, and takes the focus, in the commit that brings the reading anew.
    await act(async () => {
      view.rerender(
        <>
          {field(true)}
          {planningGrid(readAnew([DETAIL, DESKS, MILESTONE, REVIEW, FILE]))}
        </>,
      );
      releaseReading();
      await Promise.resolve();
    });
    expect(cellAt(REVIEW, "label")).toHaveTextContent("Réception des études");
    expect(cellAt(REVIEW, "label")).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("textbox", { name: "Champ" })).toHaveFocus();
  });

  it("takes Alt, Shift and an arrow a move is not offered for, and leaves the active cell in place", async () => {
    const client = serve();
    render(planningGrid());
    await focus(cellAt(DETAIL, "label"));
    await userEvent.keyboard(UP);
    expect(cellAt(DETAIL, "label")).toHaveAttribute("tabindex", "0");
    expect(cellAt(DETAIL, "label")).toHaveFocus();
    expect(moved(client)).toEqual([]);
  });

  it("moves the rows selected when the gesture was asked, though the selection changed while the write was under way", async () => {
    const hold = held();
    holdReading(router.refresh);
    const client = serve(hold.until);
    render(planningGrid(), { wrapper: Reading });
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard(UP);
    fireEvent.click(handleAt(FILE));
    await act(async () => {
      hold.release();
      await Promise.resolve();
    });
    await screen.findByText("« Pupitres opérateurs » et la ligne suivante montées d’un rang.");
    expect(moved(client)).toEqual([
      {
        node_ids: [id(DETAIL)],
        parent_id: id(STUDIES),
        after_node_id: id(REVIEW),
        lock_version: 1,
      },
    ]);
    // The selection is the one made since, through the reading anew too.
    expect(selectedRows()).toEqual([FILE]);
    await reread(readAnew([DESKS, REVIEW, DETAIL, MILESTONE, FILE]));
    expect(selectedRows()).toEqual([FILE]);
  });
});

describe("the drag of rows by their handles", () => {
  it("drops the selection under a row, its middle shaded, and moves it there, last [WF-PLA-0080-A]", async () => {
    // L'indentation d'un groupe de tâches déplace le groupe entier sous la tâche précédente : the
    // group dragged onto the middle of « Études de détail » goes under it, whole.
    const client = serve();
    render(planningGrid());
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    const { carried, target } = dragOver(DESKS, DETAIL, 14);
    expect(carried.effectAllowed).toBe("move");
    expect(carried.dropEffect).toBe("move");
    expect(rowAt(DETAIL)).toHaveAttribute("data-drop", "into");
    expect(rowAt(DETAIL)?.className).toContain("[&>td]:font-semibold");
    drag("drop", target, carried, 114);
    expect(rowAt(DETAIL)).not.toHaveAttribute("data-drop");
    expect(
      await screen.findByText("« Pupitres opérateurs » et la ligne suivante déplacées."),
    ).toBeVisible();
    expect(moved(client)).toEqual([
      { node_ids: [id(DESKS), id(REVIEW)], parent_id: id(DETAIL), lock_version: 1 },
    ]);
  });

  it("drops a row not selected alone between two rows, before the lower one, after the sibling above it", async () => {
    const client = serve();
    render(planningGrid());
    // The lower quarter of the milestone: between it and « Dossier de conception ».
    const { carried, target } = dragOver(DETAIL, MILESTONE, 25);
    expect(selectedRows()).toEqual([DETAIL]);
    expect(rowAt(MILESTONE + 1)).toHaveAttribute("data-drop", "before");
    expect(rowAt(MILESTONE)).not.toHaveAttribute("data-drop");
    drag("drop", target, carried, 125);
    await screen.findByText("« Études de détail » déplacée.");
    expect(moved(client)).toEqual([
      {
        node_ids: [id(DETAIL)],
        parent_id: id(STUDIES),
        after_node_id: id(MILESTONE),
        lock_version: 1,
      },
    ]);
  });

  it("drops a row after the last row of the grid by its lower quarter, a line under it", async () => {
    const client = serve();
    render(planningGrid());
    const { carried, target } = dragOver(DETAIL, FILE, 25);
    expect(rowAt(FILE)).toHaveAttribute("data-drop", "after");
    drag("drop", target, carried, 125);
    await screen.findByText("« Études de détail » déplacée.");
    expect(moved(client)).toEqual([
      { node_ids: [id(DETAIL)], parent_id: id(STUDIES), after_node_id: id(FILE), lock_version: 1 },
    ]);
  });

  it("shows no indicator and drops nothing where the place is refused: under a milestone, beside the rows dragged", () => {
    const client = serve();
    render(planningGrid());
    const under = dragOver(DESKS, MILESTONE, 14);
    expect(rowAt(MILESTONE)).not.toHaveAttribute("data-drop");
    drag("drop", under.target, under.carried, 114);
    const beside = dragOver(DESKS, DESKS, 2);
    expect(rowAt(DESKS)).not.toHaveAttribute("data-drop");
    drag("drop", beside.target, beside.carried, 102);
    drag("dragEnd", handleAt(DESKS), beside.carried);
    expect(moved(client)).toEqual([]);
  });

  it("takes the indicator away when the drag ends or leaves the grid", () => {
    serve();
    render(planningGrid());
    const { carried } = dragOver(DESKS, DETAIL, 14);
    expect(rowAt(DETAIL)).toHaveAttribute("data-drop", "into");
    drag("dragEnd", handleAt(DESKS), carried);
    expect(rowAt(DETAIL)).not.toHaveAttribute("data-drop");
    const again = dragOver(DESKS, DETAIL, 14);
    fireEvent.dragLeave(again.target, { relatedTarget: document.body });
    expect(rowAt(DETAIL)).not.toHaveAttribute("data-drop");
  });

  it("drops nothing while the grid is busy, then drops from the rows the reading anew shows", async () => {
    holdReading(router.refresh);
    const client = serve();
    render(planningGrid(), { wrapper: Reading });
    await focus(cellAt(REVIEW, "label"));
    await userEvent.keyboard(UP);
    await screen.findByText("« Revue de conception » montée d’un rang.");
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "true");
    // The reading suspends: the drag is awaited as it is.
    await act(async () => {
      const held = dragOver(FILE, DETAIL, 14);
      expect(rowAt(DETAIL)).not.toHaveAttribute("data-drop");
      drag("drop", held.target, held.carried, 114);
      drag("dragEnd", handleAt(FILE), held.carried);
      await Promise.resolve();
    });
    expect(moved(client)).toHaveLength(1);
    await reread(readAnew([DETAIL, REVIEW, DESKS, MILESTONE, FILE]));
    const { carried, target } = dragOver(FILE, DETAIL, 14);
    expect(rowAt(DETAIL)).toHaveAttribute("data-drop", "into");
    drag("drop", target, carried, 114);
    await screen.findByText("« Dossier de conception » déplacée.");
    expect(moved(client)).toEqual([
      { node_ids: [id(DESKS)], parent_id: id(STUDIES), after_node_id: id(REVIEW), lock_version: 1 },
      { node_ids: [id(FILE)], parent_id: id(DETAIL), lock_version: MOVED_VERSION },
    ]);
  });

  it("gives the active cell and the focus to the first of the rows dropped, once read anew [WF-IHM-0100-A]", async () => {
    // Chaque écran se parcourt entièrement au clavier et le focus reste visible : the rows dropped
    // before « Études de détail » are moved on from the keys, with no click.
    holdReading(router.refresh);
    serve();
    render(planningGrid(), { wrapper: Reading });
    fireEvent.click(handleAt(DESKS));
    fireEvent.click(handleAt(REVIEW), { shiftKey: true });
    await focus(handleAt(DESKS));
    const { carried, target } = dragOver(DESKS, DETAIL, 2);
    expect(rowAt(DETAIL)).toHaveAttribute("data-drop", "before");
    drag("drop", target, carried, 102);
    await screen.findByText("« Pupitres opérateurs » et la ligne suivante déplacées.");
    await reread(readAnew([DESKS, REVIEW, DETAIL, MILESTONE, FILE]));
    expect(handleAt(DETAIL)).toHaveAttribute("tabindex", "0");
    expect(cellAt(DETAIL, "label")).toHaveTextContent("Pupitres opérateurs");
    expect(handleAt(DETAIL)).toHaveFocus();
    expect(selectedRows()).toEqual([DETAIL, DESKS]);
  });

  it.each([
    "in the commit that ends the reading, as Next commits it",
    "before the end of the reading",
  ])(
    "gives the focus back to the active cell when the reading anew hides the row dropped, under a summary folded, the rows read anew %s [WF-IHM-0100-A]",
    async (order) => {
      // Chaque écran se parcourt entièrement au clavier et le focus reste visible : « Dossier de
      // conception » dropped under « Études de détail » folded is no longer shown, and the focus
      // does not fall to the page.
      holdReading(router.refresh);
      serve();
      const view = render(
        planningGrid(readAnew([DETAIL, DESKS, REVIEW, MILESTONE, FILE], { [DESKS]: DETAIL })),
        { wrapper: Reading },
      );
      await toggleFold(DETAIL);
      expect(rowAt(DETAIL)).toHaveAttribute("aria-expanded", "false");
      // Folded, « Dossier de conception » is the fifth row shown.
      const file = 4;
      expect(cellAt(file, "label")).toHaveTextContent("Dossier de conception");
      await focus(handleAt(file));
      const { carried, target } = dragOver(file, DETAIL, 14);
      expect(rowAt(DETAIL)).toHaveAttribute("data-drop", "into");
      drag("drop", target, carried, 114);
      await screen.findByText("« Dossier de conception » déplacée.");
      const read = readAnew([DETAIL, DESKS, FILE, REVIEW, MILESTONE], {
        [DESKS]: DETAIL,
        [FILE]: DETAIL,
      });
      if (order.startsWith("in")) {
        // The cell that had the focus is removed by the very commit that ends the reading.
        await reread(read);
      } else {
        // The cell is removed while the reading is under way, whichever commit ends it.
        await act(async () => {
          view.rerender(planningGrid(read));
          await Promise.resolve();
        });
        await act(async () => {
          releaseReading();
          await Promise.resolve();
        });
      }
      expect(screen.queryByText("Dossier de conception")).toBeNull();
      const active = screen.getByRole("treegrid").querySelector('td[tabindex="0"]');
      expect(active).not.toBeNull();
      expect(active).toHaveFocus();
      expect(document.body).not.toHaveFocus();
    },
  );

  it("gives the focus back to a cell of the grid alone: a drop made with the focus on an element outside it, which the reading removes, leaves the focus to the page", async () => {
    holdReading(router.refresh);
    serve();
    const page = (nodes: NodeList, outside: boolean) => (
      <>
        {outside ? <button type="button">Hors de la grille</button> : null}
        {planningGrid(nodes)}
      </>
    );
    render(page(planning, true), { wrapper: Reading });
    screen.getByRole("button", { name: "Hors de la grille" }).focus();
    const { carried, target } = dragOver(FILE, DETAIL, 14);
    drag("drop", target, carried, 114);
    await screen.findByText("« Dossier de conception » déplacée.");
    await act(async () => {
      releaseReading(
        page(readAnew([DETAIL, DESKS, REVIEW, MILESTONE, FILE], { [FILE]: DETAIL }), false),
      );
      await Promise.resolve();
    });
    expect(screen.queryByRole("button", { name: "Hors de la grille" })).toBeNull();
    expect(screen.getByRole("treegrid").contains(document.activeElement)).toBe(false);
  });

  it("drops nothing but what the handles drag, by its type: a text dragged in moves no row", () => {
    const client = serve();
    render(planningGrid());
    const { carried, target } = dragOver(DESKS, DETAIL, 14);
    expect(carried.types).toEqual(["application/x-waterfall-rows"]);
    expect(rowAt(DETAIL)).toHaveAttribute("data-drop", "into");
    // A text carries its own type only.
    const text = dataTransfer(["text/plain"]);
    drag("dragOver", target, text, 114);
    expect(rowAt(DETAIL)).not.toHaveAttribute("data-drop");
    drag("drop", target, text, 114);
    drag("dragEnd", handleAt(DESKS), carried);
    expect(moved(client)).toEqual([]);
  });

  it("drops no row before the first sub-task of a task that bears lines, which the planning does not show", async () => {
    // The place before « Études de détail », second under « Études » after a line the planning does
    // not read, would rest on that line; before « Pupitres opérateurs », on « Études de détail »
    // shown.
    const client = serve();
    const afterLine = {
      ...planning,
      items: planning.items.map((node, index) =>
        index === STUDIES ? node : { ...node, position: node.position + 1 },
      ),
    };
    render(planningGrid(afterLine));
    const first = dragOver(FILE, DETAIL, 2);
    expect(rowAt(DETAIL)).not.toHaveAttribute("data-drop");
    drag("drop", first.target, first.carried, 102);
    drag("dragEnd", handleAt(FILE), first.carried);
    expect(moved(client)).toEqual([]);
    const second = dragOver(FILE, DESKS, 2);
    expect(rowAt(DESKS)).toHaveAttribute("data-drop", "before");
    drag("drop", second.target, second.carried, 102);
    await screen.findByText("« Dossier de conception » déplacée.");
    expect(moved(client)).toEqual([
      { node_ids: [id(FILE)], parent_id: id(STUDIES), after_node_id: id(DETAIL), lock_version: 1 },
    ]);
  });

  it("demands busy of a screen that drags, so that the grid drops nothing before the reading anew", () => {
    const drags: RowDrag<GridNode> = { accepts: () => true, drop: () => undefined };
    const shown = { bar: () => null, menu: () => null };
    expectTypeOf({ ...shown, drag: drags, busy: false }).toExtend<RowCommands<GridNode>>();
    expectTypeOf({ ...shown, drag: drags }).not.toExtend<RowCommands<GridNode>>();
    expectTypeOf(shown).toExtend<RowCommands<GridNode>>();
  });
});
