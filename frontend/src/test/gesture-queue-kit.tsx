// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
"use client";

import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, expect, vi } from "vitest";

import type { NodeList, NodeSortColumn } from "@/components/grid/nodes";
import { PLANNING_GRID } from "@/components/grid/planning";
import { PlanningGrid } from "@/components/grid/planning-grid";
import type { GridQuery } from "@/components/grid/query";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";

import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  type Problem,
  reshaped,
} from "./fixtures";
import { address, router, server } from "./gesture-queue-state";
import { holdReading, Reading, releaseReading } from "./held-reading";
import { menuItemIn } from "./menu";

// The grid of the planning as the tests of the queue of its gestures play it
// (`gesture-queue.dom.test.tsx`, `gesture-queue-typed.dom.test.tsx`, US-5740). The reading is held
// as Next holds it, and let go with the rows the service would answer: what a gesture does at its
// turn is read in what it sends.

export const NODES =
  "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
export const MOVE = `POST ${NODES}/move` as const;
export const CREATE = `POST ${NODES}` as const;
export const DELETE = `DELETE ${NODES}/{node_id}` as const;
export const TASK = `PATCH ${NODES}/{node_id}/task` as const;
export const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo" as const;
export const PREVIEW = `POST ${NODES}/paste-preview` as const;
export const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
export const AMENDMENT = { ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000203" };
export const NO_QUERY: GridQuery<NodeSortColumn> = {
  sort: undefined,
  search: undefined,
  size: undefined,
};
export const PREFERENCES = {
  hidden_columns: PLANNING_GRID.columns
    .map((column) => column.key)
    .filter((key) => key !== "label"),
  known_columns: PLANNING_GRID.columns.map((column) => column.key),
};

// « Études », then its five sub-tasks.
export const planning = example("nodes_planning") as NodeList;
export const [STUDIES, DETAIL, DESKS, REVIEW, MILESTONE, FILE] = [0, 1, 2, 3, 4, 5];
export const id = (index: number) => planning.items[index]?.node_id;
export const labelOf = (index: number) => planning.items[index]?.task?.label ?? "";

export const UP = "{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}";
export const DOWN = "{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}";
export const REMOVE = "{Control>}{Delete}{/Control}";
export const UP_KEY = { key: "ArrowUp", altKey: true, shiftKey: true };

export const ANSWERS = {
  [MOVE]: "nodes_moved",
  [CREATE]: { example: "node_created", status: 201 },
  [DELETE]: "node_deleted",
  [TASK]: "task_attached",
  [UNDO]: "undo_task_renamed_one_left",
  [PREVIEW]: "paste_plan",
} as const;
/** The refusal of a move, as the service gives it. */
export const REFUSED_MOVE = {
  problem: example("nodes_move_completed_refused") as Problem & { status: 409 },
};
/** What the grid says of an undo given up behind a gesture that wrote nothing. */
export const GIVEN_UP = CATALOGUES.fr.grid.undo.givenUp;

/** The sub-tasks of « Études » read anew, by their index, in the order given. */
export function readAnew(order: readonly number[]): NodeList {
  const children = order.map((index, rank) => ({ ...planning.items[index], position: rank + 1 }));
  return { ...planning, items: [planning.items[STUDIES], ...children] } as NodeList;
}

/** The grid of the planning, entered, over the nodes and the version its page read. */
export function grid(nodes = planning, version = 1, structure = STRUCTURE) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={structure}
        structureVersion={version}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={PREFERENCES}
        undoable
        editable
      />
    </NextIntlClientProvider>
  );
}

/** Let a write held be answered. */
export async function release(write: ReturnType<typeof held>) {
  await act(async () => {
    write.release();
    await write.until;
  });
}

/**
 * Show the grid, its first write held until `answer`, the reading anew until `read` — or over at
 * once, with the rows it had, where the test says nothing of it (`settle` answers then).
 */
export function show(answers: FakeAnswers = ANSWERS, reads = true) {
  const first = held();
  let calls = 0;
  const client = fakeClient(answers, {
    hold: () => {
      calls += 1;
      return calls === 1 ? first.until : undefined;
    },
  });
  server.client = client;
  if (reads) {
    holdReading(router.refresh);
  }
  const view = render(grid(), { wrapper: Reading });
  return {
    client,
    view,
    /** Answer the first write, and wait for the reading anew it asks. */
    answer: async () => {
      await release(first);
      await waitFor(() => {
        expect(router.refresh).toHaveBeenCalledTimes(1);
      });
    },
    /** Answer it where no reading follows: a refusal, an answer for what is no longer shown. */
    settle: () => release(first),
  };
}

