// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { Selection } from "@tiptap/pm/state";
import type { Editor } from "@tiptap/react";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, Suspense } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { noteUnlistedReading } from "@/api/actions/readings";
import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { findOffer } from "@/components/commands/offer";
import { listedStructure } from "@/components/context/structure";
import { forgetMessages } from "@/components/notices/message-history";
import { StructureCommands } from "@/components/revisions/structure-commands";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  reshaped,
} from "@/test/fixtures";
import { estimateReference } from "@/test/reference";

import { CardsReading, ReadCardsAnew } from "./cards-reading";
import { EstimateGrid } from "./estimate-grid";
import { GridReading, StructureSummary } from "./grid-reading";
import type { NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// What a paste that creates rows, an undo and a redo read anew (US-5740/L2): the nodes alone, as a
// gesture of structure does (`structure-reread.dom.test.tsx`); and the version « Abandonner
// l’avenant » sends after a write of the grid that reads nothing anew (#7719), whose refusal by the
// service is proved by `e2e/amendment-service.spec.ts`.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn(), replace: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("@/api/actions/readings", () => ({ noteUnlistedReading: vi.fn(() => Promise.resolve()) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

type CostStructure = components["schemas"]["CostStructure"];
type UndoResult = components["schemas"]["UndoResult"];

const REVISION_PATH = "/projects/{project_id}/revisions/{revision_id}";
const STRUCTURE_PATH = `${REVISION_PATH}/structures/{structure_id}` as const;
const NODES = `GET ${STRUCTURE_PATH}/nodes` as const;
const PREVIEW = `POST ${STRUCTURE_PATH}/nodes/paste-preview` as const;
const APPLY = `POST ${STRUCTURE_PATH}/nodes/paste` as const;
const FACET = `PATCH ${STRUCTURE_PATH}/nodes/{node_id}/task` as const;
const MOVE = `POST ${STRUCTURE_PATH}/nodes/move` as const;
const ABANDON = `DELETE ${STRUCTURE_PATH}` as const;
const UNDO = `POST ${REVISION_PATH}/undo` as const;
const REDO = `POST ${REVISION_PATH}/redo` as const;
/** What the cards of the estimate are read from: its indicators, the rates, the account. */
const CARDS: FakeAnswers = {
  "GET /projects/{project_id}/estimate-indicators": "estimate_indicators",
  "GET /projects/{project_id}/estimate-indicators/missing-rates": "missing_rates_none",
  "GET /me": "me",
  "GET /reference/settings": "reference_settings",
};
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
/** A planning that shows the task the examples of an undo and a redo name; one that does not. */
const nested = example("nodes_nested") as NodeList;
const planning = example("nodes_planning") as NodeList;
const estimate = example("nodes_estimate") as NodeList;
const core = example("nodes_core") as NodeList;
const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers, hold?: (route: string) => Promise<unknown>): FakeClient {
  const client = fakeClient(answers, hold === undefined ? {} : { hold });
  server.client = client;
  return client;
}
const routes = (client: FakeClient) => client.calls.map((call) => call.route);

/** A screen in French, whose header counts the rows and which carries the reading of its grid. */
function shown(summary: ReactNode, content: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <GridReading>
        <p data-testid="summary">{summary}</p>
        <CardsReading>{content}</CardsReading>
      </GridReading>
    </NextIntlClientProvider>
  );
}

/** The screen of a planning, under the commands of the structure when they are given. */
function planningScreen(nodes: NodeList, structure = STRUCTURE, head: ReactNode = null) {
  return shown(
    <StructureSummary page="page-1" grid="planning" label="Devis" totals={nodes.totals} />,
    <>
      {head}
      <PlanningGrid
        page="page-1"
        nodes={nodes}
        structure={structure}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={undefined}
        undoable
        editable
      />
    </>,
  );
}

const CONTENT = Promise.resolve<ReactNode>(<p>cards of the page</p>);

/** The screen of an estimate, with its cards. */
function estimateScreen() {
  return shown(
    <StructureSummary page="page-1" grid="estimate" label="Devis" totals={estimate.totals} />,
    <>
      <Suspense fallback={null}>
        <ReadCardsAnew
          content={CONTENT}
          source={{
            kind: "estimate",
            projectId: STRUCTURE.project_id,
            revisionId: STRUCTURE.revision_id,
            scope: null,
          }}
        />
      </Suspense>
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
    </>,
  );
}

const grid = () => screen.getByRole("treegrid");
const summary = () => screen.getByTestId("summary").textContent;

/** The label of the first row, given the focus as a click on it would. */
async function focusLabel(): Promise<HTMLElement> {
  const cell = grid().querySelector<HTMLElement>('td[data-row="0"][data-column="label"]');
  if (cell === null) {
    throw new Error("no label in the first row");
  }
  await act(async () => {
    cell.focus();
    await Promise.resolve();
  });
  return cell;
}

