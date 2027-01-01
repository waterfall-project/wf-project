// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToReadableStream } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { nodeFieldNames } from "@/components/grid/nodes";
import { REMAINING_FIELDS } from "@/components/grid/remaining";
import type { RemainingGridProps } from "@/components/grid/remaining-grid";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { streamUntil, textOfMarkup } from "@/test/page-stream";
import { filtersOf, menuText } from "@/test/filter-menu";
import {
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
} from "@/test/fixtures";
import { namesOfRole } from "@/test/markup";

import RemainingPage, { generateMetadata } from "./page";

const server = vi.hoisted(
  (): { answers: FakeAnswers; clients: FakeClient[]; timing: FakeTiming } => ({
    answers: {},
    clients: [],
    timing: {},
  }),
);

// One client for the whole of a page, made at its first call.
vi.mock("@/api/server", () => ({
  serverClient: () => {
    const made = server.clients.at(-1);
    if (made !== undefined) {
      return made;
    }
    const client = fakeClient(server.answers, server.timing);
    server.clients.push(client);
    return client;
  },
}));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => SCREEN,
  useSearchParams: () => new URLSearchParams(),
}));
// The grid is rendered as it is, and what the page hands it is kept: the static markup of a closed
// menu does not say whether the sub-projects were given.
vi.mock("@/components/grid/remaining-grid", async (original) => {
  const actual = await original<typeof import("@/components/grid/remaining-grid")>();
  return {
    ...actual,
    RemainingGrid: (props: RemainingGridProps) => {
      handed.push(props);
      return actual.RemainingGrid(props);
    },
  };
});
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const handed = vi.hoisted((): RemainingGridProps[] => []);

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const SCREEN = `/projects/${PROJECT}/revisions/${REVISION}/remaining`;
const NODES = "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const INDICATORS = "GET /projects/{project_id}/remaining-indicators";
const COMPARISON = "GET /projects/{project_id}/revisions/comparison";
const REVISION_READ = "GET /projects/{project_id}/revisions/{revision_id}";
const STRUCTURES = "GET /projects/{project_id}/revisions/{revision_id}/structures";
// The lot of the witness and its post, as its work breakdown names them.
const LOT = "01926f3a-7c00-7000-8000-000000000711";
const ITEM = "01926f3a-7c00-7000-8000-000000000712";

/** The filter of the tasks not started in the bar of the grid, pressed or not (US-4320). */
function NOT_STARTED(pressed: "true" | "false"): RegExp {
  return new RegExp(
    `<button [^>]*aria-pressed="${pressed}"[^>]*>(?:(?!</button>).)*>Tasks not started</span></button>`,
  );
}

/** The link of the header to a view, in the same context, by its short label (US-4320). */
function VIEW(path: string, label: string): RegExp {
  return new RegExp(
    `<a [^>]*href="/projects/${PROJECT}/revisions/${REVISION}/${path}[?"][^>]*>(?:(?!</a>).)*>${label}</span></a>`,
  );
}

/** What a page says, its tags left out: the texts a reader reads, one space apart. */
function text(markup: string): string {
  // The streamed markup keeps the comments that part the texts of a node, and escapes quotes.
  return textOfMarkup(markup).replace(/\s+/g, " ").trim();
}

/**
 * The markup of a page once all of it is ready, its boundaries of suspense settled — the
 * indicators stream apart from the grid —, as the shell hands its texts to a screen, in English.
 */
async function html(page: ReactNode): Promise<string> {
  const stream = await renderToReadableStream(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <TaskTracker>{page}</TaskTracker>
    </NextIntlClientProvider>,
    // A boundary settled is written in its place, whatever its size: no fallback is left.
    { progressiveChunkSize: Infinity },
  );
  await stream.allReady;
  return new Response(stream).text();
}

/** The screen of the remaining to commit at the query given. */
async function remainingAt(search: Record<string, string> = {}) {
  return await html(
    await RemainingPage({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
      searchParams: Promise.resolve(search),
    }),
  );
}

