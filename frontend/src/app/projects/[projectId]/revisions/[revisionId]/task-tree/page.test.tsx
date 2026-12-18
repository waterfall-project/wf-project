// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { NodeList } from "@/components/grid/nodes";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import TaskTreePage, { generateMetadata } from "./page";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[] } => ({
  answers: {},
  clients: [],
}));

// One client for the whole of a page, made at its first call.
vi.mock("@/api/server", () => ({
  serverClient: () => {
    const made = server.clients.at(-1);
    if (made !== undefined) {
      return made;
    }
    const client = fakeClient(server.answers);
    server.clients.push(client);
    return client;
  },
}));
// The session of the request: the one the fake client answers, unless a test files colours in it.
const session = vi.hoisted((): { account: object | undefined } => ({ account: undefined }));
vi.mock("@/session/request", async (original) => {
  const actual = await original<typeof import("@/session/request")>();
  return {
    ...actual,
    requestSession: async () => session.account ?? (await actual.requestSession()),
  };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => SCREEN,
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/components/tasks/task-tracker", () => ({
  useTrackTask: () => () => undefined,
  useTaskRunning: () => false,
  useRunningTask: () => undefined,
  useDownloadWhenTaskSucceeds: () => undefined,
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

const SCREEN =
  "/projects/01926f3a-7c00-7000-8000-000000000001/revisions/01926f3a-7c00-7000-8000-000000000102/task-tree";
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const NODES = "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";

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
      {page}
    </NextIntlClientProvider>,
  );
}

/** The query of the call of a route, as the client serialized it. */
function queryOf(route: string): Record<string, string> | undefined {
  const call = server.clients.flatMap((client) => client.calls).find((c) => c.route === route);
  return call === undefined ? undefined : Object.fromEntries(call.query);
}

beforeEach(() => {
  session.account = undefined;
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions": "revisions",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    "GET /projects/{project_id}/revisions/{revision_id}/structures": "structures",
    [NODES]: "nodes_summaries",
    "GET /projects/{project_id}/timelines": "timelines",
  };
});

/** The task tree at the query given. */
async function treeAt(search: Record<string, string> = {}) {
  return html(
    await TaskTreePage({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
      searchParams: Promise.resolve(search),
    }),
  );
}

