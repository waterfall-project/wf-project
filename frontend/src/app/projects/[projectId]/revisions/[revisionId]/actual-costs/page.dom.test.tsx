// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The focus of a link of the pages of the actual costs that leaves with its page: it goes to the
 * section of the lines, not up to the title of the screen (US-4810, #7121).
 */
import { act, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { type FakeAnswers, fakeClient } from "@/test/fixtures";

import ActualCostsPage from "./page";

const server = vi.hoisted((): { answers: FakeAnswers } => ({ answers: {} }));

vi.mock("@/api/server", () => ({ serverClient: () => fakeClient(server.answers) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";

beforeEach(() => {
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/actual-costs": { example: "actual_costs_page", status: 200 },
    "GET /projects/{project_id}/cost-imports": "cost_imports",
  };
});

/** The page as the server renders it at an offset. */
async function page(offset: string) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {await ActualCostsPage({
        params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
        searchParams: Promise.resolve({ offset }),
      })}
    </NextIntlClientProvider>
  );
}

describe("the pages of the actual costs", () => {
  it("gives the focus to the section of the lines when the link followed leaves with its page [US-4810]", async () => {
    const view = render(await page("1"));
    const { title } = CATALOGUES.fr.actualCosts.pages.costs;
    const previous = screen.getByRole("link", { name: `Précédent, ${title}` });
    previous.focus();
    expect(previous).toHaveFocus();
    // The first page read, the lines all on it.
    server.answers = {
      ...server.answers,
      "GET /projects/{project_id}/actual-costs": "actual_costs",
    };
    const first = await page("0");
    await act(async () => {
      view.rerender(first);
      await Promise.resolve();
    });
    expect(previous).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: title })).toHaveFocus();
  });
});
