// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { readPlanningNodes } from "@/api/actions/nodes";
import type { PlanningGridProps } from "@/components/grid/planning-grid";
import type { StructureChoiceProps } from "@/components/context/structure-choice";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { filtersOf, menuText } from "@/test/filter-menu";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";
import { textOfMarkup } from "@/test/page-stream";

import PlanningPage from "./page";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[] } => ({
  answers: {},
  clients: [],
}));

// One client for the whole of a page, made at its first call.
vi.mock("@/api/server", () => ({
  serverClient: () => {
    const made = server.clients.at(-1);
    if (made !== undefined) {
      return made;
    }
    const client = fakeClient(server.answers);
    server.clients.push(client);
    return client;
  },
}));
// The choice of the structure is a menu the server renders closed: what it is offered is read here.
const choices = vi.hoisted((): { offered: StructureChoiceProps[] } => ({ offered: [] }));
vi.mock("@/components/context/structure-choice", () => ({
  StructureChoice: (props: StructureChoiceProps) => {
    choices.offered.push(props);
    return null;
  },
}));
// The grid is rendered as it is; its props are read here, to see what the page gives it.
const grid = vi.hoisted((): { given: PlanningGridProps[] } => ({ given: [] }));
vi.mock("@/components/grid/planning-grid", async (original) => {
  const planned = await original<typeof import("@/components/grid/planning-grid")>();
  return {
    ...planned,
    PlanningGrid: (props: PlanningGridProps) => {
      grid.given.push(props);
      return planned.PlanningGrid(props);
    },
  };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const NODES = "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const BREAKDOWN = "GET /projects/{project_id}/work-breakdown";
// The lot of the witness and its post, as its work breakdown names them.
const LOT = "01926f3a-7c00-7000-8000-000000000711";
const ITEM = "01926f3a-7c00-7000-8000-000000000712";
// The button of the skeleton, from its tag to its name.
const SKELETON = /<button(?:(?!<button).)*?Generate the planning skeleton<\/button>/;

/** Render in English, as the shell hands its texts to a screen. */
function html(page: ReactNode): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <TaskTracker>{page}</TaskTracker>
    </NextIntlClientProvider>,
  );
}

/** The planning of the revision of the address, as the fake back answers it. */
async function planning(search: Record<string, string> = {}) {
  return html(
    await PlanningPage({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
      searchParams: Promise.resolve(search),
    }),
  );
}

/** The calls of a route the page made. */
function callsOf(route: string) {
  return server.clients.flatMap((client) => client.calls).filter((call) => call.route === route);
}

beforeEach(() => {
  choices.offered = [];
  grid.given = [];
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures",
    [NODES]: "nodes_planning",
    [BREAKDOWN]: "work_breakdown",
    "GET /projects/{project_id}/timelines": "timelines",
    "GET /reference/duration-units": "duration_units",
    "GET /projects/{project_id}/risks": "risks",
  };
});

