// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The client of the API that server components use.
 *
 * The address comes from `WATERFALL_API_ADDRESS`: the fake back in development and in the
 * end-to-end tests, the real service from EP-03. The contract guards its operations by a
 * bearer token, which only the server of Next holds — the browser holds none (WF-ARC-0030):
 * against the service, the access token of the session of the request, found in Redis under its
 * cookie and refreshed when it expires (`src/session/tokens.ts`); `WATERFALL_AUTH=mock` is the
 * mode of the fake back, which grants the session the mock-up starts from: a fixed token
 * (`MOCK_TOKEN`). The mode is refused in a production build, except in the end-to-end
 * harness, which builds the front for production to measure it and says so with
 * `WATERFALL_E2E=1`, and in the public demonstration, which serves the production image against
 * the fake back and says so with `WATERFALL_DEMO=1` (`deploy/compose/compose.demo.yaml`). Nothing
 * else tells the fake back and the real service apart.
 * Only the server of Next imports it (§4.3.1): ESLint refuses it in a client component, and
 * `server-only` fails the build of one.
 */
import "server-only";

import { requestBearer, SessionLost } from "@/session/tokens";

import { type ApiClient, type Connections, createApiClient } from "./client";

/** The address used when none is configured: the fake back of `make mock`. */
export const DEFAULT_ADDRESS = "http://localhost:4010";

/** The token the server of Next sends in the mock mode: it opens nothing, it holds no secret. */
export const MOCK_TOKEN = "waterfall-mock-token";

/** Whether the fake back stands for the authentication (`WATERFALL_AUTH=mock`). */
export function isMockAuthentication(): boolean {
  const mode = process.env.WATERFALL_AUTH;
  if (mode === undefined || mode === "") {
    return false;
  }
  if (mode !== "mock") {
    throw new Error(`WATERFALL_AUTH must be "mock", or unset: ${mode}`);
  }
  if (
    process.env.NODE_ENV === "production" &&
    process.env.WATERFALL_E2E !== "1" &&
    process.env.WATERFALL_DEMO !== "1"
  ) {
    throw new Error("WATERFALL_AUTH=mock is refused in production");
  }
  return true;
}

/** The variable that says how the connections to the API are held (`Connections`). */
export const API_CONNECTIONS = "WATERFALL_API_CONNECTIONS";

/**
 * How the connections to the API are held, as configured: `closed` in the end-to-end harness alone
 * (`playwright.config.ts`, `Connections`); unset, empty or `kept`, kept alive. Anything else — a
 * typing error, `close` — is refused: the server of the front does not start with it
 * (`src/startup.ts`), rather than answer every request with an error.
 */
export function apiConnections(): Connections {
  const named = process.env[API_CONNECTIONS];
  if (named === undefined || named === "" || named === "kept") {
    return "kept";
  }
  if (named !== "closed") {
    throw new Error(`${API_CONNECTIONS} must be "kept" or "closed", or unset: ${named}`);
  }
  return "closed";
}

/** Where the API is, and how its connections are held, as configured. */
function apiAt(): { readonly address: string; readonly connections: Connections } {
  return {
    address: process.env.WATERFALL_API_ADDRESS ?? DEFAULT_ADDRESS,
    connections: apiConnections(),
  };
}

/**
 * Make a client of the API at the configured address: the one place that carries the token of
 * the session to the API. Without a session cookie a request does not leave (`SessionLost`, which
 * leads the screen to the sign-in page, #2914); the reads of the shell, which every page makes
 * and which must render without a session — the account of the layout, the installation that
 * decides the language —, ask for `session: "optional"`: they leave without a token, as the API
 * answers them (a 401, or the public data), so that the page of a platform out of reach
 * (`/login/unavailable`) is shown, never led to the sign-in page, which would loop (#687).
 */
export function serverClient(
  options: { readonly session?: "optional"; readonly readsSession?: true } = {},
): ApiClient {
  const optional = options.session === "optional";
  return createApiClient({
    ...apiAt(),
    bearer: isMockAuthentication()
      ? () => MOCK_TOKEN
      : () => bearerOf(optional, options.readsSession === true),
  });
}

/**
 * The token of the request, or `SessionLost` — which, for a read of a screen that finds the session
 * lost, leads the screen being rendered to the sign-in page by a redirect, as its layout does, and
 * not by the error of its own read (`leadLostSessionOfRender`, #7063): the layout reads the
 * installation, without the session, beside the account, and its own error may reach Next first.
 * The read of the account itself, `readsSession`, is the one that tells the layout, which would
 * wait for itself.
 */
async function bearerOf(optional: boolean, readsSession: boolean): Promise<string | undefined> {
  try {
    return await requestBearer(optional);
  } catch (error) {
    if (error instanceof SessionLost && !readsSession) {
      // Loaded here: the module of the session reads the API with this one.
      await (await import("@/session/request")).leadLostSessionOfRender();
    }
    throw error;
  }
}

/**
 * Make a client of the API that carries a token the server of Next has just obtained, outside any
 * session of the front: the sign-out of a session the front lost, whose silent sign-in gives the
 * token that closes the sessions of the account (#689). Kept nowhere.
 */
export function tokenClient(token: string): ApiClient {
  return createApiClient({ ...apiAt(), bearer: () => token });
}

/**
 * Make a client of the API that carries no token: for the public operations alone — the probe that
 * says the maintenance of a restoration (`getLiveness`), asked while the sessions are closed
 * (#604).
 */
export function publicClient(): ApiClient {
  return createApiClient(apiAt());
}
