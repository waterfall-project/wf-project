// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UnexpectedAnswer } from "@/api/problem";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  type Problem,
} from "@/test/fixtures";

import WorkloadPage, { generateMetadata } from "./page";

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
// The address the choice of the revision in the banner reads, outside the router of the browser.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined }),
  usePathname: () => "/projects/p/revisions/r/workload",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));
// The grid of the detail, rendered on the server as the page sends it.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => `/projects/${PROJECT}/revisions/${REVISION}/workload`,
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const MARKED = "01926f3a-7c00-7000-8000-000000000101";
const ORG_NODE = "01926f3a-7c00-7000-8000-000000000471";
const WORKLOAD_ROUTE = "GET /projects/{project_id}/workload";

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
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <TaskTracker>{page}</TaskTracker>
    </NextIntlClientProvider>,
  );
}

/** What Next hands the screen of the workload, at the query given. */
function at(search: Record<string, string> = {}) {
  return {
    params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    searchParams: Promise.resolve(search),
  };
}

/** The query of the call of a route, as the client serialized it. */
function queryOf(route: string): Record<string, string> | undefined {
  const call = server.clients.flatMap((client) => client.calls).find((c) => c.route === route);
  return call === undefined ? undefined : Object.fromEntries(call.query);
}

/** The options of a list of the page, by its identifier; the first lifts the filter. */
function options(page: string, id: string): (string | undefined)[] {
  const select = new RegExp(`<select[^>]*id="workload-${id}"[^>]*>(.*?)</select>`).exec(page);
  return [...(select?.[1] ?? "").matchAll(/<option[^>]*>(.*?)<\/option>/g)].map((m) => m[1]);
}

/** The value of the option a list of the page shows chosen; empty when it shows the first. */
function selected(page: string, id: string): string {
  const select = new RegExp(`<select[^>]*id="workload-${id}"[^>]*>(.*?)</select>`).exec(page);
  const option = [...(select?.[1] ?? "").matchAll(/<option([^>]*)>/g)].find((m) =>
    /\bselected\b/.test(m[1] ?? ""),
  );
  return /value="([^"]*)"/.exec(option?.[1] ?? "")?.[1] ?? "";
}

beforeEach(() => {
  server.clients = [];
  server.timing = {};
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    [WORKLOAD_ROUTE]: "workload",
    "GET /reference/org-nodes": "org_nodes",
    "GET /projects/{project_id}/revisions": "revisions_marked",
  };
});