describe("the screen of the planning", () => {
  it("offers the skeleton in the empty grid of a revision that lists it available, and shows no note of the mock-up", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_pricing",
      "GET /projects/{project_id}/revisions/{revision_id}": "revision_without_tasks",
      "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures_without_tasks",
      [NODES]: "nodes_empty",
      [BREAKDOWN]: "work_breakdown_default",
    };
    const page = await planning();
    const command = SKELETON.exec(page)?.[0] ?? "";
    expect(command).not.toBe("");
    expect(command).not.toContain(" aria-disabled=");
    expect(page).not.toContain("Mock-up");
    expect(page).not.toContain(CATALOGUES.en.mockup.notKept);
  });

  it("hands the grid the task the address names, which it shows and aims at, and asks the server nothing of it [WF-DEV-0090-A]", async () => {
    const task = "01926f3a-7c00-7000-8000-000000000552";
    await planning({ task });
    expect(grid.given.at(-1)?.target).toBe(task);
    // A parameter of the screen: the server reads the whole tree, the grid finds the row in it.
    expect(callsOf(NODES)[0]?.query.has("task")).toBe(false);
    grid.given = [];
    await planning({ task: "not-an-identifier" });
    expect(grid.given.at(-1)?.target).toBeUndefined();
  });

  it("enters the attachment from the work breakdown read whole, and offers no skeleton beside the tasks", async () => {
    const page = await planning();
    // The column of the attachment starts hidden (US-3720): the grid is given the lots and posts.
    expect(grid.given.at(-1)?.breakdown).toBeDefined();
    expect(page).toMatch(/<th(?:(?!<\/th>).)*>Predecessors</);
    expect(page).not.toMatch(SKELETON);
    const [read] = callsOf(BREAKDOWN);
    expect(read?.path).toBe(`/projects/${PROJECT}/work-breakdown`);
    expect(read?.query.toString()).toBe("");
  });

  it("reads the timelines of the project, which name the inscriptions of the tasks in a column hidden until it is shown [WF-PLA-0060-A]", async () => {
    // Une tâche inscrite apparaît dans la chronologie : the column and the submenu of the cells are
    // proven on the grid (`choice-menu.dom.test.tsx`).
    const page = await planning();
    const [read] = callsOf("GET /projects/{project_id}/timelines");
    expect(read?.path).toBe(`/projects/${PROJECT}/timelines`);
    expect(grid.given.at(-1)?.timelines).toBeDefined();
    expect(page).toMatch(/<th(?:(?!<\/th>).)*>Predecessors</);
    expect(page).not.toMatch(/<th(?:(?!<\/th>).)*>Timelines</);
  });

  // aucune exigence : propre à l'US (US-0530, le niveau des heures travaillées et l'export du
  // Gantt).
  it("gives the Gantt the hours of a day of the installation, and the project, the revision and the date of calculation its image names", async () => {
    await planning();
    expect(callsOf("GET /reference/duration-units")).toHaveLength(1);
    expect(grid.given.at(-1)?.gantt).toEqual({
      hoursPerDay: 8,
      exported: {
        provenance: {
          project: "Modernisation du poste de commande",
          code: "PRJ-001",
          revision: "Current revision",
        },
        scheduledAt: "2026-06-03T14:05:00Z",
      },
    });
  });

  it("gives the Gantt no hours of a day when the service refuses the units of duration (404, no resource_settings.read): no error, no level of the hours [US-3500] [WF-ADM-0020-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/duration-units": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    await planning();
    expect(grid.given.at(-1)?.gantt).toBeDefined();
    expect(grid.given.at(-1)?.gantt?.hoursPerDay).toBeUndefined();
  });

  it("hands the grid the tasks alone of an answer that mixes tasks and lines, the server rendering more than the kinds it was asked [WF-PLA-0080-A]", async () => {
    // The fake back renders its example whole whatever `kinds` asks (#1397): the witness mixes.
    server.answers = { ...server.answers, [NODES]: "nodes" };
    await planning();
    expect(callsOf(NODES).at(-1)?.query.getAll("kinds")).toEqual(["task"]);
    const rows = grid.given.at(-1)?.nodes.items ?? [];
    expect(rows.length).toBeGreaterThan(0);
    expect(rows.map((row) => row.kind)).toEqual(rows.map(() => "task"));
  });

  it("hands the grid of a differential the tasks alone of an answer that mixes them with lines [WF-PLA-0080-A]", async () => {
    server.answers = { ...server.answers, [NODES]: "nodes_amendment" };
    await planning({ structure: "01926f3a-7c00-7000-8000-000000000203" });
    const rows = grid.given.at(-1)?.nodes.items ?? [];
    expect(rows.length).toBeGreaterThan(0);
    expect(rows.every((row) => row.kind === "task")).toBe(true);
  });

  it("gives the grid the planning start date of the structure it reads, which it presents in the menu of its bar [US-4280] [WF-PLA-0020-A]", async () => {
    const page = await planning();
    // The 2 March 2026 of the witness, as the server gives it.
    expect(grid.given.at(-1)?.planningStart?.on).toBe("2026-03-02");
    expect(page).toContain("Planning settings");
    expect(page).not.toContain('<section aria-label="Planning start date"');
  });

  it("gives the grid what the project lists of the creation of a timeline, as the server says it [WF-IHM-0090-A]", async () => {
    await planning();
    expect(grid.given.at(-1)?.timelineCreation).toMatchObject({
      command: "manage_timelines",
      is_available: true,
      missing_conditions: [],
    });
    grid.given = [];
    server.clients = [];
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_reader" };
    await planning();
    expect(grid.given.at(-1)?.timelineCreation).toBeUndefined();
  });

  it("opens without timelines when the API does not find their list, the rest of the screen shown", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/timelines": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const page = await planning();
    expect(page).toMatch(/<th(?:(?!<\/th>).)*>Predecessors</);
  });

  it("reads the work breakdown whole for its filter alone on a revision that may not be planned, and shows no note of the mock-up", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}": "revision_marked",
      "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures_amendments",
    };
    const page = await planning();
    const [read] = callsOf(BREAKDOWN);
    expect(read?.query.toString()).toBe("");
    expect(filtersOf(grid.given.at(-1)).breakdown?.items.map((item) => item.id)).toContain(ITEM);
    expect(page).not.toContain(CATALOGUES.en.mockup.notKept);
  });
});

