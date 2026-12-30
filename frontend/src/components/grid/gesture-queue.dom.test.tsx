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
  reached,
} from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { menuItemIn } from "@/test/menu";

import type { NodeList, NodeSortColumn } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// The gestures asked while the write of another, or the reading anew it asks, is under way: they
// wait their turn (US-5740). The reading is held as Next holds it, and let go with the rows the
// service would answer: what a gesture does at its turn is read in what it sends.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NODES = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const MOVE = `POST ${NODES}/move` as const;
const CREATE = `POST ${NODES}` as const;
const DELETE = `DELETE ${NODES}/{node_id}` as const;
const TASK = `PATCH ${NODES}/{node_id}/task` as const;
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo" as const;
const PREVIEW = `POST ${NODES}/paste-preview` as const;
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const AMENDMENT = { ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000203" };
const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const PREFERENCES = {
  hidden_columns: PLANNING_GRID.columns
    .map((column) => column.key)
    .filter((key) => key !== "label"),
  known_columns: PLANNING_GRID.columns.map((column) => column.key),
};

// « Études », then its five sub-tasks.
const planning = example("nodes_planning") as NodeList;
const [STUDIES, DETAIL, DESKS, REVIEW, MILESTONE, FILE] = [0, 1, 2, 3, 4, 5];
const id = (index: number) => planning.items[index]?.node_id;
const labelOf = (index: number) => planning.items[index]?.task?.label ?? "";

const UP = "{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}";
const DOWN = "{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}";
const REMOVE = "{Control>}{Delete}{/Control}";
const UP_KEY = { key: "ArrowUp", altKey: true, shiftKey: true };

const ANSWERS = {
  [MOVE]: "nodes_moved",
  [CREATE]: { example: "node_created", status: 201 },
  [DELETE]: "node_deleted",
  [TASK]: "task_attached",
  [UNDO]: "undo_task_renamed_one_left",
  [PREVIEW]: "paste_plan",
} as const;
/** The refusal of a move, as the service gives it. */
const REFUSED_MOVE = {
  problem: example("nodes_move_completed_refused") as Problem & { status: 409 },
};
/** What the grid says of an undo given up behind a gesture that wrote nothing. */
const GIVEN_UP = CATALOGUES.fr.grid.undo.givenUp;

/** The sub-tasks of « Études » read anew, by their index, in the order given. */
function readAnew(order: readonly number[]): NodeList {
  const children = order.map((index, rank) => ({ ...planning.items[index], position: rank + 1 }));
  return { ...planning, items: [planning.items[STUDIES], ...children] } as NodeList;
}

/** The grid of the planning, entered, over the nodes and the version its page read. */
function grid(nodes = planning, version = 1, structure = STRUCTURE) {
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
async function release(write: ReturnType<typeof held>) {
  await act(async () => {
    write.release();
    await write.until;
  });
}

/**
 * Show the grid, its first write held until `answer`, the reading anew until `read` — or over at
 * once, with the rows it had, where the test says nothing of it (`settle` answers then).
 */
function show(answers: FakeAnswers = ANSWERS, reads = true) {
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

/** Let the reading under way go, with the rows it reads. */
async function read(order: readonly number[], version?: number) {
  await act(async () => {
    releaseReading(grid(readAnew(order), version));
    await Promise.resolve();
  });
}

/** The cell of the label of a task, wherever its row is. */
function cellOf(index: number): HTMLElement {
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
function handleOf(index: number): HTMLElement {
  const found = cellOf(index)
    .closest("tr")
    ?.querySelector<HTMLElement>('td[data-column="row_number"]');
  if (found === null || found === undefined) {
    throw new Error(`no number for « ${labelOf(index)} »`);
  }
  return found;
}

/** Ask a gesture by its key on a task: its cell given the focus, as a click does. */
async function press(index: number, keys: string) {
  await act(async () => {
    cellOf(index).focus();
    await userEvent.keyboard(keys);
  });
}

/** Choose a gesture in the menu of a task. */
async function choose(index: number, name: string) {
  fireEvent.contextMenu(cellOf(index), { clientX: 300, clientY: 200 });
  const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(await menuItemIn(menu, name));
}

const routes = (client: FakeClient) => client.calls.map((call) => call.route);
const bodyAt = (client: FakeClient, index: number) => client.calls[index]?.body;
/** Wait until so many calls were sent. */
async function sent(client: FakeClient, count: number) {
  await waitFor(() => {
    expect(client.calls).toHaveLength(count);
  });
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

describe("the gestures asked while another is written, or read anew [US-5740]", () => {
  it("are each sent in the order asked, once the one before is read anew, from its version and the rows it left [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    // While the move is written, a second; while it is read anew, a third.
    await press(REVIEW, DOWN);
    await answer();
    await press(FILE, REMOVE);
    expect(routes(client)).toEqual([MOVE]);

    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    await sent(client, 2);
    // Down from under « Pupitres opérateurs », which the first move put above it.
    expect(bodyAt(client, 1)).toEqual({
      node_ids: [id(REVIEW)],
      parent_id: id(STUDIES),
      after_node_id: id(DESKS),
      lock_version: reached("nodes_moved"),
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    expect(routes(client)).toEqual([MOVE, MOVE]);

    await read([DETAIL, DESKS, REVIEW, MILESTONE, FILE]);
    await sent(client, 3);
    expect(client.calls[2]?.route).toBe(DELETE);
    expect(client.calls[2]?.path).toContain(id(FILE));
    await screen.findByText(`« ${labelOf(FILE)} » supprimée.`);
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(3);
  });

  it("are given up when their row is gone, which is said, the next going on [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, REMOVE);
    await press(FILE, UP);
    await press(REVIEW, UP);
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    await sent(client, 2);
    expect(bodyAt(client, 1)).toMatchObject({
      node_ids: [id(DESKS)],
      after_node_id: id(REVIEW),
      lock_version: reached("node_deleted"),
    });
    // The gesture done after it does not clear what was said of the one given up.
    await screen.findByText(`« ${labelOf(REVIEW)} » montée d’un rang.`);
    expect(
      screen.getByText(
        `« Monter » n’a pas été fait : la ligne « ${labelOf(FILE)} » n’est plus dans la grille.`,
      ),
    ).toBeVisible();
  });

  it("give up a paste whose row is gone, no preview asked [US-5740]", async () => {
    const { client, answer } = show({ ...ANSWERS, [PREVIEW]: "paste_plan" });
    await press(FILE, REMOVE);
    await act(async () => {
      cellOf(FILE).focus();
      await userEvent.paste("Dossier de recette\n");
    });
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    expect(
      await screen.findByText(
        `« Coller » n’a pas été fait : la ligne « ${labelOf(FILE)} » n’est plus dans la grille.`,
      ),
    ).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });

  it("open their dialog at their turn, and hold the next until it is closed, abandoned [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await press(MILESTONE, UP);
    expect(screen.queryByRole("dialog")).toBeNull();
    await answer();
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    expect(routes(client)).toEqual([MOVE]);
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await sent(client, 2);
    expect(bodyAt(client, 1)).toMatchObject({
      node_ids: [id(DESKS)],
      after_node_id: id(MILESTONE),
      lock_version: reached("nodes_moved"),
    });
  });

  it("leave told what was given up before their dialog opened, once it writes [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, REMOVE);
    await press(FILE, UP);
    await choose(DESKS, "Insérer au-dessous");
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    fireEvent.change(within(dialog).getByRole("textbox", { name: "Libellé" }), {
      target: { value: "Essais" },
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await screen.findByText("« Essais » créée.");
    expect(routes(client)).toEqual([DELETE, CREATE]);
    expect(
      screen.getByText(
        `« Monter » n’a pas été fait : la ligne « ${labelOf(FILE)} » n’est plus dans la grille.`,
      ),
    ).toBeVisible();
  });

  it("open their dialog at their turn, and hold the next until what it writes is read anew [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await press(MILESTONE, UP);
    await answer();
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    fireEvent.change(within(dialog).getByRole("textbox", { name: "Libellé" }), {
      target: { value: "Essais" },
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    expect(routes(client)).toEqual([MOVE, CREATE]);
    expect(bodyAt(client, 1)).toMatchObject({ after_node_id: id(DESKS) });
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    await sent(client, 3);
    expect(bodyAt(client, 2)).toMatchObject({ lock_version: reached("node_created") });
  });

  it("go on after a refusal, which stays told [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: [REFUSED_MOVE, "nodes_moved"] });
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    expect(client.calls).toHaveLength(1);
    await settle();
    await sent(client, 2);
    // Nothing was written by the first: the second leaves from the same version.
    expect(bodyAt(client, 1)).toMatchObject({ node_ids: [id(REVIEW)], lock_version: 1 });
    await screen.findByText(`« ${labelOf(MILESTONE)} » montée d’un rang.`);
    expect(screen.getByRole("alert")).toBeVisible();
  });

  it("wait, after a refusal of a version gone stale, for the page read anew, and leave from its version [US-5740]", async () => {
    const stale = { problem: example("node_delete_stale") as Problem & { status: 412 } };
    const { client, answer } = show({ ...ANSWERS, [MOVE]: [stale, "nodes_moved"] });
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await answer();
    expect(routes(client)).toEqual([MOVE]);
    await read([MILESTONE, DETAIL, REVIEW, DESKS, FILE], 4);
    // Moved first meanwhile by somebody else, the milestone goes no higher: it is said, and the
    // refusal of the move before stays told.
    await screen.findByText(
      `« Monter » n’est plus possible sur « ${labelOf(MILESTONE)} » : rien n’a été fait.`,
    );
    expect(client.calls).toHaveLength(1);
    expect(screen.getByRole("alert")).toBeVisible();
    // Nothing waits any more: the move is sent at once.
    act(() => {
      cellOf(FILE).focus();
    });
    fireEvent.keyDown(cellOf(FILE), UP_KEY);
    await sent(client, 2);
    expect(bodyAt(client, 1)).toMatchObject({ lock_version: 4 });
  });

  it("act on the rows of their selection that remain, in the order then shown [US-5740]", async () => {
    const { client, answer } = show();
    await press(DESKS, REMOVE);
    fireEvent.click(handleOf(DESKS));
    fireEvent.click(handleOf(MILESTONE), { shiftKey: true });
    await press(REVIEW, UP);
    await answer();
    await read([DETAIL, MILESTONE, REVIEW, FILE]);
    await sent(client, 2);
    expect(bodyAt(client, 1)).toEqual({
      node_ids: [id(DETAIL)],
      parent_id: id(STUDIES),
      after_node_id: id(REVIEW),
      lock_version: reached("node_deleted"),
    });
  });

  it("are one for a key held down [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, UP);
    await act(async () => {
      fireEvent.keyDown(cellOf(FILE), UP_KEY);
      fireEvent.keyDown(cellOf(FILE), { ...UP_KEY, repeat: true });
      fireEvent.keyDown(cellOf(FILE), { ...UP_KEY, repeat: true });
      await Promise.resolve();
    });
    await answer();
    await read([DETAIL, DESKS, REVIEW, FILE, MILESTONE]);
    await sent(client, 2);
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    await read([DETAIL, DESKS, FILE, REVIEW, MILESTONE]);
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(2);
    // The cell the gestures were asked from is still the active one.
    expect(cellOf(FILE)).toHaveFocus();
  });

  it("are forgotten with the grid, once it is gone [US-5740]", async () => {
    const { client, view, settle } = show();
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    view.unmount();
    await settle();
    expect(client.calls).toHaveLength(1);
  });

  it("are forgotten with the structure they were asked in, once the grid shows another [US-5740]", async () => {
    const { client, view, settle } = show();
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    view.rerender(grid(planning, 1, AMENDMENT));
    await settle();
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(1);
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

/** Type in the cell of the label of a task, which opens its entry. */
async function type(index: number, keys: string) {
  await act(async () => {
    cellOf(index).focus();
    await Promise.resolve();
  });
  await userEvent.keyboard(keys);
}

/** The label of the empty row at the end of the grid. */
function emptyRow(): HTMLElement {
  const found = screen
    .getByRole("row", { name: "Nouvelle tâche", hidden: true })
    .querySelector<HTMLElement>('td[data-column="label"]');
  if (found === null) {
    throw new Error("no empty row");
  }
  return found;
}

/** Type in the empty row. */
async function typeNew(keys: string) {
  await act(async () => {
    emptyRow().focus();
    await Promise.resolve();
  });
  await userEvent.keyboard(keys);
}

/** Press « Annuler » in the bar. */
const undo = () => userEvent.click(screen.getByRole("button", { name: "Annuler" }));

/** Let what would be sent by mistake be sent. */
async function pause() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

/** The labels written by the cells, or created from the empty row, in the order sent. */
const labels = (client: FakeClient, route: string) =>
  client.calls
    .filter((call) => call.route === route)
    .map(({ body }) => {
      const { label, task } = body as { label?: string; task?: { label: string } };
      return label ?? task?.label;
    });

describe("an entry open while gestures wait [US-5740]", () => {
  it.each([
    ["an insertion", "Insérer au-dessous", () => choose(DESKS, "Insérer au-dessous")],
    [
      "the deletion of a summary",
      `Supprimer « ${labelOf(STUDIES)} » ?`,
      () => press(STUDIES, REMOVE),
    ],
    [
      "the preview of a paste",
      "Coller depuis un tableur",
      async () => {
        await act(async () => {
          cellOf(DESKS).focus();
          await userEvent.paste("Dossier de recette\n");
        });
      },
    ],
  ])(
    "keeps its field: the dialog of %s opens once it is validated, and nothing half typed is written [US-5740]",
    async (_, name, ask) => {
      const { client, settle } = show(ANSWERS, false);
      await press(REVIEW, UP);
      await ask();
      await type(FILE, "Dos");
      await settle();
      await screen.findByText(`« ${labelOf(REVIEW)} » montée d’un rang.`);
      await pause();
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(routes(client)).toEqual([MOVE]);
      await userEvent.keyboard("sier{Enter}");
      expect(await screen.findByRole("dialog", { name })).toBeVisible();
      expect(labels(client, TASK)).toEqual(["Dossier"]);
    },
  );

  it("lets the dialog open once it is abandoned, with nothing written [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await type(FILE, "Dos");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("keeps the field of the empty row too [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await typeNew("Ess");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("ais{Enter}");
    // The label takes its turn behind the insertion asked before it.
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    expect(routes(client)).toEqual([MOVE]);
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await waitFor(() => {
      expect(labels(client, CREATE)).toEqual(["Essais"]);
    });
  });

  it("holds nothing any more once its row is gone, neither validated nor abandoned [US-5740]", async () => {
    const { client, view, settle } = show(ANSWERS, false);
    await press(FILE, REMOVE);
    await choose(DESKS, "Insérer au-dessous");
    await type(FILE, "Dos");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    view.rerender(grid(readAnew([DETAIL, DESKS, REVIEW, MILESTONE])));
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });

  it("keeps its field while a duplication asked before it is refused, whose preview then opens [US-5740]", async () => {
    const { client, settle } = show(
      { ...ANSWERS, [PREVIEW]: "paste_plan_unknown_category" },
      false,
    );
    fireEvent.keyDown(cellOf(REVIEW), { key: "d", ctrlKey: true });
    await sent(client, 1);
    await type(FILE, "Dos");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(await screen.findByRole("dialog", { name: "Coller depuis un tableur" })).toBeVisible();
    expect(routes(client)).toEqual([PREVIEW]);
  });
});

describe("what is typed and the undos that wait [US-5740]", () => {
  it("has the cells validated after an undo leave after it, one by one, and be shown meanwhile [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await undo();
    await type(FILE, "Dossier{Enter}");
    expect(screen.getByText("Dossier")).toBeVisible();
    await type(MILESTONE, "Recette{Enter}");
    await pause();
    expect(routes(client)).toEqual([MOVE]);
    await settle();
    await sent(client, 4);
    expect(routes(client)).toEqual([MOVE, UNDO, TASK, TASK]);
    expect(labels(client, TASK)).toEqual(["Dossier", "Recette"]);
  });

  it("has a cell leave at once where no undo waits, a gesture waiting or not [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await type(FILE, "Dossier{Enter}");
    await sent(client, 2);
    expect(routes(client)).toEqual([MOVE, TASK]);
    await settle();
    await sent(client, 3);
  });

  it("sends the cell that waited though the grid shows another structure, the undo forgotten [US-5740]", async () => {
    const { client, view, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await undo();
    await type(FILE, "Dossier{Enter}");
    view.rerender(grid(planning, 1, AMENDMENT));
    await settle();
    await sent(client, 2);
    await pause();
    expect(routes(client)).toEqual([MOVE, TASK]);
    expect(client.calls[1]?.path).toContain(STRUCTURE.structure_id);
  });

  it("creates a label typed after a gesture that waits after it, and undoes it by the undo asked next [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await typeNew("Nouvelle{Enter}");
    await undo();
    await settle();
    await sent(client, 4);
    expect(routes(client)).toEqual([MOVE, MOVE, CREATE, UNDO]);
  });

  it("undoes each label typed by the undo asked after it [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await typeNew("Premiere{Enter}");
    await sent(client, 1);
    await undo();
    await typeNew("Seconde{Enter}");
    await undo();
    await settle();
    await sent(client, 4);
    expect(routes(client)).toEqual([CREATE, UNDO, CREATE, UNDO]);
    expect(labels(client, CREATE)).toEqual(["Premiere", "Seconde"]);
  });

  it("keeps a label refused, and those behind it, without holding the other gestures [US-5740]", async () => {
    const refusal = {
      problem: example("node_create_after_not_sibling") as Problem & { status: 422 },
    };
    const { client, settle } = show(
      { ...ANSWERS, [CREATE]: [refusal, { example: "node_created", status: 201 }] },
      false,
    );
    await typeNew("Premiere{Enter}");
    await sent(client, 1);
    await typeNew("Seconde{Enter}");
    await press(REVIEW, UP);
    await settle();
    await sent(client, 2);
    expect(routes(client)).toEqual([CREATE, MOVE]);
    expect(emptyRow()).toHaveTextContent("Premiere");
    expect(emptyRow()).toHaveTextContent("1 libellé attend la ressaisie de celui-ci.");
    await typeNew("{Enter}{Enter}");
    await sent(client, 4);
    expect(labels(client, CREATE)).toEqual(["Premiere", "Premiere", "Seconde"]);
  });
});

describe("an undo behind a gesture that writes nothing [US-5740]", () => {
  it("is given up when that gesture is refused, which is said, the others going on [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: [REFUSED_MOVE, "nodes_moved"] }, false);
    await press(REVIEW, UP);
    await undo();
    await press(MILESTONE, UP);
    await settle();
    await screen.findByText(`« ${labelOf(MILESTONE)} » montée d’un rang.`);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([MOVE, MOVE]);
    // Asked again, nothing waiting, it is done at once, and what was said goes.
    await undo();
    await sent(client, 3);
    expect(client.calls[2]?.route).toBe(UNDO);
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
  });

  it("is given up when the cell entered before it is refused, the cell validated after it leaving [US-5740]", async () => {
    const refusal = {
      problem: example("node_create_after_not_sibling") as Problem & { status: 422 },
    };
    const { client, settle } = show({ ...ANSWERS, [TASK]: [refusal, "task_attached"] }, false);
    await type(FILE, "Dossier{Enter}");
    await sent(client, 1);
    await undo();
    await type(MILESTONE, "Recette{Enter}");
    await settle();
    await sent(client, 2);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([TASK, TASK]);
  });

  it("is given up when that gesture finds its row gone [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, REMOVE);
    await press(FILE, UP);
    await undo();
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    // The gesture given up before it stays told beside it.
    expect(screen.getByText(/« Monter » n’a pas été fait/)).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });

  it("is given up when that gesture is no longer offered [US-5740]", async () => {
    const { client, answer } = show();
    await press(DESKS, UP);
    await press(DESKS, UP);
    await undo();
    await answer();
    await read([DESKS, DETAIL, REVIEW, MILESTONE, FILE]);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("is given up when the dialog of that gesture is closed, not validated [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await undo();
    await settle();
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("is given up when the paste before it is abandoned [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await act(async () => {
      cellOf(DESKS).focus();
      await userEvent.paste("Dossier de recette\n");
    });
    await undo();
    await settle();
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.keyboard("{Escape}");
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    expect(routes(client)).toEqual([MOVE, PREVIEW]);
  });

  it("is done when it was aimed at a gesture asked since, which wrote, the one behind it given up [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: [REFUSED_MOVE, "nodes_moved"] }, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await undo();
    await undo();
    await settle();
    await sent(client, 3);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([MOVE, MOVE, UNDO]);
  });

  it("is done behind gestures that wrote, and nothing is said given up [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await undo();
    await settle();
    await sent(client, 3);
    expect(routes(client)).toEqual([MOVE, MOVE, UNDO]);
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
  });
});

describe("a gesture that waits on a row folded away meanwhile [US-5740]", () => {
  /** Fold « Études », its sub-tasks no longer shown. */
  async function fold() {
    fireEvent.keyDown(cellOf(STUDIES), {
      key: "_",
      code: "Minus",
      altKey: true,
      shiftKey: true,
    });
    await waitFor(() => {
      expect(() => cellOf(DESKS)).toThrow();
    });
  }

  it("is pasted on that row, among those the grid has [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await act(async () => {
      cellOf(DESKS).focus();
      await userEvent.paste("Dossier de recette\nPlan de recette\n");
    });
    await fold();
    await settle();
    await sent(client, 2);
    expect(client.calls[1]?.route).toBe(PREVIEW);
    expect(bodyAt(client, 1)).toMatchObject({ target_node_id: id(DESKS) });
    expect(screen.queryByText(/« Coller » n’a pas été fait/)).toBeNull();
  });

  it("is duplicated after that row [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(DESKS, "{Control>}d{/Control}");
    await fold();
    await settle();
    await waitFor(() => {
      expect(routes(client)).toContain(PREVIEW);
    });
    expect(bodyAt(client, 1)).toMatchObject({
      target_node_id: id(DESKS),
      source: { node_ids: [id(DESKS)] },
    });
  });
});
