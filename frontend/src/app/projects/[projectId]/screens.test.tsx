// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import { type ComponentProps, isValidElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { Project } from "@/components/context/reading";
import { GeneratePlanning } from "@/components/projects/generate-planning";
import { TransitionList } from "@/components/projects/project-tables";
import { OPENED_REVISION } from "@/components/projects/start-offers";
import {
  ContributorList,
  SubprojectList,
  WorkBreakdownList,
} from "@/components/projects/settings-lists";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";
import { queryOfCall } from "@/test/queries";

import LifecyclePage, { generateMetadata as lifecycleMetadata } from "./lifecycle/page";
import ProjectPage from "./page";
import SettingsPage, { generateMetadata as settingsMetadata } from "./settings/page";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[] } => ({
  answers: {},
  clients: [],
}));

vi.mock("@/api/server", () => ({
  serverClient: () => {
    const client = fakeClient(server.answers);
    server.clients.push(client);
    return client;
  },
}));
const navigation = vi.hoisted(() => ({ search: "" }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/settings",
  useSearchParams: () => new URLSearchParams(navigation.search),
}));
// The session of the contract, the permissions of its role set for a test.
const kept = vi.hoisted((): { permissions: string[] | undefined } => ({ permissions: undefined }));
vi.mock("@/session/request", async (original) => {
  const actual = await original<typeof import("@/session/request")>();
  return {
    ...actual,
    requestSession: async () => {
      const session = await actual.requestSession();
      return session === undefined || kept.permissions === undefined
        ? session
        : { ...session, permissions: kept.permissions as typeof session.permissions };
    },
  };
});
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const NOT_FOUND = { problem: { code: "NOT_FOUND", status: 404 } } as const;
const BANNER = '<section aria-label="Reading context"';

type StateTransition = components["schemas"]["StateTransition"];
type WorkBreakdown = components["schemas"]["WorkBreakdownReading"];

/** What a page says, its tags left out: the texts a reader reads, one space apart. */
function text(markup: string): string {
  return markup
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Render in English, as the shell hands its texts to a screen. */
function html(page: ReactNode): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
      {page}
    </NextIntlClientProvider>,
  );
}

/** What Next hands a page of the project, at the query given. */
function at(search: Record<string, string> = {}, projectId: string = PROJECT) {
  return {
    params: Promise.resolve({ projectId }),
    searchParams: Promise.resolve(search),
  };
}

/** The paths the pages asked the API for, by route. */
function paths(): Record<string, string> {
  return Object.fromEntries(
    server.clients.flatMap((client) => client.calls).map((call) => [call.route, call.path]),
  );
}

/** The calls the pages made to an operation, each by its query. */
function queriesOf(route: string): Record<string, string>[] {
  return server.clients
    .flatMap((client) => client.calls)
    .filter((call) => call.route === route)
    .map((call) => queryOfCall(call.query));
}

/** The table a page names, its inner markup. */
function table(markup: string, name: string): string {
  const found = [...markup.matchAll(/<table[^>]*aria-label="([^"]*)"[^>]*>(.*?)<\/table>/g)].find(
    (match) => match[1] === name,
  );
  expect(found).toBeDefined();
  return found?.[2] ?? "";
}

/** The texts of the rows of a table of a page, by its name. */
function rows(markup: string, name: string): string[] {
  return [...table(markup, name).matchAll(/<tr[^>]*>(.*?)<\/tr>/g)].map((row) =>
    text(row[1] ?? ""),
  );
}

/**
 * The headings of the columns a grid sorts — those whose header holds a button —, of all its grids.
 */
function sortable(markup: string, name?: string): string[] {
  const head = /<thead[^>]*>(.*?)<\/thead>/.exec(name === undefined ? markup : table(markup, name));
  return [...(head?.[1] ?? "").matchAll(/<th[^>]*>(.*?)<\/th>/g)]
    .filter((header) => (header[1] ?? "").includes("<button"))
    .map((header) => text(header[1] ?? ""));
}

/**
 * The first element of a type a page hands down, its props as the page gave them — before anything
 * renders it.
 */
function handed<P>(node: ReactNode, type: (props: P) => ReactNode): ReactElement<P> | undefined {
  if (Array.isArray(node)) {
    for (const child of node as readonly ReactNode[]) {
      const found = handed(child, type);
      if (found !== undefined) {
        return found;
      }
    }
    return undefined;
  }
  if (!isValidElement(node)) {
    return undefined;
  }
  return node.type === type
    ? (node as ReactElement<P>)
    : handed((node.props as { readonly children?: ReactNode }).children, type);
}

/** The names of the buttons of a page. */
function buttons(markup: string): string[] {
  return [...markup.matchAll(/<button[^>]*>(.*?)<\/button>/g)].map((match) => text(match[1] ?? ""));
}