describe("the screen of the workload of a project", () => {
  it("names its function in the tab, with the project", async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    });
    expect(metadata.title).toMatch(/^Workload/);
  });

  it("shows its reading context above the workload, asked on the remaining of the revision under way unless the address names another basis [WF-DEV-0070-A]", async () => {
    const page = text(html(await WorkloadPage(at())));
    expect(queryOf(WORKLOAD_ROUTE)).toEqual({ basis: "current_remaining" });
    expect(page).toMatch(/Current · from Référence.*Workload/);
    expect(page).toContain(
      "Basis: Remaining of the current revision — revision “Current revision”",
    );
    // Its chart under its caption, with the command of its export and its date of calculation.
    expect(page).toContain("Load by role and by month Export as PNG Computed on");
  });

  it("asks the workload on the marked revision and the node of organisation chosen, the server filtering, and names the revision the API read [WF-DEV-0070-A]", async () => {
    server.answers = { ...server.answers, [WORKLOAD_ROUTE]: "workload_marked_remaining" };
    const page = text(
      html(
        await WorkloadPage(
          at({ basis: "marked_remaining", workload_revision: MARKED, org_node_id: ORG_NODE }),
        ),
      ),
    );
    expect(queryOf(WORKLOAD_ROUTE)).toEqual({
      basis: "marked_remaining",
      revision_id: MARKED,
      org_node_id: ORG_NODE,
    });
    // Every marked revision is offered, whatever the server pages: the largest page, read whole —
    // beside every revision of the project, which the banner offers to read instead (US-2330).
    const listed = server.clients
      .flatMap((client) => client.calls)
      .filter((call) => call.route === "GET /projects/{project_id}/revisions")
      .map((call) => Object.fromEntries(call.query));
    expect(listed).toEqual(
      expect.arrayContaining([
        { status: "marked", limit: "500", offset: "0" },
        { limit: "500", offset: "0" },
      ]),
    );
    expect(listed).toHaveLength(2);
    // The revision the API says it read, named from the marked revisions the screen read.
    expect(page).toContain("Basis: Remaining of a marked revision — revision “Référence”");
  });

  it("reads the first marked revision when the address names the basis of a marked revision and none, and says which [US-3820] [WF-DEV-0070-A]", async () => {
    server.answers = { ...server.answers, [WORKLOAD_ROUTE]: "workload_marked_remaining" };
    const page = html(await WorkloadPage(at({ basis: "marked_remaining" })));
    const first = (example("revisions_marked") as { items: { revision_id: string }[] }).items[0]
      ?.revision_id;
    expect(first).toBeDefined();
    expect(queryOf(WORKLOAD_ROUTE)).toEqual({ basis: "marked_remaining", revision_id: first });
    expect(selected(page, "revision")).toBe(first);
  });

  /**
   * Whether the workload was asked while the list of the marked revisions was still held: the
   * order of the two reads, which the answer alone does not tell.
   */
  async function workloadAskedBeforeTheMarkedListAnswers(
    search: Record<string, string>,
  ): Promise<boolean> {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    server.timing = {
      hold: (route) => (route === "GET /projects/{project_id}/revisions" ? gate : undefined),
    };
    const page = WorkloadPage(at(search));
    await new Promise((resolve) => setImmediate(resolve));
    const early = server.clients
      .flatMap((client) => client.calls)
      .some((call) => call.route === WORKLOAD_ROUTE);
    release();
    await page;
    return early;
  }

  it("waits for the marked revisions to read the first one only on the basis of a marked revision the address names none of [US-3820] [WF-DEV-0070-A]", async () => {
    server.answers = { ...server.answers, [WORKLOAD_ROUTE]: "workload_marked_remaining" };
    expect(await workloadAskedBeforeTheMarkedListAnswers({ basis: "marked_remaining" })).toBe(
      false,
    );
  });

  it.each([
    [
      "the basis of a marked revision the address names one of",
      { basis: "marked_remaining", workload_revision: MARKED },
    ],
    ["the revision under way", {}],
    ["the budget of the reference", { basis: "reference_budget" }],
  ])(
    "reads the workload with the other reads, not after the marked revisions, on %s [US-3820] [WF-DEV-0070-A]",
    async (_, search) => {
      server.answers = { ...server.answers, [WORKLOAD_ROUTE]: "workload_marked_remaining" };
      expect(await workloadAskedBeforeTheMarkedListAnswers(search)).toBe(true);
    },
  );

  it("reads the remaining of the revision under way when the address names no basis [US-3820] [WF-DEV-0070-A]", async () => {
    const page = html(await WorkloadPage(at({ workload_revision: MARKED })));
    expect(queryOf(WORKLOAD_ROUTE)).toEqual({ basis: "current_remaining" });
    expect(selected(page, "basis")).toBe("");
  });

  it("sends no marked revision with another basis, and offers the three bases, the marked revisions and the nodes, the lists written in the address, not in a form [US-3820] [WF-DEV-0070-A]", async () => {
    server.answers = { ...server.answers, [WORKLOAD_ROUTE]: "workload_reference_budget" };
    const page = html(
      await WorkloadPage(
        at({ basis: "reference_budget", workload_revision: MARKED, as_of: "2026-03-16" }),
      ),
    );
    expect(queryOf(WORKLOAD_ROUTE)).toEqual({ basis: "reference_budget" });
    // The revision under way, which the address does not name, lifts the filter: it comes first.
    expect(options(page, "basis")).toEqual([
      "Remaining of the current revision",
      "Budget of the reference revision",
      "Remaining of a marked revision",
    ]);
    expect(options(page, "revision")).toEqual([
      "Choose a marked revision",
      "Référence",
      "Offre v1.0",
    ]);
    expect(options(page, "org-node")).toEqual([
      "All nodes",
      "DT · Direction technique",
      "\u2003BE-ELEC · Bureau d&#x27;études électricité",
      "\u2003\u2003AT-CABL · Atelier de câblage",
      "\u2003ACHATS · Service des achats",
    ]);
    // Each field named by its label.
    expect(page).toContain('<label data-slot="label" class');
    expect(page).toMatch(/for="workload-basis"[^>]*>Basis<\/label>/);
    expect(page).toMatch(/<select[^>]*id="workload-basis"/);
  });

  it("offers the marked revisions without the reference on a project that has marked revisions and no reference revision [WF-DEV-0070-A]", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_pricing" };
    const page = html(await WorkloadPage(at()));
    expect(options(page, "basis")).toEqual([
      "Remaining of the current revision",
      "Remaining of a marked revision",
    ]);
  });

  it("offers the revision under way alone on a project with neither a reference nor a marked revision [WF-DEV-0070-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": "project_pricing",
      "GET /projects/{project_id}/revisions": "revisions_empty",
    };
    const page = html(await WorkloadPage(at()));
    expect(options(page, "basis")).toEqual(["Remaining of the current revision"]);
  });

  it("carries no note of the mock-up, the service being wired [WF-DEV-0070-A]", async () => {
    const page = text(html(await WorkloadPage(at())));
    expect(page).not.toContain("Mock-up");
  });

  it("does not offer the marked revisions as a basis when the project has none", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/revisions": "revisions_empty",
    };
    const page = html(await WorkloadPage(at()));
    expect(options(page, "basis")).toEqual([
      "Remaining of the current revision",
      "Budget of the reference revision",
    ]);
  });

  it("says the workload unavailable on a project without a reference revision, and why, the choice left [WF-DEV-0070-A]", async () => {
    server.answers = {
      ...server.answers,
      // The refusal the contract gives as its example: a project in pricing.
      [WORKLOAD_ROUTE]: { problem: example("workload_no_reference") as Problem & { status: 409 } },
    };
    const page = text(html(await WorkloadPage(at({ basis: "reference_budget" }))));
    expect(page).toContain(
      "The workload is not available on this basis: the project has no reference revision, and only the current revision is one.",
    );
    // The banner and the choice stay, the chart is gone.
    expect(page).toContain("Revision Current · from Référence");
    expect(page).toContain("Organisation node and its descendants All nodes");
    expect(page).not.toContain("Load by role and by month");
  });

  it.each([
    [
      [{ pointer: "/query/revision_id", code: "VALIDATION_FAILED" }],
      "The workload is not available on this basis: the marked revision asked for is missing, or is not marked.",
    ],
    [
      [{ pointer: "/query/org_node_id", code: "VALIDATION_FAILED" }],
      "The workload is not available: the organisation node asked for does not exist.",
    ],
    [[], "The workload is not available: the API refuses what is asked."],
    [
      [{ pointer: "/constructor", code: "VALIDATION_FAILED" }],
      "The workload is not available: the API refuses what is asked.",
    ],
    [
      // A field of a body, not the parameter of the query.
      [{ pointer: "/revision_id", code: "VALIDATION_FAILED" }],
      "The workload is not available: the API refuses what is asked.",
    ],
    [
      [
        { pointer: "/query/revision_id", code: "VALIDATION_FAILED" },
        { pointer: "/query/org_node_id", code: "VALIDATION_FAILED" },
      ],
      "The workload is not available: the API refuses what is asked.",
    ],
  ] as const)(
    "says the workload unavailable on a parameter the API refuses, by what its envelope points at: %j",
    async (fields, sentence) => {
      server.answers = {
        ...server.answers,
        [WORKLOAD_ROUTE]: {
          problem: { code: "VALIDATION_FAILED", status: 422, fields: [...fields] },
        },
      };
      const page = text(
        html(
          await WorkloadPage(
            at({ basis: "marked_remaining", workload_revision: REVISION, org_node_id: "x" }),
          ),
        ),
      );
      expect(queryOf(WORKLOAD_ROUTE)).toEqual({
        basis: "marked_remaining",
        revision_id: REVISION,
        org_node_id: "x",
      });
      expect(page).toContain(sentence);
    },
  );

  it("does not take a refusal of the same status for another reason as one of the basis", async () => {
    server.answers = {
      ...server.answers,
      [WORKLOAD_ROUTE]: { problem: { code: "ALREADY_EXISTS", status: 409 } },
    };
    await expect(WorkloadPage(at())).rejects.toBeInstanceOf(UnexpectedAnswer);
  });

  it("is not found when the API does not find the project", async () => {
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    await expect(WorkloadPage(at())).rejects.toMatchObject({
      digest: "NEXT_HTTP_ERROR_FALLBACK;404",
    });
  });

  it.each([
    [404, { code: "NOT_FOUND", status: 404 }],
    [403, { code: "PERMISSION_MISSING", status: 403 }],
  ] as const)(
    "opens without the nodes of organisation the session may not read (%i), and offers no filter by node, the plan and the other choices kept [US-3510] [WF-ADM-0110-A]",
    async (_status, problem) => {
      server.answers = {
        ...server.answers,
        "GET /reference/org-nodes": { problem },
      };
      const page = html(await WorkloadPage(at()));
      expect(page).not.toContain('id="workload-org-node"');
      expect(page).not.toContain("All nodes");
      expect(options(page, "basis")).toContain("Remaining of the current revision");
      expect(text(page)).toContain("Load by role and by month");
    },
  );

  it("says no label of node for a node the address names when the nodes are not readable, the server filtering [US-3510] [WF-ADM-0110-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/org-nodes": { problem: { code: "NOT_FOUND", status: 404 } },
    };
    const page = html(await WorkloadPage(at({ org_node_id: ORG_NODE })));
    expect(page).not.toContain(ORG_NODE);
    expect(page).not.toContain("unknown node");
    expect(queryOf(WORKLOAD_ROUTE)).toEqual({
      basis: "current_remaining",
      org_node_id: ORG_NODE,
    });
  });
});

