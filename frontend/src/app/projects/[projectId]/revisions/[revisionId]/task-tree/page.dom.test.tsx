// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The task tree read anew, as a document follows it: the tree takes what the page brings only with
 * the date it was read at (US-4820), which the page hands it.
 */
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { type FakeAnswers, fakeClient } from "@/test/fixtures";

import TaskTreePage from "./page";

const server = vi.hoisted((): { answers: FakeAnswers } => ({ answers: {} }));

vi.mock("@/api/server", () => ({ serverClient: () => fakeClient(server.answers) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/components/tasks/task-tracker", () => ({
  useTrackTask: () => () => undefined,
  useTaskRunning: () => false,
  useRunningTask: () => undefined,
  useDownloadWhenTaskSucceeds: () => undefined,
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
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures",
    "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes":
      "nodes_summaries",
  };
});

/** The page as the server renders it, at each reading. */
async function page() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {await TaskTreePage({
        params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
        searchParams: Promise.resolve({}),
      })}
    </NextIntlClientProvider>
  );
}

describe("the task tree read anew [US-4820]", () => {
  it("hands the tree the date of its reading, without which it would not take what the page brings [US-4820]", async () => {
    const view = render(await page());
    const coloured = () => screen.getByRole("tree").innerHTML.includes("background-color");
    expect(coloured()).toBe(false);
    // The account was given colours since, from elsewhere.
    server.answers = { ...server.answers, "GET /me": "me_task_tree_colors" };
    view.rerender(await page());
    expect(coloured()).toBe(true);
  });
});