/** Paste a block on the first label, and apply its plan. */
async function paste() {
  await focusLabel();
  await userEvent.paste("Étude\nEssais\nRecette\n");
  const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
}

/** Press a button of the grid. */
const press = async (name: string) => {
  await userEvent.click(screen.getByRole("button", { name }));
};

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
  vi.mocked(noteUnlistedReading).mockClear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

const CREATING = { [PREVIEW]: "paste_plan_creating", [APPLY]: "paste_applied_creating" } as const;

describe("what a paste that creates, an undo and a redo read anew", () => {
  it.each([
    ["a paste that creates tasks", CREATING, paste, [PREVIEW, APPLY]],
    ["an undo", { [UNDO]: "undo_task_renamed" } as const, () => press("Annuler"), [UNDO]],
    ["a redo", { [REDO]: "redo_task_renamed" } as const, () => press("Rétablir"), [REDO]],
  ])(
    "asks the API, on the planning, the write of %s and the nodes, and nothing else [US-5740]",
    async (_, answers, write, sent) => {
      const client = serve({ ...answers, [NODES]: "nodes_planning" });
      render(planningScreen(nested));
      await write();
      await waitFor(() => {
        expect(summary()).toBe(`Devis · ${planning.totals.task_count.toString()} tâches`);
      });
      await waitFor(() => {
        expect(grid()).not.toHaveAttribute("aria-busy", "true");
      });
      expect(routes(client)).toEqual([...sent, NODES]);
      expect(router.refresh).not.toHaveBeenCalled();
      expect(noteUnlistedReading).not.toHaveBeenCalled();
    },
  );

  it.each([
    ["a paste that creates tasks", CREATING, paste, [PREVIEW, APPLY]],
    ["an undo", { [UNDO]: "undo_task_renamed" } as const, () => press("Annuler"), [UNDO]],
    ["a redo", { [REDO]: "redo_task_renamed" } as const, () => press("Rétablir"), [REDO]],
  ])(
    "asks the API, on the estimate, the write of %s, the nodes, and what the cards are read from, once [US-5740]",
    async (_, answers, write, sent) => {
      const client = serve({ ...CARDS, ...answers, [NODES]: "nodes_core" });
      await act(async () => {
        render(estimateScreen());
        await Promise.resolve();
      });
      await write();
      const { task_count: tasks, estimate_line_count: lines } = core.totals;
      await waitFor(() => {
        expect(summary()).toBe(`Devis · ${tasks.toString()} tâches, ${lines.toString()} lignes`);
      });
      const reads = [NODES, ...Object.keys(CARDS)];
      await waitFor(() => {
        expect(routes(client).length).toBeGreaterThanOrEqual(sent.length + reads.length);
      });
      await waitFor(() => {
        expect(grid()).not.toHaveAttribute("aria-busy", "true");
      });
      expect(routes(client).toSorted()).toEqual([...sent, ...reads].toSorted());
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );

  it.each([
    ["a paste that creates tasks", CREATING, paste],
    ["an undo", { [UNDO]: "undo_task_renamed" } as const, () => press("Annuler")],
  ])(
    "holds the grid, its Undo and its Redo after %s until the nodes are shown [US-5740]",
    async (_, answers, write) => {
      const reading = held();
      const client = serve({ ...answers, [NODES]: "nodes_planning" }, (route) =>
        route === NODES ? reading.until : Promise.resolve(),
      );
      render(planningScreen(nested));
      await write();
      await waitFor(() => {
        expect(routes(client)).toContain(NODES);
      });
      expect(grid()).toHaveAttribute("aria-busy", "true");
      expect(screen.getByRole("button", { name: "Annuler" })).toHaveAttribute(
        "aria-disabled",
        "true",
      );
      await act(async () => {
        reading.release();
        await reading.until;
      });
      await waitFor(() => {
        expect(grid()).not.toHaveAttribute("aria-busy", "true");
      });
      expect(screen.getByRole("button", { name: "Annuler" })).not.toHaveAttribute("aria-disabled");
    },
  );

  it("has the gesture after an undo leave from the version the undo reached [US-5740]", async () => {
    const client = serve({
      [UNDO]: "undo_task_renamed",
      [NODES]: "nodes_planning",
      [MOVE]: "nodes_reordered",
    });
    render(planningScreen(nested));
    await press("Annuler");
    await waitFor(() => {
      expect(summary()).toBe(`Devis · ${planning.totals.task_count.toString()} tâches`);
    });
    const review = screen.getByText("Revue de conception").closest<HTMLElement>("td");
    await act(async () => {
      review?.focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    await waitFor(() => {
      expect(client.calls.find((call) => call.route === MOVE)?.body).toMatchObject({
        lock_version: (example("undo_task_renamed") as UndoResult).written?.structure_lock_version,
      });
    });
  });

  // No example of the contract undoes a write of the structure itself, nor an entry of a risk: the
  // answer of each is derived from the undo of a task, in what the contract says of its kind.
  it.each([
    [
      "the start date or the label of the structure, which the page shows out of the grid",
      "undoneStructure",
      (answer: UndoResult): UndoResult => ({
        ...answer,
        undone: { ...answer.undone, kind: "structure_update", node_ids: [] },
      }),
    ],
    [
      "an entry of a risk, whose answer gives no version of the structure",
      "undoneRisk",
      (answer: UndoResult): UndoResult => ({ ...answer, written: null }),
    ],
  ])(
    "reads the page whole, and notes it in the log of the server, when the undo is of %s [US-5740]",
    async (_, why, change) => {
      const client = serve({ [UNDO]: "undo_task_renamed" });
      reshaped(client, UNDO, change);
      render(planningScreen(nested));
      await press("Annuler");
      await waitFor(() => {
        expect(router.refresh).toHaveBeenCalledTimes(1);
      });
      expect(routes(client)).toEqual([UNDO]);
      expect(noteUnlistedReading).toHaveBeenCalledExactlyOnceWith(why, "/");
    },
  );

  it("reads the page whole, and notes it in the log of the server, when the change undone is of nodes the grid never showed — another structure of the revision [US-5740]", async () => {
    const client = serve({ [UNDO]: "undo_task_renamed" });
    render(planningScreen(planning));
    await press("Annuler");
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(routes(client)).toEqual([UNDO]);
    expect(noteUnlistedReading).toHaveBeenCalledExactlyOnceWith("undoneElsewhere", "/");
  });
});

/** The amendment not merged of the example of the structures of a revision. */
function listedAmendment(): CostStructure {
  const found = (example("structures") as CostStructure[]).find(
    (structure) => structure.kind === "amendment" && !structure.is_merged,
  );
  if (found === undefined) {
    throw new Error("structures lists no amendment not merged");
  }
  return found;
}
const AMENDMENT = listedAmendment();
const DESCRIBED = "Description de la tâche";

/** The screen of the planning of an amendment, its commands over its grid. */
function amendmentScreen(nodes: NodeList) {
  const commands = (
    <StructureCommands
      structure={listedStructure(AMENDMENT)}
      version={1}
      commands={new Set(["delete"])}
      mergeOffer={findOffer([], "merge_structure")}
      revision={{ projectId: STRUCTURE.project_id, revisionId: STRUCTURE.revision_id }}
    />
  );
  return (
    <TaskTracker>
      {planningScreen(nodes, { ...STRUCTURE, structure_id: AMENDMENT.structure_id }, commands)}
    </TaskTracker>
  );
}

describe("the version « Abandonner l’avenant » sends after a write of its grid", () => {
  it.each([
    [
      "a cell entered",
      { [FACET]: "task_description_entered" } as const,
      FACET,
      async () => {
        await focusLabel();
        await userEvent.keyboard("{F2}");
        fireEvent.change(within(grid()).getByRole("textbox"), { target: { value: "Études" } });
        await userEvent.keyboard("{End} revues{Enter}");
      },
      "task_description_entered",
    ],
    [
      "a block pasted that creates nothing",
      { [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" } as const,
      APPLY,
      paste,
      "paste_applied",
    ],
    [
      "a description saved",
      { [FACET]: "task_description_entered" } as const,
      FACET,
      async () => {
        await userEvent.click(await focusLabel());
        await userEvent.keyboard("{Shift>}{F2}{/Shift}");
        const text = await screen.findByRole("textbox", { name: DESCRIBED });
        await userEvent.click(text);
        const { editor } = text as unknown as { editor: Editor };
        act(() => {
          const { tr, doc } = editor.state;
          editor.view.dispatch(tr.insertText("Texte", Selection.atEnd(doc).from));
        });
        await userEvent.keyboard("{Escape}");
      },
      "task_description_entered",
    ],
  ])(
    "is the one %s reached, the page not being read anew [US-5740]",
    async (_, answers, route, write, answered) => {
      const client = serve({ ...answers, [ABANDON]: { status: 204 } });
      render(amendmentScreen(planning));
      await write();
      await waitFor(() => {
        expect(routes(client)).toContain(route);
      });
      await waitFor(() => {
        expect(grid()).not.toHaveAttribute("aria-busy", "true");
      });
      await press("Abandonner l’avenant");
      await userEvent.click(screen.getByRole("button", { name: /Confirmer l’abandon/ }));
      await waitFor(() => {
        expect(routes(client)).toContain(ABANDON);
      });
      const reached = (example(answered) as { structure_lock_version: number })
        .structure_lock_version;
      expect(client.calls.find((call) => call.route === ABANDON)?.query.get("lock_version")).toBe(
        reached.toString(),
      );
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );
});
