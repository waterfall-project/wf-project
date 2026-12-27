// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { randomUUID } from "node:crypto";
import { setTimeout as sleep } from "node:timers/promises";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { updateEstimateLine } from "@/api/actions/nodes";
import type { ApiClient } from "@/api/client";
import { readOrFail } from "@/api/problem";
import {
  componentDigest,
  SESSION_LOST_DIGEST,
  SESSION_REQUIRED_DIGEST,
  SIGN_IN_REFUSED_DIGEST,
  UNREACHABLE_DIGEST,
} from "@/components/system/failure";
import { fakeClient } from "@/test/fixtures";
import { TEST_SETTINGS, type TestRealm, testRealm } from "@/test/identity-provider";
import { type CookieJar, cookieJar, withTestRedis } from "@/test/session";

import { createIdentityProvider, type IdentityProvider, type Send } from "./provider";
import { closeStore, type FrontSession, holdRefresh, openSession, readSession } from "./store";
import {
  bearerOf,
  closeRequestSessions,
  forgottenSessionCookie,
  REFRESH_MARGIN,
  requestBearer,
  SESSION_COOKIE,
  SIGN_IN_REFUSED_COOKIE,
  sessionCookie,
  sessionIdOf,
  signInCookie,
  signInCookieName,
  spentSignInCookie,
} from "./tokens";

const state = vi.hoisted(() => ({
  jar: undefined as CookieJar | undefined,
  provider: undefined as IdentityProvider | undefined,
  client: undefined as ApiClient | undefined,
}));

vi.mock("next/headers", () => ({ cookies: () => Promise.resolve(state.jar) }));
vi.mock("./provider", async (original) => ({
  ...(await original<typeof import("./provider")>()),
  identityProvider: () => state.provider,
}));
vi.mock("@/api/server", () => ({ serverClient: () => state.client }));

withTestRedis();

const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const STRUCTURE = { project_id: "p", revision_id: "r", structure_id: "s" };
const NODE = "n";

let realm: TestRealm;

// A spy of the console a failing test did not restore would blind the next tests to the guard.
afterEach(() => {
  vi.restoreAllMocks();
});

beforeEach(async () => {
  realm = await testRealm();
  state.provider = createIdentityProvider(TEST_SETTINGS, realm.send);
  state.jar = cookieJar();
});

/** The session an identifier names, which the test expects to live. */
async function living(id: string): Promise<FrontSession> {
  const session = await readSession(id);
  if (session === undefined) {
    throw new Error(`no session ${id}`);
  }
  return session;
}

/** The realm, answering a refresh it took only once released, or once its time is up. */
function late(send: Send, released: Promise<unknown>): Send {
  return async (url, init) => {
    const answer = await send(url, init);
    await new Promise((resolve, reject) => {
      void released.then(resolve);
      init.signal?.addEventListener("abort", () => {
        reject(init.signal?.reason as Error);
      });
    });
    return answer;
  };
}

/** The realm out of reach for its tokens: the request to its token endpoint never leaves. */
function down(send: Send): Send {
  const refused = Object.assign(new Error("connect ECONNREFUSED"), { code: "ECONNREFUSED" });
  return (url, init) =>
    url.endsWith("/token")
      ? Promise.reject(new TypeError("fetch failed", { cause: refused }))
      : send(url, init);
}

/**
 * The realm behind a proxy that fails once it has passed a request on: the realm took the refresh
 * token and turned it, and the front receives `fail` instead of the answer.
 */
function failingAfter(send: Send, fail: () => Promise<Response>): Send {
  return async (url, init) => {
    const answer = await send(url, init);
    return url.endsWith("/token") ? fail() : answer;
  };
}

/** The realm failing before it takes a refresh token: its token endpoint answers 500. */
function failingBefore(send: Send): Send {
  return (url, init) =>
    url.endsWith("/token")
      ? Promise.resolve(Response.json({ error: "unknown_error" }, { status: 500 }))
      : send(url, init);
}

/** What a read of a page throws, or nothing when it reads. */
async function failureOfRead(client: ApiClient): Promise<unknown> {
  return readOrFail("listProjects", () => client.GET("/projects")).then(
    () => undefined,
    (error: unknown) => error,
  );
}

const SESSION_REQUIRED = { problem: { code: "SESSION_REQUIRED", status: 401 } } as const;

