// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { TIME_ZONE } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";
import type { PageSearchParams } from "@/navigation/context";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
} from "@/test/fixtures";
import { textOfMarkup } from "@/test/page-stream";

import ExchangesPage, { generateMetadata } from "./page";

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
// The session of the contract, some of the sizes of pages its account keeps set for a test.
const kept = vi.hoisted((): { grids: Record<string, { page_size: number }> } => ({ grids: {} }));
vi.mock("@/session/request", async (original) => {
  const actual = await original<typeof import("@/session/request")>();
  return {
    ...actual,
    requestSession: async () => {
      const session = await actual.requestSession();
      return session === undefined
        ? undefined
        : {
            ...session,
            display_preferences: {
              ...session.display_preferences,
              grids: { ...session.display_preferences?.grids, ...kept.grids },
            },
          };
    },
  };
});
// The query of the address the browser shows, which the links of the pages are built from.
const browser = vi.hoisted(() => ({ search: "" }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(browser.search),
}));
// The tracker of the shell, which a screen hands its tasks over to, is above the page.
vi.mock("@/components/tasks/task-tracker", () => ({
  useTrackTask: () => () => undefined,
  useWhenTaskSucceeds: () => undefined,
  useWhenTaskFails: () => undefined,
  useReadAnewWhenTaskEnds: () => undefined,
  useTaskRunning: () => false,
  useRunningTask: () => undefined,
  useDownloadWhenTaskSucceeds: () => undefined,
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const MARKED = "01926f3a-7c00-7000-8000-000000000101";
const PATHNAME = `/projects/${PROJECT}/revisions/${REVISION}/exchanges`;
const IMPORT = "01926f3a-7c00-7000-8000-000000000a11";
const GET_IMPORT = "GET /projects/{project_id}/imports/{import_id}";
const GET_REVISION = "GET /projects/{project_id}/revisions/{revision_id}";
const IMPORTS = "GET /projects/{project_id}/imports";

/** What a page says, its tags left out: the texts a reader reads, one space apart. */
function text(markup: string): string {
  return textOfMarkup(markup)
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * The names of the buttons of a page under its banner — whose choice of the revision read the tests
 * of the banner prove.
 */
function buttons(markup: string): string[] {
  const screen = markup.replace(/^<section aria-label="Reading context".*?<\/section>/, "");
  return [...screen.matchAll(/<button[^>]*>(.*?)<\/button>/g)]
    .map((match) => text(match[1] ?? ""))
    .filter((name) => !GRID_BUTTONS.has(name));
}

/** The buttons of the bar and the headers of the grid of the imports, left aside by the tests. */
const GRID_BUTTONS = new Set(["Filters", "Columns", "File", "Kind", "Status", "Opened on"]);

/** The addresses the links of a page lead to. */
function links(markup: string): string[] {
  return [...markup.matchAll(/<a [^>]*href="([^"]*)"/g)].map((match) => match[1] ?? "");
}

/** Render the screen of the imports and exports in a language, at the query given. */
async function exchangesAt(
  search: PageSearchParams = {},
  locale: Locale = "en",
  revisionId = REVISION,
) {
  const page = await ExchangesPage({
    params: Promise.resolve({ projectId: PROJECT, revisionId }),
    searchParams: Promise.resolve(search),
  });
  return renderToStaticMarkup(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone={TIME_ZONE}>
      {page as ReactNode}
    </NextIntlClientProvider>,
  );
}

/** The calls the page made to a route, by path and query. */
function calls(route: string): string[] {
  return server.clients
    .flatMap((client) => client.calls)
    .filter((call) => call.route === route)
    .map((call) => `${call.path}?${call.query.toString()}`);
}

beforeEach(() => {
  kept.grids = {};
  browser.search = "";
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/revisions": "revisions",
    [GET_REVISION]: "revision",
    "GET /projects/{project_id}/subprojects": "subprojects",
    [IMPORTS]: "imports",
    [GET_IMPORT]: "import_analysed",
  };
});

describe("the screen of the imports and exports", () => {
  it("sets each section in a card — the report of the import shown, the import, the list of the imports, the export —, in the order of the screen [WF-IHM-0100-A]", async () => {
    const markup = await exchangesAt({ import: IMPORT });
    const cards = [...markup.matchAll(/<section aria-label="([^"]*)" data-slot="section-card"/g)];
    expect(cards.map((card) => card[1])).toEqual([
      expect.stringContaining("Report of the import"),
      "Import a file",
      "Imports of the project",
      "Request an export",
    ]);
    expect(markup).not.toContain("rounded-md border p-3");
  });

  it("shows to a costing engineer who does not read the planning, the project listing them the imports, guarded by the commands it exercises (#521)", async () => {
    // A session without `planning.read`, the import of an estimate listed to it.
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const markup = await exchangesAt();
    expect(text(markup)).toContain("Import an estimate");
  });

  it("shows to a costing engineer to whom the project lists an import, even unavailable: its permission guards the screen, its availability the command (#521)", async () => {
    server.answers = {
      ...server.answers,
      "GET /me": "me_estimator",
      // The import of an estimate listed, unavailable: the project has no revision the session may
      // create.
      "GET /projects/{project_id}": "project_pricing_estimator",
    };
    expect(text(await exchangesAt())).toContain("Import an estimate");
  });

  it("says on the import of actual costs unavailable the columns without a label, with the way to the correspondence, to a session that reads the cost settings [WF-REF-0190-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_actual_cost_mapping_incomplete",
      "GET /reference/actual-cost-mapping": "actual_cost_mapping_empty",
    };
    const markup = await exchangesAt();
    expect(text(markup)).toContain(
      "Required columns without a label in the mapping: WBS element, Document no., Document date, Amount. Set the mapping of the extraction",
    );
    expect(links(markup)).toContain("/reference/costs/actual-cost-mapping");
    expect(calls("GET /reference/actual-cost-mapping")).toEqual([
      "/reference/actual-cost-mapping?",
    ]);
  });

  it("reads and links no correspondence for a session that may not read the cost settings, the condition alone being said [WF-REF-0190-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /me": "me_auditor",
      "GET /projects/{project_id}": "project_actual_cost_mapping_incomplete",
    };
    const markup = await exchangesAt();
    expect(links(markup)).not.toContain("/reference/costs/actual-cost-mapping");
    expect(calls("GET /reference/actual-cost-mapping")).toEqual([]);
  });

  it("reads no correspondence while the import of actual costs is available [WF-REF-0190-A]", async () => {
    await exchangesAt();
    expect(calls("GET /reference/actual-cost-mapping")).toEqual([]);
  });

  it("is not found for a session that neither reads the planning nor is listed an import (#521)", async () => {
    // A session of no role, and the project as one who may exercise none of its commands reads
    // it: no import listed. The pair is wanted: the universe has no realistic reader who neither
    // reads the planning nor is listed an import — the API would not even let this account read
    // the project, which is not found either way.
    server.answers = {
      ...server.answers,
      "GET /me": "me_without_roles",
      "GET /projects/{project_id}": "project_reader",
    };
    await expect(exchangesAt()).rejects.toThrow("NEXT_HTTP_ERROR_FALLBACK;404");
    // A manager reads the planning and the same project, no command listed to him: the screen
    // shows all the same, no import offered — it is the leaf of the planning.
    server.clients = [];
    server.answers = { ...server.answers, "GET /me": "me_manager" };
    const markup = await exchangesAt();
    expect(text(markup)).toContain("Imports and exports");
    expect(text(markup)).not.toContain("Import an estimate");
  });

  it("titles the tab with the leaf and the project", async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    });
    expect(metadata.title).toBe(
      "Imports and exports · Modernisation du poste de commande — Waterfall",
    );
  });

  it("starts with the imports the server offers, the imports of the project and the export, and reads no report", async () => {
    const page = await exchangesAt();
    expect(page.startsWith('<section aria-label="Reading context"')).toBe(true);
    expect(buttons(page)).toEqual([
      "Help",
      "Import an MS Project planning",
      "Import an estimate",
      "Import a remaining to commit",
      "Import actual costs",
      "Request the export",
    ]);
    expect(calls(GET_IMPORT)).toEqual([]);
    // The revision read says which exports it offers, read once; the project, which imports.
    expect(calls(GET_REVISION)).toEqual([`/projects/${PROJECT}/revisions/${REVISION}?`]);
    expect(calls(IMPORTS)).toEqual([
      `/projects/${PROJECT}/imports?limit=10&sort_by=created_at&sort_order=desc`,
    ]);
    expect(text(page)).toContain(
      "File Kind Status Opened on devis-avenant-2-reprise-des-essais.xlsx Estimate Analysed couts-reels-2026-05.xlsx Actual costs Applied couts-reels-2026-04-reextraction.xlsx Actual costs Applied",
    );
    expect(links(page)).toContain(`${PATHNAME}?import=${IMPORT}`);
    // No import expired or abandoned is listed: the purge deletes it (US-3250).
    // The filter of the state names them all: only the rows of the grid are looked at.
    const rows = text(page).slice(text(page).indexOf("devis-avenant"));
    expect(rows).not.toContain("Abandoned");
    expect(rows).not.toContain("Expired");
  });

  it("shows no note of the mock-up: the screen is served, its writes kept by the service", async () => {
    const page = await exchangesAt();
    expect(page).not.toContain("Mock-up");
    expect(page).not.toContain(CATALOGUES.en.mockup.notKept);
    expect(page).not.toContain(CATALOGUES.en.mockup.notFiltered);
  });

  it("reads no revision but the one of its route, whose exports it offers, and no import of a grid when it is marked, the actual costs excepted [US-4260]", async () => {
    server.answers = { ...server.answers, [GET_REVISION]: "revision_marked" };
    const page = await exchangesAt({}, "en", MARKED);
    expect(calls(GET_REVISION)).toEqual([`/projects/${PROJECT}/revisions/${MARKED}?`]);
    // A revision marked takes no import of a grid; its exports stay (US-4260), and the actual costs
    // are imported on it (WF-INTF-0140).
    expect(buttons(page)).toEqual(["Help", "Import actual costs", "Request the export"]);
  });

  it("offers a reader who modifies nothing the exports of what it reads", async () => {
    server.answers = { ...server.answers, [GET_REVISION]: "revision_reader" };
    const page = await exchangesAt();
    expect(buttons(page)).toContain("Request the export");
    expect(text(page)).not.toContain("No export is offered to you on this revision.");
  });

  it("shows the report of the import the address names, its context kept, the import marked in the list", async () => {
    const page = await exchangesAt({ import: IMPORT, as_of: "2026-05-31" });
    expect(calls(GET_IMPORT)).toEqual([`/projects/${PROJECT}/imports/${IMPORT}?`]);
    expect(page).toContain(
      '<section aria-label="Report of the import “devis-avenant-2-reprise-des-essais.xlsx”"',
    );
    expect(text(page)).toContain("5 lines read.");
    expect(text(page)).toContain(
      "2 lines rejected Tab Line Reason Hors lot 3 Unknown task. Value read in the file: “Essais de compatibilité électromagnétique”. Hors lot 5 Unknown resource role. Value read in the file: “Soudeur (SOUD)”.",
    );
    expect(text(page)).toContain(
      "3 differences with the existing data Change Object Label Fields Added Estimate line Essais de continuité Updated Estimate line Assistance à la reprise des essais Hours Removed Estimate line Câblage sur site",
    );
    // The help of the screen first, in its header.
    expect(buttons(page).slice(0, 3)).toEqual(["Help", "Apply the import", "Abandon the import"]);
    const current = [...page.matchAll(/<a aria-current="page"[^>]*href="([^"]*)"/g)];
    // The screen as a whole, and the import shown in the list.
    expect(current.map((match) => match[1])).toEqual([
      `${PATHNAME}?as_of=2026-05-31`,
      `${PATHNAME}?as_of=2026-05-31&amp;import=${IMPORT}`,
    ]);
  });

  it("asks nothing of an import the address names by what no identifier can be", async () => {
    const page = await exchangesAt({ import: ".." });
    expect(calls(GET_IMPORT)).toEqual([]);
    expect(page).not.toContain("Report of the import");
  });

  it("renders the report from its codes in the language of its reader, whoever made the import [WF-ARC-0110-A]", async () => {
    const french = text(await exchangesAt({ import: IMPORT }, "fr"));
    const english = text(await exchangesAt({ import: IMPORT }, "en"));
    expect(french).toContain(
      "2 lignes rejetées Onglet Ligne Motif Hors lot 3 Tâche inconnue. Valeur lue dans le fichier : « Essais de compatibilité électromagnétique ». Hors lot 5 Rôle de ressource inconnu. Valeur lue dans le fichier : « Soudeur (SOUD) ».",
    );
    expect(english).toContain(
      "2 lines rejected Tab Line Reason Hors lot 3 Unknown task. Value read in the file: “Essais de compatibilité électromagnétique”. Hors lot 5 Unknown resource role. Value read in the file: “Soudeur (SOUD)”.",
    );
  });

  it("names the reasons a report asks an explicit confirmation for", async () => {
    server.answers = {
      ...server.answers,
      [GET_IMPORT]: { example: "import_actual_costs_dotted_code", status: 200 },
    };
    const page = text(await exchangesAt({ import: IMPORT }));
    expect(page).toContain("Explicit confirmation required Lines outside the project");
  });

  it("names the fields a difference changes by the columns of its object, in the language of its reader [WF-ARC-0110-A]", async () => {
    const french = text(await exchangesAt({ import: IMPORT }, "fr"));
    expect(french).toContain("Modifié Ligne de devis Assistance à la reprise des essais Charge");
    server.answers = {
      ...server.answers,
      [GET_IMPORT]: { example: "import_actual_costs_analysed", status: 200 },
    };
    // Two lines of actual cost already imported: a credit note whose OTP element changed,
    // charged anew on its sub-project; an invoice whose amount changed in the ERP.
    const english = text(await exchangesAt({ import: IMPORT }));
    expect(english).toContain(
      "2 differences with the existing data Change Object Label Fields Updated Actual cost line AV-2026-0388 Subproject Updated Actual cost line FA-2026-0412, item 10 Amount",
    );
    server.answers = {
      ...server.answers,
      [GET_IMPORT]: { example: "import_planning_mismatch", status: 200 },
    };
    // A round trip: a task lengthened in the file, a started task the file no longer holds, kept.
    const planning = text(await exchangesAt({ import: IMPORT }));
    expect(planning).toContain("Updated Task Revue de conception Duration");
    expect(planning).toContain("Kept Task Études de détail");
  });

  it("says the analysis under way, without a report, abandonable, and its application listed unavailable [WF-IHM-0090-A]", async () => {
    server.answers = {
      ...server.answers,
      [GET_IMPORT]: { example: "import_analysing", status: 200 },
    };
    const page = await exchangesAt({ import: IMPORT });
    expect(text(page)).toContain("The file is being analysed.");
    expect(buttons(page).slice(0, 3)).toEqual(["Help", "Apply the import", "Abandon the import"]);
    expect(page).toMatch(
      /<button[^>]*aria-disabled="true"[^>]*>(?:(?!<\/button>).)*Apply the import/s,
    );
  });

  it("asks the page of the imports the address names, and leads to the pages around it", async () => {
    server.answers = { ...server.answers, [IMPORTS]: { example: "imports_page", status: 200 } };
    const page = await exchangesAt({ offset: "2", limit: "10", import: IMPORT });
    expect(calls(IMPORTS)).toEqual([
      `/projects/${PROJECT}/imports?limit=10&offset=2&sort_by=created_at&sort_order=desc`,
    ]);
    expect(page).toContain('aria-label="Pages of the imports of the project"');
    // The pages turn from the address the browser shows, here without a query.
    expect(links(page)).toEqual(expect.arrayContaining([PATHNAME, `${PATHNAME}?offset=4`]));
    // The imports of the page lead to their report, on the same page of the list.
    expect(links(page)).toContain(
      `${PATHNAME}?limit=10&amp;offset=2&amp;import=01926f3a-7c00-7000-8000-000000000a09`,
    );
  });

  it("asks the server for the filters and the sort of the list the address names, by the names of the contract, and keeps them in the links to the reports [WF-IHM-0130-A] [US-4620]", async () => {
    const page = await exchangesAt({
      kind: "estimate",
      status: "applied",
      filename: "devis",
      from: "2026-05-01T00:00:00Z",
      to: "2026-06-01T00:00:00Z",
      sort_by: "filename",
      sort_order: "asc",
    });
    expect(calls(IMPORTS)).toEqual([
      `/projects/${PROJECT}/imports?kind=estimate&limit=10&status=applied&filename=devis&from=2026-05-01T00%3A00%3A00Z&to=2026-06-01T00%3A00%3A00Z&sort_by=filename&sort_order=asc`,
    ]);
    // A report opened leaves the list as it was filtered and sorted.
    const report = links(page).find((href) => href.includes("import="));
    expect(report).toContain("status=applied");
    expect(report).toContain("filename=devis");
    expect(report).toContain("sort_by=filename");
  });

  it("asks nothing of a filter the contract would refuse: a state it does not know, a text too long, an end that is no instant [US-4620]", async () => {
    await exchangesAt({ status: "lost", filename: "x".repeat(256), to: "tomorrow" });
    expect(calls(IMPORTS)).toEqual([
      `/projects/${PROJECT}/imports?limit=10&sort_by=created_at&sort_order=desc`,
    ]);
  });

  it("says the list unread when the API refuses its filters, the filters kept, and keeps the rest of the screen [US-4620]", async () => {
    server.answers = {
      ...server.answers,
      [IMPORTS]: { problem: example("imports_period_inverted") as Problem & { status: 422 } },
    };
    const page = await exchangesAt({ from: "2026-06-01T00:00:00Z", to: "2026-05-01T00:00:00Z" });
    expect(text(page)).toContain("The list is not read: the API refuses the filters asked.");
    expect(buttons(page)).toContain("Import actual costs");
  });

  it("offers the imports of a project without a current revision, which the import creates", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": { example: "project_pricing", status: 200 },
      [IMPORTS]: { example: "imports_empty", status: 200 },
    };
    const page = await exchangesAt();
    expect(buttons(page)).toEqual([
      "Help",
      "Import an MS Project planning",
      "Import an estimate",
      "Import a remaining to commit",
      "Import actual costs",
      "Request the export",
    ]);
    expect(text(page)).toContain("No import has been opened on this project yet.");
  });

  it("names the permission to create the revision an import would create, when the caller lacks it", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": { example: "project_pricing_estimator", status: 200 },
      [GET_REVISION]: "revision_estimator",
    };
    const page = await exchangesAt();
    expect(buttons(page)).toEqual(["Help", "Import an estimate", "Request the export"]);
    expect(text(page)).toContain("holding the permission to create a revision");
    expect(text(page)).toContain("Estimate Remaining to commit");
  });

  it("says the import the address names is gone, and lists the others, without an error page [US-3280]", async () => {
    server.answers = {
      ...server.answers,
      [GET_IMPORT]: { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const page = await exchangesAt({ import: IMPORT });
    expect(text(page)).toContain("The import the address names no longer exists");
    expect(text(page)).toContain("The imports of the project are listed below.");
    expect(text(page)).toContain("devis-avenant-2-reprise-des-essais.xlsx");
    expect(page).not.toContain("Report of");
  });

  it("says nothing of a gone import when the address names none [US-3280]", async () => {
    expect(text(await exchangesAt())).not.toContain("no longer exists");
  });

  it.each([
    ["no limit in the address", {}, "25"],
    ["a limit in the address, which wins over the preference", { limit: "10" }, "10"],
  ])(
    "reads the journal of the imports with the page size kept, %s [WF-IHM-0060-A]",
    async (_name, search, limit) => {
      kept.grids = { imports: { page_size: 25 } };
      await exchangesAt(search);
      const call = server.clients
        .flatMap((client) => client.calls)
        .find((each) => each.route === IMPORTS);
      expect(Object.fromEntries(call?.query ?? []).limit).toBe(limit);
    },
  );
});