/** The query of the call of a route, as the client serialized it. */
function queryOf(route: string): Record<string, string> | undefined {
  const call = server.clients.flatMap((client) => client.calls).find((c) => c.route === route);
  return call === undefined ? undefined : Object.fromEntries(call.query);
}

/** The opening tag of the cell of a row, by its index among the rows, and of a column. */
function cellTag(page: string, row: number, column: string): string {
  const tags = page.match(/<td\b[^>]*>/g) ?? [];
  const found = tags.find(
    (tag) =>
      tag.includes(`data-row="${row.toString()}"`) && tag.includes(`data-column="${column}"`),
  );
  if (found === undefined) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** What the cell of a row, by its index among the rows, and of a column says to a reader. */
function cellText(page: string, row: number, column: string): string {
  const tag = cellTag(page, row, column);
  const start = page.indexOf(tag);
  return text(page.slice(start, page.indexOf("</td>", start)));
}

/** The section a page names, from its opening tag to its end. */
function section(page: string, name: string): string {
  // The cards of figures, from the first one, which carries the name, to the grid that follows.
  const named = page.indexOf(`role="region" aria-label="${name}"`);
  const start = page.lastIndexOf("<div", named);
  return named < 0
    ? ""
    : page.slice(start, page.indexOf('aria-label="Remaining to commit grid"', start));
}

beforeEach(() => {
  handed.length = 0;
  server.timing = {};
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /reference/settings": "reference_settings",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions": "revisions",
    [REVISION_READ]: "revision",
    [STRUCTURES]: "structures",
    [NODES]: "nodes_estimate",
    [INDICATORS]: "remaining_indicators",
    "GET /projects/{project_id}/work-breakdown": "work_breakdown",
    "GET /reference/cost-categories": "volume/cost_categories",
    "GET /reference/resource-roles": "resource_roles",
    "GET /reference/cost-types": "cost_types",
    "GET /reference/org-nodes": "org_nodes",
  };
});

