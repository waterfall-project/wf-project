// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { CostsGridProps } from "@/components/costs/costs-grid";
import { CATALOGUES } from "@/i18n/catalogues";
import type { PageSearchParams } from "@/navigation/context";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
} from "@/test/fixtures";
import { queryOfCall } from "@/test/queries";

import ActualCostsPage, { generateMetadata } from "./page";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[]; shared: boolean } => ({
  answers: {},
  clients: [],
  // One client for every call of a render, so that a sequence of answers serves them in turn.
  shared: false,
}));

vi.mock("@/api/server", () => ({
  serverClient: () => {
    const [first] = server.clients;
    if (server.shared && first !== undefined) {
      return first;
    }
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
// The grid renders as it would, and keeps what its page handed it.
const grids = vi.hoisted((): { costs: CostsGridProps[] } => ({ costs: [] }));
vi.mock("@/components/costs/costs-grid", async (original) => {
  const actual = await original<typeof import("@/components/costs/costs-grid")>();
  const { createElement } = await import("react");
  return {
    ...actual,
    CostsGrid: (props: CostsGridProps) => {
      grids.costs.push(props);
      return createElement(actual.CostsGrid, props);
    },
  };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const PATHNAME = `/projects/${PROJECT}/revisions/${REVISION}/actual-costs`;
const CAMILLE = "01926f3a-7c00-7000-8000-000000000301";
const COMMAND = "01926f3a-7c00-7000-8000-000000000801";
const NOT_FOUND = { problem: { code: "NOT_FOUND", status: 404 } } as const;
const BANNER = '<section aria-label="Reading context"';
const COSTS = "GET /projects/{project_id}/actual-costs";
const IMPORTS = "GET /projects/{project_id}/cost-imports";

/** What a page says, its tags left out: the texts a reader reads, one space apart. */
function text(markup: string): string {
  return markup
    .replace(/<[^>]*>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ")
    .trim();
}

/** Render the screen of the actual costs in English, at the query given. */
async function costsAt(search: PageSearchParams = {}) {
  const page = await ActualCostsPage({
    params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    searchParams: Promise.resolve(search),
  });
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
      {page as ReactNode}
    </NextIntlClientProvider>,
  );
}

/** The calls the page made to an operation, in the order they were made. */
function callsTo(route: string) {
  return server.clients.flatMap((client) => client.calls).filter((each) => each.route === route);
}

/**
 * The query of the one call the page made to an operation. The journal is read twice: its page,
 * which is sorted, then the authors the filter offers (`limit=100`, unsorted, unfiltered): the two
 * are told apart by their parameters, not by the order the page made them in.
 */
function queryOf(route: string): Record<string, string> {
  const sorted = (each: { query: Iterable<readonly [string, string]> }) =>
    new Map(each.query).has("sort_by");
  const calls = route === IMPORTS ? callsTo(route).filter(sorted) : callsTo(route);
  expect(calls).toHaveLength(1);
  return queryOfCall(calls[0]?.query ?? []);
}

/** The query of the read of the authors the filter of the journal offers. */
function authorsQuery(): Record<string, string>[] {
  const authors = callsTo(IMPORTS).filter((each) => !new Map(each.query).has("sort_by"));
  return authors.map((each) => Object.fromEntries(each.query));
}

beforeEach(() => {
  kept.grids = {};
  grids.costs = [];
  server.clients = [];
  server.shared = false;
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/subprojects": "subprojects",
    [COSTS]: "actual_costs",
    [IMPORTS]: "cost_imports",
  };
});

describe("the screen of the actual costs", () => {
  it("titles the tab with the function and the project", async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    });
    expect(metadata.title).toMatch(/^Actual costs · /);
  });

  it("reads the first page of the actual costs of the project, and of the journal of its imports, under the banner [WF-CRE-0040-A]", async () => {
    const page = await costsAt();
    expect(page.startsWith(BANNER)).toBe(true);
    expect(queryOf(COSTS)).toEqual({});
    expect(queryOf(IMPORTS)).toEqual({ sort_by: "imported_at", sort_order: "desc" });
    // The authors the filter offers: one more read of the journal, the newest hundred, unfiltered.
    expect(authorsQuery()).toEqual([{ limit: "100" }]);
    // The title says no count of lines: the total line of the grid says they are the ones retained
    // (WF-CRE-0040-A) — said, not merely absent from a page that would be empty.
    expect(text(page)).toContain("General total of the lines retained");
    expect(text(page)).not.toContain("28 lines retained");
  });

  it("leads from its head to the imports and exports of the project, on the actual costs, in the same context [US-4260]", async () => {
    const page = await costsAt({ subproject_id: "unassigned", as_of: "2026-05-31" });
    expect(page).toMatch(
      new RegExp(
        `<a [^>]*href="/projects/${PROJECT}/revisions/${REVISION}/exchanges\\?subproject_id=unassigned&amp;as_of=2026-05-31&amp;kind=actual_costs"[^>]*>.*?Import / Export</span></a>`,
      ),
    );
  });

  it("presents the three totals and the date of the last import the server gives [WF-CRE-0040-A] [WF-CRE-0050-A]", async () => {
    const page = await costsAt();
    expect(text(page)).toContain(
      "Tracked scope 1,446,508.58 Excluded from the tracked scope 650.00 General total 1,447,158.58 Last import",
    );
    expect(page).toContain('<time dateTime="2026-06-03T08:30:00Z">');
  });

  it("hands the grid the lines of the page in the order of the answer, of each the fields it reads alone", async () => {
    await costsAt();
    const [handed] = grids.costs;
    // The most recent documents first: the invoices of the drawn tasks completed, those written by
    // hand among them at their dates (EP-14/L45a).
    const documents = handed?.costs.items.map((line) => line.document_number) ?? [];
    expect(documents).toHaveLength(28);
    expect(documents.slice(0, 3)).toEqual(["FA-2026-1011", "FA-2026-1012", "FA-2026-1021"]);
    // The invoice FA-2026-0301 is split into two items, so it opens two lines (US-0630).
    expect(documents.slice(-7)).toEqual([
      "FA-2026-1014",
      "FA-2026-0412",
      "FA-2026-0409",
      "AV-2026-0388",
      "FA-2026-0301",
      "FA-2026-0301",
      "FA-2026-0295",
    ]);
    expect(documents.indexOf("FA-2026-0521")).toBe(10);
    expect(Object.keys(handed?.costs.items[0] ?? {})).toEqual([
      "cost_line_id",
      "document_number",
      "document_item",
      "document_date",
      "amount",
      "subproject_code",
      "subproject_label",
      "is_in_tracked_scope",
      "excluded_reason",
      "passthrough",
    ]);
    expect(handed?.costs.totals).toEqual({
      tracked: "1446508.58",
      excluded: "650.00",
      overall: "1447158.58",
    });
  });

  it("asks the server for the sort, the filters and the pages the address names, by the names of the contract [WF-CRE-0040-A]", async () => {
    await costsAt({
      sort_by: "amount",
      sort_order: "desc",
      in_tracked_scope: "false",
      subproject_id: COMMAND,
      from: "2026-04-01",
      to: "2026-04-30",
      offset: "50",
      imports_offset: "12",
      imports_limit: "25",
      search: "câbles",
    });
    expect(queryOf(COSTS)).toEqual({
      offset: "50",
      subproject_id: COMMAND,
      from: "2026-04-01",
      to: "2026-04-30",
      in_tracked_scope: "false",
      sort_by: "amount",
      sort_order: "desc",
    });
    expect(queryOf(IMPORTS)).toEqual({
      limit: "25",
      offset: "12",
      sort_by: "imported_at",
      sort_order: "desc",
    });
    expect(grids.costs[0]?.query.sort).toEqual({ column: "amount", order: "desc" });
  });

  it("asks the server for the filters of each column the address names: the texts, the bounds of the amount, a text on each column kept, by the names of the contract [WF-IHM-0130-A] [US-4620]", async () => {
    await costsAt({
      document_number: "FA-2026",
      document_item: "10",
      excluded_reason: "doublon",
      amount_min: "100.00",
      amount_max: "5000.50",
      "passthrough[Fournisseur]": "Atelier",
      "passthrough[Texte de commande]": "câbles",
    });
    expect(queryOf(COSTS)).toEqual({
      document_number: "FA-2026",
      document_item: "10",
      excluded_reason: "doublon",
      amount_min: "100.00",
      amount_max: "5000.50",
      "passthrough[Fournisseur]": "Atelier",
      "passthrough[Texte de commande]": "câbles",
    });
  });

  it("asks nothing of a filter on a column the contract would refuse: an empty text, a text too long, a bound that is no amount, more than twenty columns kept [US-4620]", async () => {
    const tooMany = Object.fromEntries(
      Array.from({ length: 22 }, (_, at) => [`passthrough[C${String(at)}]`, "x"]),
    );
    await costsAt({
      document_number: "",
      document_item: "x".repeat(201),
      excluded_reason: "x".repeat(1001),
      amount_min: "12,5",
      amount_max: "1e3",
      "passthrough[Long]": "x".repeat(501),
      ...tooMany,
    });
    const asked = queryOf(COSTS);
    expect(Object.keys(asked).filter((name) => name.startsWith("passthrough["))).toHaveLength(20);
    expect(asked).not.toHaveProperty("document_number");
    expect(asked).not.toHaveProperty("document_item");
    expect(asked).not.toHaveProperty("excluded_reason");
    expect(asked).not.toHaveProperty("amount_min");
    expect(asked).not.toHaveProperty("amount_max");
    expect(asked).not.toHaveProperty("passthrough[Long]");
  });

  it("shows the totals the server gives for the lines the filters retain, never a sum of the lines it shows [WF-IHM-0130-A] [US-4620]", async () => {
    // The witness answers the lines the filters retain: four of them, whose totals are not the sum
    // of the lines it carries but the figures of the answer.
    server.answers = { ...server.answers, [COSTS]: "actual_costs_subproject" };
    const answer = example("actual_costs_subproject") as { totals: Record<string, string> };
    const page = text(await costsAt({ subproject_id: COMMAND, amount_min: "100.00" }));
    const costs = grids.costs[0]?.costs;
    expect(costs?.totals).toEqual(answer.totals);
    expect(page).toContain("General total of the lines retained");
  });

  it("keeps the header and the field of a column kept the address names when the filters retain no line, so that its filter can be emptied [US-4620] (#6495)", async () => {
    server.answers = { ...server.answers, [COSTS]: "actual_costs_empty" };
    const markup = await costsAt({
      "passthrough[Atelier]": "zzz",
      sort_by: "passthrough.Fournisseur",
    });
    // The answer names no column kept, the address names two: both stay, each with its field.
    expect(grids.costs[0]?.costs.kept).toEqual(["Atelier", "Fournisseur"]);
    expect(markup).toContain("Atelier");
    expect(/<input[^>]*type="search"[^>]*value="zzz"/.exec(markup)).not.toBeNull();
    expect(markup).toMatch(/<label[^>]*>Fournisseur<\/label>/);
  });

  it("says at the field of the bounds of the amount a bound the API refuses, the filters kept [US-4620]", async () => {
    server.answers = {
      ...server.answers,
      [COSTS]: {
        problem: example("actual_costs_amount_bounds_inverted") as Problem & { status: 422 },
      },
    };
    const markup = await costsAt({ amount_min: "50000.00", amount_max: "20000.00" });
    expect(text(markup)).toContain(
      "The actual costs are not read: the bounds of the amount are refused.",
    );
    expect(markup).toMatch(
      /<input[^>]*value="20000.00"[^>]*aria-invalid="true"|<input[^>]*aria-invalid="true"[^>]*value="20000.00"/,
    );
  });

  it("asks the server for the filters and the sort of the journal of the imports, under the names of the contract, and reads the authors it offers from the journal unfiltered [WF-IHM-0130-A] [US-4620]", async () => {
    await costsAt({
      imports_from: "2026-05-01T00:00:00Z",
      imports_to: "2026-06-01T00:00:00Z",
      imports_actor_id: "01926f3a-7c00-7000-8000-000000000301",
      imports_created_count_min: "3",
      imports_rejected_count_max: "10",
      imports_sort_by: "actor",
      imports_sort_order: "asc",
    });
    const calls = server.clients
      .flatMap((client) => client.calls)
      .filter((call) => call.route === IMPORTS)
      .map((call) => Object.fromEntries(call.query));
    expect(calls).toHaveLength(2);
    expect(calls).toContainEqual({
      from: "2026-05-01T00:00:00Z",
      to: "2026-06-01T00:00:00Z",
      actor_id: "01926f3a-7c00-7000-8000-000000000301",
      created_count_min: "3",
      rejected_count_max: "10",
      sort_by: "actor",
      sort_order: "asc",
      limit: "10",
    });
    // The other, for the authors the filter offers: nothing narrows it.
    expect(calls).toContainEqual({ limit: "100" });
  });

  it("offers the same authors on every page of the journal, the author of imports not on the page shown among them [WF-IHM-0130-A] [US-4620]", async () => {
    server.answers = {
      ...server.answers,
      // The page shown, the second, has no import; the journal read for the authors has five.
      [IMPORTS]: [
        { example: "cost_imports_beyond", status: 200 },
        { example: "cost_imports", status: 200 },
      ],
    };
    server.shared = true;
    const markup = await costsAt({ imports_offset: "12", imports_actor_id: CAMILLE });
    const calls = server.clients
      .flatMap((client) => client.calls)
      .filter((call) => call.route === IMPORTS)
      .map((call) => Object.fromEntries(call.query));
    expect(calls).toContainEqual({ limit: "100" });
    expect(markup).toContain("Camille Martin</option>");
    expect(markup).not.toContain("Unknown account</option>");
  });

  it("says that the journal is not read when the API refuses its filters, and does not take the costs down [US-4620]", async () => {
    server.answers = {
      ...server.answers,
      // Every read of the journal is refused, the one for the authors it offers too: it takes
      // nothing down.
      [IMPORTS]: { problem: example("cost_imports_period_inverted") as Problem & { status: 422 } },
    };
    const markup = await costsAt({
      imports_from: "2026-06-01T00:00:00Z",
      imports_to: "2026-05-01T00:00:00Z",
    });
    expect(text(markup)).toContain("The log is not read: the API refuses the filters asked.");
    expect(text(markup)).toContain("General total of the lines retained");
  });

  it("asks the server to sort by a column kept from the file, by its name in the file [WF-IHM-0060-A]", async () => {
    await costsAt({ sort_by: "passthrough.Fournisseur", sort_order: "desc" });
    expect(queryOf(COSTS)).toEqual({ sort_by: "passthrough.Fournisseur", sort_order: "desc" });
    expect(grids.costs[0]?.query.sort).toEqual({
      column: "passthrough.Fournisseur",
      order: "desc",
    });
  });

  it("asks nothing the contract would refuse: a sort by a column it does not sort by, a page that is no place", async () => {
    await costsAt({ sort_by: "passthrough.", offset: "-3", in_tracked_scope: "maybe" });
    expect(queryOf(COSTS)).toEqual({});
  });

  it("offers the sub-projects of the project to filter on, the one the address names chosen", async () => {
    const page = await costsAt({ subproject_id: COMMAND });
    expect(page).toMatch(
      new RegExp(
        `<option value="${COMMAND}" selected="">PRJ-001/SP-CMD — Poste de commande</option>`,
      ),
    );
    expect(page).toContain('<option value="unassigned">No subproject</option>');
  });

  it("asks the service for the lines charged to no subproject when the address names `unassigned` [WF-CRE-0040-A]", async () => {
    await costsAt({ subproject_id: "unassigned" });
    expect(queryOf(COSTS)).toEqual({ subproject_id: "unassigned" });
  });

  it("shows the way to the next page when the server holds more lines than the page [WF-CRE-0040-A]", async () => {
    server.answers = { ...server.answers, [COSTS]: { example: "actual_costs_page", status: 200 } };
    const page = await costsAt({ offset: "1" });
    // The title says no count of lines: the total line of the grid says they are the ones retained
    // (WF-CRE-0040-A) — said, not merely absent from a page that would be empty.
    expect(text(page)).toContain("General total of the lines retained");
    expect(text(page)).not.toContain("28 lines retained");
    expect(page).toContain('aria-label="Pages of the actual costs"');
    expect(page).toContain(`href="${PATHNAME}?offset=2"`);
  });

  it("says nothing has been imported yet: no line, null totals, no import [WF-CRE-0050-A]", async () => {
    server.answers = {
      ...server.answers,
      [COSTS]: { example: "actual_costs_empty", status: 200 },
      [IMPORTS]: { example: "cost_imports_empty", status: 200 },
    };
    const said = text(await costsAt());
    expect(said).not.toContain("no line retained");
    expect(said).toContain("General total 0.00 Last import No import");
    expect(said).toContain("No row matches the request.");
    expect(said).toContain("Journal of the imports No actual cost has been imported yet.");
  });

  it.each([
    [
      "actual_costs_period_inverted",
      "The actual costs cannot be read over this period: its end precedes its start.",
    ],
    [
      "actual_costs_subproject_unknown",
      "The actual costs cannot be read: the sub-project asked for does not exist.",
    ],
  ])(
    "says filters the API refuses in place of the lines, the filters kept to be changed: %s",
    async (refusal, sentence) => {
      server.answers = {
        ...server.answers,
        [COSTS]: { problem: example(refusal) as Problem & { status: 422 } },
      };
      const markup = await costsAt({ from: "2026-04-30", to: "2026-03-01" });
      const said = text(markup);
      expect(said).toContain(sentence);
      // The period refused stays in the bar, to be changed.
      expect(markup).toMatch(/<input[^>]*type="date"[^>]*value="2026-04-30"/);
      expect(markup).toMatch(/<input[^>]*type="date"[^>]*value="2026-03-01"/);
      expect(said).not.toContain("General total");
      expect(said).toContain("Journal of the imports");
      expect(grids.costs).toEqual([]);
    },
  );

  it("says at the field of its end a period the API refuses, by the start it names", async () => {
    server.answers = {
      ...server.answers,
      [COSTS]: { problem: example("actual_costs_period_inverted") as Problem & { status: 422 } },
    };
    const markup = await costsAt({ from: "2026-04-30", to: "2026-03-01" });
    const end = /<input[^>]*value="2026-03-01"[^>]*>/.exec(markup)?.[0] ?? "";
    expect(end).toContain('aria-invalid="true"');
    const described = /aria-describedby="([^"]+)"/.exec(end)?.[1] ?? "";
    expect(markup).toContain(
      `<p id="${described}" class="text-xs text-destructive">The end of the period may not precede its start, 30 Apr 2026.</p>`,
    );
    expect(/<input[^>]*value="2026-04-30"[^>]*>/.exec(markup)?.[0]).not.toContain("aria-invalid");
  });

  it.each([
    [
      "two parameters at once",
      [
        { pointer: "/query/to", code: "VALUE_OUT_OF_RANGE" as const },
        { pointer: "/query/subproject_id", code: "UNKNOWN_SUBPROJECT" as const },
      ],
    ],
    [
      "a parameter it does not know",
      [{ pointer: "/query/in_tracked_scope", code: "VALUE_OUT_OF_RANGE" as const }],
    ],
  ])(
    "says the filters refused without naming one, when the envelope points at %s",
    async (_, fields) => {
      server.answers = {
        ...server.answers,
        [COSTS]: {
          problem: {
            code: "VALIDATION_FAILED",
            status: 422,
            fields,
          },
        },
      };
      expect(text(await costsAt())).toContain(
        "The actual costs cannot be read: the API refuses the filters asked for.",
      );
    },
  );

  it("is not found when the API does not find the project", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": NOT_FOUND };
    await expect(costsAt()).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
  });

  it("shows the line the address names to change its place in the tracked scope, where the project lists its exclusion (#291)", async () => {
    const cables = "01926f3a-7c00-7000-8000-000000000c01";
    const page = await costsAt({ line: cables });
    expect(grids.costs.at(-1)?.linked).toBe(true);
    expect(page).toMatch(
      /<section aria-labelledby="[^"]*"[^>]*><div[^>]*><h2[^>]*>Line FA-2026-0412, item 10</,
    );
    expect(text(page)).toContain("Exclude from the tracked scope");
  });

  it("stacks the totals, the journal of the imports in the whole width, then the grid; no side panel without a selected line [WF-CRE-0050-A] [US-4670]", async () => {
    const page = await costsAt();
    const totals = page.indexOf("Last import");
    const journal = page.indexOf("Journal of the imports");
    expect(totals).toBeGreaterThan(-1);
    expect(journal).toBeGreaterThan(totals);
    const grid = page.indexOf('data-slot="grid-card"');
    expect(grid).toBeGreaterThan(-1);
    expect(grid).toBeGreaterThan(journal);
    expect(page).not.toContain("<aside");
  });

  it("puts the scope of the selected line in a panel beside the grid, none when no line is selected [WF-CRE-0050-A] [US-4670]", async () => {
    const page = await costsAt({ line: "01926f3a-7c00-7000-8000-000000000c01" });
    expect(page.indexOf("<aside")).toBeGreaterThan(page.indexOf("Journal of the imports"));
    expect(page.indexOf("Exclude from the tracked scope")).toBeGreaterThan(page.indexOf("<aside"));
  });

  it("shows no line, and links none, where the project does not list the exclusion of its lines", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_pricing_estimator",
    };
    const page = await costsAt({ line: "01926f3a-7c00-7000-8000-000000000c01" });
    expect(grids.costs.at(-1)?.linked).toBe(false);
    expect(page).not.toContain("Line FA-2026-0412");
  });

  it("shows no line, and links none, on a project that ended, which lists no command (US-0702/L3)", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_completed",
    };
    const page = await costsAt({ line: "01926f3a-7c00-7000-8000-000000000c01" });
    expect(grids.costs.at(-1)?.linked).toBe(false);
    expect(page).not.toContain("Line FA-2026-0412");
    expect(page).not.toContain("Exclude from the tracked scope");
  });

  it("shows no line the page does not hold", async () => {
    const page = await costsAt({ line: "01926f3a-7c00-7000-8000-000000000c99" });
    expect(page).not.toContain("Exclude from the tracked scope");
  });

  it("reads anew, once a line is excluded, the tracked total lessened and the excluded total grown by its amount [WF-CRE-0040-A]", async () => {
    const cables = "01926f3a-7c00-7000-8000-000000000c01";
    const before = text(await costsAt({ line: cables }));
    expect(before).toContain(
      "Tracked scope 1,446,508.58 Excluded from the tracked scope 650.00 General total 1,447,158.58",
    );
    // The exclusion written, the page rendered again reads the consultation the server gives now:
    // 1,800.00 of cables move from one total to the other, the general total unchanged.
    server.answers = { ...server.answers, [COSTS]: "actual_costs_after_exclusion" };
    const after = text(await costsAt({ line: cables }));
    expect(after).toContain(
      "Tracked scope 1,444,708.58 Excluded from the tracked scope 2,450.00 General total 1,447,158.58",
    );
    expect(after).toContain(
      "Excluded from the tracked scope: Câbles d'un autre projet, à réimputer",
    );
    expect(after).toContain("Reinstate in the tracked scope");
  });
});