/** Sign a person in at the realm, open her session, and hold its cookie in the request. */
async function signedIn(subject = randomUUID(), expiresIn = 300_000): Promise<string> {
  const provider = createIdentityProvider(TEST_SETTINGS, realm.send);
  // The verifier and the challenge of RFC 7636, appendix B.
  const challenge = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";
  const address = provider.signInAddress("state", "nonce", challenge);
  const query = realm.signIn(address.toString(), subject);
  const verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
  const opened = await provider.exchange(query, "state", "nonce", verifier);
  if (opened === undefined) {
    throw new Error("the realm refused the sign-in");
  }
  const { lifetime, ...tokens } = opened;
  const id = randomUUID();
  await openSession(id, { ...tokens, expiresAt: Date.now() + expiresIn }, lifetime);
  state.jar = cookieJar({ [SESSION_COOKIE]: id });
  return id;
}

describe("the token of a request", () => {
  it("is the session lost without the cookie of a session, which has the screen lead to the sign-in page [WF-SEC-0020-A] (#2914)", async () => {
    await expect(requestBearer()).rejects.toMatchObject({ digest: SESSION_LOST_DIGEST });
    expect(realm.refreshes).toEqual([]);
  });

  it("is the sign-in refused, the request not leaving, without the cookie of a session while a sign-in refused is remembered: the screen says it, and nothing loops [WF-SEC-0020-A] (#2914)", async () => {
    state.jar = cookieJar({ [SIGN_IN_REFUSED_COOKIE]: "1" });
    await expect(requestBearer()).rejects.toMatchObject({ digest: SIGN_IN_REFUSED_DIGEST });
    // A read of the shell still leaves without a token.
    expect(await requestBearer(true)).toBeUndefined();
    expect(realm.refreshes).toEqual([]);
  });

  it("is none, for a read of the shell, without a cookie, and still the session lost for a cookie that names a session gone [WF-SEC-0020-A] (#2914)", async () => {
    expect(await requestBearer(true)).toBeUndefined();
    state.jar = cookieJar({ [SESSION_COOKIE]: randomUUID() });
    await expect(requestBearer(true)).rejects.toMatchObject({ digest: SESSION_LOST_DIGEST });
  });

  it("is the access token of the session its cookie names, and the session lost once the session lives no more", async () => {
    const id = await signedIn();
    const session = await readSession(id);
    expect(await requestBearer()).toBe(session?.accessToken);
    state.jar = cookieJar({ [SESSION_COOKIE]: randomUUID() });
    await expect(requestBearer()).rejects.toMatchObject({ digest: SESSION_LOST_DIGEST });
    expect(realm.refreshes).toEqual([]);
  });

  it("is refreshed when it expires within thirty seconds, the new tokens kept", async () => {
    const id = await signedIn(randomUUID(), REFRESH_MARGIN - 1000);
    const before = await living(id);
    const token = await requestBearer();
    const after = await living(id);
    expect(realm.refreshes).toEqual([before.refreshToken]);
    expect(token).toBe(after.accessToken);
    expect(after.accessToken).not.toBe(before.accessToken);
    expect(after.refreshToken).not.toBe(before.refreshToken);
    expect(after.expiresAt - Date.now()).toBeGreaterThan(REFRESH_MARGIN);
    expect(after.subject).toBe(before.subject);
  });

  it("is refreshed once for requests made together, which never present the same refresh token twice", async () => {
    const id = await signedIn(randomUUID(), 0);
    const tokens = await Promise.all(Array.from({ length: 5 }, () => requestBearer()));
    const session = await living(id);
    expect(realm.refreshes).toHaveLength(1);
    expect(tokens).toEqual(Array.from({ length: 5 }, () => session.accessToken));
  });

  it("never presents a refresh token twice when the realm answers after its time: the refresh ends before its lock, and the session is lost", async () => {
    const id = await signedIn(randomUUID(), 0);
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    let release: (value?: unknown) => void = () => undefined;
    const released = new Promise((resolve) => {
      release = resolve;
    });
    state.provider = createIdentityProvider(TEST_SETTINGS, late(realm.send, released), 50);
    const timing = { lock: 200, wait: 10 };
    const first = bearerOf(id, timing);
    await sleep(timing.lock + 50);
    const second = bearerOf(id, timing);
    const tokens = await Promise.all([first, second]);
    release();
    expect(tokens).toEqual([undefined, undefined]);
    expect(realm.refreshes).toHaveLength(1);
    expect(await readSession(id)).toBeUndefined();
    // The refresh that ended after its time says so on the console.
    expect(error).toHaveBeenCalledWith(
      "A refresh failed once sent: its session is closed",
      expect.anything(),
    );
    error.mockRestore();
  });

  it("serves the access token while it lives when the realm cannot be reached, and fails as the service out of reach once it has expired", async () => {
    state.provider = createIdentityProvider(TEST_SETTINGS, down(realm.send));
    const id = await signedIn(randomUUID(), 20_000);
    expect(await requestBearer()).toBe((await living(id)).accessToken);
    const expired = await signedIn(randomUUID(), -1000);
    await expect(requestBearer()).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
    expect(await readSession(expired)).toBeDefined();
  });

  it("fails as the cache out of reach, a write refused naming it, when Redis cannot be reached, never as an unexpected error (#861) [WF-EXP-0040-A]", async () => {
    await signedIn();
    const client = fakeClient(
      { "GET /projects": "projects", [LINE]: SESSION_REQUIRED },
      {},
      requestBearer,
    );
    state.client = client;
    // A Redis nobody serves: the connection is refused, and the store says so on the console.
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    await closeStore();
    vi.stubEnv("WATERFALL_REDIS_URL", "redis://127.0.0.1:1/0");
    try {
      const failure = await failureOfRead(client);
      // The screen of failure names the component: the cache.
      expect(failure).toMatchObject({ digest: componentDigest("cache") });
      // The log of the server names Redis, not the API.
      expect((failure as Error).message).toMatch(/Redis/);
      const outcome = await updateEstimateLine(STRUCTURE, NODE, { hours: "15", lock_version: 3 });
      expect(outcome).toMatchObject({
        kind: "refused",
        problem: { code: "COMPONENT_UNAVAILABLE", params: { component: "cache" } },
      });
      expect(client.calls).toEqual([]);
      expect(error).toHaveBeenCalledWith(
        "The sessions of the front cannot reach Redis",
        expect.objectContaining({ code: "ECONNREFUSED" }),
      );
    } finally {
      await closeStore();
      vi.unstubAllEnvs();
      error.mockRestore();
    }
  });

  it("fails naming the variable, never as the service out of reach, when the address of Redis is missing, the session open (#861)", async () => {
    await signedIn();
    const client = fakeClient({ "GET /projects": "projects" }, {}, requestBearer);
    // The session open, the connection to Redis too: the address goes missing all the same.
    vi.stubEnv("WATERFALL_REDIS_URL", "");
    try {
      const failure = await failureOfRead(client);
      expect(failure).toBeInstanceOf(Error);
      expect(failure).not.toMatchObject({ digest: UNREACHABLE_DIGEST });
      expect((failure as Error).message).toMatch(/WATERFALL_REDIS_URL/);
      expect(client.calls).toEqual([]);
    } finally {
      vi.unstubAllEnvs();
    }
  });

  it("fails as a defect, never as the service out of reach, when Redis refuses the password of its address", async () => {
    await signedIn();
    const client = fakeClient({ "GET /projects": "projects" }, {}, requestBearer);
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    // A user the Redis of the tests does not know: it answers WRONGPASS at each attempt.
    const address = new URL(process.env.WATERFALL_TEST_REDIS_URL ?? "");
    Object.assign(address, { username: "nobody", password: "wrong" });
    await closeStore();
    vi.stubEnv("WATERFALL_REDIS_URL", address.href);
    try {
      const failure = await failureOfRead(client);
      expect(failure).toBeInstanceOf(Error);
      expect(failure).not.toMatchObject({ digest: UNREACHABLE_DIGEST });
      expect((failure as Error).message).toMatch(/WRONGPASS/);
      expect(client.calls).toEqual([]);
    } finally {
      await closeStore();
      vi.unstubAllEnvs();
      error.mockRestore();
    }
  });

  it("closes the session when the connection of a refresh is cut once sent: the token the realm turned is never presented again [US-5510] (#687)", async () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const cut = () => Promise.reject(new TypeError("fetch failed"));
    state.provider = createIdentityProvider(TEST_SETTINGS, failingAfter(realm.send, cut));
    const id = await signedIn(randomUUID(), 0);
    await expect(requestBearer()).rejects.toMatchObject({ digest: SESSION_LOST_DIGEST });
    await expect(requestBearer()).rejects.toMatchObject({ digest: SESSION_LOST_DIGEST });
    expect(realm.refreshes).toHaveLength(1);
    expect(await readSession(id)).toBeUndefined();
    // The refresh that failed once sent says so, once: the second read finds the session closed.
    expect(error).toHaveBeenCalledExactlyOnceWith(
      "A refresh failed once sent: its session is closed",
      expect.anything(),
    );
  });

  it("keeps the session when the realm answers a refresh by a server error: the access token serves while it lives, then the request is the service out of reach, and the next one refreshes [US-5510] (#7378)", async () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    state.provider = createIdentityProvider(TEST_SETTINGS, failingBefore(realm.send));
    const alive = await signedIn(randomUUID(), 20_000);
    expect(await requestBearer()).toBe((await living(alive)).accessToken);

    const id = await signedIn(randomUUID(), -1000);
    const before = await living(id);
    await expect(requestBearer()).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
    expect(await living(id)).toEqual(before);
    expect(error).not.toHaveBeenCalledWith(
      "A refresh failed once sent: its session is closed",
      expect.anything(),
    );

    // The realm serves again: the lock was given back, and the next request refreshes at once.
    state.provider = createIdentityProvider(TEST_SETTINGS, realm.send);
    const token = await requestBearer();
    const after = await living(id);
    expect(realm.refreshes).toEqual([before.refreshToken]);
    expect(token).toBe(after.accessToken);
    expect(after.accessToken).not.toBe(before.accessToken);
    expect(after.refreshToken).not.toBe(before.refreshToken);
    expect(after.expiresAt - Date.now()).toBeGreaterThan(REFRESH_MARGIN);
  });

  it("closes the session at the next refresh, which the realm refuses, when it took the refresh token before it answered by a server error [US-5510] (#7378)", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const unavailable = () => Promise.resolve(new Response("", { status: 503 }));
    state.provider = createIdentityProvider(TEST_SETTINGS, failingAfter(realm.send, unavailable));
    const id = await signedIn(randomUUID(), 0);
    const { refreshToken } = await living(id);
    await expect(requestBearer()).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
    expect(await readSession(id)).toBeDefined();

    // The realm serves again, and refuses the token it has taken: `invalid_grant`.
    state.provider = createIdentityProvider(TEST_SETTINGS, realm.send);
    await expect(requestBearer()).rejects.toMatchObject({ digest: SESSION_LOST_DIGEST });
    expect(realm.refreshes).toEqual([refreshToken, refreshToken]);
    expect(await readSession(id)).toBeUndefined();
  });

  it("is the service out of reach, the session kept, when the refresh of another lasts past the wait and the access token has expired [US-5510] (#7378)", async () => {
    const timing = { lock: 50, wait: 10 };
    const id = await signedIn(randomUUID(), -1000);
    expect(await holdRefresh(id, "another", 10_000)).toBe(true);
    await expect(bearerOf(id, timing)).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
    expect(await readSession(id)).toBeDefined();
    expect(realm.refreshes).toEqual([]);
  });

  it("interrupts a write when the session has expired: it does not leave, is not applied, and the screen is told to lead to the sign-in [WF-SEC-0020-A]", async () => {
    const subject = randomUUID();
    const id = await signedIn(subject, 0);
    realm.end(subject);
    const client = fakeClient({ [LINE]: SESSION_REQUIRED }, {}, requestBearer);
    state.client = client;

    // A cell of the grid of the estimate entered: its hours.
    const outcome = await updateEstimateLine(STRUCTURE, NODE, { hours: "15", lock_version: 3 });

    // An outcome the screen says, and never a failure: the screen of failure would lead away at
    // once.
    expect(outcome).toMatchObject({ kind: "signed_out", problem: { code: "SESSION_REQUIRED" } });
    expect(client.calls).toEqual([]);
    expect(await readSession(id)).toBeUndefined();
  });

  it("leads a page to the sign-in at once when its session has expired: the read does not leave, and fails as the session lost [WF-SEC-0020-A]", async () => {
    const subject = randomUUID();
    await signedIn(subject, 0);
    realm.end(subject);
    const client = fakeClient({ "GET /projects": SESSION_REQUIRED }, {}, requestBearer);
    expect(await failureOfRead(client)).toMatchObject({ digest: SESSION_LOST_DIGEST });
    expect(client.calls).toEqual([]);
  });

  it("refuses a write without a session after a sign-in the realm refused as for want of one: it does not leave, and the screen offers the sign-in by a link [WF-SEC-0020-A]", async () => {
    state.jar = cookieJar({ [SIGN_IN_REFUSED_COOKIE]: "1" });
    const client = fakeClient({ [LINE]: SESSION_REQUIRED }, {}, requestBearer);
    state.client = client;
    const outcome = await updateEstimateLine(STRUCTURE, NODE, { hours: "15", lock_version: 3 });
    expect(outcome).toMatchObject({ kind: "signed_out", problem: { code: "SESSION_REQUIRED" } });
    expect(client.calls).toEqual([]);
  });

  it("does not read a cookie of refusal without the prefix __Host-, which a neighbouring subdomain may set: the read leads to the sign-in as for a visitor without a session [WF-SEC-0020-A]", async () => {
    state.jar = cookieJar({ wf_sign_in_refused: "1" });
    const client = fakeClient({ "GET /projects": SESSION_REQUIRED }, {}, requestBearer);
    expect(await failureOfRead(client)).toMatchObject({ digest: SESSION_LOST_DIGEST });
    expect(client.calls).toEqual([]);
  });

  it("says a page refused after a sign-in the realm refused, the read not leaving [WF-SEC-0020-A]", async () => {
    state.jar = cookieJar({ [SIGN_IN_REFUSED_COOKIE]: "1" });
    const client = fakeClient({ "GET /projects": SESSION_REQUIRED }, {}, requestBearer);
    expect(await failureOfRead(client)).toMatchObject({ digest: SIGN_IN_REFUSED_DIGEST });
    expect(client.calls).toEqual([]);
  });

  it("leaves a page on its screen when the API refuses the token of a session that lives: the read fails as refused, and leads nowhere by itself", async () => {
    const id = await signedIn();
    const client = fakeClient({ "GET /projects": SESSION_REQUIRED }, {}, requestBearer);
    expect(await failureOfRead(client)).toMatchObject({ digest: SESSION_REQUIRED_DIGEST });
    const { accessToken } = await living(id);
    expect(client.calls.map((call) => call.authorization)).toEqual([`Bearer ${accessToken}`]);
  });
});