describe("the screen of the remaining to commit", () => {
  it("names its function in the tab, with the project", async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    });
    expect(metadata.title).toBe(
      "Remaining to commit · Modernisation du poste de commande — Waterfall",
    );
  });

  it("reads the lines of the tasks started alone, the fields its grid shows, for the sub-project its banner shows alone, said to restrict the grid alone [WF-IHM-0020-A]", async () => {
    // Un filtre actif est visible sans avoir à ouvrir le panneau de filtres — the sub-project, by
    // which the nodes are read and not the indicators, the chip saying so (#459); the date, which
    // no read of the screen takes, is not shown (#302).
    const page = await remainingAt({ subproject_id: SUBPROJECT, as_of: "2026-05-31" });
    const { fields, ...query } = queryOf(NODES) ?? {};
    expect(query).toEqual({ progress: "started", subproject_id: SUBPROJECT });
    expect(fields?.split(",").sort()).toEqual(nodeFieldNames(REMAINING_FIELDS).sort());
    const banner = page.slice(0, page.indexOf("</section>"));
    expect(text(banner)).toContain(
      "Subproject: PRJ-001/SP-CMD — Poste de commande, on the grid only",
    );
    expect(text(banner)).not.toContain("Calculation date");
    expect(queryOf(INDICATORS)).toEqual({ revision_id: REVISION });
  });

  it("hands the grid without waiting for the indicators, which a filter of the grid does not change: the address of a filter arrives with the grid alone (US-2290, #3630)", async () => {
    // The indicators are held at the API: the page resolves, and its first markup — what the
    // address of a filter waits for — shows the grid and the card of the indicators loading.
    const indicators = held();
    server.clients = [
      fakeClient(server.answers, {
        hold: (route) => (route === INDICATORS ? indicators.until : undefined),
      }),
    ];
    const rendered = await RemainingPage({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
      searchParams: Promise.resolve({ work_package_id: LOT }),
    });
    const page = await streamUntil(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <TaskTracker>{rendered}</TaskTracker>
      </NextIntlClientProvider>,
      'aria-label="Remaining to commit grid"',
    );
    // The shell is written to the grid; the indicators, held, are not in it, their card is.
    expect(page.shell).toContain("Remaining to commit grid");
    expect(page.shell).not.toContain("Margin on the reference budget");
    expect(page.shell).toContain("Remaining to commit indicators");
    // The figures follow once the API has given them.
    indicators.release();
    expect(text(await page.rest())).toContain("Margin on the reference budget");
  });

  it("asks the tasks not started too when the address asks them, their lines then entered, and offers to show the started alone again [WF-RAE-0040-A]", async () => {
    // Les tâches non démarrées n'apparaissent qu'à la demande, et sont alors modifiables : a filter
    // of the bar of the grid asks them (US-4320), its state shown, and the lines of the mounting on
    // site, not started, take a re-estimation of their figures.
    const page = await remainingAt({ subproject_id: SUBPROJECT });
    expect(page).toMatch(NOT_STARTED("false"));

    server.clients = [];
    server.answers = { ...server.answers, [NODES]: "nodes_installation" };
    const shown = await remainingAt({ progress: "not_started,started", sort_by: "label" });
    expect(queryOf(NODES)?.progress).toBe("not_started,started");
    // The wiring on site, the first line of the mounting: its effort and its quantity entered.
    expect(cellTag(shown, 2, "hours")).not.toContain("aria-readonly");
    expect(cellTag(shown, 2, "quantity")).not.toContain("aria-readonly");
    expect(cellTag(shown, 2, "reestimated_amount")).toContain('aria-readonly="true"');
    expect(shown).toMatch(NOT_STARTED("true"));

    // A state the contract does not know is not asked: the tasks started.
    server.clients = [];
    await remainingAt({ progress: "half_done" });
    expect(queryOf(NODES)?.progress).toBe("started");
  });

  it("asks no sort by the progress nor the finish of a task, which the server leaves in the order of the tree, and no header shows one (#526)", async () => {
    for (const sort_by of ["progress", "finish"]) {
      server.clients = [];
      const page = await remainingAt({ sort_by, sort_order: "desc" });
      expect(queryOf(NODES)?.sort_by).toBeUndefined();
      expect(queryOf(NODES)?.sort_order).toBeUndefined();
      expect(page).not.toContain("aria-sort");
    }
  });

  it("shows the indicators of the remaining to commit as the server gives them, dated, its deviations signed [WF-RAE-0020-A]", async () => {
    // Les écarts sont présents et signés. La couverture des risques présente la réserve de
    // référence, les provisions restantes, le coût des risques survenus et l'écart de couverture.
    const summary = section(await remainingAt(), "Remaining to commit indicators");
    expect(summary).toMatch(/Computed on <time dateTime="2026-06-03T14:05:00Z"/);
    expect(text(summary)).toContain(
      "Remaining to commit 69,226,636.25 Margin on the reference budget -356,748.27 " +
        "Deviation from the previous review -1,841,422.44 By cost type",
    );
    // Each amount bears the one mark of a computed value.
    expect(summary.match(/aria-label="Computed"/g)).toHaveLength(8);
    expect(text(summary)).toContain("Débours: €59,387,850.94 (85.79%)");
    expect(text(summary)).toContain(
      "Risk reserve 850,060.00 Remaining provisions 500,000.00 Cost of the occurred risks 200.00 reestimated Reestimated cost of the occurred risks (information) 200.00 Coverage variance 349,860.00",
    );
  });

  it("signals the scope outside the sub-projects over its budget in the zone the server classes it in, the others not, the deviations signed [WF-RAE-0020-A]", async () => {
    // Les écarts sont présents et signés. Un sous-projet dont le coût réel augmenté du reste à
    // engager dépasse son budget est signalé par la couleur, les autres non.
    // Variant of the example, whose whole outside the sub-projects is already in alert: here its
    // margin is deeper still. The remaining to commit had the risk of rework of the wiring been
    // re-examined today at 60 % instead of 40 %: its provision, which no sub-project
    // bears, deepens the overrun of the whole outside the sub-projects alone; the two sub-projects
    // keep theirs.
    server.answers = { ...server.answers, [INDICATORS]: "remaining_indicators_over_budget" };
    const markup = section(await remainingAt(), "Remaining to commit indicators");
    const summary = text(markup);
    expect(summary).toContain("Poste de commande: €23,924,456.27, margin €31,253.56");
    expect(summary).toContain("Essais et mise en service: €21,361,174.56, margin €54,709.19");
    expect(summary).toContain("No subproject: €24,191,005.42, margin -€692,711.02");
    // Each by the zone the server gives it, named: the whole outside the sub-projects alone is
    // over its budget, signalled; the two sub-projects within theirs are not.
    const zones = ["Alert", "Nominal", "Watch"];
    expect(namesOfRole(markup, "img").filter((name) => zones.includes(name))).toEqual([
      "Nominal",
      "Nominal",
      "Alert",
    ]);
    // The margin on the reference budget, in the sense of the balances: 250,000 less of it, the
    // provision the review adds.
    expect(summary).toContain("Margin on the reference budget -606,748.27");
    expect(summary).toContain("Deviation from the previous review -1,591,422.44");
  });

  it("says the indicators unavailable when the API does not find them, the grid shown", async () => {
    server.answers = {
      ...server.answers,
      [INDICATORS]: { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const page = await remainingAt();
    expect(text(page)).toContain("The remaining to commit indicators are unavailable.");
    expect(page).toContain('aria-label="Remaining to commit grid"');
  });

  it("leads to the imports and exports, in the same context, when the project lists the import of a remaining to commit (#521)", async () => {
    const page = await remainingAt({ subproject_id: SUBPROJECT });
    expect(page).toContain(
      `href="/projects/${PROJECT}/revisions/${REVISION}/exchanges?subproject_id=${SUBPROJECT}&amp;kind=remaining"`,
    );
    server.clients = [];
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_pricing_estimator",
    };
    // The revision still lists the export of the remaining to commit: the button stays (US-4260).
    expect(await remainingAt()).toContain("/exchanges?kind=remaining");
  });

  it("leads to the Kanban of the start of the tasks, in the same context", async () => {
    const page = await remainingAt({ subproject_id: SUBPROJECT });
    expect(page).toContain(
      `href="/projects/${PROJECT}/revisions/${REVISION}/kanban?subproject_id=${SUBPROJECT}"`,
    );
    expect(page).toMatch(VIEW("kanban", "Kanban"));
  });

  it("leads to the workload of the project on the remaining of the revision under way, in the same context [WF-DEV-0070-A]", async () => {
    const page = await remainingAt({ subproject_id: SUBPROJECT });
    expect(page).toContain(
      `href="/projects/${PROJECT}/revisions/${REVISION}/workload?subproject_id=${SUBPROJECT}&amp;basis=current_remaining"`,
    );
    expect(page).toMatch(VIEW("workload", "Workload"));
  });

  it("leads to the spending projection of the project on the remaining of the revision under way, in the same context [WF-DEV-0100-A]", async () => {
    const page = await remainingAt({ subproject_id: SUBPROJECT });
    expect(page).toContain(
      `href="/projects/${PROJECT}/revisions/${REVISION}/spending?subproject_id=${SUBPROJECT}&amp;basis=current_remaining"`,
    );
    expect(page).toMatch(VIEW("spending", "Spending"));
  });

  it("places undo and redo in the remaining to commit of a revision in progress, and none in that of a marked one, whose marking nothing undoes [WF-IHM-0110-A]", async () => {
    // Aucune commande n'annule un marquage : the grid of a marked revision enters nothing.
    const open = await remainingAt();
    expect(open).toContain('aria-label="Undo"');
    expect(open).toContain('aria-label="Redo"');

    server.clients = [];
    server.answers = {
      ...server.answers,
      [REVISION_READ]: "revision_marked",
      [STRUCTURES]: "structures_amendments",
    };
    const marked = await remainingAt();
    expect(marked).not.toContain('aria-label="Undo"');
    expect(marked).not.toMatch(/<td(?![^>]*aria-readonly)[^>]*data-column=/);
  });

  it("is read only on a project that is not in progress, the structure listing the remaining to commit unavailable, and reads no category to create a line from [WF-RAE-0040-A]", async () => {
    // Sur un projet qui n'est pas En cours, la grille ne propose ni création ni suppression de
    // tâche ou de ligne : the structure says it (`project_in_progress` lacks), the front deduces
    // nothing from the state of the project.
    server.answers = { ...server.answers, [STRUCTURES]: "structures_without_tasks" };
    const page = await remainingAt();
    expect(page).not.toContain('aria-label="Undo"');
    expect(page).not.toMatch(/<td(?![^>]*aria-readonly)[^>]*data-column=/);
    const calls = server.clients.flatMap((client) => client.calls.map((call) => call.route));
    expect(calls).not.toContain("GET /reference/cost-categories");
    expect(calls).not.toContain("GET /reference/resource-roles");
    expect(calls).not.toContain("GET /reference/cost-types");
    expect(calls).not.toContain("GET /reference/org-nodes");
  });

  it("opens the grid to entry on a project in progress, where tasks and lines are created and deleted, and reads the categories a line is created from", async () => {
    // The gestures themselves, in the menu of a cell, are proven on the grid
    // (`structure-gestures.dom.test.tsx`).
    const page = await remainingAt();
    expect(page).toContain('aria-label="Undo"');
    expect(page).toMatch(/<td(?![^>]*aria-readonly)[^>]*data-column=/);
    const calls = server.clients.flatMap((client) => client.calls.map((call) => call.route));
    expect(calls).toContain("GET /reference/cost-categories");
  });

  it("still hands the grid the lines of the answer, asking no kind, whatever the tasks beside them [WF-PLA-0080-A]", async () => {
    await remainingAt();
    expect(queryOf(NODES)).not.toHaveProperty("kinds");
    const items = handed[0]?.nodes.items ?? [];
    expect(items.some((row) => row.kind === "estimate_line")).toBe(true);
  });

  it("hands the grid the sub-projects of the project, with their codes, when the structure lists the remaining to commit available", async () => {
    await remainingAt();
    expect(handed).toHaveLength(1);
    expect(handed[0]?.subprojects).toEqual([
      { id: SUBPROJECT, label: "Poste de commande", code: "PRJ-001/SP-CMD" },
      {
        id: "01926f3a-7c00-7000-8000-000000000802",
        label: "Essais et mise en service",
        code: "PRJ-001/SP-ESS",
      },
    ]);
  });

  it("hands the grid no sub-project when the structure lists the remaining to commit unavailable, the grid read only", async () => {
    server.answers = { ...server.answers, [STRUCTURES]: "structures_without_tasks" };
    await remainingAt();
    expect(handed).toHaveLength(1);
    expect(handed[0]?.subprojects).toBeUndefined();
    expect(handed[0]?.editable).toBe(false);
  });

  it("reads what a line is created from and the sub-projects as soon as the structure says it is entered, without waiting for the comparison [US-5430]", async () => {
    const comparison = held();
    server.timing = { hold: (route) => (route === COMPARISON ? comparison.until : undefined) };
    server.answers = { ...server.answers, [COMPARISON]: "comparison_current" };
    const page = remainingAt({ base_revision_id: "01926f3a-7c00-7000-8000-000000000101" });
    const calls = () => server.clients.flatMap((client) => client.calls.map(({ route }) => route));
    await vi.waitFor(() => {
      expect(calls()).toEqual(
        expect.arrayContaining([
          COMPARISON,
          "GET /reference/cost-categories",
          "GET /reference/resource-roles",
          "GET /reference/cost-types",
          "GET /reference/org-nodes",
          "GET /projects/{project_id}/subprojects",
        ]),
      );
    });
    expect(handed).toHaveLength(0);
    comparison.release();
    await page;
    expect(handed[0]?.entry).toBeDefined();
    expect(handed[0]?.subprojects).toBeDefined();
    expect(calls().filter((route) => route === STRUCTURES)).toHaveLength(1);
  });

  it("hands the grid what a line is created from: the type of the cost of the categories, the roles, the natures and the tree of the organisation [WF-DEV-0020-A]", async () => {
    await remainingAt();
    const entry = handed[0]?.entry;
    expect(entry?.categories.some((each) => each.cost_type_kind === "non_labor")).toBe(true);
    expect(entry?.categories.some((each) => each.cost_type_kind === "labor")).toBe(true);
    expect(entry?.roles.map(({ label }) => label)).toContain("Ingénieur électricien");
    expect(entry?.costTypes.map(({ code }) => code)).toEqual(["DEB", "MO", "PRV"]);
    expect(entry?.nodes.map(({ code }) => code)).toContain("BE-ELEC");
    const calls = server.clients.flatMap((client) => client.calls.map((call) => call.route));
    expect(calls).toContain("GET /reference/resource-roles");
    expect(calls).toContain("GET /reference/cost-types");
    expect(calls).toContain("GET /reference/org-nodes");
  });

  it("hands the grid no role when the API refuses the list, the lines of expense still offered [WF-DEV-0020-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/resource-roles": { problem: { code: "PERMISSION_MISSING", status: 403 } },
    };
    await remainingAt();
    expect(handed).toHaveLength(1);
    expect(handed[0]?.entry?.roles).toEqual([]);
    expect(handed[0]?.entry?.categories.length).toBeGreaterThan(0);
    expect(handed[0]?.editable).toBe(true);
  });

  it("hands the grid neither role nor category, and invents none, when the service answers 404 to both, as to a session that consults neither the resources nor the costs [US-3510] [WF-ADM-0110-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/resource-roles": { problem: { code: "NOT_FOUND", status: 404 } },
      "GET /reference/cost-categories": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    await remainingAt();
    expect(handed).toHaveLength(1);
    // The grid is rendered, editable, with no entry of lines to create: no role, no category.
    expect(handed[0]?.entry).toBeUndefined();
    expect(handed[0]?.editable).toBe(true);
  });

  it("hands the grid no line to create when the API refuses the categories or the cost types, the grid still entered [WF-DEV-0020-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/cost-types": { problem: { code: "PERMISSION_MISSING", status: 403 } },
    };
    await remainingAt();
    expect(handed[0]?.entry).toBeUndefined();
    expect(handed[0]?.editable).toBe(true);
  });

  it("hands the grid no sub-project when the API refuses the list, the grid still entered", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/subprojects": {
        problem: { code: "NOT_FOUND", status: 404 },
      },
    };
    await remainingAt();
    expect(handed).toHaveLength(1);
    expect(handed[0]?.subprojects).toBeUndefined();
    expect(handed[0]?.editable).toBe(true);
  });

  it("offers the filter by a lot or a post, read from the work breakdown whole, as the planning and the estimate do", async () => {
    // Le lot ou le poste porté par une tâche rattachée : the server retains its subtree and its
    // ancestors, the banner says the filter restricts the grid alone.
    const page = await remainingAt({ order_item_id: ITEM });
    expect(menuText(page, "Work package or order item")).toBe("Order item: Poste 1.1");
    expect(filtersOf(handed[0]).breakdown?.items.map((item) => item.id)).toEqual([LOT, ITEM]);
    expect(queryOf(NODES)).toMatchObject({ progress: "started", order_item_id: ITEM });
    expect(text(page.slice(0, page.indexOf("</section>")))).toContain(
      "Order item: Poste 1.1, on the grid only",
    );
    expect(queryOf(INDICATORS)).toEqual({ revision_id: REVISION });
  });

  it("opens without the filter when the API refuses the work breakdown, the grid read whole", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/work-breakdown": {
        problem: { code: "VALIDATION_FAILED", status: 422 },
      },
    };
    const page = await remainingAt();
    expect(page).not.toContain("Work package or order item");
    expect(queryOf(NODES)?.order_item_id).toBeUndefined();
  });

  it("is compared to the base its address names, which the banner names and offers to lift [WF-IHM-0010-A]", async () => {
    // Une comparaison active sur le planning l'est encore sur le devis puis sur le reste à engager,
    // avec la même base : arrived with the base, the remaining to commit reads the comparison of
    // its tasks started.
    const reference = "01926f3a-7c00-7000-8000-000000000101";
    server.answers = { ...server.answers, [COMPARISON]: "comparison_current" };
    const page = await remainingAt({ base_revision_id: reference });
    expect(queryOf(NODES)).toBeUndefined();
    const { fields, ...query } = queryOf(COMPARISON) ?? {};
    expect(query).toEqual({
      from_revision_id: reference,
      to_revision_id: REVISION,
      progress: "started",
      include_differences: "true",
    });
    expect(fields?.split(",").sort()).toEqual(nodeFieldNames(REMAINING_FIELDS).sort());
    const banner = text(page.slice(0, page.indexOf("</section>")));
    expect(banner).toContain("Compared to “Référence”");
    expect(page).toContain('aria-label="Lift the comparison with “Référence”"');
    expect(page).toContain('aria-label="Compared to “Référence”, change the base"');
  });

  it("shows unasked, compared, a line in difference of a task not started, and the values at the previous remaining to commit as the revision read carries them, whatever the base [WF-IHM-0150-A]", async () => {
    // Dans la grille de reste à engager, une ligne en écart d'une tâche non démarrée apparaît sans
    // être demandée, et les valeurs au reste à engager précédent ne changent pas avec la base.
    // Ce test ne prouve que la demande et l'affichage : la sélection des lignes en écart est tenue
    // par le service, éprouvée par les tests du back d'US-2340/L1.
    const reference = "01926f3a-7c00-7000-8000-000000000101";
    server.answers = { ...server.answers, [COMPARISON]: "comparison_current" };
    const page = await remainingAt({ base_revision_id: reference });
    // The tasks started alone are asked, and the lines in difference besides, which the server
    // retains whatever their task (`include_differences`): the fake back serves the comparison of
    // the mounting on site, none of whose tasks is started.
    const query = queryOf(COMPARISON);
    expect(query?.progress).toBe("started");
    expect(query?.include_differences).toBe("true");
    const nodes = handed.at(-1)?.nodes.items ?? [];
    const wiring = nodes.findIndex((node) => node.estimate_line?.label === "Câblage sur site");
    const task = nodes.find((node) => node.node_id === nodes[wiring]?.parent_id);
    expect(task?.task?.progress).toBe("not_started");
    expect(nodes[wiring]?.difference).toBe("modified");
    expect(cellText(page, wiring, "label")).toContain("Câblage sur site");
    // Its figures at the previous remaining to commit are those of the revision read — the review
    // written since —, the base, which held none, given beside them on demand alone.
    expect(cellText(page, wiring, "previous_hours")).toBe("Δ 120 Base: no value");
    expect(cellText(page, wiring, "previous_quantity")).toBe("Δ 1 Base: no value");
  });

  it("asks no line in difference besides out of a comparison, nor of the base", async () => {
    await remainingAt();
    expect(queryOf(NODES)?.include_differences).toBeUndefined();
  });

  it("reads the main structure alone, whatever structure the address names, and offers no other", async () => {
    // The remaining to commit is the main structure of the current revision, read by its
    // re-estimated amounts: a differential or the own estimate of a risk has none (WF-RAE-0040).
    const page = await remainingAt({ structure: "01926f3a-7c00-7000-8000-000000000203" });
    const nodes = server.clients
      .flatMap((client) => client.calls)
      .find((call) => call.route === NODES);
    expect(nodes?.path).toContain("/structures/01926f3a-7c00-7000-8000-000000000201/nodes");
    expect(page).not.toContain('role="tablist"');
    expect(page).not.toContain("Avenant 2");
  });
});

describe("the note of the fake back on the remaining to commit", () => {
  it("shows none: the service serves the screen, its grid and its indicators", async () => {
    const page = await remainingAt();
    expect(page).not.toContain('role="note"');
    expect(page).not.toContain("Filters, search, sort and pages are ignored");
  });
});