describe("the filter of the planning by a lot or a post", () => {
  it("offers the lots and the posts of the work breakdown read whole, named by their kind, and filters nothing by default", async () => {
    const page = await planning();
    expect(menuText(page, "Work package or order item")).toBe("All work packages and order items");
    // The lot, then its post, in the order of the work breakdown, which the menu of the bar lists.
    expect(filtersOf(grid.given.at(-1)).breakdown?.items.map((item) => item.id)).toEqual([
      LOT,
      ITEM,
    ]);
    const [read] = callsOf(NODES);
    expect(read?.query.get("work_package_id")).toBeNull();
    expect(read?.query.get("order_item_id")).toBeNull();
    expect(page).not.toContain("Active filters");
  });

  it("asks the server for the subtree of the post the address names, shows it chosen and active in the banner, with a link that lifts it", async () => {
    const page = await planning({ order_item_id: ITEM, search: "Revue" });
    const [read] = callsOf(NODES);
    expect(read?.query.get("order_item_id")).toBe(ITEM);
    expect(read?.query.get("work_package_id")).toBeNull();
    expect(read?.query.get("search")).toBe("Revue");
    expect(menuText(page, "Work package or order item")).toBe("Order item: Poste 1.1");
    const chips = /<ul aria-label="Active filters"(?:(?!<\/ul>).)*<\/ul>/.exec(page)?.[0] ?? "";
    expect(chips).toContain("Order item: Poste 1.1");
    expect(chips).toContain(`aria-label="Remove the filter “Order item: Poste 1.1”"`);
  });

  it("asks the subtree of the lot the address names, the post it would name besides not read", async () => {
    const page = await planning({ work_package_id: LOT, order_item_id: ITEM });
    const [read] = callsOf(NODES);
    expect(read?.query.get("work_package_id")).toBe(LOT);
    expect(read?.query.get("order_item_id")).toBeNull();
    expect(menuText(page, "Work package or order item")).toBe("Work package: Lot 1");
    // The chip is the lot's alone: it lifts both parameters, the post left in the address taking
    // the place of the lot (`structure-screens.dom.test.tsx`).
    expect(page).toContain('aria-label="Remove the filter “Work package: Lot 1');
  });
});

describe("the nodes a gesture of the planning reads alone", () => {
  it("are asked by the very request of the page — fields, kinds, search and filters —, and are the rows it hands its grid [US-5740]", async () => {
    await planning({ order_item_id: ITEM, search: "Revue" });
    const given = grid.given.at(-1);
    if (given === undefined) {
      throw new Error("the page handed no grid");
    }
    const anew = await readPlanningNodes(given.structure, {
      sort: given.query.sort,
      filters: given.filters,
    });
    const [page, alone, ...others] = callsOf(NODES);
    expect(others).toEqual([]);
    expect(alone?.path).toBe(page?.path);
    expect(alone?.query.toString()).toBe(page?.query.toString());
    expect(anew).toMatchObject({ kind: "done", data: { nodes: given.nodes } });
  });

  it("belong to one reading of the page: each has its own identity [US-5740]", async () => {
    await planning();
    const first = grid.given.at(-1)?.page;
    await planning();
    expect(first).toBeTruthy();
    expect(grid.given.at(-1)?.page).not.toBe(first);
  });
});

describe("the planning whose work breakdown the API refuses", () => {
  it.each([
    { code: "NOT_FOUND", status: 404 },
    { code: "VALIDATION_FAILED", status: 422 },
    { code: "COMPONENT_UNAVAILABLE", status: 503 },
  ] as const)(
    "opens without the filter on a revision that may not be planned ($status), the post of the address read and shown active",
    async (problem) => {
      server.answers = {
        ...server.answers,
        "GET /projects/{project_id}/revisions/{revision_id}": "revision_marked",
        [BREAKDOWN]: { problem },
      };
      const page = await planning({ order_item_id: ITEM });
      expect(page).not.toContain("Work package or order item");
      const [read] = callsOf(NODES);
      expect(read?.query.get("order_item_id")).toBe(ITEM);
      const chips = /<ul aria-label="Active filters"(?:(?!<\/ul>).)*<\/ul>/.exec(page)?.[0] ?? "";
      expect(chips).toContain(ITEM);
      expect(chips).toContain(`aria-label="Remove the filter “Order item: ${ITEM}”"`);
    },
  );

  it("is not found where the attachment is entered, which cannot do without the work breakdown", async () => {
    server.answers = {
      ...server.answers,
      [BREAKDOWN]: { problem: { code: "NOT_FOUND", status: 404 } },
    };
    await expect(planning()).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
  });

  it("fails where the attachment is entered on a work breakdown the API cannot answer", async () => {
    server.answers = {
      ...server.answers,
      [BREAKDOWN]: { problem: { code: "COMPONENT_UNAVAILABLE", status: 503 } },
    };
    await expect(planning()).rejects.toMatchObject({ name: "UnexpectedAnswer" });
  });
});

