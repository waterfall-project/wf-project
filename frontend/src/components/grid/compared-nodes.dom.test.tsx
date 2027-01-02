// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Selection } from "@tiptap/pm/state";
import { userEvent } from "@testing-library/user-event";
import type { Editor } from "@tiptap/react";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, Suspense } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { CardsSource } from "@/components/indicator-cards";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
  reshaped,
} from "@/test/fixtures";
import { SHOWN } from "@/test/grid-preferences";
import { menuItemIn } from "@/test/menu";
import { estimateReference } from "@/test/reference";

import { CardsReading, ReadCardsAnew } from "./cards-reading";
import { ESTIMATE_FIELDS } from "./estimate";
import { EstimateGrid } from "./estimate-grid";
import { GridReading, StructureSummary } from "./grid-reading";
import { type NodeList, projectNodes } from "./nodes";
import { PLANNING_FIELDS } from "./planning";
import { PlanningGrid } from "./planning-grid";

// A grid compared to a base whose screen carries the reading of its nodes (US-5430): once a cell or
// a gesture is written, the comparison alone is read anew, by the request of the page, the page
// left as it is. What the answers of a write say of a comparison, and a grid whose screen carries
// no reading, are proved by `compared-reread.dom.test.tsx`.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const NODES =
  "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes" as const;
const LINE = `PATCH ${NODES}/{node_id}/estimate-line` as const;
const MOVE = `POST ${NODES}/move` as const;
const DELETE = `DELETE ${NODES}/{node_id}` as const;
const COMPARISON = "GET /projects/{project_id}/revisions/comparison";
const TASK = `PATCH ${NODES}/{node_id}/task` as const;
const PREVIEW = `POST ${NODES}/paste-preview` as const;
const APPLY = `POST ${NODES}/paste` as const;
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo";
const REDO = "POST /projects/{project_id}/revisions/{revision_id}/redo";
const BASE = "01926f3a-7c00-7000-8000-000000000101";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const SOURCE: CardsSource = {
  kind: "estimate",
  projectId: STRUCTURE.project_id,
  revisionId: STRUCTURE.revision_id,
  scope: null,
};
/** What the cards of the estimate are read from. */
const CARDS: FakeAnswers = {
  "GET /projects/{project_id}/estimate-indicators": "estimate_indicators",
  "GET /projects/{project_id}/estimate-indicators/missing-rates": "missing_rates_none",
  "GET /me": "me",
  "GET /reference/settings": "reference_settings",
};

// The comparison the page read: « Installation sur site » differs by its amounts, and the write of
// « Câblage sur site » below it answers it whole, without the marks no write answers.
const comparison = example("comparison_current") as NodeList;
const indexOf = (label: string) =>
  comparison.items.findIndex((node) => (node.task?.label ?? node.estimate_line?.label) === label);
const SUMMARY = indexOf("Installation sur site");
const WIRING = indexOf("Câblage sur site");
const COMMISSIONING = indexOf("Mise en service");

function serve(answers: FakeAnswers, hold?: FakeTiming["hold"]): FakeClient {
  const client = fakeClient(
    { ...CARDS, [COMPARISON]: "comparison_current", ...answers },
    hold === undefined ? {} : { hold },
  );
  server.client = client;
  return client;
}

/** The screen of the estimate compared, as its page lays it out. */
async function mount() {
  const nodes = projectNodes(comparison, ESTIMATE_FIELDS);
  const content = Promise.resolve<ReactNode>(<p>cards of the page</p>);
  await act(async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <GridReading>
          <CardsReading>
            <StructureSummary page="page-1" grid="estimate" label="Devis" totals={nodes.totals} />
            <Suspense fallback={null}>
              <ReadCardsAnew content={content} source={SOURCE} />
            </Suspense>
            <EstimateGrid
              page="page-1"
              nodes={nodes}
              structure={STRUCTURE}
              structureVersion={1}
              reference={estimateReference()}
              editable
              tasksEditable
              query={{
                sort: { column: "base_amount", order: "desc" },
                search: undefined,
                size: undefined,
              }}
              filters={{}}
              preferences={SHOWN}
              base={BASE}
            />
          </CardsReading>
        </GridReading>
      </NextIntlClientProvider>,
    );
    await Promise.resolve();
  });
}