beforeEach(() => {
  kept.permissions = undefined;
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/contributors": "contributors",
    "GET /projects/{project_id}/contributors/suggestions": "contributor_suggestions",
    "GET /projects/{project_id}/work-breakdown": "work_breakdown",
    "GET /projects/{project_id}/state-transitions": "state_transitions",
    "GET /projects/{project_id}/next-state": "next_state",
    "GET /reference/activities": "activities",
  };
});

describe("the screen of a project without a revision, the only one a project keeps (US-0720)", () => {
  beforeEach(() => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_pricing",
      "GET /projects/{project_id}/revisions": "revisions_empty",
    };
  });

  it("shows what the project is as the API reads it, a value it lacks said missing, never invented", async () => {
    const page = html(await ProjectPage(at()));
    expect(text(page)).toContain(
      "Code PRJ-002 State Pricing Order received on Not set Description Not set",
    );
    expect(page).toContain('<dl aria-label="The project"');
  });

  it("offers nothing to create or modify: those forms belong to the epic of their domain", async () => {
    const page = html(await ProjectPage(at()));
    // The help of the screen, the start of the planning and the imports: no command of the project.
    expect(buttons(page)).toEqual([
      "Help",
      "Import an MS Project file",
      "Later",
      "Import an MS Project planning",
      "Import an estimate",
      "Import a remaining to commit",
      "Import actual costs",
    ]);
    expect(page).not.toContain("<form");
  });
});

describe("the generation of the planning on the screen of the work breakdown", () => {
  const REVISION = "GET /projects/{project_id}/revisions/{revision_id}";

  it("offers « Engendrer le planning » as the revision in progress lists the skeleton: available on a structure without task, and the planning it leads to", async () => {
    server.answers = { ...server.answers, [REVISION]: "revision_without_tasks" };
    const found = handed<ComponentProps<typeof GeneratePlanning>>(
      await SettingsPage(at()),
      GeneratePlanning,
    );
    expect(found?.props.offer).toMatchObject({ command: "generate_skeleton", is_available: true });
    expect(found?.props.projectId).toBe(PROJECT);
    expect(found?.props.planningHref).toBe(
      `/projects/${PROJECT}/revisions/${found?.props.revisionId ?? ""}/planning`,
    );
  });

  it("offers it unavailable, naming its condition, only to the user who comes from the encart, once the structure bears a task [WF-PRJ-0030-A]", async () => {
    const other = handed<ComponentProps<typeof GeneratePlanning>>(
      await SettingsPage(at()),
      GeneratePlanning,
    );
    expect(other).toBeUndefined();
    const started = handed<ComponentProps<typeof GeneratePlanning>>(
      await SettingsPage(at({ start: "skeleton" })),
      GeneratePlanning,
    );
    expect(started?.props.offer).toMatchObject({
      is_available: false,
      missing_conditions: ["main_structure_without_tasks"],
    });
  });

  it("does not hide the offer in silence when the revision in progress is refused: the screen fails, as it does for its context", async () => {
    server.answers = {
      ...server.answers,
      [REVISION]: { problem: { code: "COMPONENT_UNAVAILABLE", status: 503 } },
    };
    await expect(SettingsPage(at({ start: "skeleton" }))).rejects.toMatchObject({
      name: "UnexpectedAnswer",
    });
  });

  it("offers it as the project lists it when there is no revision in progress, the planning to lead to waiting for the revision the generation opens [WF-PRJ-0030-A]", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_created" };
    const found = handed<ComponentProps<typeof GeneratePlanning>>(
      await SettingsPage(at()),
      GeneratePlanning,
    );
    expect(found?.props.offer).toMatchObject({ command: "generate_skeleton", is_available: true });
    expect(found?.props.revisionId).toBeUndefined();
    expect(found?.props.planningHref).toBe(
      `/projects/${PROJECT}/revisions/${OPENED_REVISION}/planning`,
    );
  });

  it("offers nothing to a session whose revision does not list the skeleton", async () => {
    server.answers = { ...server.answers, [REVISION]: "revision_reader" };
    const found = handed<ComponentProps<typeof GeneratePlanning>>(
      await SettingsPage(at({ start: "skeleton" })),
      GeneratePlanning,
    );
    expect(found).toBeUndefined();
  });
});