describe("a lot or a post of the address that is no identifier", () => {
  it("is neither sent to the server nor shown active, the post the address names read in its place", async () => {
    const page = await planning({ work_package_id: "pas-un-uuid", order_item_id: ITEM });
    const [read] = callsOf(NODES);
    expect(read?.query.get("work_package_id")).toBeNull();
    expect(read?.query.get("order_item_id")).toBe(ITEM);
    expect(page).not.toContain("pas-un-uuid");
  });

  it("leaves the grid unfiltered when it is the one the address names", async () => {
    const page = await planning({ order_item_id: "../x" });
    const [read] = callsOf(NODES);
    expect(read?.query.get("order_item_id")).toBeNull();
    expect(page).not.toContain("Active filters");
  });
});

describe("the structure the planning reads", () => {
  // The structures of the current revision (`structures`): the main one, the amendment 2, a
  // differential not merged, and the own estimate of the risk of the rewiring.
  const MAIN = "01926f3a-7c00-7000-8000-000000000201";
  const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";
  const RISK = "01926f3a-7c00-7000-8000-000000000204";
  /** What the banner offered to choose beside its tabs: the structures of the kind read. */
  function offered() {
    const choice = choices.offered.at(-1);
    return {
      chosen: choice?.chosen,
      label: choice?.label,
      name: choice?.name,
      options: choice?.options.map(({ structure_id, text }) => [structure_id, text]),
    };
  }
  /** The tabs of the banner of a page: the address, the state and the name of each. */
  function tabsOf(page: string) {
    return [...page.matchAll(/<a [^>]*role="tab"[^>]*>/g)].map(([tab]) => ({
      href: /href="([^"]*)"/.exec(tab)?.[1]?.replaceAll("&amp;", "&"),
      selected: tab.includes('aria-selected="true"'),
      label: /aria-label="([^"]*)"/.exec(tab)?.[1],
    }));
  }

  it("reads the main structure when the address names none, and offers the project, its amendments and its risks in tabs [US-4200]", async () => {
    const page = await planning();
    const [read] = callsOf(NODES);
    expect(read?.path).toContain(`/structures/${MAIN}/nodes`);
    // Each tab the address of the same screen on the main structure, on the first amendment, on
    // the first own estimate; the tabs of the amendments and of the risks with their counts.
    expect(tabsOf(page)).toEqual([
      { href: "/projects/p/revisions/r/planning", selected: true, label: "Project" },
      {
        href: `/projects/p/revisions/r/planning?structure=${AMENDMENT}`,
        selected: false,
        label: "Amendments 1, 1 amendment",
      },
      {
        href: `/projects/p/revisions/r/planning?structure=${RISK}`,
        selected: false,
        label: "Risks 3, 3 risk estimates",
      },
    ]);
    // On the main structure, nothing beside the tabs: no choice, and no word « structure ».
    expect(choices.offered).toEqual([]);
    const banner =
      /<section aria-label="Reading context"(?:(?!<\/section>).)*<\/section>/.exec(page)?.[0] ?? "";
    expect(textOfMarkup(banner)).not.toMatch(/structure/i);
  });

  it("reads the differential the address names, which the active tab, the choice beside it and the head of the grid name [WF-IHM-0020-A]", async () => {
    // Sur un avenant ou sur le chiffrage du risque d'un risque, l'onglet actif dit sa nature et le
    // sélecteur voisin nomme le différentiel ou le chiffrage du risque lu.
    const page = await planning({ structure: AMENDMENT });
    const [read] = callsOf(NODES);
    expect(read?.path).toContain(`/structures/${AMENDMENT}/nodes`);
    expect(tabsOf(page).find(({ selected }) => selected)?.label).toBe("Amendments 1, 1 amendment");
    expect(offered()).toEqual({
      chosen: AMENDMENT,
      label: "Change the amendment, “Avenant 2 — reprise des essais” read",
      name: "Avenant 2 — reprise des essais",
      options: [[AMENDMENT, "Avenant 2 — reprise des essais"]],
    });
    expect(page).toContain("Avenant 2 — reprise des essais ·");
  });

  it("names the own estimate of a risk read beside the active tab, and lists those of the risks, the consumed one said so [WF-IHM-0020-A]", async () => {
    await planning({ structure: RISK });
    expect(offered()).toEqual({
      chosen: RISK,
      label: "Change the risk estimate, “Risque de reprise du câblage” read",
      name: "Risque de reprise du câblage",
      options: [
        [RISK, "Risque de reprise du câblage"],
        ["01926f3a-7c00-7000-8000-000000000205", "Retard de livraison des armoires (consumed)"],
        ["01926f3a-7c00-7000-8000-000000000206", "Indisponibilité de l'automaticien"],
      ],
    });
  });

  it("offers the contractualisation of the amendment on its grid, as the revision lists it, and on no other structure [WF-REV-0050-A]", async () => {
    const amendment = await planning({ structure: AMENDMENT });
    expect(amendment).toContain("Contractualise the amendment");
    expect(await planning()).not.toContain("Contractualise the amendment");
  });

  it("offers the merge on the amendment of the last revision marked, the project having none in progress, as it lists the command [WF-REV-0050-A]", async () => {
    // Conception d'EP-16, « Une fusion sans révision en cours » (#790) : le Vérif de WF-REV-0050-A
    // ne dit pas ce cas, la fusion crée alors la révision en cours.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}": "revision_marked_merge_offered",
      "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures",
    };
    const page = await planning({ structure: AMENDMENT });
    const command = /<button(?:(?!<button).)*?Contractualise the amendment<\/button>/.exec(
      page,
    )?.[0];
    expect(command).toBeDefined();
    expect(command).not.toContain(" aria-disabled=");
  });

  it("says an amendment in arrears is late and does not offer its merge, which the service refuses before its update [US-2640]", async () => {
    // `structures_amendments`: the amendment 2, opened before the merge of the amendment 1 wrote
    // the main structure, is out of date (`is_up_to_date` false) — whatever the revision lists.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}": "revision_marked_merge_offered",
      "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures_amendments",
    };
    const page = await planning({ structure: "01926f3a-7c00-7000-8000-000000000213" });
    expect(page).toContain("is out of date");
    expect(page).not.toContain("Contractualise the amendment</button>");
  });

  it("offers the abandon of the amendment where its structure lists `delete` available, and not on the main structure [US-2640]", async () => {
    expect(await planning({ structure: AMENDMENT })).toContain("Abandon the amendment");
    expect(await planning()).not.toContain("Abandon the amendment");
  });

  it("lists every differential of the revision, two coexisting in it [WF-REV-0100-A]", async () => {
    // Deux structures différentielles coexistent dans une même révision : the reference revision
    // (`structures_amendments`) bears the amendment 1, merged, and the amendment 2, not merged: the
    // tab of the amendments counts both, and the choice beside it lists both, each to be read.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}": "revision_marked",
      "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures_amendments",
    };
    const page = await planning({ structure: "01926f3a-7c00-7000-8000-000000000213" });
    expect(tabsOf(page).map(({ label }) => label)).toContain("Amendments 2, 2 amendments");
    expect(offered().options).toEqual([
      ["01926f3a-7c00-7000-8000-000000000212", "Avenant 1 — extension du poste (merged)"],
      ["01926f3a-7c00-7000-8000-000000000213", "Avenant 2 — reprise des essais"],
    ]);
  });

  it("is not found on a structure the revision does not list", async () => {
    // The amendment 2 of the reference revision, not of the current one.
    await expect(
      planning({ structure: "01926f3a-7c00-7000-8000-000000000213" }),
    ).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
    expect(callsOf(NODES)).toEqual([]);
  });

  it.each([
    { kind: "a differential", structure: AMENDMENT },
    { kind: "the own estimate of a risk", structure: RISK },
  ])(
    "never offers the skeleton in the empty grid of $kind, where it does on the main structure",
    async ({ structure }) => {
      // A revision that lists the skeleton available (`revision_without_tasks`), read on the
      // structures of the current revision, each empty: the skeleton fills the main one alone.
      server.answers = {
        ...server.answers,
        "GET /projects/{project_id}/revisions/{revision_id}": "revision_without_tasks",
        [NODES]: "nodes_empty",
      };
      expect(await planning()).toMatch(SKELETON);
      server.clients = [];
      expect(await planning({ structure })).not.toMatch(SKELETON);
    },
  );
});

