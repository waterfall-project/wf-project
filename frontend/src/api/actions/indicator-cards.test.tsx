// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToReadableStream } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";
import { textOfMarkup } from "@/test/page-stream";

import { readIndicatorCards } from "./indicator-cards";

// The cards of the indicators rendered by the action, out of any page (US-3920, decision 7 of
// EP-34): the server of Next as far as the action needs it, the API by the examples of the
// contract.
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
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const REMAINING = "GET /projects/{project_id}/remaining-indicators";
const ESTIMATE = "GET /projects/{project_id}/estimate-indicators";

/** What the cards rendered say, their tags left out, one space apart, in French. */
async function said(cards: ReactNode): Promise<string> {
  const stream = await renderToReadableStream(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {cards}
    </NextIntlClientProvider>,
  );
  await stream.allReady;
  return textOfMarkup(await new Response(stream).text())
    .replace(/\s+/g, " ")
    .trim();
}

/** The query the action read a route with. */
function queryOf(route: string): Record<string, string> | undefined {
  const call = server.clients.flatMap((client) => client.calls).find((c) => c.route === route);
  return call === undefined ? undefined : Object.fromEntries(call.query);
}

/** What the cards read beside their indicators: the currency, the session, the rates lacking. */
const BESIDE: FakeAnswers = {
  "GET /reference/settings": "reference_settings",
  "GET /me": "me",
  "GET /projects/{project_id}/estimate-indicators/missing-rates": "missing_rates_none",
};

beforeEach(() => {
  server.answers = BESIDE;
  server.clients = [];
});

describe("the cards of the indicators rendered by the server action", () => {
  it("renders the cards of the remaining to commit of the revision as the service gives them, its margin and the overrun of a sub-project said by the server (FCO-01) [US-3920]", async () => {
    server.answers = { ...BESIDE, [REMAINING]: "remaining_indicators_over_budget" };
    const text = await said(
      await readIndicatorCards({
        kind: "remaining",
        projectId: PROJECT,
        revisionId: REVISION,
        scope: null,
      }),
    );
    expect(queryOf(REMAINING)).toEqual({ revision_id: REVISION });
    // The figures of the example, never computed here: the total, the margin, and the whole out of
    // any sub-project over its budget.
    expect(text).toMatch(/Reste à engager 67\s747\s090,97/);
    expect(text).toMatch(/Marge sur le budget de référence 1\s156\s335,39/);
    expect(text).toMatch(/marge -88\s694,68\s€/);
  });

  it("says the cards of the remaining to commit unavailable when the API does not find them [US-3920]", async () => {
    server.answers = { ...BESIDE, [REMAINING]: { problem: { code: "NOT_FOUND", status: 404 } } };
    const text = await said(
      await readIndicatorCards({
        kind: "remaining",
        projectId: PROJECT,
        revisionId: REVISION,
        scope: null,
      }),
    );
    expect(text).toContain("Les indicateurs du reste à engager sont indisponibles.");
  });

  it("renders the cards of the estimate for the sub-project given, its total and its shares by nature (FCO-01) [US-3920]", async () => {
    server.answers = { ...BESIDE, [ESTIMATE]: "estimate_indicators" };
    const text = await said(
      await readIndicatorCards({
        kind: "estimate",
        projectId: PROJECT,
        revisionId: REVISION,
        scope: SUBPROJECT,
      }),
    );
    expect(queryOf(ESTIMATE)).toEqual({ revision_id: REVISION, scope: SUBPROJECT });
    expect(text).toContain("Indicateurs du devis");
    expect(text).toContain("Par nature de coût");
  });
});
