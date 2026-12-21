// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it, vi } from "vitest";

import { type ApiClient, createApiClient } from "@/api/client";
import { ACCOUNT_REFUSALS } from "@/api/problem-kind";
import { example, fakeClient } from "@/test/fixtures";

import { readAtOf, requestSession, requestSessionState } from "./request";

const server = vi.hoisted(() => ({ client: undefined as ApiClient | undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

const UNAUTHORIZED = { problem: { code: "SESSION_REQUIRED", status: 401 } } as const;

describe("the session of a request", () => {
  it("holds the account, its preferences, and the permissions the API evaluated", async () => {
    server.client = fakeClient({ "GET /me": "me_dark" });
    const session = await requestSession();
    expect(session?.display_preferences?.theme).toBe("dark");
    expect(session?.permissions).toContain("system_status.read");
  });

  it("dates the reading of the account before the API is asked [US-4820]", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    try {
      const before = Date.now();
      // The API takes its time: the clock moves while it answers.
      server.client = createApiClient({
        address: "http://slow.invalid",
        fetch: () => {
          vi.setSystemTime(before + 5000);
          return Promise.resolve(Response.json(example("me")));
        },
      });
      expect(readAtOf(await requestSession())).toBe(before);
      expect(Date.now()).toBe(before + 5000);
    } finally {
      vi.useRealTimers();
    }
    expect(readAtOf(undefined)).toBeUndefined();
  });

  it("is none without a session", async () => {
    server.client = fakeClient({ "GET /me": UNAUTHORIZED });
    expect(await requestSession()).toBeUndefined();
  });

  it("is none when the API cannot be reached", async () => {
    server.client = createApiClient({
      address: "http://unreachable.invalid",
      fetch: () => Promise.reject(new TypeError("fetch failed")),
    });
    expect(await requestSession()).toBeUndefined();
  });

  it("tells a session the API says is none from one that cannot be read", async () => {
    server.client = fakeClient({ "GET /me": UNAUTHORIZED });
    expect(await requestSessionState()).toEqual({ kind: "signed_out" });
    server.client = createApiClient({
      address: "http://unreachable.invalid",
      fetch: () => Promise.reject(new TypeError("fetch failed")),
    });
    expect(await requestSessionState()).toEqual({ kind: "unreadable" });
    server.client = createApiClient({
      address: "http://gateway.invalid",
      fetch: () => Promise.resolve(new Response("<html>Bad gateway</html>", { status: 502 })),
    });
    expect(await requestSessionState()).toEqual({ kind: "unreadable" });
    server.client = fakeClient({ "GET /me": "me" });
    expect(await requestSessionState()).toMatchObject({ kind: "open" });
  });

  it.each(Object.entries(ACCOUNT_REFUSALS))(
    "tells an account refused (%s) from a session that is none: the screen says it, no sign-in leads back [WF-ADM-0060-A]",
    async (code, kind) => {
      // Every code of the list of the refusals of an account, never two written again here (#1005).
      server.client = fakeClient({
        "GET /me": { problem: { code: code as keyof typeof ACCOUNT_REFUSALS, status: 401 } },
      });
      expect(await requestSessionState()).toEqual({ kind });
      expect(await requestSession()).toBeUndefined();
      server.client = createApiClient({
        address: "http://proxy.invalid",
        fetch: () => Promise.resolve(new Response("<html>Unauthorized</html>", { status: 401 })),
      });
      expect(await requestSessionState()).toEqual({ kind: "signed_out" });
    },
  );

  it("tells a session closed, whose sign-in asks for the identifiers again, from one that expired (#855) [WF-SEC-0020-A]", async () => {
    server.client = fakeClient({
      "GET /me": { problem: { code: "SESSION_REVOKED", status: 401 } },
    });
    expect(await requestSessionState()).toEqual({ kind: "revoked" });
    server.client = fakeClient({
      "GET /me": { problem: { code: "SESSION_EXPIRED", status: 401 } },
    });
    expect(await requestSessionState()).toEqual({ kind: "signed_out" });
  });

  it("lets a defect through rather than take it for an API out of reach", async () => {
    server.client = fakeClient({});
    await expect(requestSession()).rejects.toThrow("fakeClient: no answer for GET /me");
  });
});
