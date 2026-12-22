// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { API_PREFIX } from "./client";
import {
  API_CONNECTIONS,
  DEFAULT_ADDRESS,
  isMockAuthentication,
  MOCK_TOKEN,
  publicClient,
  serverClient,
  tokenClient,
} from "./server";

// A request that leaves without a token: whether it leaves at all, and with which token, is the
// session's to say, which src/session/tokens.test.ts tries, against Redis.
const session = vi.hoisted(() => ({
  lost: false,
  led: 0,
  SessionLost: class SessionLost extends Error {},
}));

vi.mock("@/session/tokens", () => ({
  SessionLost: session.SessionLost,
  requestBearer: () =>
    session.lost ? Promise.reject(new session.SessionLost()) : Promise.resolve(undefined),
}));

vi.mock("@/session/request", () => ({
  leadLostSessionOfRender: () => {
    session.led += 1;
    return Promise.resolve();
  },
}));

/** Stub the platform's fetch, which the server client uses: the addresses it is asked for. */
function stubFetch(authorizations: (string | null)[] = []): string[] {
  const urls: string[] = [];
  vi.stubGlobal("fetch", (request: Request) => {
    urls.push(request.url);
    authorizations.push(request.headers.get("Authorization"));
    return Promise.resolve(Response.json({ status: "ok" }));
  });
  return urls;
}