describe("« Écarts seulement » on the grid of the planning [WF-REV-0100-A] [WF-REV-0080-A]", () => {
  const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";
  const RISK = "01926f3a-7c00-7000-8000-000000000204";
  const ALL = "added,removed,modified";
  /** The button the page offers, from its tag to its name; none when it does not. */
  const BUTTON =
    /<button[^>]*aria-pressed="(true|false)"[^>]*>(?:(?!<\/button>).)*Differences only(?:<\/span>)?<\/button>/;
  const chips = (page: string) =>
    /<ul aria-label="Active filters"(?:(?!<\/ul>).)*<\/ul>/.exec(page)?.[0] ?? "";

  it("is offered on a differential, unpressed by default, and asks the server nothing of the differences", async () => {
    const page = await planning({ structure: AMENDMENT });
    expect(BUTTON.exec(page)?.[1]).toBe("false");
    expect(callsOf(NODES)[0]?.query.has("difference")).toBe(false);
    expect(page).not.toContain("Active filters");
  });

  it("passes the differences the address names to the server, presses the button and says it in the banner, the grid reading what the server answers", async () => {
    server.answers = { ...server.answers, [NODES]: "nodes_amendment_differences" };
    const page = await planning({ structure: AMENDMENT, difference: ALL });
    const [read] = callsOf(NODES);
    expect(read?.query.get("difference")).toBe(ALL);
    expect(BUTTON.exec(page)?.[1]).toBe("true");
    expect(chips(page)).toContain("Differences only");
    expect(chips(page)).toContain(`aria-label="Remove the filter “Differences only”"`);
    // The rows are the tasks of the answer: the front retains none of its own, but the lines the
    // server rendered besides the tasks it was asked (`kinds`, #1397).
    const answered = example("nodes_amendment_differences") as { items: { kind: string }[] };
    expect(grid.given.at(-1)?.nodes.items).toHaveLength(
      answered.items.filter((node) => node.kind === "task").length,
    );
    expect(grid.given.at(-1)?.filters.difference).toEqual(["added", "removed", "modified"]);
  });

  it("names the differences of an address that names some of them, and offers the button unpressed", async () => {
    const page = await planning({ structure: AMENDMENT, difference: "modified,added" });
    expect(callsOf(NODES)[0]?.query.get("difference")).toBe("added,modified");
    expect(BUTTON.exec(page)?.[1]).toBe("false");
    expect(chips(page)).toContain("Differences: Added and Modified");
  });

  it("folds the grid of a comparison, the address read the same: nothing asked of the server, no filter said in the banner [WF-IHM-0170-A]", async () => {
    // « Écarts seulement » d'une comparaison est le repli de la grille, non un filtre : la pastille
    // du bandeau disparaît, et l'adresse ne change pas la lecture.
    const reference = "01926f3a-7c00-7000-8000-000000000101";
    const COMPARISON = "GET /projects/{project_id}/revisions/comparison";
    server.answers = { ...server.answers, [COMPARISON]: "comparison_current" };
    const page = await planning({ base_revision_id: reference, difference: ALL });
    const [read] = callsOf(COMPARISON);
    expect(read?.query.get("from_revision_id")).toBe(reference);
    expect(read?.query.has("difference")).toBe(false);
    expect(BUTTON.exec(page)?.[1]).toBe("false");
    expect(page).not.toContain("Active filters");
    expect(grid.given.at(-1)?.comparing).toBe(true);
  });

  it("neither offers, nor sends, nor says it on the main structure", async () => {
    const page = await planning({ difference: ALL });
    expect(callsOf(NODES)[0]?.query.has("difference")).toBe(false);
    expect(page).not.toContain("Differences only");
    expect(page).not.toContain("Active filters");
  });

  it("is offered on the own estimate of a risk, which presents what it designates as added, modified or removed [US-3140] [WF-IHM-0020-A]", async () => {
    const page = await planning({ structure: RISK, difference: ALL });
    expect(callsOf(NODES)[0]?.query.get("difference")).toBe(ALL);
    expect(BUTTON.exec(page)?.[1]).toBe("true");
    expect(grid.given.at(-1)?.differential).toBe(true);
  });

  it("offers no start date of its own on the own estimate of a risk, the main structure's being copied, and offers it on the main structure [US-3140]", async () => {
    await planning({ structure: RISK });
    expect(grid.given.at(-1)?.planningStart?.editable).toBe(false);
    await planning();
    expect(grid.given.at(-1)?.planningStart?.editable).toBe(true);
  });

  it("reads the own estimate of a risk occurred as the main structure, which bears no difference: none asked, none offered [US-3140]", async () => {
    const consumed = "01926f3a-7c00-7000-8000-000000000205";
    server.answers = { ...server.answers, [NODES]: "nodes_risk_estimate_occurred" };
    const page = await planning({ structure: consumed, difference: ALL });
    expect(callsOf(NODES)[0]?.path).toContain(`/structures/${consumed}/nodes`);
    expect(callsOf(NODES)[0]?.query.has("difference")).toBe(false);
    expect(BUTTON.exec(page)).toBeNull();
    expect(grid.given.at(-1)?.differential).toBe(false);
  });
});

