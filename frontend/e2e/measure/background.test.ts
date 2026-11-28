// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { type Caller, costsSubprojects, importCosts } from "./background";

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

describe("the subprojects of the import of the costs [WF-QUA-0060]", () => {
  it("reads the code and the subprojects of the project once, before the load", async () => {
    const { api, asked } = recorded([{ code: "PRJ-001.A" }, { code: "PRJ-001.B" }]);
    expect(await costsSubprojects(api, "PRJ-001")).toEqual(["PRJ-001.A", "PRJ-001.B"]);
    expect(asked).toEqual(["GET /projects/PRJ-001", "GET /projects/PRJ-001/subprojects"]);
  });

  it("refuses a project that has no code or no subproject: the witness is not loaded", async () => {
    await expect(costsSubprojects(recorded([]).api, "PRJ-001")).rejects.toThrow(/not loaded/);
    await expect(costsSubprojects(recorded([{ code: "A" }], null).api, "PRJ-001")).rejects.toThrow(
      /not loaded/,
    );
  });

  it("asks nothing of the project in the step: the upload comes first, the subprojects are given", async () => {
    const { api, asked } = recorded([]);
    await expect(importCosts(api, "PRJ-001", 0, ["PRJ-001.A"])).rejects.toThrow(/upload/);
    expect(asked).toEqual(["UPLOAD"]);
  });
});
