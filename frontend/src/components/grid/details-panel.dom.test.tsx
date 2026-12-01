// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The pane « Détails » of the grid of the planning (US-3740, WF-PLA-0130): opened by the bar, it
 * follows the active row, takes the focus by Shift and F2 and gives it back by Escape, saves the
 * description by `updateTaskFacet` when the writer leaves the field or changes row, tells a stale
 * version without losing the text, and the note icon of a described task previews it and opens the
 * pane on it.
 */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Selection } from "@tiptap/pm/state";
import type { Editor } from "@tiptap/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, use, useEffect, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  type FakeTiming,
  fakeClient,
  type Problem,
} from "@/test/fixtures";
import { allShown, PREFERENCES } from "@/test/grid-preferences";

import type { NodeList, NodeSortColumn } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import type { GridPreferences } from "./settings";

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
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// The tasks of the studies, none described.
const studies = example("nodes_planning") as NodeList;
const FIRST = 1;
const SECOND = 5;
const DESCRIBED = "**Contexte** des études";

/** The plan, one of its tasks described. */
function described(at: number): NodeList {
  return {
    ...studies,
    items: studies.items.map((node, index) =>
      index === at && node.task != null
        ? { ...node, task: { ...node.task, description: DESCRIBED } }
        : node,
    ),
  };
}

/** The grid of the planning on a plan, entered, with the preferences of the account. */
function grid(nodes: NodeList, extra: GridPreferences = {}, editable = true) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={{ ...allShown(PLANNING_GRID.columns), ...extra }}
        undoable
        editable={editable}
      />
    </NextIntlClientProvider>
  );
}

/** Serve the fake back. */
function serve(answers: FakeAnswers, timing?: FakeTiming): FakeClient {
  const client = fakeClient(answers, timing);
  server.client = client;
  return client;
}