/** The query the page asked a route with, by the end of its route. */
function queryOf(end: string): URLSearchParams | undefined {
  return server.clients.flatMap((client) => client.calls).find((call) => call.route.endsWith(end))
    ?.query;
}

describe("the filter of the planning on the rows a risk occurred merged", () => {
  const OCCURRED = "01926f3a-7c00-7000-8000-000000000752";
  const IDENTIFIED = "01926f3a-7c00-7000-8000-000000000751";
  const RISKS = "GET /projects/{project_id}/risks";

  it("offers « Coming from a risk » and the risks occurred of the project alone, never one identified [WF-RIS-0060-A]", async () => {
    const page = await planning();
    expect(menuText(page, "Origin")).toBe("All rows");
    expect(filtersOf(grid.given.at(-1)).origin?.risks.map((risk) => risk.id)).toEqual([OCCURRED]);
    expect(page).not.toContain(IDENTIFIED);
    expect(queryOf("/risks")?.getAll("states")).toEqual(["occurred"]);
    expect(queryOf("/nodes")?.has("is_from_risk")).toBe(false);
    expect(queryOf("/nodes")?.has("origin_risk_ids")).toBe(false);
  });

  it("asks the server for the rows of any risk when the address says so, and shows it chosen [WF-RIS-0060-A]", async () => {
    const page = await planning({ is_from_risk: "true" });
    expect(queryOf("/nodes")?.get("is_from_risk")).toBe("true");
    expect(grid.given.at(-1)?.filters).toMatchObject({ is_from_risk: true });
    expect(menuText(page, "Origin")).toBe("Coming from a risk");
  });

  it("asks the server for the rows of the risk the address names, and hands the grid its label to name it by [WF-RIS-0060-A]", async () => {
    const page = await planning({ origin_risk_ids: OCCURRED });
    expect(queryOf("/nodes")?.get("origin_risk_ids")).toBe(OCCURRED);
    expect(queryOf("/nodes")?.has("is_from_risk")).toBe(false);
    expect(grid.given.at(-1)?.origins).toEqual({ [OCCURRED]: "Retard de livraison des armoires" });
    expect(menuText(page, "Origin")).toBe("Retard de livraison des armoires");
  });

  it("reads no value that is no identifier, as if the address named nothing [WF-RIS-0060-A]", async () => {
    await planning({ origin_risk_ids: "not-an-identifier" });
    expect(queryOf("/nodes")?.has("origin_risk_ids")).toBe(false);
  });

  it("asks for no risk that the project does not list as occurred — one since back to identified, or of another revision — and keeps the page [WF-RIS-0060-A]", async () => {
    const page = await planning({ origin_risk_ids: IDENTIFIED });
    expect(queryOf("/nodes")?.has("origin_risk_ids")).toBe(false);
    expect(menuText(page, "Origin")).toBe("All rows");
  });

  it("keeps the page, unfiltered and the filter lifted, when the session lists no risk and the server finds the one named unknown [WF-RIS-0060-A]", async () => {
    server.answers = {
      ...server.answers,
      [RISKS]: { problem: { code: "NOT_FOUND", status: 404 } },
      [NODES]: [
        {
          problem: {
            code: "VALIDATION_FAILED",
            status: 422,
            fields: [{ pointer: "/query/origin_risk_ids/0", code: "UNKNOWN_RISK" }],
          },
        },
        "nodes",
      ],
    };
    const page = await planning({ origin_risk_ids: OCCURRED });
    expect(callsOf(NODES).map((call) => call.query.has("origin_risk_ids"))).toEqual([true, false]);
    expect(grid.given.at(-1)?.filters).not.toHaveProperty("origin_risk_ids");
    expect(menuText(page, "Origin")).toBe("All rows");
    expect(filtersOf(grid.given.at(-1)).origin?.risks).toEqual([]);
  });

  it("falls into error, the nodes read once, when the server refuses the rows for another cause than an unknown risk [WF-RIS-0060-A]", async () => {
    server.answers = {
      ...server.answers,
      [RISKS]: { problem: { code: "NOT_FOUND", status: 404 } },
      [NODES]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [{ pointer: "/query/origin_risk_ids/0", code: "VALUE_OUT_OF_RANGE" }],
        },
      },
    };
    await expect(planning({ origin_risk_ids: OCCURRED })).rejects.toThrow();
    expect(callsOf(NODES)).toHaveLength(1);
  });

  /** A client whose list of the risks is held until `release`, which the page is then given. */
  function withHeldRisks() {
    const answer = held();
    server.clients.push(
      fakeClient(server.answers, { hold: (route) => (route === RISKS ? answer.until : undefined) }),
    );
    return answer.release;
  }

  /** Wait until the page has made a call of the route, and let the calls it would make next go. */
  async function called(route: string) {
    await vi.waitFor(() => {
      expect(callsOf(route)).not.toHaveLength(0);
    });
    await new Promise((settle) => setTimeout(settle, 20));
  }

  it("reads the rows with the risks occurred, not after them, when the address names no risk [WF-RIS-0060-A]", async () => {
    // #1955: the list of the risks is held; the rows are asked for all the same.
    const release = withHeldRisks();
    const loaded = planning();
    try {
      await vi.waitFor(() => {
        expect(callsOf(RISKS)).not.toHaveLength(0);
      });
      await vi.waitFor(() => {
        expect(callsOf(NODES)).not.toHaveLength(0);
      });
    } finally {
      release();
    }
    await loaded;
    expect(callsOf(NODES)).toHaveLength(1);
  });

  it("reads the rows with the risks occurred when the address asks for the rows of any risk [WF-RIS-0060-A]", async () => {
    const release = withHeldRisks();
    const loaded = planning({ is_from_risk: "true" });
    try {
      await vi.waitFor(() => {
        expect(callsOf(NODES)).not.toHaveLength(0);
      });
    } finally {
      release();
    }
    await loaded;
    expect(callsOf(NODES)[0]?.query.get("is_from_risk")).toBe("true");
  });

  it("asks for the rows of a risk the address names after the list of the risks occurred, which judges it [WF-RIS-0060-A]", async () => {
    const release = withHeldRisks();
    const loaded = planning({ origin_risk_ids: OCCURRED });
    try {
      await called(RISKS);
      await called("GET /projects/{project_id}/revisions/{revision_id}/structures");
      expect(callsOf(NODES)).toHaveLength(0);
    } finally {
      release();
    }
    await loaded;
    expect(callsOf(NODES)[0]?.query.get("origin_risk_ids")).toBe(OCCURRED);
  });

  it("opens with « Coming from a risk » alone when the project has no risks to read to it", async () => {
    server.answers = {
      ...server.answers,
      [RISKS]: { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const page = await planning();
    expect(menuText(page, "Origin")).toBe("All rows");
    expect(filtersOf(grid.given.at(-1)).origin?.risks).toEqual([]);
  });
});

