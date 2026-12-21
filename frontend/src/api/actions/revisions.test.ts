// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import { readOpenedRevision } from "./revisions";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

const READ = "GET /projects/{project_id}/revisions/{revision_id}";
const PROJECT = "01926f3a-7c00-7000-8000-000000000003";
const REVISION = "01926f3a-7c00-7000-8000-000000000103";

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

describe("the reading of the revision an opening has opened", () => {
  it("reads it by getRevision, at the address the result of the task designates [WF-ARC-0090-A] [US-4910]", async () => {
    const client = serve({ [READ]: "revision_created" });
    const read = await readOpenedRevision(`/api/v1/projects/${PROJECT}/revisions/${REVISION}`);
    expect(read.kind).toBe("done");
    expect(client.calls.map((call) => call.path)).toEqual([
      `/projects/${PROJECT}/revisions/${REVISION}`,
    ]);
  });

  it.each([
    ["a file of the task", `/api/v1/tasks/${REVISION}/result`],
    ["a revision without its project", `/api/v1/revisions/${REVISION}`],
    ["an address that goes on", `/api/v1/projects/${PROJECT}/revisions/${REVISION}/nodes`],
    ["no address", ""],
  ])(
    "throws a result that designates no revision: %s, and reads nothing [WF-ARC-0090-A] [US-4910]",
    async (_name, url) => {
      const client = serve({});
      await expect(readOpenedRevision(url)).rejects.toThrow(/designates no revision/);
      expect(client.calls).toEqual([]);
    },
  );
});
