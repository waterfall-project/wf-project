// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToReadableStream } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UnexpectedAnswer } from "@/api/problem";
import type { RiskSheetProps } from "@/components/risks/risk-sheet";
import { CATALOGUES } from "@/i18n/catalogues";
import { TIME_ZONE } from "@/i18n/format";
import type { PageSearchParams } from "@/navigation/context";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
} from "@/test/fixtures";

import RisksPage from "./page";

/*
 * The neighbours the page hands the sheet of a risk (US-4360), the fake back answering the examples
 * of the contract, a sequence answering the reads of the list in turn — the page, then the windows
 * —, which one client of a render answers. How the register is read by windows is the test of
 * `readRiskSteps`.
 */
const server = vi.hoisted((): { answers: FakeAnswers; client: FakeClient | undefined } => ({
  answers: {},
  client: undefined,
}));

vi.mock("@/api/server", () => ({
  serverClient: () => {
    server.client ??= fakeClient(server.answers);
    return server.client;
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
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone={TIME_ZONE}>
      {page as ReactNode}
    </NextIntlClientProvider>,
    { progressiveChunkSize: Infinity },
  );
  await stream.allReady;
  await new Response(stream).text();
}

/** The calls the page made to an operation. */
function callsTo(route: string) {
  return (server.client?.calls ?? []).filter((call) => call.route === route);
}

beforeEach(() => {
  sheets.props = [];
  server.client = undefined;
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
    "GET /reference/resource-roles": "resource_roles",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures",
    "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes": "nodes",
  };
});

describe("the neighbours of the risk the sheet shows", () => {
  /** The identifier of a risk of the examples, by its last digits. */
  const risk = (last: string) => `01926f3a-7c00-7000-8000-000000000${last}`;

  it("reads the register beyond the page for a risk the page does not hold, in the order of the server, and leaves « suivant » unavailable at its end [US-4360]", async () => {
    // The page holds the first two of the three risks; the window, read whole, the three.
    server.answers = { ...server.answers, [LIST]: ["risks_page", "risks"] };
    await risksAt({ risk: risk("753") });
    expect(sheets.props[0]?.previous?.id).toBe(risk("752"));
    expect(sheets.props[0]?.next).toBeUndefined();
    const [, window] = callsTo(LIST);
    expect(window?.query.get("limit")).toBe("500");
    expect(window?.query.get("offset")).toBeNull();
    expect(callsTo(LIST)).toHaveLength(2);
  });

  it("takes the neighbours from the page when it holds them, and reads nothing more [US-4360]", async () => {
    server.answers = { ...server.answers, [LIST]: "risks" };
    await risksAt({ risk: risk("752") });
    expect(sheets.props[0]?.previous?.id).toBe(risk("751"));
    expect(sheets.props[0]?.next?.id).toBe(risk("753"));
    expect(callsTo(LIST)).toHaveLength(1);
  });

  it("leaves both commands unavailable, and shows the page, when the server refuses a window of the register [US-4360]", async () => {
    const refusal = example("risks_period_inverted") as Problem & { status: 422 };
    server.answers = { ...server.answers, [LIST]: ["risks_page", { problem: refusal }] };
    await risksAt({ risk: risk("753") });
    expect(sheets.props[0]?.risk.id).toBe(risk("753"));
    expect(sheets.props[0]?.previous).toBeUndefined();
    expect(sheets.props[0]?.next).toBeUndefined();
  });

  it("fails as it does for its own reads when the server cannot read a window of the register [US-4360]", async () => {
    const failure = example("internal_error") as Problem & { status: 500 };
    server.answers = { ...server.answers, [LIST]: ["risks_page", { problem: failure }] };
    await expect(risksAt({ risk: risk("753") })).rejects.toBeInstanceOf(UnexpectedAnswer);
  });
});
