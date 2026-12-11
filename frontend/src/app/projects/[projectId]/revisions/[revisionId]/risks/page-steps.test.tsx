// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToReadableStream } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import type { RiskSheetProps } from "@/components/risks/risk-sheet";
import { CATALOGUES } from "@/i18n/catalogues";
import type { PageSearchParams } from "@/navigation/context";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import RisksPage from "./page";

/*
 * The neighbours the page hands the sheet of a risk (US-4360): the register read by windows to
 * situate a risk outside the page. The fake back serves the lists in sequence, the n-th read of the
 * list the n-th answer, whatever the window asked.
 */
const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[]; reads: number } => ({
  answers: {},
  clients: [],
  reads: 0,
}));

vi.mock("@/api/server", () => ({
  serverClient: () => {
    const answers = new Proxy(server.answers, {
      get(table, route) {
        const listed: unknown = Reflect.get(table, route);
        return route === "GET /projects/{project_id}/risks" && Array.isArray(listed)
          ? (listed as unknown[])[Math.min(server.reads++, listed.length - 1)]
          : listed;
      },
    });
    const client = fakeClient(answers);
    server.clients.push(client);
    return client;
  },
}));
// The sheet of the detail is a portal: stood for by its title, and keeps what its page handed it.
const sheets = vi.hoisted((): { props: RiskSheetProps[] } => ({ props: [] }));
vi.mock("@/components/risks/risk-sheet", async () => {
  const { createElement } = await import("react");
  return {
    RiskSheet: (props: RiskSheetProps) => {
      sheets.props.push(props);
      return createElement("h2", null, props.risk.label);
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
const PATHNAME = `/projects/${PROJECT}/revisions/${REVISION}/risks`;
const LIST = "GET /projects/{project_id}/risks";
const RISK = "GET /projects/{project_id}/risks/{risk_id}";
const REVIEWS = "GET /projects/{project_id}/risks/{risk_id}/reviews";

/** Render the screen of the risks in English, at the query given. */
async function risksAt(search: PageSearchParams = {}) {
  const page = await RisksPage({
    params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    searchParams: Promise.resolve(search),
  });
  const stream = await renderToReadableStream(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
      {page as ReactNode}
    </NextIntlClientProvider>,
    { progressiveChunkSize: Infinity },
  );
  await stream.allReady;
  await new Response(stream).text();
}

/** The calls the page made to an operation. */
function callsTo(route: string) {
  return server.clients.flatMap((client) => client.calls).filter((call) => call.route === route);
}

beforeEach(() => {
  sheets.props = [];
  server.clients = [];
  server.reads = 0;
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    [LIST]: "risks",
    "GET /projects/{project_id}/risks/matrix": "risk_matrix",
    "GET /projects/{project_id}/risks/coverage": "risk_coverage",
    [RISK]: "risk",
    [REVIEWS]: "risk_reviews",
    "GET /reference/cost-categories": "volume/cost_categories",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures",
    "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes": "nodes",
  };
});

describe("the neighbours of the risk the sheet shows", () => {
  /** The identifier of the risk at a place of a register of the tests. */
  const at = (index: number) => `01926f3a-7c00-7000-8000-${String(index).padStart(12, "1")}`;

  /** An answer of the list, `total` risks in all, holding these ones, in the form of the fake. */
  function listing(total: number, ids: readonly string[]) {
    const template = example("risks_page") as { items: { risk_id: string; label: string }[] };
    const [model] = template.items;
    const body = {
      ...template,
      items: ids.map((id) => ({ ...model, risk_id: id, label: `Risque ${id.slice(-4)}` })),
      meta: { limit: ids.length, offset: 0, total },
    };
    return { body: JSON.stringify(body), type: "application/json", status: 200 };
  }

  /** The `count` risks of a register from a place. */
  const run = (from: number, count: number) =>
    Array.from({ length: count }, (_, each) => at(from + each));

  /** Serve the list these answers, one a read, in the order of the reads. */
  function serve(...answers: readonly ReturnType<typeof listing>[]) {
    server.answers = { ...server.answers, [LIST]: answers as never };
  }

  it("situates a risk beyond the first window by reading every window of the register at once, and hands the sheet its neighbours [US-4360]", async () => {
    // 1 200 risks: three windows, the page read before them.
    serve(
      listing(1200, run(0, 2)),
      listing(1200, run(0, 500)),
      listing(1200, run(500, 500)),
      listing(1200, run(1000, 200)),
    );
    await risksAt({ risk: at(600) });
    const [sheet] = sheets.props;
    expect(sheet?.previous?.id).toBe(at(599));
    expect(sheet?.next?.id).toBe(at(601));
    const scans = callsTo(LIST).slice(1);
    expect(scans.map((call) => call.query.get("offset"))).toEqual([null, "500", "1000"]);
    expect(scans.map((call) => call.query.get("limit"))).toEqual(["500", "500", "500"]);
  });

  it("reads no window the page already holds: a register the page shows whole is read once [US-4360]", async () => {
    serve(listing(3, run(0, 3)));
    await risksAt({ risk: at(1) });
    expect(sheets.props[0]?.previous?.id).toBe(at(0));
    expect(sheets.props[0]?.next?.id).toBe(at(2));
    expect(callsTo(LIST)).toHaveLength(1);
  });

  it("leaves both commands unavailable for a risk the register does not hold — deleted, or filtered out — and reads a bounded number of windows [US-4360]", async () => {
    serve(
      listing(1200, run(0, 2)),
      listing(1200, run(0, 500)),
      listing(1200, run(500, 500)),
      listing(1200, run(1000, 200)),
    );
    await risksAt({ risk: at(5000) });
    expect(sheets.props[0]?.previous).toBeUndefined();
    expect(sheets.props[0]?.next).toBeUndefined();
    expect(callsTo(LIST)).toHaveLength(4);
    // Beyond 10 windows of 500 risks the register is not scanned: the page alone is read.
    sheets.props = [];
    server.clients = [];
    server.reads = 0;
    serve(listing(5001, run(0, 2)));
    await risksAt({ risk: at(9000) });
    expect(sheets.props[0]?.previous).toBeUndefined();
    expect(sheets.props[0]?.next).toBeUndefined();
    expect(callsTo(LIST)).toHaveLength(1);
  });

  it("reads nothing more of a register with no risk, and gives a lone risk no neighbour [US-4360]", async () => {
    serve(listing(0, []));
    await risksAt({ risk: at(1) });
    expect(sheets.props[0]?.previous).toBeUndefined();
    expect(sheets.props[0]?.next).toBeUndefined();
    expect(callsTo(LIST)).toHaveLength(1);
    server.clients = [];
    server.reads = 0;
    serve(listing(1, run(1, 1)));
    await risksAt({ risk: at(1) });
    expect(sheets.props.at(-1)?.previous).toBeUndefined();
    expect(sheets.props.at(-1)?.next).toBeUndefined();
    expect(callsTo(LIST)).toHaveLength(1);
  });

  it("does not take a read the server refused for a risk absent: the page fails as it does for its own reads [US-4360]", async () => {
    const refusal = example("risks_period_inverted") as components["schemas"]["Problem"] & {
      status: 422;
    };
    server.answers = {
      ...server.answers,
      [LIST]: [listing(1200, run(0, 2)), { problem: refusal }] as never,
    };
    await expect(risksAt({ risk: at(600) })).rejects.toThrow();
  });

  it("never gives the risk itself as its own neighbour when the register moved between the two reads [US-4360]", async () => {
    // The page holds the first two of three; the read of the risk after the second answers it too.
    serve(listing(3, run(0, 2)), listing(3, run(1, 1)));
    await risksAt({ risk: at(1) });
    expect(sheets.props[0]?.previous?.id).toBe(at(0));
    expect(sheets.props[0]?.next).toBeUndefined();
  });
});