describe("the own estimate of a risk on the grid of the planning [US-3140]", () => {
  const LATE = "01926f3a-7c00-7000-8000-000000000206";
  const UP_TO_DATE = "01926f3a-7c00-7000-8000-000000000204";

  it("names the own estimate it reads, says it is late, offers its update and opens the grid to entry, the first one updating it [US-3140] [WF-IHM-0020-A] [WF-RIS-0070-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}/structures":
        "structures_own_estimate_late",
    };
    const page = await planning({ structure: LATE });
    expect(page).toContain(
      "the risk estimate “Indisponibilité de l&#x27;automaticien” is out of date",
    );
    expect(page).toContain("Update the risk estimate");
    expect(grid.given.at(-1)?.editable).toBe(true);
    expect(grid.given.at(-1)?.differential).toBe(true);
  });

  it("tells the grid of an own estimate in arrears that it is updated before it is written, and no other [US-5740]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}/structures":
        "structures_own_estimate_late",
    };
    await planning({ structure: LATE });
    expect(grid.given.at(-1)?.updatedFirst).toBe("updatedFirst");
    await planning({ structure: UP_TO_DATE });
    expect(grid.given.at(-1)?.updatedFirst).toBeUndefined();
  });

  it("opens an own estimate up to date to entry without a word of delay [US-3140]", async () => {
    const page = await planning({ structure: UP_TO_DATE });
    expect(page).not.toContain("is out of date");
    expect(page).not.toContain("Update the risk estimate");
    expect(grid.given.at(-1)?.editable).toBe(true);
  });

  it("reads an own estimate in arrears of a marked revision, which lists no entry for it, as it is: read only, with no update offered [US-3140]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures_amendments",
    };
    const page = await planning({ structure: "01926f3a-7c00-7000-8000-000000000214" });
    expect(page).not.toContain("Update the risk estimate");
    expect(grid.given.at(-1)?.editable).toBe(false);
  });
});
