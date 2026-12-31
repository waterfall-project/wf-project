// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, Suspense } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { findOffer } from "@/components/commands/offer";
import { listedStructure } from "@/components/context/structure";
import type { CardsSource } from "@/components/indicator-cards";
import { forgetMessages } from "@/components/notices/message-history";
import { OwnEstimateScope } from "@/components/revisions/own-estimate-scope";
import { StructureCommands } from "@/components/revisions/structure-commands";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  type Problem,
} from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";
import { estimateReference } from "@/test/reference";

import { CardsReading, ReadCardsAnew } from "./cards-reading";
import { EstimateGrid } from "./estimate-grid";
import { GridReading, StructureSummary } from "./grid-reading";
import type { NodeFilters, NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import type { UpdatedFirstReading } from "./whole-readings";

// What the grids of the planning and of the estimate read once a gesture of structure is written
// (US-5740): the nodes alone, by the request of the page, the page left as it is. The gestures
// themselves, and the grids whose screen does not carry its reading, are proved by
// `structure-gestures.dom.test.tsx` and `structure-move.dom.test.tsx`; the carrier of the reading,
// late and lost answers included, by `grid-reading.dom.test.tsx`.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const STRUCTURE_PATH =
  "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const NODES = `GET ${STRUCTURE_PATH}` as const;
const CREATE = `POST ${STRUCTURE_PATH}` as const;
const MOVE = `POST ${STRUCTURE_PATH}/move` as const;
const DELETE = `DELETE ${STRUCTURE_PATH}/{node_id}` as const;
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const planning = example("nodes_planning") as NodeList;
const estimate = example("nodes_estimate") as NodeList;
const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers, hold?: (route: string) => Promise<unknown>): FakeClient {
  const client = fakeClient(answers, hold === undefined ? {} : { hold });
  server.client = client;
  return client;
}

/** The routes the gesture sent to the API, in their order. */
const routes = (client: FakeClient) => client.calls.map((call) => call.route);

/** A screen: the subtitle of its header, and its grid. */
function shown(summary: ReactNode, grid: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <GridReading>
        <p data-testid="summary">{summary}</p>
        {grid}
      </GridReading>
    </NextIntlClientProvider>
  );
}

/** The screen of the planning, as a page read it. */
function planningScreen({
  page = "page-1",
  nodes = planning,
  filters = { kinds: ["task"] },
  query = NO_QUERY,
  comparing = false,
  updatedFirst,
}: {
  page?: string;
  nodes?: NodeList;
  filters?: NodeFilters;
  query?: GridQuery<NodeSortColumn>;
  comparing?: boolean;
  updatedFirst?: UpdatedFirstReading | undefined;
} = {}) {
  return shown(
    <StructureSummary page={page} grid="planning" label="Devis initial" totals={nodes.totals} />,
    <PlanningGrid
      page={page}
      updatedFirst={updatedFirst}
      nodes={nodes}
      structure={STRUCTURE}
      structureVersion={1}
      filters={filters}
      query={query}
      preferences={undefined}
      comparing={comparing}
      undoable
      editable
    />,
  );
}

/** The screen of the estimate, as a page read it. */
function estimateScreen() {
  return shown(
    <StructureSummary
      page="page-1"
      grid="estimate"
      label="Devis initial"
      totals={estimate.totals}
    />,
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
    />,
  );
}

/** The cell of the label of the row a label names. */
function labelled(label: string): HTMLElement {
  const found = [
    ...screen
      .getByRole("treegrid")
      .querySelectorAll<HTMLElement>(`td[data-row][data-column="label"]`),
  ].find((cell) => cell.textContent.includes(label));
  if (found === undefined) {
    throw new Error(`no row labelled ${label}`);
  }
  return found;
}

/** Choose a gesture in the menu of the row a label names. */
async function choose(label: string, name: string) {
  fireEvent.contextMenu(labelled(label), { clientX: 300, clientY: 200 });
  const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(await menuItemIn(menu, name));
}

/** Insert a task below the row a label names, by the dialog. */
async function insertBelow(label: string) {
  await choose(label, "Insérer au-dessous");
  const dialog = screen.getByRole("dialog");
  fireEvent.change(within(dialog).getByRole("textbox", { name: "Libellé" }), {
    target: { value: "Note de calcul" },
  });
  await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
}

/** Delete the row a label names, confirming what the grid asks to confirm. */
async function remove(label: string) {
  await choose(label, "Supprimer");
  const dialog = screen.queryByRole("dialog") ?? screen.queryByRole("alertdialog");
  if (dialog !== null) {
    await userEvent.click(within(dialog).getByRole("button", { name: "Supprimer" }));
  }
}

