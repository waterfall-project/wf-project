// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import type { APIRequestContext } from "@playwright/test";
import { describe, expect, it } from "vitest";

import { type Caller, caller, costsSubprojects, importCosts, PREPARATION_CALL } from "./background";

/** A caller that answers the reads of a project and records every path it is asked. */
function recorded(subprojects: { code: string }[], code: string | null = "PRJ-001") {
  const asked: string[] = [];
  const api: Caller = {
    get: (path) => {
      asked.push(`GET ${path}`);
      return Promise.resolve((path.endsWith("/subprojects") ? subprojects : { code }) as never);
    },
    timed: () => Promise.resolve({ seconds: 0, status: 200 }),
    post: (path) => {
      asked.push(`POST ${path}`);
      return Promise.reject(new Error("stop after the first write"));
    },
    upload: () => {
      asked.push("UPLOAD");
      return Promise.reject(new Error("stop after the upload"));
    },
  };
  return { api, asked };
}

describe("the subprojects of the import of the costs", () => {
  it("reads the code and the subprojects of the project once, before the load", async () => {
    const { api, asked } = recorded([{ code: "PRJ-001.A" }, { code: "PRJ-001.B" }]);
    expect(await costsSubprojects(api, "PRJ-001")).toEqual(["PRJ-001.A", "PRJ-001.B"]);
    expect(asked).toEqual(["GET /projects/PRJ-001", "GET /projects/PRJ-001/subprojects"]);
  });

  it("refuses a project that has no code or no subproject, and says which", async () => {
    await expect(costsSubprojects(recorded([]).api, "PRJ-001")).rejects.toThrow(/no subproject/);
    await expect(costsSubprojects(recorded([{ code: "A" }], null).api, "PRJ-001")).rejects.toThrow(
      /no code/,
    );
  });

  it(
    "asks nothing of the project in the step: the upload comes first, the subprojects" +
      " are given",
    async () => {
      const { api, asked } = recorded([]);
      await expect(importCosts(api, "PRJ-001", 0, ["PRJ-001.A"])).rejects.toThrow(/upload/);
      expect(asked).toEqual(["UPLOAD"]);
    },
  );
});

/** The options a fake request context was given, by the verb that took them. */
interface Sent {
  verb: "get" | "post";
  options: { timeout?: number; maxRetries?: number; headers?: Record<string, string> };
}

/** A request context that answers 200 with an empty object and records the options of each call. */
function fakeContext() {
  const sent: Sent[] = [];
  const answer = {
    status: () => 200,
    ok: () => true,
    text: () => Promise.resolve(""),
    json: () => Promise.resolve({}),
    body: () => Promise.resolve(Buffer.from("")),
  };
  const call = (verb: Sent["verb"]) => (_url: string, options: Sent["options"]) => {
    sent.push({ verb, options });
    return Promise.resolve(answer);
  };
  const request = { get: call("get"), post: call("post") } as unknown as APIRequestContext;
  return { request, sent };
}

describe("the calls of the preparation wait and retry as the load asks", () => {
  it("waits two minutes for a read and sends it again on a cut connection", async () => {
    const { request, sent } = fakeContext();
    await caller(request, () => Promise.resolve("t")).get("/projects/PRJ-001");
    expect(PREPARATION_CALL).toBe(120_000);
    expect(sent).toHaveLength(1);
    expect(sent[0]?.verb).toBe("get");
    expect(sent[0]?.options.timeout).toBe(PREPARATION_CALL);
    expect(sent[0]?.options.maxRetries).toBe(5);
    expect(sent[0]?.options.headers).toEqual({ Authorization: "Bearer t" });
  });

  it("waits two minutes for a write and never sends it again", async () => {
    const { request, sent } = fakeContext();
    await caller(request, () => Promise.resolve("t")).post("/projects/PRJ-001/imports", {});
    expect(sent).toHaveLength(1);
    expect(sent[0]?.verb).toBe("post");
    expect(sent[0]?.options.timeout).toBe(PREPARATION_CALL);
    expect(sent[0]?.options).not.toHaveProperty("maxRetries");
  });

  it("waits two minutes for a read the measure times, and never sends it again", async () => {
    const { request, sent } = fakeContext();
    const read = await caller(request, () => Promise.resolve("t")).timed("/portfolio/projects");
    expect(read.status).toBe(200);
    expect(sent[0]?.options.timeout).toBe(PREPARATION_CALL);
    expect(sent[0]?.options).not.toHaveProperty("maxRetries");
  });
});