/** The screen of the planning compared, as its page lays it out. */
function mountPlanning(shown: NodeList = comparison) {
  const nodes = projectNodes(shown, PLANNING_FIELDS, ["task"]);
  render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <GridReading>
        <PlanningGrid
          page="page-1"
          nodes={nodes}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{ kinds: ["task"] }}
          query={{ sort: undefined, search: undefined, size: undefined }}
          preferences={SHOWN}
          base={BASE}
          undoable
          editable
        />
      </GridReading>
    </NextIntlClientProvider>,
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** Enter the hours of « Câblage sur site ». */
async function enter(hours: string) {
  cell(WIRING, "hours").focus();
  await userEvent.keyboard(`${hours}{Enter}`);
}

/** Choose a gesture in the menu of a row, by its index. */
async function choose(row: number, name: string) {
  fireEvent.contextMenu(cell(row, "label"), { clientX: 300, clientY: 200 });
  const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(await menuItemIn(menu, name));
}

const routes = (client: FakeClient) => client.calls.map((call) => call.route);
/** The sign of a difference to the base in the amount of the summary. */
const mark = () => within(cell(SUMMARY, "base_amount")).queryByText("Δ");
const settled = async () => {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
};

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("what a grid compared to a base reads anew once it is written", () => {
  it("asks, after a cell, the write, the comparison as the page asked it, and the cards, never the page: the marks and the totals of the base come back with it [US-5430] [WF-IHM-0150-A]", async () => {
    const reading = held();
    const client = serve({ [LINE]: "estimate_line_redated" }, (route) =>
      route === COMPARISON ? reading.until : undefined,
    );
    await mount();
    expect(mark()).toBeInTheDocument();
    await enter("121");
    await waitFor(() => {
      expect(routes(client)).toEqual([LINE, COMPARISON]);
    });
    // The answer of the write alone, until the comparison comes.
    expect(mark()).toBeNull();
    expect(screen.queryByText(/^Base : Total/)).toBeNull();
    const asked = Object.fromEntries(client.calls[1]?.query ?? []);
    expect(asked).toMatchObject({
      from_revision_id: BASE,
      to_revision_id: STRUCTURE.revision_id,
      sort_by: "base_amount",
      sort_order: "desc",
    });
    reading.release();
    await waitFor(() => {
      expect(mark()).toBeInTheDocument();
    });
    expect(screen.getByText(/^Base : Total/)).toBeInTheDocument();
    await waitFor(() => {
      expect(routes(client)).toHaveLength(2 + Object.keys(CARDS).length);
    });
    expect(routes(client).slice(2).toSorted()).toEqual(Object.keys(CARDS).toSorted());
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("reads the comparison anew once more for a cell written while it was being read, whose answer alone is shown [US-5430]", async () => {
    const first = held();
    const client = serve({ [LINE]: "estimate_line_redated" }, (route, index) =>
      route === COMPARISON && index === 0 ? first.until : undefined,
    );
    await mount();
    await enter("121");
    await waitFor(() => {
      expect(routes(client)).toEqual([LINE, COMPARISON]);
    });
    // The service moves the structure on at each write: to a version the reading under way was not
    // asked at.
    reshaped(client, LINE, (written) => ({
      ...written,
      structure_lock_version: written.structure_lock_version + 1,
    }));
    await enter("122");
    await waitFor(() => {
      expect(routes(client).filter((route) => route === COMPARISON)).toHaveLength(2);
    });
    first.release();
    await settled();
    expect(mark()).toBeInTheDocument();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it.each([
    ["a deletion", WIRING, "Supprimer", { [DELETE]: "node_deleted" } as const, DELETE],
    [
      "an indentation, whose answer shows its rows at once",
      COMMISSIONING,
      "Indenter",
      { [MOVE]: "nodes_indented" } as const,
      MOVE,
    ],
  ])(
    "reads it once after %s, the page left as it is [US-5430]",
    async (_, row, gesture, answers, sent) => {
      const client = serve(answers);
      await mount();
      await choose(row, gesture);
      const dialog = screen.queryByRole("dialog") ?? screen.queryByRole("alertdialog");
      if (dialog !== null) {
        await userEvent.click(within(dialog).getByRole("button", { name: gesture }));
      }
      await waitFor(() => {
        expect(routes(client)).toHaveLength(2 + Object.keys(CARDS).length);
      });
      await settled();
      expect(routes(client).slice(0, 2)).toEqual([sent, COMPARISON]);
      expect(routes(client).slice(2).toSorted()).toEqual(Object.keys(CARDS).toSorted());
      expect(mark()).toBeInTheDocument();
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );

  it("reads it once after a description written from the pane « Détails » of the planning, the page left as it is [US-5430]", async () => {
    const client = serve({ [TASK]: "task_description_entered" });
    mountPlanning();
    await userEvent.click(cell(0, "label"));
    await userEvent.click(screen.getByRole("button", { name: "Détails" }));
    const text = await screen.findByRole("textbox", { name: "Description de la tâche" });
    await userEvent.click(text);
    // The rich editor takes its text as a transaction, not as keys of the DOM.
    const { editor } = text as unknown as { editor: Editor };
    act(() => {
      editor.view.dispatch(
        editor.state.tr.insertText("Objectif", Selection.atEnd(editor.state.doc).from),
      );
    });
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(routes(client)).toEqual([TASK, COMPARISON]);
    });
    await settled();
    expect(routes(client)).toEqual([TASK, COMPARISON]);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("reads it once after a paste that creates rows, the page left as it is [US-5430]", async () => {
    const client = serve({
      [PREVIEW]: "paste_plan_inserting_reordered",
      [APPLY]: "paste_applied_creating",
    });
    mountPlanning();
    cell(0, "label").focus();
    await userEvent.paste("Essais\nRéception\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
    await waitFor(() => {
      expect(routes(client)).toEqual([PREVIEW, APPLY, COMPARISON]);
    });
    await settled();
    expect(routes(client)).toEqual([PREVIEW, APPLY, COMPARISON]);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it.each([
    ["an undo", "Annuler", UNDO, { [UNDO]: "undo_task_renamed" } as const],
    ["a redo", "Rétablir", REDO, { [REDO]: "redo_task_renamed" } as const],
  ])(
    "reads it once after %s, the page left as it is [US-5430]",
    async (_, command, sent, answers) => {
      const client = serve(answers);
      // The change is one of a node the grid compared shows: « Montage des armoires sur site »
      // bears the identifier of the node the example undoes.
      const { undone } = example("undo_task_renamed") as { undone: { node_ids: string[] } };
      const renamed = indexOf("Montage des armoires sur site");
      mountPlanning({
        ...comparison,
        items: comparison.items.map((node, at) =>
          at === renamed ? { ...node, node_id: undone.node_ids[0] ?? "" } : node,
        ),
      });
      await userEvent.click(screen.getByRole("button", { name: command }));
      await waitFor(() => {
        expect(routes(client)).toEqual([sent, COMPARISON]);
      });
      await settled();
      expect(routes(client)).toEqual([sent, COMPARISON]);
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );

  it.each([
    [
      "refused",
      { [COMPARISON]: { problem: { code: "INTERNAL_ERROR", status: 500 } } } as const,
      undefined,
    ],
    [
      "rejected, its server action not answering",
      {},
      (route: string) =>
        route === COMPARISON ? Promise.reject(new TypeError("Failed to fetch")) : Promise.resolve(),
    ],
  ])("reads the page whole when the comparison is %s [US-5430]", async (_, answers, hold) => {
    const client = serve({ [LINE]: "estimate_line_redated", ...answers }, hold);
    await mount();
    await enter("121");
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(routes(client)).toEqual([LINE, COMPARISON]);
  });
});