describe("the cookie of the session", () => {
  it.each([
    ["given", sessionCookie("abc")],
    ["forgotten", forgottenSessionCookie()],
  ])(
    "is %s under the prefix __Host-: over HTTPS only, for the whole front, by its host alone, never a neighbouring subdomain (#887)",
    (_, cookie) => {
      const [pair = "", ...attributes] = cookie.split("; ");
      expect(pair.startsWith("__Host-wf_session=")).toBe(true);
      expect(attributes).toEqual(expect.arrayContaining(["Secure", "Path=/", "HttpOnly"]));
      expect(attributes.filter((attribute) => /^domain=/i.test(attribute))).toEqual([]);
    },
  );
});

describe("the cookie that binds a sign-in to its browser", () => {
  it.each([
    ["given", signInCookie("s"), "Max-Age=900"],
    ["spent", spentSignInCookie("s"), "Max-Age=0"],
  ])(
    "is %s under the prefix __Host-, for the whole front, by its host alone: a neighbouring subdomain cannot set one for a return it holds [WF-SEC-0020-A]",
    (_, cookie, age) => {
      const [pair = "", ...attributes] = cookie.split("; ");
      expect(signInCookieName("s")).toBe("__Host-wf_sign_in_s");
      expect(pair.startsWith("__Host-wf_sign_in_s=")).toBe(true);
      expect(attributes).toEqual(["Path=/", "HttpOnly", "Secure", "SameSite=Lax", age]);
    },
  );
});

