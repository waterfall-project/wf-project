// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { afterEach, describe, expect, it, vi } from "vitest";

import { TEST_SETTINGS } from "@/test/identity-provider";

import { createIdentityProvider, identityProvider, RealmUnreachable, type Send } from "./provider";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

/** A token endpoint that answers every refresh with one body, at one status. */
function answering(body: Record<string, unknown>, status = 200): Send {
  return () => Promise.resolve(Response.json(body, { status }));
}

/** A token endpoint that answers every request with a body as it is, or none. */
function raw(
  body: string | null,
  status: number,
  type = "text/plain",
  headers: Record<string, string> = {},
): Send {
  return () =>
    Promise.resolve(new Response(body, { status, headers: { "Content-Type": type, ...headers } }));
}

/** A connection cut once made: the request may have arrived. */
const CUT = Object.assign(new Error("read ECONNRESET"), { code: "ECONNRESET" });

const TOKENS = { access_token: "a", refresh_token: "r", token_type: "Bearer", expires_in: 300 };

describe("the identity provider", () => {
  it("is the realm the environment names, which the browser signs in at, coming back to the front", () => {
    vi.stubEnv("WATERFALL_KEYCLOAK_ADDRESS", "https://sso.example/auth");
    vi.stubEnv("WATERFALL_KEYCLOAK_BACKCHANNEL", "https://keycloak:8443/auth");
    vi.stubEnv("WATERFALL_FRONT_ADDRESS", "https://waterfall.example");
    vi.stubEnv("WATERFALL_FRONT_CLIENT_SECRET", "secret");
    const address = identityProvider().signInAddress("s", "n", "c");
    expect(`${address.origin}${address.pathname}`).toBe(
      "https://sso.example/auth/realms/waterfall/protocol/openid-connect/auth",
    );
    expect(address.searchParams.get("redirect_uri")).toBe(
      "https://waterfall.example/auth/callback",
    );
    expect(identityProvider()).toBe(identityProvider());
  });

  it("keeps a session as long as the access token when the realm does not say how long it lives", async () => {
    const tokens = await createIdentityProvider(TEST_SETTINGS, answering(TOKENS)).refresh("r0");
    expect(tokens).toMatchObject({ accessToken: "a", refreshToken: "r", lifetime: 300 });
  });

  it.each([
    ["answers without a refresh token", answering({ ...TOKENS, refresh_token: undefined })],
    ["answers a page instead of tokens", raw("<html></html>", 200, "text/html")],
    ["refuses the token", answering({ error: "invalid_grant" }, 400)],
    ["refuses the client", answering({ error: "unauthorized_client" }, 401)],
    ["refuses by a challenge", raw("", 401, "text/plain", { "WWW-Authenticate": "Basic" })],
    ["refuses without a word", raw(null, 499)],
    ["cuts the connection", () => Promise.reject(new TypeError("fetch failed", { cause: CUT }))],
  ])(
    "closes the session when the realm %s: the token sent may have been taken, and is not presented again [US-5510] (#687)",
    async (_, send) => {
      vi.spyOn(console, "error").mockReturnValue();
      await expect(createIdentityProvider(TEST_SETTINGS, send).refresh("r0")).resolves.toBe(
        undefined,
      );
    },
  );

  it.each([
    ["an error of OAuth", answering({ error: "unknown_error" }, 500)],
    // The body of a refusal: the status decides, not the body.
    ["the body of a refusal", answering({ error: "invalid_grant" }, 503)],
    ["a body of JSON without an error", answering({ message: "no database" }, 500)],
    ["JSON cut short", raw('{"error":', 500, "application/json")],
    ["the page of a proxy", raw("<html>Bad Gateway</html>", 502, "text/html")],
    ["no body", raw(null, 504)],
    ["a challenge", raw("", 503, "text/plain", { "WWW-Authenticate": 'Basic realm="proxy"' })],
  ])(
    "keeps the session when a refresh is answered by a server error, %s, and says so on the console [US-5510] (#7378)",
    async (_, send) => {
      const error = vi.spyOn(console, "error").mockReturnValue();
      await expect(
        createIdentityProvider(TEST_SETTINGS, send).refresh("r0"),
      ).rejects.toBeInstanceOf(RealmUnreachable);
      expect(error).toHaveBeenCalledExactlyOnceWith(
        "The realm answered a refresh by a server error: its session is kept",
        expect.anything(),
      );
    },
  );

  it.each([
    "ECONNREFUSED",
    "ENETDOWN",
    "EHOSTDOWN",
    "UND_ERR_CONNECT_TIMEOUT",
    "UNABLE_TO_VERIFY_LEAF_SIGNATURE",
    "CERT_HAS_EXPIRED",
    "DEPTH_ZERO_SELF_SIGNED_CERT",
    "SELF_SIGNED_CERT_IN_CHAIN",
  ])(
    "says the realm out of reach when a refresh could not leave, rather than close the session: %s",
    async (code) => {
      const failed = Object.assign(new Error(code), { code });
      const send: Send = () => Promise.reject(new TypeError("fetch failed", { cause: failed }));
      const provider = createIdentityProvider(TEST_SETTINGS, send);
      await expect(provider.refresh("r0")).rejects.toBeInstanceOf(RealmUnreachable);
    },
  );

  it("says the realm out of reach when the code of a sign-in cannot be exchanged", async () => {
    const send: Send = () => Promise.reject(new TypeError("fetch failed"));
    const provider = createIdentityProvider(TEST_SETTINGS, send);
    const exchange = provider.exchange("?code=c&state=s", "s", "n", "v");
    await expect(exchange).rejects.toBeInstanceOf(RealmUnreachable);
  });

  it.each([
    // Read as a refusal before (#7458): the status decides, not the body.
    ["an error of OAuth", answering({ error: "unknown_error" }, 500)],
    ["the body of a refusal", answering({ error: "invalid_grant" }, 503)],
    ["the page of a proxy", raw("<html>Bad Gateway</html>", 502, "text/html")],
    ["no body", raw(null, 504)],
    ["a challenge", raw("", 503, "text/plain", { "WWW-Authenticate": 'Basic realm="proxy"' })],
  ])(
    "says the realm out of reach when the exchange of a code is answered by a server error, %s [US-5640] (#7458)",
    async (_, send) => {
      const provider = createIdentityProvider(TEST_SETTINGS, send);
      await expect(provider.exchange("?code=c&state=s", "s", "n", "v")).rejects.toBeInstanceOf(
        RealmUnreachable,
      );
    },
  );

  it("keeps a code the realm refuses (4xx) a refusal, and another answer of a client error an error, neither the realm out of reach [US-5640] (#7458)", async () => {
    const exchange = (send: Send) =>
      createIdentityProvider(TEST_SETTINGS, send).exchange("?code=c&state=s", "s", "n", "v");
    await expect(exchange(answering({ error: "invalid_grant" }, 400))).resolves.toBeUndefined();
    await expect(exchange(answering({ error: "invalid_client" }, 401))).resolves.toBeUndefined();
    const failure: unknown = await exchange(raw(null, 499)).catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(Error);
    expect(failure).not.toBeInstanceOf(RealmUnreachable);
  });

  it("asks the realm for a silent sign-in, which shows no page (#689), or for one that asks for the identifiers again (#855)", () => {
    const provider = createIdentityProvider(TEST_SETTINGS);
    expect(provider.signInAddress("s", "n", "c", "none").searchParams.get("prompt")).toBe("none");
    expect(provider.signInAddress("s", "n", "c", "login").searchParams.get("prompt")).toBe("login");
    expect(provider.signInAddress("s", "n", "c").searchParams.has("prompt")).toBe(false);
  });

  it("fails a logout when the keys of the realm are out of reach, rather than refuse it", async () => {
    const send: Send = () => Promise.reject(new TypeError("fetch failed"));
    const provider = createIdentityProvider(TEST_SETTINGS, send);
    const token = "eyJhbGciOiJSUzI1NiIsImtpZCI6InJlYWxtIn0.eyJzdWIiOiJjIn0.c2ln";
    await expect(provider.loggedOut(token)).rejects.toThrow("fetch failed");
  });

  it("speaks to the realm over HTTPS only", () => {
    const clear = { ...TEST_SETTINGS, realmAddress: "http://localhost:8080/auth/realms/waterfall" };
    expect(() => createIdentityProvider(clear).signInAddress("s", "n", "c")).toThrow("HTTPS");
  });
});