describe("the detail of the workload by role and by task", () => {
  /** The addresses the links of the page lead to the planning grid by. */
  function planningLinks(page: string): string[] {
    return [...page.matchAll(/href="([^"]*\/planning\?[^"]*)"/g)].map((m) =>
      (m[1] ?? "").replaceAll("&amp;", "&"),
    );
  }

  it("presents the detail under the chart, the grid of the same plan, with no choice of its own [WF-DEV-0090-A]", async () => {
    // Propre à l'US : l'écran du plan de charge présente ce détail sous l'histogramme ; la base et
    // le filtre par nœud d'organisation sont ceux de l'histogramme.
    const page = html(await WorkloadPage(at({ org_node_id: ORG_NODE })));
    const chart = page.indexOf("Load by role and by month");
    const detail = page.indexOf('aria-label="Detail by role and by task"');
    expect(chart).toBeGreaterThan(0);
    expect(detail).toBeGreaterThan(chart);
    // One reading of the plan, on the node the choice of the chart asked: the detail asks nothing.
    const calls = server.clients.flatMap((client) => client.calls);
    expect(calls.filter((call) => call.route === WORKLOAD_ROUTE)).toHaveLength(1);
    expect(page).toContain('aria-label="Workload detail by role and by task"');
    expect(page.slice(detail)).not.toContain("<select");
  });

  it("leads from a task to the planning grid of the revision under way the basis reads, the context kept [WF-DEV-0090-A]", async () => {
    const plan = example("workload") as { roles: { tasks: { node_id: string }[] }[] };
    const task = plan.roles[0]?.tasks[0]?.node_id ?? "";
    const links = planningLinks(html(await WorkloadPage(at({ as_of: "2026-03-16" }))));
    expect(links[0]).toBe(
      `/projects/${PROJECT}/revisions/${REVISION}/planning?as_of=2026-03-16&task=${task}`,
    );
  });

  it.each([
    ["reference_budget", "workload_reference_budget"],
    ["marked_remaining", "workload_marked_remaining"],
  ] as const)(
    "leads, on the basis %s, to the planning grid of the revision the API says it read, not the one of the address [WF-DEV-0090-A]",
    async (basis, answer) => {
      // Depuis une tâche du détail, l'utilisateur atteint cette tâche dans la grille de planning,
      // la révision conservée : the revision the basis reads (`context.revision_id`).
      server.answers = { ...server.answers, [WORKLOAD_ROUTE]: answer };
      const links = planningLinks(html(await WorkloadPage(at({ basis }))));
      expect(links.length).toBeGreaterThan(0);
      for (const link of links) {
        expect(link).toMatch(
          new RegExp(`^/projects/${PROJECT}/revisions/${MARKED}/planning\\?task=`),
        );
      }
    },
  );

  it("names the tasks without a link for a session that does not read the planning", async () => {
    server.answers = { ...server.answers, "GET /me": "me_estimator" };
    const page = html(await WorkloadPage(at()));
    expect(planningLinks(page)).toEqual([]);
    expect(page).toContain("Câblage des armoires");
  });

  it("presents no detail when the API refuses the basis", async () => {
    server.answers = {
      ...server.answers,
      [WORKLOAD_ROUTE]: { problem: example("workload_no_reference") as Problem & { status: 409 } },
    };
    const page = html(await WorkloadPage(at({ basis: "reference_budget" })));
    expect(page).not.toContain("Detail by role and by task");
  });
});

describe("the note of the fake back on the workload", () => {
  it("carries none, the service being wired (US-1520) [WF-DEV-0070-A]", async () => {
    const page = html(await WorkloadPage(at()));
    expect(page).not.toContain('role="note"');
    expect(page).not.toContain("Filters, search, sort and pages are ignored");
  });
});