describe("the session a request to a route holds", () => {
  it.each([
    ["__Host-wf_session=abc", "abc"],
    ["__Host-wf_sign_in_s=1; __Host-wf_session=abc; wf_last_project=p", "abc"],
    ["not_wf_session=abc", undefined],
    // The name it had before its prefix (#887): a cookie of that name is anyone's to set.
    ["wf_session=abc", undefined],
    ["__Host-wf_session=", undefined],
    ["", undefined],
    // As `cookies()` of Next reads it, which arms the ticket: the cookie given twice, at its last.
    ["__Host-wf_session=first; __Host-wf_session=last", "last"],
    // Its value decoded, as `cookies()` gives it.
    ["__Host-wf_session=a%2Fb%3D", "a/b="],
  ])(
    "is read from its cookies as Next reads them, none without the cookie of the session: %j",
    (cookie, id) => {
      const headers: HeadersInit = cookie === "" ? {} : { Cookie: cookie };
      expect(sessionIdOf(new Request("https://front.test/login", { headers }))).toBe(id);
    },
  );
});

describe("closing the sessions of the request", () => {
  it("closes every session of its account, on all its workstations, another account's untouched, its cookie left to the sign-in (#724)", async () => {
    const subject = randomUUID();
    const elsewhere = await signedIn(subject);
    const other = await signedIn();
    const here = await signedIn(subject);
    await closeRequestSessions();
    expect(await readSession(here)).toBeUndefined();
    expect(await readSession(elsewhere)).toBeUndefined();
    expect(await readSession(other)).toBeDefined();
    expect(state.jar?.held.get(SESSION_COOKIE)).toBe(here);
    // Without a session, there is nothing to close.
    await expect(closeRequestSessions()).resolves.toBeUndefined();
  });
});