beforeEach(() => {
  session.lost = false;
  session.led = 0;
  vi.stubEnv("WATERFALL_AUTH", undefined);
  vi.stubEnv("WATERFALL_E2E", undefined);
  vi.stubEnv("WATERFALL_DEMO", undefined);
  vi.stubEnv("WATERFALL_API_CONNECTIONS", undefined);
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("serverClient", () => {
  it("has a read that needs the session, which finds it lost, lead its screen to the sign-in page, as its layout does (#7063) [WF-SEC-0020-A]", async () => {
    session.lost = true;
    vi.stubEnv("WATERFALL_API_ADDRESS", "http://mock:4010");
    stubFetch();
    await expect(serverClient().GET("/health")).rejects.toBeInstanceOf(session.SessionLost);
    expect(session.led).toBe(1);
  });

  it("has the read of the shell, the installation, lead it as well, whose layout reads it beside the account (#7063) [WF-SEC-0020-A]", async () => {
    session.lost = true;
    vi.stubEnv("WATERFALL_API_ADDRESS", "http://mock:4010");
    stubFetch();
    await expect(serverClient({ session: "optional" }).GET("/health")).rejects.toBeInstanceOf(
      session.SessionLost,
    );
    expect(session.led).toBe(1);
  });

  it("leaves the read of the account itself, which tells the layout, to say the session lost itself (#7063) [WF-SEC-0020-A]", async () => {
    session.lost = true;
    vi.stubEnv("WATERFALL_API_ADDRESS", "http://mock:4010");
    stubFetch();
    await expect(
      serverClient({ session: "optional", readsSession: true }).GET("/health"),
    ).rejects.toBeInstanceOf(session.SessionLost);
    expect(session.led).toBe(0);
  });

  it("calls the fake back of make mock when no address is configured", async () => {
    vi.stubEnv("WATERFALL_API_ADDRESS", undefined);
    const urls = stubFetch();
    const { data } = await serverClient().GET("/health");
    expect(DEFAULT_ADDRESS).toBe("http://localhost:4010");
    expect(urls).toEqual([`http://localhost:4010${API_PREFIX}/health`]);
    expect(data).toEqual({ status: "ok" });
  });

  it("calls the API at the configured address, read each time a client is made", async () => {
    const urls = stubFetch();
    vi.stubEnv("WATERFALL_API_ADDRESS", "http://mock:4010");
    await serverClient().GET("/health");
    vi.stubEnv("WATERFALL_API_ADDRESS", "https://api.example");
    await serverClient().GET("/health");
    expect(urls).toEqual([
      `http://mock:4010${API_PREFIX}/health`,
      `https://api.example${API_PREFIX}/health`,
    ]);
  });
});

describe("the connections to the API (#1145)", () => {
  /** The `Connection` header each client of the server sends, as the environment configures it. */
  async function connectionHeaders(): Promise<(string | null)[]> {
    const headers: (string | null)[] = [];
    vi.stubGlobal("fetch", (request: Request) => {
      headers.push(request.headers.get("Connection"));
      return Promise.resolve(Response.json({ status: "ok" }));
    });
    await serverClient().GET("/health");
    await tokenClient("t0k").GET("/health");
    await publicClient().GET("/health");
    return headers;
  }

  it("are kept alive unless the environment says otherwise", async () => {
    expect(await connectionHeaders()).toEqual([null, null, null]);
    vi.stubEnv("WATERFALL_API_CONNECTIONS", "kept");
    expect(await connectionHeaders()).toEqual([null, null, null]);
  });

  it("are each closed once answered when the harness says so, by every client", async () => {
    vi.stubEnv("WATERFALL_API_CONNECTIONS", "closed");
    expect(await connectionHeaders()).toEqual(["close", "close", "close"]);
  });

  it("refuses any other way of holding them", () => {
    vi.stubEnv("WATERFALL_API_CONNECTIONS", "close");
    expect(() => serverClient()).toThrow('WATERFALL_API_CONNECTIONS must be "kept" or "closed"');
  });

  it("are never closed by the deployment: no file of deploy/ nor the image of the front names the variable", () => {
    const repository = join(import.meta.dirname, "../../..");
    const deploy = join(repository, "deploy");
    const files = [
      ...readdirSync(deploy, { recursive: true, encoding: "utf8" }).map((file) =>
        join(deploy, file),
      ),
      join(repository, "frontend/Dockerfile"),
    ].filter((file) => statSync(file).isFile());
    expect(files).toContain(join(deploy, "compose/compose.prod.yaml"));
    expect(files).toContain(join(deploy, "compose/production.env.example"));
    const naming = files.filter((file) => readFileSync(file, "utf8").includes(API_CONNECTIONS));
    expect(naming).toEqual([]);
  });
});

describe("the mock authentication", () => {
  it("sends the fixed token of the fake back, and that of the session without the mode — none without one", async () => {
    const sent: (string | null)[] = [];
    stubFetch(sent);
    vi.stubEnv("WATERFALL_AUTH", undefined);
    await serverClient().GET("/health");
    vi.stubEnv("WATERFALL_AUTH", "mock");
    await serverClient().GET("/health");
    expect(sent).toEqual([null, `Bearer ${MOCK_TOKEN}`]);
  });

  it("is refused in production, except for the end-to-end harness and the demonstration", () => {
    vi.stubEnv("WATERFALL_AUTH", "mock");
    vi.stubEnv("NODE_ENV", "production");
    expect(() => isMockAuthentication()).toThrow("refused in production");
    vi.stubEnv("WATERFALL_E2E", "1");
    expect(isMockAuthentication()).toBe(true);
    vi.stubEnv("WATERFALL_E2E", undefined);
    vi.stubEnv("WATERFALL_DEMO", "1");
    expect(isMockAuthentication()).toBe(true);
    vi.stubEnv("WATERFALL_DEMO", "true");
    expect(() => isMockAuthentication()).toThrow("refused in production");
  });

  it("refuses a mode that is not mock", () => {
    vi.stubEnv("WATERFALL_AUTH", "oidc");
    expect(() => isMockAuthentication()).toThrow('must be "mock"');
  });
});

describe("the module of the server client", () => {
  afterEach(() => {
    vi.doMock("server-only", () => ({}));
    vi.resetModules();
  });

  it("refuses to load outside the server of Next", async () => {
    vi.doUnmock("server-only");
    vi.resetModules();
    await expect(import("./server")).rejects.toThrow("Client Component");
  });
});