describe("the settings of a project", () => {
  it("hands the sub-projects the revision in progress whose estimate a deletion leads to, the session reading the estimate (EP-14/L53)", async () => {
    const list = handed<ComponentProps<typeof SubprojectList>>(
      await SettingsPage(at()),
      SubprojectList,
    );
    expect(list?.props.editing?.estimated).toBe(
      (example("project") as Project).current_revision_id,
    );
  });

  it("hands the work breakdown the command `update_work_breakdown` the project lists, and the reading whole its commands write from — none to a project that lists no command (EP-14/L44c, US-0702/L3)", async () => {
    const open = handed<ComponentProps<typeof WorkBreakdownList>>(
      await SettingsPage(at()),
      WorkBreakdownList,
    );
    expect(open?.props.editing).toEqual({
      project: PROJECT,
      offer: { command: "update_work_breakdown", is_available: true, missing_conditions: [] },
      counter: 1,
      whole: example("work_breakdown"),
    });
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_completed" };
    const closed = handed<ComponentProps<typeof WorkBreakdownList>>(
      await SettingsPage(at()),
      WorkBreakdownList,
    );
    expect(closed?.props.editing?.offer).toBeUndefined();
    expect(closed?.props.editing?.whole).toBeUndefined();
    // Read whole, the work breakdown is read once a page.
    expect(queriesOf("GET /projects/{project_id}/work-breakdown")).toHaveLength(2);
  });

  it("shows the inflation rate and the probability of winning as the API gives them", async () => {
    const page = html(await SettingsPage(at()));
    expect(page.startsWith(BANNER)).toBe(true);
    expect(page).toMatch(
      /<h1[^>]*><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg>Project settings<\/h1>/,
    );
    expect(text(page)).toContain(
      "Label Modernisation du poste de commande Code PRJ-001 Client Papeteries de la Vienne Order received on 15 Jan 2026 " +
        "Description Not set Annual inflation rate 3% Probability of winning 100%",
    );
  });

  it("shows the work breakdown of the project, read by the server, in a region of its own: a tree of each work package, its order items under it and their deliverables under them, which sorts nothing and folds", async () => {
    const page = html(await SettingsPage(at()));
    expect(paths()["GET /projects/{project_id}/work-breakdown"]).toBe(
      `/projects/${PROJECT}/work-breakdown`,
    );
    const region = /<section aria-label="Work breakdown"[^>]*>(.*?)<\/section>/.exec(page)?.[1];
    expect(region).toMatch(
      /<h2[^>]*><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg>Work breakdown<\/h2>/,
    );
    // The project lists the command: the rows have handles (US-3700), numbered by their place.
    expect(rows(region ?? "", "Work breakdown")).toEqual([
      "No. Label Kind",
      "1 Lot 1 Work package",
      "2 Poste 1.1 Order item",
      "3 Procès-verbal de réception usine des armoires Deliverable",
      "1 work package, 1 order item and 1 deliverable",
    ]);
    expect(region).toMatch(/<table[^>]*role="treegrid"[^>]*aria-label="Work breakdown"/);
    expect(region).toContain('aria-level="3"');
    expect(sortable(region ?? "")).toEqual([]);
    // Searched by the server on its labels, filtered on its kinds; read whole, nothing says it
    // partial.
    expect(region).toContain('type="search"');
    expect(text(region ?? "")).toContain("Every kind");
    expect(text(region ?? "")).not.toContain("show only what the search and the filter retain");
  });

  it("asks the server for the search and the kinds of the work breakdown the address names, under the names of the contract, says the work packages and order items kept partial, and counts the elements retained alone (#574)", async () => {
    // Read filtered, then whole besides, for the commands of the grid to write from.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/work-breakdown": ["work_breakdown_order_items", "work_breakdown"],
    };
    const page = html(
      await SettingsPage(
        at({
          breakdown_search: "Armoires",
          breakdown_kinds: "deliverable,unknown,order_item",
          // The names of the contract alone belong to no grid of this screen.
          kinds: "work_package",
        }),
      ),
    );
    expect(queriesOf("GET /projects/{project_id}/work-breakdown")).toEqual([
      { search: "Armoires", kinds: "order_item,deliverable" },
      {},
    ]);
    // The work package kept for its order item holds it alone: the list says so; and it is there
    // for the context alone: the totals count the order item the filter retains, and no work
    // package — le front affiche le total des seuls retenus.
    expect(rows(page, "Work breakdown").slice(1)).toEqual([
      "1 Lot 1 Work package",
      "2 Poste 1.1 Order item",
      "1 order item",
    ]);
    expect(text(page)).toContain(
      "The work packages and order items show only what the search and the filter retain.",
    );
  });

  it("names in the note of a work breakdown read partial only what narrows it: the search, or the filter by kind", () => {
    const searched = example("work_breakdown_search") as WorkBreakdown;
    expect(
      text(
        html(
          <WorkBreakdownList
            breakdown={searched}
            project={PROJECT}
            shown={{
              query: { sort: undefined, search: "Montage", size: undefined },
              preferences: undefined,
            }}
          />,
        ),
      ),
    ).toContain("The work packages and order items show only what the search retains.");
    const items = example("work_breakdown_order_items") as WorkBreakdown;
    expect(
      text(html(<WorkBreakdownList breakdown={items} project={PROJECT} kinds={["order_item"]} />)),
    ).toContain("The work packages and order items show only what the filter by kind retains.");
  });

  it("keeps the grid of a work breakdown a search narrows to nothing, never saying the project has no work package", () => {
    // Read filtered, the server gives the reading no counter: it is partial.
    const filtered = example("work_breakdown_search") as WorkBreakdown;
    const none = html(
      <WorkBreakdownList
        breakdown={{ ...filtered, work_packages: [] }}
        project={PROJECT}
        shown={{
          query: { sort: undefined, search: "zzz", size: undefined },
          preferences: undefined,
        }}
      />,
    );
    expect(rows(none, "Work breakdown")).toContain("No row matches the request.");
    expect(text(none)).not.toContain("This project has no work package.");
  });

  it("shows the work breakdown by default of a project whose order was not entered: one work package, one order item, no deliverable, both bearing the label of the project [WF-PRJ-0020-A]", async () => {
    // The project created today, its first revision opened, its order not entered.
    const project = example("project_revision_opened") as Project;
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_revision_opened",
      "GET /projects/{project_id}/work-breakdown": "work_breakdown_default",
    };
    const page = html(await SettingsPage(at({}, project.project_id)));
    expect(rows(page, "Work breakdown").slice(1)).toEqual([
      `1 ${project.label} Work package`,
      `2 ${project.label} Order item`,
      "1 work package and 1 order item",
    ]);
  });

  it("shows a work package without an order item alone, and says a work breakdown without a work package empty", () => {
    const fallback = example("work_breakdown_default") as WorkBreakdown;
    const project = example("project_created") as Project;
    const [pack] = fallback.work_packages;
    const bare = { ...fallback, work_packages: pack ? [{ ...pack, order_items: [] }] : [] };
    expect(
      rows(
        html(<WorkBreakdownList breakdown={bare} project={project.project_id} />),
        "Work breakdown",
      ),
    ).toEqual(["Label Kind", `${project.label} Work package`, "1 work package"]);
    expect(
      text(
        html(
          <WorkBreakdownList breakdown={{ ...fallback, work_packages: [] }} project={PROJECT} />,
        ),
      ),
    ).toBe("Work breakdown This project has no work package.");
  });

  it("lists the sub-projects of the project on a grid, each by its ERP code, and whether actual costs are charged to it, searched, sorted and filtered by the server on each column", async () => {
    // Each sub-project of the witness is cited by the reference revision and charged (EP-14/L42l),
    // and borne by lines of the current revision (EP-14/L42q).
    const undeletable =
      "Unmet conditions: subproject cited by no marked revision, no actual cost booked against " +
      "the subproject and no estimate line of the current revision bearing the subproject.";
    const page = html(await SettingsPage(at()));
    expect(paths()["GET /projects/{project_id}/subprojects"]).toBe(
      `/projects/${PROJECT}/subprojects`,
    );
    expect(page).toMatch(/<h2[^>]*><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg>Subprojects<\/h2>/);
    expect(rows(page, "Subprojects")).toEqual([
      "ERP code Label Actual costs Modify Delete",
      `PRJ-001/SP-CMD Poste de commande Charged Modify Delete ${undeletable}`,
      `PRJ-001/SP-ESS Essais et mise en service Charged Modify Delete ${undeletable}`,
      "2 subprojects",
    ]);
    expect(sortable(page, "Subprojects")).toEqual(["ERP code", "Label", "Actual costs"]);
    expect(page).toContain('aria-label="Search in “Subprojects”"');
    expect(text(page)).toContain(
      "Actual costs Every subproject With actual costs charged Without actual costs charged",
    );
  });

  it("lists the contributors of the project on a grid, the project manager told from a contributor in words and by an icon, an account deactivated since said so, searched, sorted and filtered by the server on each column", async () => {
    const page = html(await SettingsPage(at()));
    expect(paths()["GET /projects/{project_id}/contributors"]).toBe(
      `/projects/${PROJECT}/contributors`,
    );
    expect(rows(page, "Contributors")).toEqual([
      "Name Capacity Account",
      "CM Camille Martin Project manager Active",
      "AM Alix Moreau Contributor Deactivated",
      "LP Lucas Petit Contributor Active",
      "IR Inès Roux Contributor Active",
      "4 contributors",
    ]);
    expect(sortable(page, "Contributors")).toEqual(["Name", "Capacity", "Account"]);
    expect(page).toContain('aria-label="Search in “Contributors”"');
    // The project manager alone bears the icon, beside the words that say it.
    const capacities = [
      ...table(page, "Contributors").matchAll(/<td[^>]*data-column="kind"[^>]*>(.*?)<\/td>/g),
    ].map((match) => match[1] ?? "");
    expect(capacities).toHaveLength(4);
    expect(capacities[0]).toMatch(/<svg[^>]*aria-hidden="true"[^>]*>.*<\/svg>Project manager/);
    expect(capacities.slice(1).every((cell) => !cell.includes("<svg"))).toBe(true);
    expect(text(page)).toContain("Every capacity");
    expect(text(page)).toContain(
      "Account state Every account Active accounts Deactivated accounts",
    );
  });

  it("asks the server for the search, the sort and the filters of each list the address names, under the names of the contract", async () => {
    await SettingsPage(
      at({
        subproject_search: "SP-C",
        subproject_sort_by: "has_actual_costs",
        subproject_sort_order: "desc",
        subproject_has_actual_costs: "false",
        contributor_search: "Mar",
        contributor_sort_by: "kind",
        contributor_kinds: "contributor,unknown,project_manager",
        contributor_is_active: "true",
        // The names of the contract alone belong to no grid of this screen.
        search: "ignored",
        kinds: "contributor",
        is_active: "false",
      }),
    );
    expect(queriesOf("GET /projects/{project_id}/subprojects")).toEqual([
      {
        search: "SP-C",
        sort_by: "has_actual_costs",
        sort_order: "desc",
        has_actual_costs: "false",
      },
    ]);
    expect(queriesOf("GET /projects/{project_id}/contributors")).toEqual([
      {
        search: "Mar",
        sort_by: "kind",
        sort_order: "asc",
        kinds: "project_manager,contributor",
        is_active: "true",
      },
    ]);
  });

  it("asks nothing the contract would refuse: a column it does not sort by, a filter that is no boolean", async () => {
    await SettingsPage(
      at({
        subproject_sort_by: "actual_costs",
        subproject_has_actual_costs: "yes",
        contributor_sort_by: "name",
        contributor_is_active: "1",
      }),
    );
    expect(queriesOf("GET /projects/{project_id}/subprojects")).toEqual([{}]);
    expect(queriesOf("GET /projects/{project_id}/contributors")).toEqual([{}]);
  });

  it("keeps the grid of a list a search or a filter narrows to nothing", () => {
    const searched = html(
      <SubprojectList
        subprojects={[]}
        shown={{
          query: { sort: undefined, search: "XX", size: undefined },
          preferences: undefined,
        }}
      />,
    );
    expect(rows(searched, "Subprojects")).toContain("No row matches the request.");
    const charged = html(<SubprojectList subprojects={[]} actualCosts={false} />);
    expect(rows(charged, "Subprojects")).toContain("No row matches the request.");
    const filtered = html(<ContributorList contributors={[]} kinds={["project_manager"]} />);
    expect(rows(filtered, "Contributors")).toContain("No row matches the request.");
    const inactive = html(<ContributorList contributors={[]} active={false} />);
    expect(rows(inactive, "Contributors")).toContain("No row matches the request.");
    const named = html(
      <ContributorList
        contributors={[]}
        shown={{
          query: { sort: undefined, search: "Zoé", size: undefined },
          preferences: undefined,
        }}
      />,
    );
    expect(rows(named, "Contributors")).toContain("No row matches the request.");
    // Nothing narrows it: the list says it is empty.
    expect(text(html(<ContributorList contributors={[]} />))).toBe(
      "Contributors This project has no contributor.",
    );
  });

  it("offers the commands of the sub-projects and the contributors as the project lists them, and carries no note of the mock-up [WF-PRJ-0050-A]", async () => {
    const page = html(await SettingsPage(at()));
    expect(page).not.toContain('role="note"');
    expect(text(page)).not.toContain("Mock-up");
    expect(buttons(page)).toEqual(
      expect.arrayContaining([
        "Edit the project",
        "New subproject",
        "Modify",
        "Delete",
        "Modify the contributors",
      ]),
    );
    // A sub-project charged with actual costs no longer deletes: its deletion says why. Both are,
    // the tests and commissioning by the invoices of the drawn tasks of its lots (EP-14/L45a).
    expect(page).toMatch(/aria-label="Delete “PRJ-001\/SP-CMD”"[^>]*aria-disabled="true"/);
    expect(page).toMatch(/aria-label="Delete “PRJ-001\/SP-ESS”"[^>]*aria-disabled="true"/);
    expect(text(page)).toContain(
      "Proposed from the roles of the estimate, to be confirmed: Sacha Lefèvre.",
    );
    // The list shown is whole, with its counter: it is not read twice.
    expect(queriesOf("GET /projects/{project_id}/contributors")).toEqual([{}]);
  });

  it("reads the contributors whole besides a reading filtered, which has no counter to write from", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/contributors": ["contributors_search", "contributors"],
    };
    const page = html(await SettingsPage(at({ contributor_search: "Petit" })));
    expect(queriesOf("GET /projects/{project_id}/contributors")).toEqual([{ search: "Petit" }, {}]);
    expect(rows(page, "Contributors")).toHaveLength(3);
    expect(buttons(page)).toContain("Modify the contributors");
  });

  it("carries no note of the mock-up on a terminal project, which lists the registration of a participant alone (US-0702/L3, US-0760, #3990)", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_completed",
      "GET /projects/{project_id}/subprojects": "subprojects_completed",
    };
    const page = html(await SettingsPage(at()));
    expect(page).not.toContain('role="note"');
    // Nothing is offered that writes, the commands of the sub-projects' rows neither, but the
    // registration of a participant, the one command the project lists (US-3580; the dialog
    // itself is narrowed to it, as page.dom.test.tsx checks).
    expect(buttons(page).filter((name) => /Edit|New|Modify|Delete/.test(name))).toEqual([
      "Modify the contributors",
    ]);
    expect(page).not.toContain('aria-disabled="true"');
    // The proposals are read for the dialog it opens, which the project lists (US-3580).
    expect(paths()["GET /projects/{project_id}/contributors/suggestions"]).toBeDefined();
  });

  it("offers no command to a session the project lists none to, and reads nothing it would propose", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_reader" };
    const read = html(await SettingsPage(at()));
    expect(buttons(read).filter((name) => /New|Modify|Delete|Edit/.test(name))).toEqual([]);
    expect(read).not.toContain('role="note"');
    expect(paths()["GET /projects/{project_id}/contributors/suggestions"]).toBeUndefined();
  });

  it("offers to modify the project as it lists the command, besides the commands of its lists, with no note of the mock-up (EP-02/L44a)", async () => {
    const page = html(await SettingsPage(at()));
    expect(buttons(page)).toContain("Edit the project");
    expect(page).not.toContain('role="note"');
    expect(page).not.toContain("Filters, search, sort and pages are ignored");
    // The forms are the searches of the work breakdown, the sub-projects and the contributors: the
    // commands open theirs in a dialog.
    expect([...page.matchAll(/<form[^>]*>/g)].map((form) => form[0])).toEqual([
      expect.stringContaining('role="search"'),
      expect.stringContaining('role="search"'),
      expect.stringContaining('role="search"'),
    ]);
  });

  it("offers no modification to a session the project lists none for, and carries no note of the mock-up either (US-0760)", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_reader" };
    const page = html(await SettingsPage(at()));
    expect(buttons(page).filter((name) => name.includes("Edit"))).toEqual([]);
    expect(page).not.toContain('role="note"');
  });

  it("offers no modification of a terminal project, which lists no command [WF-CYC-0100-A]", async () => {
    // Toute modification d'un projet terminal est refusée : le projet ne liste plus la commande.
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_completed" };
    const page = html(await SettingsPage(at()));
    expect(buttons(page).filter((name) => name.includes("Edit"))).toEqual([]);
    expect(page).not.toContain('role="note"');
  });

  it("is not found to a session that does not read the settings, as for an object that does not exist, before anything is read [US-3520] [WF-ADM-0110-A]", async () => {
    kept.permissions = ["planning.read", "planning.write", "lifecycle.read"];
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_planning_only" };
    await expect(SettingsPage(at({ start: "skeleton" }))).rejects.toMatchObject({
      digest: "NEXT_HTTP_ERROR_FALLBACK;404",
    });
    // The session alone was read: neither the project nor any of its lists.
    expect(
      server.clients.flatMap((client) => client.calls).filter((call) => call.route !== "GET /me"),
    ).toEqual([]);
  });

  it("is not found for a project the API does not find, as the other screens of a project", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}/contributors": NOT_FOUND };
    await expect(SettingsPage(at())).rejects.toMatchObject({
      digest: "NEXT_HTTP_ERROR_FALLBACK;404",
    });
    server.answers = { ...server.answers, "GET /projects/{project_id}": NOT_FOUND };
    await expect(SettingsPage(at())).rejects.toMatchObject({
      digest: "NEXT_HTTP_ERROR_FALLBACK;404",
    });
  });

  it("is not found at an address that names no project, before the API is asked", async () => {
    const page = SettingsPage({
      params: Promise.resolve({ projectId: "a.b" }),
      searchParams: Promise.resolve({}),
    });
    await expect(page).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
    expect(server.clients.flatMap((client) => client.calls)).toEqual([]);
  });

  it("titles the tab with the settings and the project", async () => {
    const params = Promise.resolve({ projectId: PROJECT });
    expect((await settingsMetadata({ params })).title).toBe(
      "Project settings · Modernisation du poste de commande — Waterfall",
    );
  });
});

