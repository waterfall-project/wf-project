// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { beforeEach, describe, expect, it, vi } from "vitest";

import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import { projectAddress, readProjectScreen } from "./screen";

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

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const ABANDONED = "01926f3a-7c00-7000-8000-0000000009ab";
const NOT_FOUND = { problem: { code: "NOT_FOUND", status: 404 } } as const;
const REVISION = "GET /projects/{project_id}/revisions/{revision_id}";
const PROJECT_ROUTE = "GET /projects/{project_id}";

beforeEach(() => {
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    [PROJECT_ROUTE]: "project",
    "GET /projects/{project_id}/revisions": "revisions",
    [REVISION]: "revision",
    "GET /projects/{project_id}/subprojects": "subprojects",
  };
});

/** What the screen of a project does with an address: where it leads, or that it is not found. */
async function outcome(
  search: Record<string, string>,
  screen?: string,
): Promise<{ digest?: string; read?: boolean }> {
  try {
    const address = await projectAddress(
      { params: Promise.resolve({ projectId: PROJECT }), searchParams: Promise.resolve(search) },
      screen,
    );
    await readProjectScreen(address);
    return { read: true };
  } catch (error) {
    return { digest: String((error as { digest?: unknown }).digest) };
  }
}

describe("the screen of a project whose address names a revision the API does not find [US-3820]", () => {
  it("leads a screen of the project to its address without the revision, the rest of its context kept (FPL-07)", async () => {
    server.answers = { ...server.answers, [REVISION]: NOT_FOUND };
    const lost = await outcome({ revision_id: ABANDONED, as_of: "2026-03-16" }, "lifecycle");
    expect(lost.digest).toMatch(
      new RegExp(`^NEXT_REDIRECT;[a-z]+;/projects/${PROJECT}/lifecycle\\?as_of=2026-03-16;`),
    );
  });

  it("keeps the parameters that are not of the context, the revision alone lost (FPL-07)", async () => {
    server.answers = { ...server.answers, [REVISION]: NOT_FOUND };
    const lost = await outcome(
      { revision_id: ABANDONED, import: "abc", as_of: "2026-03-16" },
      "lifecycle",
    );
    expect(lost.digest).toMatch(
      new RegExp(
        `^NEXT_REDIRECT;[a-z]+;/projects/${PROJECT}/lifecycle\\?as_of=2026-03-16&import=abc;`,
      ),
    );
    expect(lost.digest).not.toContain("revision_id");
  });

  it("is not found when the project is not found either, nothing to lead to", async () => {
    server.answers = { ...server.answers, [REVISION]: NOT_FOUND, [PROJECT_ROUTE]: NOT_FOUND };
    expect((await outcome({ revision_id: ABANDONED }, "lifecycle")).digest).toBe(
      "NEXT_HTTP_ERROR_FALLBACK;404",
    );
  });

  it("reads the screen as it is when the revision is found", async () => {
    expect(await outcome({ revision_id: ABANDONED }, "lifecycle")).toEqual({ read: true });
  });

  it("leaves a screen of a revision, whose path names it, not found", async () => {
    server.answers = { ...server.answers, [REVISION]: NOT_FOUND };
    const address = {
      projectId: PROJECT,
      pathname: `/projects/${PROJECT}/revisions/${ABANDONED}/planning`,
      context: {
        projectId: PROJECT,
        revisionId: ABANDONED,
        revisionInPath: true,
        parameters: new URLSearchParams(),
      },
    };
    await expect(readProjectScreen(address)).rejects.toMatchObject({
      digest: "NEXT_HTTP_ERROR_FALLBACK;404",
    });
  });
});