/** Show the grid, its first two writes each held until it is let go, no reading anew held. */
export function showTwo(answers: FakeAnswers) {
  const [first, second] = [held(), held()];
  let calls = 0;
  const client = fakeClient(answers, {
    hold: () => {
      calls += 1;
      return [first, second][calls - 1]?.until;
    },
  });
  server.client = client;
  render(grid(), { wrapper: Reading });
  return { client, first, second };
}

/**
 * Have the service answer the cells written with the rows of these tasks, as it does: the cell of
 * another, which its answer does not hold, is told refused.
 */
export function writes(client: FakeClient, ...written: readonly number[]) {
  reshaped(client, TASK, (answer) => ({
    ...answer,
    nodes: planning.items.filter((_, index) => written.includes(index)),
  }));
}

/** Let the reading under way go, with the rows it reads. */
export async function read(order: readonly number[], version?: number) {
  await act(async () => {
    releaseReading(grid(readAnew(order), version));
    await Promise.resolve();
  });
}

/** The cell of the label of a task, wherever its row is. */
export function cellOf(index: number): HTMLElement {
  const found = [
    ...screen
      .getByRole("treegrid", { hidden: true })
      .querySelectorAll<HTMLElement>('td[data-column="label"]'),
  ].find((each) => each.textContent.includes(labelOf(index)));
  if (found === undefined) {
    throw new Error(`no row « ${labelOf(index)} »`);
  }
  return found;
}

/** The number of the row of a task, by which it is selected. */
export function handleOf(index: number): HTMLElement {
  const found = cellOf(index)
    .closest("tr")
    ?.querySelector<HTMLElement>('td[data-column="row_number"]');
  if (found === null || found === undefined) {
    throw new Error(`no number for « ${labelOf(index)} »`);
  }
  return found;
}

/** Ask a gesture by its key on a task: its cell given the focus, as a click does. */
export async function press(index: number, keys: string) {
  await act(async () => {
    cellOf(index).focus();
    await userEvent.keyboard(keys);
  });
}

/** Choose a gesture in the menu of a task. */
export async function choose(index: number, name: string) {
  fireEvent.contextMenu(cellOf(index), { clientX: 300, clientY: 200 });
  const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(await menuItemIn(menu, name));
}

export const routes = (client: FakeClient) => client.calls.map((call) => call.route);
export const bodyAt = (client: FakeClient, index: number) => client.calls[index]?.body;
/** Wait until so many calls were sent. */
export async function sent(client: FakeClient, count: number) {
  await waitFor(() => {
    expect(client.calls).toHaveLength(count);
  });
}

/** Type in the cell of the label of a task, which opens its entry. */
export async function type(index: number, keys: string) {
  await act(async () => {
    cellOf(index).focus();
    await Promise.resolve();
  });
  await userEvent.keyboard(keys);
}

/** The label of the empty row at the end of the grid. */
export function emptyRow(): HTMLElement {
  const found = screen
    .getByRole("row", { name: "Nouvelle tâche", hidden: true })
    .querySelector<HTMLElement>('td[data-column="label"]');
  if (found === null) {
    throw new Error("no empty row");
  }
  return found;
}

/** Type in the empty row. */
export async function typeNew(keys: string) {
  await act(async () => {
    emptyRow().focus();
    await Promise.resolve();
  });
  await userEvent.keyboard(keys);
}

/** Press « Annuler » in the bar. */
export const undo = () => userEvent.click(screen.getByRole("button", { name: "Annuler" }));

/** Let what would be sent by mistake be sent. */
export async function pause() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

/** The labels written by the cells, or created from the empty row, in the order sent. */
export const labels = (client: FakeClient, route: string) =>
  client.calls
    .filter((call) => call.route === route)
    .map(({ body }) => {
      const { label, task } = body as { label?: string; task?: { label: string } };
      return label ?? task?.label;
    });

/** Set the page a grid is shown in for each test, and let go what one left held. */
export function queuePage() {
  beforeEach(() => {
    window.sessionStorage.clear();
    forgetMessages();
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
    router.refresh.mockReset();
    address.query = "";
  });

  afterEach(() => {
    releaseReading();
    vi.restoreAllMocks();
  });
}