describe("the lifecycle of a project", () => {
  it("on a project in pricing, presents completion unavailable, naming the condition it lacks [WF-IHM-0090-A]", async () => {
    // Sur un projet en chiffrage, la commande de terminaison est présentée indisponible en
    // nommant la condition manquante.
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_pricing" };
    const page = html(await LifecyclePage(at()));
    const complete =
      /<button[^>]*aria-describedby="([^"]+)"[^>]*aria-disabled="true"[^>]*>(?:(?!<\/button>).)*Complete the project<\/button>/.exec(
        page,
      );
    expect(complete).not.toBeNull();
    expect(page).toContain(`id="${complete?.[1] ?? ""}"`);
    expect(text(page)).toContain("Complete the project Unmet condition: project in progress.");
  });

  it("offers the exits of the lifecycle alone, in the order of the server: nothing to create or modify", async () => {
    const page = html(await LifecyclePage(at()));
    expect(page.startsWith(BANNER)).toBe(true);
    // In progress, losing is no longer an exit the project lists (WF-CYC-0060).
    expect(buttons(page)).toEqual(["Help", "Complete the project", "Abandon the project"]);
  });

  it("shows the current state of the project, and the history of its states, each transition dated as the API gives it and by whom [WF-ARC-0020-A]", async () => {
    // Les montants, dates et indices affichés sont ceux que l'API renvoie, sans recalcul.
    const page = html(await LifecyclePage(at()));
    expect(paths()["GET /projects/{project_id}/state-transitions"]).toBe(
      `/projects/${PROJECT}/state-transitions`,
    );
    expect(text(page)).toMatch(/^.*Project lifecycle Help State In progress/);
    expect(text(page)).toContain(
      "History of states Date Transition By Reason " +
        "Creation Created Camille Martin Created Pricing Camille Martin Pricing In progress Camille Martin",
    );
    // Each instant, in the local time of the workstation, which the browser writes.
    expect([...page.matchAll(/<time dateTime="([^"]+)"/g)].map((match) => match[1])).toEqual([
      "2025-10-06T09:00:00Z",
      "2025-11-03T08:30:00Z",
      "2026-01-15T11:00:00Z",
    ]);
  });

  it("says the next state of a project before it is in progress, its trigger and the conditions it lacks, one by one, without trying anything [WF-CYC-0050-A]", async () => {
    // Pour un projet dans chacun des états Créé et Chiffrage, l'utilisateur consulte le prochain
    // état, son déclencheur et les conditions restantes, sans avoir tenté d'action.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_pricing",
      "GET /projects/{project_id}/next-state": "next_state_pricing",
    };
    const pricing = html(await LifecyclePage(at()));
    expect(paths()["GET /projects/{project_id}/next-state"]).toBe(
      `/projects/${PROJECT}/next-state`,
    );
    expect(text(pricing)).toContain(
      "Next state State ahead In progress Trigger Reference revision designated and project code " +
        "filled in Remaining conditions reference revision designated History of states",
    );
    expect(pricing).toMatch(/<ul[^>]*><li>reference revision designated<\/li><\/ul>/);
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_created",
      "GET /projects/{project_id}/next-state": "next_state_created",
    };
    const created = html(await LifecyclePage(at()));
    expect(text(created)).toContain(
      "Next state State ahead Pricing Trigger First revision created Remaining conditions None",
    );
  });

  it("offers no command that leads to pricing or in progress, whichever state the project is in [WF-CYC-0020-A]", async () => {
    // Aucun écran ne propose de commande menant à Chiffrage ou En cours : seules les sorties.
    for (const [project, next] of [
      ["project_created", "next_state_created"],
      ["project_pricing", "next_state_pricing"],
      ["project", "next_state"],
    ] as const) {
      server.answers = {
        ...server.answers,
        "GET /projects/{project_id}": project,
        "GET /projects/{project_id}/next-state": next,
      };
      const page = html(await LifecyclePage(at()));
      for (const name of buttons(page).filter((each) => each !== "Help")) {
        expect(name).toMatch(/^(Complete|Declare|Abandon) the project/);
      }
    }
  });

  it("lists the exits each state offers, the loss no longer offered once the project is in progress [WF-CYC-0060-A]", async () => {
    for (const [project, next, lose] of [
      ["project_created", "next_state_created", true],
      ["project_pricing", "next_state_pricing", true],
      ["project", "next_state", false],
    ] as const) {
      server.answers = {
        ...server.answers,
        "GET /projects/{project_id}": project,
        "GET /projects/{project_id}/next-state": next,
      };
      const page = html(await LifecyclePage(at()));
      expect(buttons(page)).toEqual([
        "Help",
        "Complete the project",
        ...(lose ? ["Declare the project lost"] : []),
        "Abandon the project",
      ]);
    }
  });

  it("says a terminal project closed, no state following it, and lists no exit [WF-CYC-0080-A]", async () => {
    // Aucune transition ne part d'un état terminal : aucune sortie ne le deviendra, donc aucune
    // n'est listée (Vérif de WF-CYC-0060).
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_completed",
      "GET /projects/{project_id}/next-state": "next_state_completed",
    };
    const page = html(await LifecyclePage(at()));
    expect(text(page)).toContain("Next state The project is closed: no state follows it.");
    for (const exit of [
      "Complete the project",
      "Declare the project lost",
      "Abandon the project",
    ]) {
      expect(buttons(page), exit).not.toContain(exit);
    }
  });

  it("says a project in progress awaits no next state: only the exits of its lifecycle remain", async () => {
    const page = html(await LifecyclePage(at()));
    expect(text(page)).toContain(
      "Next state No fact leads the project to another state any more: only the exits of the " +
        "lifecycle remain.",
    );
    expect(text(page)).not.toContain("Trigger");
  });

  it.each([
    ["the history of its states", "GET /projects/{project_id}/state-transitions"],
    ["its next state", "GET /projects/{project_id}/next-state"],
    ["the project", "GET /projects/{project_id}"],
  ] as const)(
    "is not found when the API does not find %s, as the other screens of a project",
    async (_, route) => {
      server.answers = { ...server.answers, [route]: NOT_FOUND };
      await expect(LifecyclePage(at())).rejects.toMatchObject({
        digest: "NEXT_HTTP_ERROR_FALLBACK;404",
      });
    },
  );

  it("is not found at an address that names no project, before the API is asked", async () => {
    const page = LifecyclePage({
      params: Promise.resolve({ projectId: "a.b" }),
      searchParams: Promise.resolve({}),
    });
    await expect(page).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
    expect(server.clients.flatMap((client) => client.calls)).toEqual([]);
  });

  it("titles the tab with the lifecycle and the project", async () => {
    const params = Promise.resolve({ projectId: PROJECT });
    expect((await lifecycleMetadata({ params })).title).toBe(
      "Project lifecycle · Modernisation du poste de commande — Waterfall",
    );
  });
});