/** The cell of the name of the row at a position. */
function nameAt(row: number): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="label"]`);
  if (found === null) {
    throw new Error(`no name for the row ${row.toString()}`);
  }
  return found;
}

/** What the writer types at the end of the text: a character, in one transaction of its own. */
function typed(text: HTMLElement, character = "!") {
  const { editor } = text as unknown as { editor: Editor };
  act(() => {
    editor.view.dispatch(
      editor.state.tr.insertText(character, Selection.atEnd(editor.state.doc).from),
    );
  });
}

/** The writes of a description the fake back received. */
function written(client: FakeClient) {
  return client.calls
    .filter((call) => call.route === TASK)
    .map((call) => ({ node: call.path.split("/").at(-2), body: call.body }));
}

// The reading of the plan the test holds: a transition that suspends until `release`.
const gate: {
  hold: ((reading: Promise<void>) => void) | undefined;
  release: (() => void) | undefined;
} = { hold: undefined, release: undefined };

/** Above the grid: suspends, in the transition of the refresh, while the test holds it. */
function Gate({ children }: { readonly children: ReactNode }) {
  const [held, setHeld] = useState<Promise<void> | undefined>(undefined);
  useEffect(() => {
    gate.hold = setHeld;
  }, []);
  if (held !== undefined) {
    use(held);
  }
  return children;
}

/** The refresh that does not end until `release`. */
function hold() {
  gate.hold?.(
    new Promise<void>((resolve) => {
      gate.release = resolve;
    }),
  );
}

/** Run the gestures during the held reading: React tells a suspense inside a sync `act` a fault. */
async function holding(gestures: () => void) {
  await act(async () => {
    gestures();
    await Promise.resolve();
  });
}

/** Let the held reading end, the plan being what `answer` renders. */
async function release(answer: () => void) {
  await act(async () => {
    answer();
    gate.release?.();
    await Promise.resolve();
  });
}

/** Open the pane by the button of the bar. */
async function open(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Détails" }));
  return screen.getByRole("region", { name: "Détails" });
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockClear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the pane « Détails » of the planning", () => {
  it("is closed until the bar opens it, then holds the editor of the active task and its invite [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(studies));
    const button = screen.getByRole("button", { name: "Détails" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("region", { name: "Détails" })).toBeNull();
    await user.click(nameAt(FIRST));
    const pane = await open(user);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(pane).toHaveTextContent("Détails — Études de détail");
    expect(
      within(pane).getByText(
        "Décrivez le contexte de cette tâche : objectif, hypothèses, interlocuteurs…",
      ),
    ).toBeInTheDocument();
    expect(
      await within(pane).findByRole("textbox", { name: "Description de la tâche" }),
    ).toBeVisible();
    await user.click(button);
    expect(screen.queryByRole("region", { name: "Détails" })).toBeNull();
  });

  it("follows the active row [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(studies));
    await user.click(nameAt(FIRST));
    const pane = await open(user);
    expect(pane).toHaveTextContent("Détails — Études de détail");
    await user.click(nameAt(SECOND));
    expect(pane).toHaveTextContent("Détails — Dossier de conception");
  });

  it("takes the focus by Shift and F2, opening itself, and gives it back to the grid by Escape [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(studies));
    const cell = nameAt(FIRST);
    await user.click(cell);
    await user.keyboard("{Shift>}{F2}{/Shift}");
    const text = await screen.findByRole("textbox", { name: "Description de la tâche" });
    await waitFor(() => {
      expect(text).toHaveFocus();
    });
    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(cell).toHaveFocus();
    });
    // Open, the key takes the focus again.
    await user.keyboard("{Shift>}{F2}{/Shift}");
    await waitFor(() => {
      expect(text).toHaveFocus();
    });
  });

  it("saves the description when the writer leaves the field, by updateTaskFacet with the version read, and says it [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    const client = serve({ [TASK]: "task_description_entered" });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "# Objectif");
    expect(written(client)).toEqual([]);
    await user.keyboard("{Escape}");
    expect(await within(pane).findByText("Enregistré")).toBeInTheDocument();
    expect(written(client)).toEqual([
      {
        node: studies.items[SECOND]?.node_id,
        body: { description: "# Objectif", lock_version: studies.items[SECOND]?.lock_version },
      },
    ]);
  });

  it("saves the description as the row changes [US-3740]", async () => {
    const user = userEvent.setup();
    const client = serve({ [TASK]: "task_description_entered" });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Texte");
    await user.click(nameAt(FIRST));
    await waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]?.node).toBe(studies.items[SECOND]?.node_id);
    expect(pane).toHaveTextContent("Détails — Études de détail");
  });

  it("writes an emptied description as none [US-3740]", async () => {
    const user = userEvent.setup();
    const client = serve({ [TASK]: "task_description_entered" });
    const nodes = described(SECOND);
    render(grid(nodes));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    const { editor } = text as unknown as { editor: Editor };
    act(() => {
      editor.commands.setContent("", { contentType: "markdown", emitUpdate: true });
    });
    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]?.body).toEqual({
      description: null,
      lock_version: nodes.items[SECOND]?.lock_version,
    });
  });

  it("tells a version gone stale, offers to read it again and keeps the text typed [US-3740]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    serve({ [TASK]: { problem } });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Un texte à garder");
    await user.keyboard("{Escape}");
    const alert = await within(pane).findByRole("alert");
    expect(alert).toHaveTextContent("La description n’est pas enregistrée");
    expect(text).toHaveTextContent("Un texte à garder");
    await user.click(within(alert).getByRole("button", { name: "Relire la tâche" }));
    expect(router.refresh).toHaveBeenCalled();
    expect(within(pane).queryByRole("alert")).toBeNull();
  });

  it("tells a refusal that comes after the row changed, and gives the text back on the return to the task [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    const client = serve({ [TASK]: { problem } });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Un texte à garder");
    await user.click(nameAt(FIRST));
    const alert = await within(pane).findByRole("alert");
    expect(alert).toHaveTextContent(
      "La description de « Dossier de conception » n’est pas enregistrée",
    );
    expect(pane).toHaveTextContent("Détails — Études de détail");
    expect(written(client)).toHaveLength(1);
    await user.click(nameAt(SECOND));
    const back = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    expect(back).toHaveTextContent("Un texte à garder");
    expect(within(pane).getByRole("alert")).toHaveTextContent(
      "La description n’est pas enregistrée",
    );
  });

  it("tells a refusal that comes after the pane was closed, once it is opened again [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    const client = serve({ [TASK]: { problem } });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Un texte à garder");
    await user.click(screen.getByRole("button", { name: "Détails" }));
    expect(screen.queryByRole("region", { name: "Détails" })).toBeNull();
    await waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    const again = await open(user);
    expect(await within(again).findByRole("alert")).toHaveTextContent(
      "La description n’est pas enregistrée",
    );
    expect(
      await within(again).findByRole("textbox", { name: "Description de la tâche" }),
    ).toHaveTextContent("Un texte à garder");
  });

  it("says « Enregistré » on the return to a task saved as the row changed [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    const client = serve({ [TASK]: "task_description_entered" });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Texte");
    await user.click(nameAt(FIRST));
    await waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    await user.click(nameAt(SECOND));
    expect(await within(pane).findByText("Enregistré")).toBeInTheDocument();
  });

  it("goes on from the version a save answered when the task is shown again before the answer [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    let release: () => void = () => undefined;
    const gate = new Promise<void>((settle) => {
      release = settle;
    });
    const client = serve(
      { [TASK]: "task_description_entered" },
      { hold: (_route, index) => (index === 0 ? gate : undefined) },
    );
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Premier");
    await user.click(nameAt(FIRST));
    await waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    await user.click(nameAt(SECOND));
    const again = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(again);
    typed(again, "Second");
    await user.keyboard("{Escape}");
    release();
    await waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    const [first, second] = written(client);
    expect(first?.body).toMatchObject({ lock_version: studies.items[SECOND]?.lock_version });
    expect(second?.body).toMatchObject({ lock_version: 2 });
  });

  it("keeps the text completed after a refusal while it saves and once accepted [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    const client = serve({ [TASK]: [{ problem }, "task_description_entered"] });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "X");
    await user.click(nameAt(FIRST));
    await within(pane).findByRole("alert");
    await user.click(nameAt(SECOND));
    const back = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    expect(back).toHaveTextContent("X");
    await user.click(back);
    typed(back, "Z");
    await user.keyboard("{Escape}");
    expect(back).toHaveTextContent("XZ");
    expect(await within(pane).findByText("Enregistré")).toBeInTheDocument();
    expect(written(client)).toHaveLength(2);
    expect(back).toHaveTextContent("XZ");
    expect(within(pane).queryByRole("alert")).toBeNull();
  });

  it("says the state of each task, whatever the order the saves answer in [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    let release: () => void = () => undefined;
    const gate = new Promise<void>((settle) => {
      release = settle;
    });
    const client = serve(
      { [TASK]: "task_description_entered" },
      { hold: (_route, index) => (index === 0 ? gate : undefined) },
    );
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "A");
    await user.click(nameAt(FIRST));
    await waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    const other = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(other);
    typed(other, "B");
    await user.keyboard("{Escape}");
    expect(await within(pane).findByText("Enregistré")).toBeInTheDocument();
    release();
    await act(async () => {
      await gate;
    });
    expect(within(pane).getByText("Enregistré")).toBeInTheDocument();
    expect(within(pane).queryByText("Enregistrement…")).toBeNull();
    await user.click(nameAt(SECOND));
    expect(await within(pane).findByText("Enregistré")).toBeInTheDocument();
  });

  it("reads the task again: the refusal goes, the editor shows the text of the server, nothing is written more [US-3740]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    const client = serve({ [TASK]: { problem } });
    const view = render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Refusé");
    await user.keyboard("{Escape}");
    const alert = await within(pane).findByRole("alert");
    typed(text, " et retapé");
    // The server holds a text of its own by the time the plan is read again.
    router.refresh.mockImplementationOnce(() => {
      view.rerender(grid(described(SECOND)));
    });
    await user.click(within(alert).getByRole("button", { name: "Relire la tâche" }));
    await waitFor(() => {
      expect(within(pane).queryByRole("alert")).toBeNull();
    });
    expect(
      await within(pane).findByRole("textbox", { name: "Description de la tâche" }),
    ).toHaveTextContent("Contexte des études");
    expect(written(client)).toHaveLength(1);
  });

  it("goes on reading the task when the pane is closed meanwhile [US-3740]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    const client = serve({ [TASK]: { problem } });
    const view = render(<Gate>{grid(studies)}</Gate>);
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Refusé");
    await user.keyboard("{Escape}");
    const alert = await within(pane).findByRole("alert");
    // The reading lasts until the test lets it end.
    router.refresh.mockImplementationOnce(hold);
    await holding(() => {
      fireEvent.click(within(alert).getByRole("button", { name: "Relire la tâche" }));
      fireEvent.click(screen.getByRole("button", { name: "Détails" }));
    });
    expect(screen.queryByRole("region", { name: "Détails" })).toBeNull();
    await release(() => {
      view.rerender(<Gate>{grid(described(SECOND))}</Gate>);
    });
    const again = await open(user);
    await waitFor(() => {
      expect(within(again).queryByRole("alert")).toBeNull();
    });
    expect(
      await within(again).findByRole("textbox", { name: "Description de la tâche" }),
    ).toHaveTextContent("Contexte des études");
    expect(written(client)).toHaveLength(1);
  });

  it("does not save the text typed on a task whose reading ends with the pane closed [US-3740]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    const client = serve({ [TASK]: { problem } });
    const view = render(<Gate>{grid(studies)}</Gate>);
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(text);
    typed(text, "Refusé");
    await user.keyboard("{Escape}");
    const alert = await within(pane).findByRole("alert");
    typed(text, " et retapé");
    router.refresh.mockImplementationOnce(hold);
    await holding(() => {
      fireEvent.click(within(alert).getByRole("button", { name: "Relire la tâche" }));
      fireEvent.click(screen.getByRole("button", { name: "Détails" }));
    });
    await release(() => {
      view.rerender(<Gate>{grid(described(SECOND))}</Gate>);
    });
    const again = await open(user);
    expect(
      await within(again).findByRole("textbox", { name: "Description de la tâche" }),
    ).toHaveTextContent("Contexte des études");
    expect(within(again).queryByRole("alert")).toBeNull();
    expect(written(client)).toHaveLength(1);
  });

  it("gives up only the refusal of the task read again [US-3740]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    serve({ [TASK]: { problem } });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const first = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(first);
    typed(first, "A refusé");
    await user.click(nameAt(FIRST));
    await within(pane).findByRole("alert");
    const second = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(second);
    typed(second, "B refusé");
    await user.click(nameAt(SECOND));
    await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(nameAt(FIRST));
    const alert = await within(pane).findByRole("alert");
    await user.click(within(alert).getByRole("button", { name: "Relire la tâche" }));
    // The refusal of the task read goes; the one of the other task is still told, and its text
    // kept.
    await waitFor(() => {
      expect(within(pane).getByRole("alert")).toHaveTextContent("n’est pas enregistrée");
      expect(within(pane).getByRole("alert")).toHaveTextContent("Dossier de conception");
    });
    await user.click(nameAt(SECOND));
    expect(
      await within(pane).findByRole("textbox", { name: "Description de la tâche" }),
    ).toHaveTextContent("A refusé");
  });

  it("keeps the refusal and the text of each task refused [US-3740] [WF-PLA-0130-A]", async () => {
    const user = userEvent.setup();
    const problem = example("cost_category_update_stale") as Problem & { readonly status: 412 };
    serve({ [TASK]: { problem } });
    render(grid(studies));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    const first = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(first);
    typed(first, "A");
    await user.click(nameAt(FIRST));
    await within(pane).findByRole("alert");
    const second = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    await user.click(second);
    typed(second, "B");
    await user.click(nameAt(SECOND));
    const backOnFirst = await within(pane).findByRole("textbox", {
      name: "Description de la tâche",
    });
    expect(backOnFirst).toHaveTextContent("A");
    await waitFor(() => {
      expect(within(pane).getByRole("alert")).toHaveTextContent(
        "La description n’est pas enregistrée",
      );
    });
    await user.click(nameAt(FIRST));
    const backOnSecond = await within(pane).findByRole("textbox", {
      name: "Description de la tâche",
    });
    expect(backOnSecond).toHaveTextContent("B");
    expect(within(pane).getByRole("alert")).toHaveTextContent("n’est pas enregistrée");
  });

  it("shows the description formatted where the planning may not be entered [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(described(SECOND), {}, false));
    await user.click(nameAt(SECOND));
    const pane = await open(user);
    expect(pane.querySelector("strong")).toHaveTextContent("Contexte");
    expect(within(pane).queryByRole("textbox")).toBeNull();
    await user.click(nameAt(FIRST));
    expect(pane).toHaveTextContent("Cette tâche n’a pas de description.");
  });

  it("records its state and its height with the settings of the grid [US-3740]", async () => {
    const user = userEvent.setup();
    const client = serve({ [PREFERENCES]: "preferences" });
    const view = render(grid(studies));
    await open(user);
    view.unmount();
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PREFERENCES)).toHaveLength(1);
    });
    const recorded = client.calls.filter((call) => call.route === PREFERENCES);
    const body = recorded[0]?.body as { grids: { planning: GridPreferences } };
    expect(body.grids.planning.details_panel).toEqual({ open: true, height: 260 });
  });

  it("starts open, at the height the account kept [US-3740]", () => {
    serve({});
    render(grid(studies, { details_panel: { open: true, height: 300 } }));
    expect(screen.getByRole("region", { name: "Détails" }).parentElement).toHaveStyle({
      height: "300px",
    });
    expect(screen.getByRole("separator", { name: "Hauteur du volet « Détails »" })).toHaveAttribute(
      "aria-valuenow",
      "300",
    );
  });

  it("resizes by the arrows of its separator, bounded, and by a double click back to 260 [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(studies, { details_panel: { open: true, height: 130 } }));
    const separator = screen.getByRole("separator", { name: "Hauteur du volet « Détails »" });
    expect(separator).toHaveAttribute("aria-orientation", "horizontal");
    separator.focus();
    await user.keyboard("{ArrowDown}");
    expect(separator).toHaveAttribute("aria-valuenow", "120");
    await user.keyboard("{ArrowUp}");
    expect(Number(separator.getAttribute("aria-valuenow"))).toBeGreaterThan(120);
    await user.dblClick(separator);
    expect(separator).toHaveAttribute("aria-valuenow", "260");
  });
});

describe("the note of a described task", () => {
  it("marks the task in the column of its name, and only it [US-3740] [WF-PLA-0130-A]", () => {
    serve({});
    render(grid(described(SECOND)));
    expect(
      within(nameAt(SECOND)).getByRole("button", { name: "Description de la tâche" }),
    ).toBeInTheDocument();
    expect(within(nameAt(FIRST)).queryByRole("button")).toBeNull();
  });

  it("previews the description formatted when hovered [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(described(SECOND)));
    await user.hover(
      within(nameAt(SECOND)).getByRole("button", { name: "Description de la tâche" }),
    );
    const preview = await screen.findAllByText("Contexte");
    expect(preview.some((shown) => shown.tagName === "STRONG")).toBe(true);
  });

  it("opens the pane on its task when clicked [US-3740]", async () => {
    const user = userEvent.setup();
    serve({});
    render(grid(described(SECOND)));
    expect(screen.queryByRole("region", { name: "Détails" })).toBeNull();
    await user.click(
      within(nameAt(SECOND)).getByRole("button", { name: "Description de la tâche" }),
    );
    const pane = screen.getByRole("region", { name: "Détails" });
    expect(pane).toHaveTextContent("Détails — Dossier de conception");
    const text = await within(pane).findByRole("textbox", { name: "Description de la tâche" });
    expect(text.querySelector("strong")).toHaveTextContent("Contexte");
  });
});
