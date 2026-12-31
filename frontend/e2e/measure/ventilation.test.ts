// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { type FrontCall, recorder } from "./front-calls";
import { callsOf, chainOf, median, routeOf, stepSummary, ventilationText } from "./ventilation";

const ID = "01926f3a-7c00-7000-8000-000000000001";

/** A step of 1 000 ms: one call, then two beside each other, one after usable. [US-5430] */
const PASS = {
  usable: 1000,
  calls: [
    { route: "GET /me", start: 100, end: 200, api: 80 },
    { route: "GET /nodes", start: 250, end: 700, api: 300 },
    { route: "GET /me", start: 250, end: 400, api: 100 },
    { route: "GET /late", start: 1100, end: 1200 },
  ],
};

describe("the ventilation of a step [US-5430]", () => {
  it("names a request by its route, its identifiers and most values dropped", () => {
    expect(
      routeOf("GET", `/api/v1/projects/${ID}/nodes?fields=label&kinds=task&base_revision_id=${ID}`),
    ).toBe("GET /projects/{id}/nodes?base_revision_id&fields&kinds=task");
  });

  it("keeps the requests of the front from the start of the step, the API's duration joined", () => {
    const front: FrontCall[] = [
      { method: "GET", path: "/api/v1/me", start: 5100, end: 5200, correlation: "a" },
      { method: "GET", path: "/api/v1/me", start: 100, end: 200, correlation: "b" },
    ];
    const api = [
      {
        actor: "",
        method: "GET",
        path: "/api/v1/me",
        status: 200,
        start: 0,
        end: 60,
        correlation: "a",
      },
    ];
    expect(callsOf({ start: 5000, end: 6000 }, 6500, front, api)).toEqual([
      { route: "GET /me", start: 100, end: 200, api: 60 },
    ]);
  });

  it("keeps a request that failed, its route saying so", () => {
    const front: FrontCall[] = [
      { method: "GET", path: "/api/v1/me", start: 10, end: 20, correlation: "", failed: true },
    ];
    expect(callsOf({ start: 0, end: 100 }, 100, front, [])).toEqual([
      { route: "GET /me (failed)", start: 10, end: 20 },
    ]);
  });

  it("reads the chain backwards from the end: a call beside it and a later one are off it", () => {
    expect(chainOf(PASS).map(({ route, end }) => [route, end])).toEqual([
      ["GET /me", 200],
      ["GET /nodes", 700],
    ]);
  });

  it("sums up a step over its passes, the calls of one route ranked", () => {
    const summary = stepSummary([PASS, PASS]);
    expect(summary).toMatchObject({
      usable_ms: [1000, 1000],
      in_api_ms: 550,
      outside_api_ms: 450,
      before_ms: 100,
      between_ms: 50,
      after_ms: 300,
    });
    expect(summary.calls.map(({ call, chain_ms, after }) => [call, chain_ms, after])).toEqual([
      ["GET /me", 100, "the gesture"],
      ["GET /nodes", 450, "GET /me"],
      ["GET /me #2", 0, "GET /me"],
      ["GET /late", 0, "GET /nodes"],
    ]);
    expect(summary.calls[1]).toMatchObject({ front_ms: [450, 450], wait_ms: [150, 150] });
    expect(median([3, 1, 2, 4])).toBe(2.5);
  });

  it("writes a report that reads back, one call a line", () => {
    const text = ventilationText({ users: 50 }, { alone: { "planning.compared": [PASS] } });
    const read = JSON.parse(text) as { levels: { alone: Record<string, { calls: unknown[] }> } };
    expect(read.levels.alone["planning.compared"]?.calls).toHaveLength(4);
  });
});

describe("the requests the front makes of the API [US-5430]", () => {
  it("keeps those of the API, from their creation to the end of their answer or failure", () => {
    const kept: FrontCall[] = [];
    let now = 10;
    const on = recorder(
      (call) => kept.push(call),
      () => (now += 10),
    );
    const request = { method: "GET", path: "/api/v1/me" };
    const other = { method: "GET", path: "/realms/waterfall" };
    on.create({ request });
    on.create({ request: other });
    on.headers({
      request,
      response: { headers: [Buffer.from("X-Correlation-ID"), Buffer.from("abc")] },
    });
    on.trailers({ request: other });
    on.trailers({ request });
    const broken = { method: "GET", path: "/api/v1/installation" };
    on.create({ request: broken });
    on.error({ request: broken });
    on.error({ request: broken });
    expect(kept).toEqual([
      { method: "GET", path: "/api/v1/me", start: 20, end: 30, correlation: "abc" },
      {
        method: "GET",
        path: "/api/v1/installation",
        start: 40,
        end: 50,
        correlation: "",
        failed: true,
      },
    ]);
  });
});