/** Press the keys of a gesture on the row a label names. */
async function press(label: string, keys: string) {
  await act(async () => {
    labelled(label).focus();
    await Promise.resolve();
  });
  await userEvent.keyboard(keys);
}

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

describe("what a gesture of structure reads anew on the planning of a main structure", () => {
  it.each([
    [
      "an insertion",
      CREATE,
      { [CREATE]: { example: "node_created", status: 201 } } as const,
      () => insertBelow("Revue de conception"),
    ],
    [
      "an indentation",
      MOVE,
      { [MOVE]: "nodes_indented" } as const,
      () => choose("Revue de conception", "Indenter"),
    ],
    [
      "an outdentation",
      MOVE,
      { [MOVE]: "nodes_moved" } as const,
      () => choose("Études de détail", "Désindenter"),
    ],
    [
      "a move among its siblings",
      MOVE,
      { [MOVE]: "nodes_reordered" } as const,
      () => press("Revue de conception", "{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}"),
    ],
    [
      "a deletion",
      DELETE,
      { [DELETE]: "node_deleted" } as const,
      () => remove("Revue de conception"),
    ],
  ])(
    "asks the API the write of %s and the nodes, and nothing else [US-5740]",
    async (_, write, answers, gesture) => {
      const client = serve({ ...answers, [NODES]: "nodes_nested" });
      render(planningScreen());
      await gesture();
      const nested = example("nodes_nested") as NodeList;
      // The rows read, and the count of the header, are those of the nodes read alone.
      await waitFor(() => {
        expect(screen.getByTestId("summary")).toHaveTextContent(
          `Devis initial · ${nested.totals.task_count.toString()} tâches`,
        );
      });
      expect(labelled(nested.items[0]?.task?.label ?? "")).toBeVisible();
      expect(screen.getByRole("treegrid")).not.toHaveAttribute("aria-busy", "true");
      expect(routes(client)).toEqual([write, NODES]);
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );

  it("asks the nodes as the page did: its kinds, its search, its filters and its sort [US-5740]", async () => {
    const client = serve({ [DELETE]: "node_deleted", [NODES]: "nodes_planning" });
    render(
      planningScreen({
        filters: { kinds: ["task"], search: "revue", is_critical: true },
        query: { ...NO_QUERY, search: "revue", sort: { column: "label", order: "desc" } },
      }),
    );
    await remove("Revue de conception");
    await waitFor(() => {
      expect(routes(client)).toEqual([DELETE, NODES]);
    });
    const { query } = client.calls[1] ?? {};
    expect(Object.fromEntries(query ?? [])).toMatchObject({
      kinds: "task",
      search: "revue",
      is_critical: "true",
      sort_by: "label",
      sort_order: "desc",
    });
  });

  it("shows the row an indentation moved before the nodes are read, and holds the gestures until they are [US-5740]", async () => {
    const reading = held();
    const client = serve({ [MOVE]: "nodes_indented", [NODES]: "nodes_planning" }, (route) =>
      route === NODES ? reading.until : Promise.resolve(),
    );
    render(planningScreen());
    await choose("Revue de conception", "Indenter");
    await screen.findByText("« Revue de conception » indentée.");
    const row = labelled("Revue de conception").closest("tr");
    const written = (example("nodes_indented") as { nodes: NodeList["items"] }).nodes[0];
    expect(row).toHaveAttribute("aria-level", String(written?.level));
    await press("Études de détail", "{Alt>}{Shift>}{ArrowLeft}{/Shift}{/Alt}");
    expect(routes(client)).toEqual([MOVE, NODES]);
    reading.release();
  });

  it.each([
    ["compared to a base", { comparing: true }],
    ["whose structure is updated before it is written", { updatedFirst: "updatedFirst" as const }],
  ])("reads the page whole on a grid %s [US-5740]", async (_, props) => {
    const client = serve({ [DELETE]: "node_deleted" });
    render(planningScreen(props));
    await remove("Revue de conception");
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(routes(client)).toEqual([DELETE]);
  });

  it("reads the page whole when a refusal says the reading stale, not its nodes alone [US-5740]", async () => {
    const client = serve({
      [CREATE]: { problem: example("node_create_after_not_sibling") as Problem & { status: 422 } },
    });
    render(planningScreen());
    await insertBelow("Revue de conception");
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(routes(client)).toEqual([CREATE]);
  });
});

describe("what a gesture of structure reads anew on the estimate", () => {
  it.each([
    [
      "an insertion",
      CREATE,
      { [CREATE]: { example: "node_created", status: 201 } } as const,
      () => insertBelow("Câblage des armoires"),
    ],
    [
      "an indentation",
      MOVE,
      { [MOVE]: "nodes_indented" } as const,
      () => choose("Transport exceptionnel", "Indenter"),
    ],
    [
      "an outdentation",
      MOVE,
      { [MOVE]: "nodes_moved" } as const,
      () => choose("Relance du fournisseur", "Désindenter"),
    ],
    [
      "a deletion",
      DELETE,
      { [DELETE]: "node_deleted" } as const,
      () => remove("Raccordement des borniers"),
    ],
  ])(
    "in a grid mounted without the cards of its screen, asks the write of %s and the nodes, and counts the tasks and the lines read [US-5740]",
    async (_, write, answers, gesture) => {
      const client = serve({ ...answers, [NODES]: "nodes_core" });
      render(estimateScreen());
      await gesture();
      const { totals } = example("nodes_core") as NodeList;
      await waitFor(() => {
        expect(screen.getByTestId("summary")).toHaveTextContent(
          `Devis initial · ${totals.task_count.toString()} tâches, ${totals.estimate_line_count.toString()} lignes`,
        );
      });
      expect(labelled("Études de détail")).toBeVisible();
      expect(routes(client)).toEqual([write, NODES]);
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );

  it("gives the focus back to the grid when the nodes read come without the row deleted, which had it [US-5740] [WF-IHM-0100-A]", async () => {
    serve({ [DELETE]: "node_deleted", [NODES]: "nodes" });
    render(estimateScreen());
    await press("Raccordement des borniers", "{Control>}{Delete}{/Control}");
    await waitFor(() => {
      expect(screen.queryByText("Raccordement des borniers")).not.toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toContainElement(
        document.activeElement instanceof HTMLElement ? document.activeElement : null,
      );
    });
  });

  it("has the active cell follow the row moved where the nodes read bring it [US-5740]", async () => {
    serve({ [MOVE]: "nodes_indented", [NODES]: "nodes_core" });
    render(estimateScreen());
    const before = labelled("Transport exceptionnel").dataset.row;
    await press("Transport exceptionnel", "{Alt>}{Shift>}{ArrowRight}{/Shift}{/Alt}");
    await waitFor(() => {
      expect(labelled("Études de détail")).toBeVisible();
    });
    const moved = labelled("Transport exceptionnel");
    expect(moved.dataset.row).not.toBe(before);
    expect(moved).toHaveFocus();
  });
});

type CostStructure = components["schemas"]["CostStructure"];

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
const AMENDMENT_PATH = { ...STRUCTURE, structure_id: AMENDMENT.structure_id };

const STRUCTURES = "GET /projects/{project_id}/revisions/{revision_id}/structures";
/** What the cards of the estimate are read from: its indicators, the rates lacking, the account. */
const CARDS = [
  "GET /projects/{project_id}/estimate-indicators",
  "GET /projects/{project_id}/estimate-indicators/missing-rates",
  "GET /me",
  "GET /reference/settings",
] as const;
const CARDS_ANSWERS: FakeAnswers = {
  [CARDS[0]]: "estimate_indicators",
  [CARDS[1]]: "missing_rates_none",
  [CARDS[2]]: "me",
  [CARDS[3]]: "reference_settings",
};

/** The grid under what the page of an amendment puts around it: its commands, and its amount. */
function amendmentScope(grid: ReactNode) {
  const commands = new Set(
    AMENDMENT.available_commands.filter((each) => each.is_available).map((each) => each.command),
  );
  const revision = {
    projectId: STRUCTURE.project_id,
    revisionId: STRUCTURE.revision_id,
  };
  return (
    <TaskTracker>
      <OwnEstimateScope
        structure={listedStructure(AMENDMENT)}
        commands={commands}
        gated={new Set()}
        revision={revision}
        version={AMENDMENT.lock_version}
        head={
          <StructureCommands
            structure={listedStructure(AMENDMENT)}
            version={AMENDMENT.lock_version}
            commands={commands}
            mergeOffer={findOffer([], "merge_structure")}
            revision={revision}
          />
        }
      >
        {grid}
      </OwnEstimateScope>
    </TaskTracker>
  );
}

/** The screen of the estimate with its cards, as the page lays it out. */
function estimateScreenWithCards(amendment: boolean, filters: NodeFilters = {}) {
  const structure = amendment ? AMENDMENT_PATH : STRUCTURE;
  const source: CardsSource = {
    kind: "estimate",
    projectId: structure.project_id,
    revisionId: structure.revision_id,
    scope: null,
  };
  const content = Promise.resolve<ReactNode>(<p>cards of the page</p>);
  const grid = (
    <EstimateGrid
      page="page-1"
      nodes={estimate}
      structure={structure}
      structureVersion={1}
      reference={estimateReference()}
      editable
      tasksEditable
      query={NO_QUERY}
      filters={filters}
      preferences={undefined}
      differential={amendment}
    />
  );
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <GridReading>
        <CardsReading>
          <Suspense fallback={null}>
            <ReadCardsAnew content={content} source={source} />
          </Suspense>
          {amendment ? amendmentScope(grid) : grid}
        </CardsReading>
      </GridReading>
    </NextIntlClientProvider>
  );
}

describe("all that a gesture of structure asks the API, on the screen as the page mounts it", () => {
  it("reads the cards once on the indentation of the estimate, asked after the nodes, though the rows answered are shown before them [US-5740]", async () => {
    const client = serve({ ...CARDS_ANSWERS, [MOVE]: "nodes_indented", [NODES]: "nodes_core" });
    await act(async () => {
      render(estimateScreenWithCards(false));
      await Promise.resolve();
    });
    await choose("Transport exceptionnel", "Indenter");
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).not.toHaveAttribute("aria-busy", "true");
      expect(routes(client).length).toBeGreaterThanOrEqual(CARDS.length + 2);
    });
    await act(async () => {
      await Promise.resolve();
    });
    expect(routes(client).slice(0, 2)).toEqual([MOVE, NODES]);
    expect(routes(client).slice(2).toSorted()).toEqual(CARDS.toSorted());
  });

  it("asks, on a filtered estimate, the write of an indentation, the nodes and the cards, not the totals the nodes bring [US-5740]", async () => {
    const reading = held();
    const client = serve(
      { ...CARDS_ANSWERS, [MOVE]: "nodes_indented", [NODES]: "nodes_core" },
      (route) => (route === NODES ? reading.until : Promise.resolve()),
    );
    await act(async () => {
      render(estimateScreenWithCards(false, { search: "transport" }));
      await Promise.resolve();
    });
    await choose("Transport exceptionnel", "Indenter");
    await screen.findByText("« Transport exceptionnel » indentée.");
    await act(async () => {
      reading.release();
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).not.toHaveAttribute("aria-busy", "true");
      expect(routes(client).length).toBeGreaterThanOrEqual(CARDS.length + 2);
    });
    await act(async () => {
      await Promise.resolve();
    });
    expect(routes(client).slice(0, 2)).toEqual([MOVE, NODES]);
    expect(routes(client).slice(2).toSorted()).toEqual(CARDS.toSorted());
  });

  it("reads the page whole, its totals with it, when the nodes of a filtered estimate are refused after an indentation [US-5740]", async () => {
    const client = serve({
      ...CARDS_ANSWERS,
      [MOVE]: "nodes_indented",
      [NODES]: { problem: example("node_create_after_not_sibling") as Problem & { status: 422 } },
    });
    await act(async () => {
      render(estimateScreenWithCards(false, { search: "transport" }));
      await Promise.resolve();
    });
    await choose("Transport exceptionnel", "Indenter");
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(routes(client).filter((route) => route === NODES)).toHaveLength(1);
  });

  it.each([
    ["the estimate", false, [NODES, ...CARDS]],
    ["the estimate of an amendment, its amount too", true, [NODES, ...CARDS, STRUCTURES]],
  ])(
    "asks, on %s, the write, the nodes and what the cards are read from [US-5740]",
    async (_, amendment, reads) => {
      const client = serve({
        ...CARDS_ANSWERS,
        [DELETE]: "node_deleted",
        [NODES]: "nodes_core",
        [STRUCTURES]: "structures",
      });
      await act(async () => {
        render(estimateScreenWithCards(amendment));
        await Promise.resolve();
      });
      expect(client.calls).toEqual([]);
      await remove("Raccordement des borniers");
      await waitFor(() => {
        expect(routes(client)).toHaveLength(reads.length + 1);
      });
      const [write, ...others] = routes(client);
      expect(write).toBe(DELETE);
      expect(others.toSorted()).toEqual(reads.toSorted());
      expect(router.refresh).not.toHaveBeenCalled();
    },
  );

  it("asks, on the planning of an amendment, the write, the nodes and its amount [US-5740]", async () => {
    const client = serve({
      [DELETE]: "node_deleted",
      [NODES]: "nodes_planning",
      [STRUCTURES]: "structures",
    });
    render(
      shown(
        null,
        amendmentScope(
          <PlanningGrid
            page="page-1"
            nodes={planning}
            structure={AMENDMENT_PATH}
            structureVersion={1}
            filters={{ kinds: ["task"] }}
            query={NO_QUERY}
            preferences={undefined}
            differential
            undoable
            editable
          />,
        ),
      ),
    );
    await remove("Revue de conception");
    await waitFor(() => {
      expect(routes(client)).toHaveLength(3);
    });
    const [write, ...others] = routes(client);
    expect(write).toBe(DELETE);
    expect(others.toSorted()).toEqual([NODES, STRUCTURES].toSorted());
    expect(router.refresh).not.toHaveBeenCalled();
  });
});