describe("the actual costs, the size of the pages", () => {
  // The fake back answers its example, whose `meta.limit` is 50 whatever is asked: only this
  // reading proves the opening on ten rows without a preference, which the shared e2e cannot
  // (#5312).
  it.each([
    ["no preference", {}, "10"],
    ["a page size of 25", { limit: "25" }, "25"],
  ])("sends %s as the limit of its reading [WF-IHM-0060-A]", async (_name, search, limit) => {
    await costsAt(search);
    const call = server.clients
      .flatMap((client) => client.calls)
      .find((each) => each.route === COSTS);
    expect(Object.fromEntries(call?.query ?? []).limit).toBe(limit);
  });
});

describe("the journal of the imports, the size of the pages", () => {
  it.each([
    ["no limit in the address", {}, "25"],
    ["a limit in the address, which wins over the preference", { imports_limit: "100" }, "100"],
  ])("reads it with the page size kept, %s [WF-IHM-0060-A]", async (_name, search, limit) => {
    kept.grids = { cost_imports: { page_size: 25 } };
    await costsAt(search);
    expect(queryOf(IMPORTS).limit).toBe(limit);
  });
});

describe("the screen served by the service, not by the fake back", () => {
  it("shows no note of the mock-up: its reads are filtered, sorted and paged by the service, its writes kept [WF-CRE-0040-A]", async () => {
    const page = await costsAt();
    expect(page).not.toContain('role="note"');
    expect(page).not.toContain(CATALOGUES.en.mockup.notKept);
    expect(page).not.toContain(CATALOGUES.en.mockup.notFiltered);
  });

  it("reads the date of the last import from the answer of the actual costs, not from the journal, which the service answers apart [WF-CRE-0050-A]", async () => {
    // The journal is empty: only the answer of the actual costs holds a last import.
    server.answers = {
      ...server.answers,
      [IMPORTS]: { example: "cost_imports_empty", status: 200 },
    };
    const page = await costsAt();
    expect(page).toContain('<time dateTime="2026-06-03T08:30:00Z">');
    // The title says no count of lines: the total line of the grid says they are the ones retained
    // (WF-CRE-0040-A) — said, not merely absent from a page that would be empty.
    expect(text(page)).toContain("General total of the lines retained");
    expect(text(page)).not.toContain("28 lines retained");
    expect(text(page)).toContain("No actual cost has been imported yet.");
  });
});