describe("the screen of the imports and exports on a nature of file [US-4260]", () => {
  it("mounts the four natures when the address names none, as the menu opens it", async () => {
    const page = await exchangesAt();
    expect(buttons(page)).toEqual([
      "Help",
      "Import an MS Project planning",
      "Import an estimate",
      "Import a remaining to commit",
      "Import actual costs",
      "Request the export",
    ]);
    // An address that names none of the four natures is the screen as a whole.
    expect(buttons(await exchangesAt({ kind: "nothing" }))).toEqual(buttons(page));
  });

  it("mounts only the import and the exports of the nature the address names [US-4260]", async () => {
    const page = await exchangesAt({ kind: "estimate" });
    expect(buttons(page)).toEqual(["Help", "Import an estimate", "Request the export"]);
  });

  it("leaves the export out for a nature that has none, the actual costs", async () => {
    const page = await exchangesAt({ kind: "actual_costs" });
    expect(buttons(page)).toEqual(["Help", "Import actual costs"]);
    expect(text(page)).not.toContain("Request the export");
  });

  it("puts a choice of the natures at its head, which names the nature in the address, the one presented current", async () => {
    const page = await exchangesAt({ kind: "remaining", as_of: "2026-05-31" });
    const nav = /<nav aria-label="Kind of file">(.*?)<\/nav>/.exec(page)?.[1] ?? "";
    expect([...nav.matchAll(/href="([^"]*)"/g)].map((match) => match[1])).toEqual([
      `${PATHNAME}?as_of=2026-05-31`,
      `${PATHNAME}?as_of=2026-05-31&amp;kind=ms_project_schedule`,
      `${PATHNAME}?as_of=2026-05-31&amp;kind=estimate`,
      `${PATHNAME}?as_of=2026-05-31&amp;kind=remaining`,
      `${PATHNAME}?as_of=2026-05-31&amp;kind=actual_costs`,
    ]);
    const current = [...nav.matchAll(/aria-current="page"[^>]*href="([^"]*)"/g)];
    expect(current.map((match) => match[1])).toEqual([
      `${PATHNAME}?as_of=2026-05-31&amp;kind=remaining`,
    ]);
  });

  it("keeps the nature in the address of the report of an import it shows", async () => {
    const page = await exchangesAt({ kind: "estimate", import: IMPORT });
    expect(links(page)).toContain(`${PATHNAME}?kind=estimate&amp;import=${IMPORT}`);
  });

  it("asks the imports of the nature the address names, and of no nature for the screen as a whole [US-4260]", async () => {
    await exchangesAt({ kind: "estimate" });
    const asked = server.clients
      .flatMap((client) => client.calls)
      .filter((call) => call.route === IMPORTS)
      .map((call) => Object.fromEntries(call.query).kind);
    expect(asked).toEqual(["estimate"]);
    server.clients.length = 0;
    await exchangesAt({});
    const whole = server.clients
      .flatMap((client) => client.calls)
      .filter((call) => call.route === IMPORTS)
      .map((call) => Object.fromEntries(call.query).kind);
    expect(whole).toEqual([undefined]);
  });

  it("lists what the API gives for the nature and counts its total, without a word on the limit of the page read (#6132) [US-4260]", async () => {
    // The example of the contract: the two latest actual costs, of the five the nature holds.
    server.answers = { ...server.answers, [IMPORTS]: { example: "imports_filtered", status: 200 } };
    const page = await exchangesAt({ kind: "actual_costs", limit: "2" });
    const words = text(page);
    expect(words).toContain("couts-reels-2026-05.xlsx");
    expect(words).toContain("1–2 of 5");
    expect(words).not.toContain("of this kind of file");
    expect(words).not.toContain("on this page");
    expect(links(page)).toContain(`${PATHNAME}?offset=2`);
  });

  it("keeps the nature in the link to the next page of the list [US-4260]", async () => {
    server.answers = { ...server.answers, [IMPORTS]: { example: "imports_filtered", status: 200 } };
    browser.search = "kind=actual_costs";
    const page = await exchangesAt({ kind: "actual_costs", limit: "2" });
    expect(links(page)).toContain(`${PATHNAME}?kind=actual_costs&amp;offset=2`);
  });

  it("says no import of the nature the address names, not that none was ever opened [US-4260]", async () => {
    server.answers = { ...server.answers, [IMPORTS]: { example: "imports_empty", status: 200 } };
    const kind = text(await exchangesAt({ kind: "estimate" }));
    expect(kind).toContain("No import of this kind of file on this project.");
    expect(kind).not.toContain("No import has been opened on this project yet.");
    expect(text(await exchangesAt({}))).toContain("No import has been opened on this project yet.");
  });

  it("shows the report of an import only on the screen of its nature, or on the whole [US-4260]", async () => {
    // The import named is an estimate.
    expect(text(await exchangesAt({ kind: "estimate", import: IMPORT }))).toContain(
      "Report of the import",
    );
    expect(text(await exchangesAt({ import: IMPORT }))).toContain("Report of the import");
    expect(text(await exchangesAt({ kind: "actual_costs", import: IMPORT }))).not.toContain(
      "Report of the import",
    );
  });
});
