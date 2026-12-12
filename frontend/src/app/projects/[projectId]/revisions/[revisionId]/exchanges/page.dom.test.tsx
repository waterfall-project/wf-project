// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The screen of the imports and exports composed in a document, on the address of a nature
 * (US-4260, #6137): the page mounts the pages of its list with the list of the screen
 * (`EXCHANGES_LIST`), so that turning them keeps `kind` and the context in the address. The pager
 * alone is proved by `import-pages.dom.test.tsx`; here the page is what mounts it.
 */
import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import type { PageSearchParams } from "@/navigation/context";
import { type FakeAnswers, fakeClient } from "@/test/fixtures";

import ExchangesPage from "./page";

const server = vi.hoisted((): { answers: FakeAnswers } => ({ answers: {} }));

vi.mock("@/api/server", () => ({ serverClient: () => fakeClient(server.answers) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => window.location.pathname,
  useSearchParams: () => new URLSearchParams(window.location.search),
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
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const PATHNAME = `/projects/${PROJECT}/revisions/${REVISION}/exchanges`;
const SHOWN = window.location.href;

beforeEach(() => {
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/imports": { example: "imports_page", status: 200 },
  };
});

afterEach(() => {
  window.history.replaceState(null, "", SHOWN);
});

/** Render the screen at the query the browser shows, and the page reads. */
async function exchangesAt(query: string, search: PageSearchParams) {
  window.history.replaceState(null, "", `${PATHNAME}${query}`);
  const page = await ExchangesPage({
    params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    searchParams: Promise.resolve(search),
  });
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {page}
    </NextIntlClientProvider>,
  );
}

/** The addresses the pager of the imports leads to. */
function pager(): (string | null)[] {
  const nav = screen.getByRole("navigation", { name: /imports/i });
  return within(nav)
    .getAllByRole("link")
    .map((link) => link.getAttribute("href"));
}

describe("the pager of the imports on the screen of a nature, composed [US-4260]", () => {
  it("keeps the nature and the context of the address when it turns the pages (#6137)", async () => {
    await exchangesAt("?as_of=2026-05-31&kind=estimate&offset=2", {
      as_of: "2026-05-31",
      kind: "estimate",
      offset: "2",
    });
    expect(pager()).toEqual([
      `${PATHNAME}?as_of=2026-05-31&kind=estimate`,
      `${PATHNAME}?as_of=2026-05-31&kind=estimate&offset=4`,
    ]);
  });

  it("adds no nature to the address of the screen as a whole", async () => {
    await exchangesAt("?offset=2", { offset: "2" });
    expect(pager()).toEqual([PATHNAME, `${PATHNAME}?offset=4`]);
  });
});