describe("the lists of a project", () => {
  it("say a list is empty, rather than showing an empty table", () => {
    const page = html(
      <>
        <SubprojectList subprojects={[]} />
        <ContributorList contributors={[]} />
        <TransitionList transitions={[]} />
      </>,
    );
    expect(text(page)).toBe(
      "Subprojects This project has no subproject. Contributors This project has no contributor. " +
        "History of states No transition is recorded.",
    );
    expect(page).not.toContain("<table");
  });

  it("name an automatic process of the platform for a transition no user made", () => {
    const [created] = example("state_transitions") as StateTransition[];
    const page = html(
      <TransitionList
        transitions={created === undefined ? [] : [{ ...created, actor: { kind: "platform" } }]}
      />,
    );
    expect(text(page)).toContain("Creation Created Automatic process");
  });

  it("show the motive of an exit to Lost as the user gave it, and none for a transition without one [WF-CYC-0130-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/state-transitions": "state_transitions_exited",
    };
    const page = html(await LifecyclePage(at()));
    const rows = [...page.matchAll(/<tr[^>]*>(.*?)<\/tr>/g)].map((match) => match[1] ?? "");
    const reasons = rows
      .filter((row) => row.includes("<td"))
      .map((row) => [...row.matchAll(/<td[^>]*>(.*?)<\/td>/g)].at(-1)?.[1]);
    expect(reasons).toEqual([
      "",
      "",
      "Offre non retenue : le client a préféré une solution sur étagère.",
    ]);
    expect(text(page)).toContain(
      "Pricing Lost Camille Martin Offre non retenue : le client a préféré une solution sur étagère.",
    );

    // An automatic transition bears none.
    const [created] = example("state_transitions_exited") as StateTransition[];
    const automatic = html(
      <TransitionList
        transitions={created === undefined ? [] : [{ ...created, actor: { kind: "platform" } }]}
      />,
    );
    expect(automatic).toMatch(/Automatic process<\/span><\/td><td[^>]*><\/td><\/tr>/);
  });

  it("say actual costs charged to a sub-project", () => {
    const [subproject] = example("subprojects") as components["schemas"]["Subproject"][];
    const page = html(
      <SubprojectList
        subprojects={subproject === undefined ? [] : [{ ...subproject, has_actual_costs: true }]}
      />,
    );
    expect(text(page)).toContain("PRJ-001/SP-CMD Poste de commande Charged");
  });
});