describe("the screen of the task tree", () => {
  it("names its leaf in the tab, with the project", async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    });
    expect(metadata.title).toBe("Task tree · Modernisation du poste de commande — Waterfall");
  });

  it("asks the server for the summaries down to the depth of the address, their parents, for the sub-project its banner shows [WF-PLA-0110-A]", async () => {
    // Sur un planning de quatre niveaux, l'affichage demandé au niveau 2 ne représente que les
    // récapitulatives des deux premiers niveaux : the server selects them, the screen asks it.
    await treeAt({ subproject_id: SUBPROJECT });
    const { fields, ...query } = queryOf(NODES) ?? {};
    expect(query).toEqual({
      kinds: "task",
      subproject_id: SUBPROJECT,
      summaries_only: "true",
      max_level: "2",
    });
    expect(fields?.split(",")).toContain("parent_id");
    server.clients = [];
    await treeAt({ depth: "1" });
    expect(queryOf(NODES)).toMatchObject({ summaries_only: "true", max_level: "1" });
  });

  it("draws the summaries the server renders under the project, and the levels to choose, the one shown current [WF-PLA-0110-A]", async () => {
    const page = await treeAt({ subproject_id: SUBPROJECT });
    expect(page).toMatch(/role="tree" aria-label="Tree of the summary tasks"/);
    expect(text(page)).toContain(
      "Modernisation du poste de commande 1 Études 8 Installation sur site 9 Poste de commande",
    );
    expect(page).toContain(`href="${SCREEN}?subproject_id=${SUBPROJECT}&amp;depth=1"`);
    expect(page).toMatch(/aria-current="true"[^>]*>Level 2</);
    // The structure has a summary at the third level, which the server says though it does not
    // render it: the third is offered.
    expect(page).toContain(`href="${SCREEN}?subproject_id=${SUBPROJECT}&amp;depth=3"`);
    const first = await treeAt({ depth: "1" });
    expect(first).toMatch(/aria-current="true"[^>]*>Level 1</);
  });

  it("offers exactly the levels the structure has, as the server says them, whatever the level shown", async () => {
    // From the first, the third is offered at once, and no fourth, which the structure does not
    // have (#494).
    const first = await treeAt({ depth: "1" });
    expect(first.match(/>Level \d</g)).toEqual([">Level 1<", ">Level 2<", ">Level 3<"]);
    expect(first).toContain(`href="${SCREEN}?depth=3"`);
    expect(first).not.toContain("depth=4");
    // A structure of two levels whose second holds a summary offers no third (#494).
    server.answers = { ...server.answers, [NODES]: "nodes_core" };
    server.clients = [];
    const core = await treeAt({ depth: "2" });
    expect(core.match(/>Level \d</g)).toEqual([">Level 1<", ">Level 2<"]);
    // Asked deeper than the structure goes, the tree is whole, its deepest level the one shown.
    const deeper = await treeAt({ depth: "5" });
    expect(deeper).toMatch(/aria-current="true"[^>]*>Level 2</);
    expect(deeper).not.toContain("depth=5");
  });

  it("is the project alone, with no level to choose, for a plan of leaves alone [WF-PLA-0110-A]", async () => {
    // Un planning composé uniquement de tâches feuilles produit une arborescence réduite au nœud
    // du projet.
    server.answers = { ...server.answers, [NODES]: "nodes_summaries_leaves" };
    const page = await treeAt();
    expect(page).toMatch(/role="tree" aria-label="Tree of the summary tasks"/);
    expect(page.match(/role="treeitem"/g)).toHaveLength(1);
    expect(page).not.toContain('aria-label="Level shown"');
    expect(text(page)).toContain(
      "This plan has no summary task: the tree comes down to the project.",
    );
  });

  it("draws the answer as the server gives it, keeping none aside [WF-PLA-0110-A]", async () => {
    // Aucun jalon ni aucune tâche feuille n'apparaît, quel que soit le niveau demandé : the server
    // selects, the screen applies no criterion of its own to the answer (#496).
    const page = await treeAt({ depth: "2" });
    const items = (example("nodes_summaries") as NodeList).items;
    expect(page.match(/role="treeitem"/g)).toHaveLength(items.length + 1);
  });

  it("offers the export of the image at the level shown, the command the revision lists [WF-PLA-0120-A]", async () => {
    const page = await treeAt({ depth: "1" });
    expect(text(page)).toContain("Export as PNG");
  });
});

/**
 * Give the page the session of the contract, the colours the contract shows the account kept for
 * a tree filed under the project given. Both come from examples of the contract.
 */
function keepUnder(project: string): void {
  const kept = example("preferences_task_tree_colors") as { task_trees: Record<string, unknown> };
  const account = example("me") as { display_preferences: object };
  const [colours] = Object.values(kept.task_trees);
  session.account = {
    ...account,
    display_preferences: { ...account.display_preferences, task_trees: { [project]: colours } },
  };
}

describe("the colours of the task tree, read from the session [US-4630]", () => {
  it("reads them under the key of the project of the revision, and not under another project [WF-PLA-0110-A]", async () => {
    keepUnder(PROJECT);
    expect(await treeAt()).toContain("background-color:#1f3a5f");
    keepUnder(SUBPROJECT);
    expect(await treeAt()).not.toContain("background-color");
  });
});

describe("the screen of the task tree against the service", () => {
  it("carries no note of the mock-up", async () => {
    const page = await treeAt();
    expect(page).not.toContain('role="note"');
    expect(page).not.toContain("Filters, search, sort and pages are ignored");
  });
});
