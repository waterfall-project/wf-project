// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The token a request of the front carries to the API (US-0350, WF-ARC-0030): the browser holds
 * no token, only the opaque identifier of its session in the cookie `__Host-wf_session`; the
 * server of Next finds the tokens under it in Redis, and refreshes the access token when it expires
 * within thirty seconds — under the lock of the session, so that two requests never present the
 * same refresh token together. A refresh the realm answers by a server error keeps the session, and
 * the next request tries again (#7378).
 *
 * When the session its cookie names lives no more — closed by the back channel, its refresh
 * refused by the realm, or over —, the request does not leave: it fails with `SessionLost`. A read
 * of a page leads to the sign-in page at once, without a click — the screen of failure does it —;
 * a write is not applied, and its screen says so before it leads there (`decode`,
 * `src/api/problem.ts`). A request without the cookie does not leave either: its screen leads to
 * the sign-in page at once — unless the realm has just refused a sign-in, which comes back without
 * the cookie and would loop: the request fails with `SignInRefused`, and its screen says the
 * refusal and offers the sign-in page, going nowhere by itself.
 *
 * The cookies of the browser are made here too: the identifier of its session, and the cookie
 * that binds a sign-in under way to the browser that asked for it.
 */
import "server-only";

import { randomUUID } from "node:crypto";
import { setTimeout as sleep } from "node:timers/promises";

import { cookies } from "next/headers";
import { NextRequest } from "next/server";

import { ComponentUnreachable, Unreachable } from "@/api/client";
import { SESSION_LOST_DIGEST, SIGN_IN_REFUSED_DIGEST } from "@/components/system/failure";

import { identityProvider, RealmUnreachable, REFRESH_TIMEOUT, type Tokens } from "./provider";
import {
  armSignOut,
  type FrontSession,
  forgetAccount,
  forgetSession,
  holdRefresh,
  readSession,
  releaseRefresh,
  renewSession,
  SIGN_IN_LIFETIME,
  StoreUnreachable,
} from "./store";

/**
 * The cookie that holds the identifier of the session of the front: nothing else. Its prefix has
 * the browser take it only sent over HTTPS, for the whole front and from this host alone (#887):
 * a neighbouring subdomain cannot set one of its own, under a longer path, that `/login` would read
 * first — and arm a sign-out for. A browser takes it from `http://localhost` too, as any `Secure`
 * cookie, which the paths and the workstation are served on.
 */
export const SESSION_COOKIE = "__Host-wf_session";

const SESSION_ATTRIBUTES = "Path=/; HttpOnly; Secure; SameSite=Lax";

/**
 * The cookie that opens a session: its identifier, out of reach of the scripts of the page, sent
 * over HTTPS only, for the whole front, from this host alone — no `Domain`, which its prefix
 * forbids —, and on a navigation from another site but never with its requests. No expiry: Redis
 * says how long the session lives.
 */
export function sessionCookie(id: string): string {
  return `${SESSION_COOKIE}=${id}; ${SESSION_ATTRIBUTES}`;
}

/** The cookie that forgets the identifier of a session: a sign-in refused leaves none behind. */
export function forgottenSessionCookie(): string {
  return `${SESSION_COOKIE}=; ${SESSION_ATTRIBUTES}; Max-Age=0`;
}

/**
 * The cookie that says a sign-in was refused by the realm a moment ago (#2914). Under the prefix
 * `__Host-`: a neighbouring subdomain cannot set one.
 */
export const SIGN_IN_REFUSED_COOKIE = "__Host-wf_sign_in_refused";

/** How long a refused sign-in is remembered, in seconds: a few minutes, no more. */
export const SIGN_IN_REFUSED_LIFETIME = 5 * 60;

const SIGN_IN_REFUSED_ATTRIBUTES = "Path=/; HttpOnly; Secure; SameSite=Lax";

/**
 * The cookie the return of a sign-in the realm refused gives the browser (WF-SEC-0020, #2914):
 * while it lives, a screen opened without a session does not lead to the sign-in page by itself,
 * which would refuse again and loop, but says the refusal and offers it by a link (US-5040). Short,
 * so that the next visit leads there again.
 */
export function signInRefusedCookie(): string {
  return `${SIGN_IN_REFUSED_COOKIE}=1; ${SIGN_IN_REFUSED_ATTRIBUTES}; Max-Age=${String(SIGN_IN_REFUSED_LIFETIME)}`;
}

/** The cookie that forgets a refused sign-in: a sign-in that succeeds clears it. */
export function forgottenSignInRefusedCookie(): string {
  return `${SIGN_IN_REFUSED_COOKIE}=; ${SIGN_IN_REFUSED_ATTRIBUTES}; Max-Age=0`;
}

/**
 * The cookie that binds a sign-in under way to the browser that asked for it, one per state, so
 * that two tabs may sign in together: only the browser that went to `/login` may open the session
 * of its return — a return brought to another browser opens none (RFC 9700, §4.7). It lives as
 * long as the sign-in may take. Its prefix, as that of the session (#887), has the browser take it
 * from this host alone, over HTTPS and for the whole front: a neighbouring subdomain cannot set one
 * of its own for the state of a return it holds, and bring the browser there to open its session —
 * a sign-in of its own account (US-5040). The prefix demands `Path=/`: the cookie goes to every
 * route of the front while the sign-in is under way, fifteen minutes at most.
 */
export function signInCookieName(state: string): string {
  return `__Host-wf_sign_in_${state}`;
}

const SIGN_IN_ATTRIBUTES = "Path=/; HttpOnly; Secure; SameSite=Lax";

/** The cookie `/login` gives the browser for a sign-in under way. */
export function signInCookie(state: string): string {
  return `${signInCookieName(state)}=1; ${SIGN_IN_ATTRIBUTES}; Max-Age=${String(SIGN_IN_LIFETIME)}`;
}

/** The cookie the return of a sign-in gives back, to forget the one `/login` gave. */
export function spentSignInCookie(state: string): string {
  return `${signInCookieName(state)}=; ${SIGN_IN_ATTRIBUTES}; Max-Age=0`;
}

/** Whether the request holds the cookie of the sign-in of a state: it went to `/login` for it. */
export async function holdsSignIn(state: string): Promise<boolean> {
  return (await cookies()).get(signInCookieName(state)) !== undefined;
}

/**
 * The session the cookie of the request names lives no more — closed by the back channel, its
 * refresh refused, or over —, and the request does not leave for the API. Its digest, the one
 * thing of it Next forwards, has the screen of failure lead to the sign-in page at once: it cannot
 * loop, since the session a sign-in opens lives, and one it refuses leaves a short cookie that
 * keeps the next screen from leading there (`signInRefusedCookie`, #2914; `SignInRefused`). A token
 * that lives and that the API refuses is another failure, `SignedOut` (`src/api/problem.ts`),
 * whose screen leads to the sign-in page by a link only.
 */
export class SessionLost extends Error {
  readonly digest = SESSION_LOST_DIGEST;

  /** The session of the request lost: nothing more to say of it. */
  constructor() {
    super("the request holds no session that lives");
    this.name = "SessionLost";
  }
}

/**
 * The request holds no cookie of a session, and the realm has just refused a sign-in of this
 * browser (`signInRefusedCookie`): the request does not leave — the API would refuse it for want
 * of a session —, and its digest has the screen say that the identity provider refused the
 * sign-in and offer it again by a link, never leading there by itself, which would loop
 * (WF-SEC-0020-A, US-5040). An action is refused as for want of a session (`decodeOrLost`).
 */
export class SignInRefused extends Error {
  readonly digest = SIGN_IN_REFUSED_DIGEST;

  /** The sign-in refused a moment ago: nothing more to say of it. */
  constructor() {
    super("the request holds no session, the realm having refused the sign-in");
    this.name = "SignInRefused";
  }
}

/** Whether the realm refused a sign-in of the browser of the request a moment ago. */
export async function isSignInRefused(): Promise<boolean> {
  return (await cookies()).get(SIGN_IN_REFUSED_COOKIE) !== undefined;
}

/** How long before its expiry an access token is refreshed, in milliseconds. */
export const REFRESH_MARGIN = 30_000;

/** How a request waits on the refresh of a session, in milliseconds. */
export interface RefreshTiming {
  /** How long the lock of a refresh is held at most, and waited for. */
  readonly lock: number;
  /** How often a request waiting for the refresh of another looks again. */
  readonly wait: number;
}

/**
 * The lock lives twice as long as a request to the realm may take: a refresh ends, answered or
 * not, before another request may take the lock and present the same refresh token.
 */
const REFRESH_TIMING: RefreshTiming = { lock: 2 * REFRESH_TIMEOUT, wait: 50 };

/** Whether the access token of a session is good for thirty seconds more. */
function fresh(session: FrontSession): boolean {
  return session.expiresAt - Date.now() > REFRESH_MARGIN;
}

/**
 * The access token of a session that could not be refreshed, while it lives; the request is then
 * the service out of reach, as its screen says, and the session stays (#687).
 */
function unrefreshed(session: FrontSession, cause?: unknown): string {
  if (session.expiresAt > Date.now()) {
    return session.accessToken;
  }
  throw new Unreachable(cause, "the session of the front cannot be refreshed by the realm");
}

/**
 * Refresh a session under its lock, held by `holder`: the session as it is then, its access token.
 */
async function renew(id: string, holder: string): Promise<string | undefined> {
  try {
    // Read again under the lock: the refresh of another may have ended just before.
    const session = await readSession(id);
    if (session === undefined || fresh(session)) {
      return session?.accessToken;
    }
    let tokens: Tokens | undefined;
    try {
      tokens = await identityProvider().refresh(session.refreshToken);
    } catch (error) {
      if (!(error instanceof RealmUnreachable)) {
        throw error;
      }
      // The realm out of reach, or answering by a server error, closes no session. The lock given
      // back, the next request presents the same refresh token: had the realm taken it before it
      // failed, it refuses it then, which closes the session (#7378).
      return unrefreshed(session, error);
    }
    if (tokens === undefined) {
      await forgetSession(id);
      return undefined;
    }
    const { lifetime, ...renewed } = tokens;
    await renewSession(id, { ...renewed, subject: session.subject }, lifetime);
    return tokens.accessToken;
  } finally {
    await releaseRefresh(id, holder);
  }
}

/**
 * The access token of a session, refreshed when it expires within thirty seconds; none when the
 * session does not live. A request that finds the refresh under way waits for it, as long as the
 * lock lives at most, then carries the token it has while it lives.
 */
export async function bearerOf(
  id: string,
  timing: RefreshTiming = REFRESH_TIMING,
): Promise<string | undefined> {
  const holder = randomUUID();
  const deadline = Date.now() + timing.lock;
  for (;;) {
    const session = await readSession(id);
    if (session === undefined || fresh(session)) {
      return session?.accessToken;
    }
    if (await holdRefresh(id, holder, timing.lock)) {
      return renew(id, holder);
    }
    if (Date.now() >= deadline) {
      return unrefreshed(session);
    }
    await sleep(timing.wait);
  }
}

/** The identifier of the session of the request, as its cookie names it. */
async function requestSessionId(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

/**
 * The identifier of the session a request to a route of the front holds in its cookie, if any, read
 * from its header as `cookies()` reads it — by the class of Next behind it, the cookie given twice
 * taken at its last, its value decoded —, so that `/login` finds the identifier the ticket was
 * armed for (`armRequestSignOut`). The request Next hands a route is of its own class, which a
 * `NextRequest` made of it does not take: one is made of its address and its headers alone, whose
 * cookies Next reads by that same class.
 */
export function sessionIdOf(request: Request): string | undefined {
  const id = new NextRequest(request.url, { headers: request.headers }).cookies.get(
    SESSION_COOKIE,
  )?.value;
  return id === "" ? undefined : id;
}

/**
 * Arm the sign-out of the session the request lost (#689), bound to the identifier its cookie
 * holds: `/login` takes the ticket only from the browser that holds this cookie, never from one a
 * link of another site brings, the ticket armed by a third party for a cookie of its own. The
 * cookie stays as it is (#724). Without it, there is no ticket: the request had no session to lose.
 */
export async function armRequestSignOut(): Promise<string | undefined> {
  const id = await requestSessionId();
  return id === undefined ? undefined : armSignOut(id);
}

/**
 * The access token of the session of the request; `SessionLost` without its cookie — none open,
 * the sign-in page being where it leads (#2914) — or when the session it names lives no more;
 * `SignInRefused` without its cookie just after a sign-in the realm refused (US-5040); none (a
 * request without a token) without its cookie when the read is `optional` (the reads of the
 * shell, `serverClient`). Redis out of reach is a
 * component of the platform out of reach, as Keycloak is (WF-EXP-0040): the request is
 * `Unreachable`, never an unexpected error (#861), and its digest names the cache, which the
 * screen of failure says (tableau 12, WF-EXP-0040-A); an action it stops is refused naming it
 * (`COMPONENT_UNAVAILABLE`, `decodeOrLost`), and the log of the server says Redis out of reach.
 * Only the network fails so: a variable missing, an address badly written, a password or a
 * database Redis refuses, a certificate of Redis the front refuses, is a defect, thrown as it is.
 */
export async function requestBearer(optional = false): Promise<string | undefined> {
  const id = await requestSessionId();
  if (id === undefined || id === "") {
    // No cookie of session: the request does not leave, and the screen leads to the sign-in page
    // at once (WF-SEC-0020, #2914) — unless the realm just refused a sign-in, which would loop:
    // the screen says the refusal, and offers the sign-in by a link (US-5040).
    if (optional) {
      return undefined;
    }
    throw (await isSignInRefused()) ? new SignInRefused() : new SessionLost();
  }
  let token: string | undefined;
  try {
    token = await bearerOf(id);
  } catch (error) {
    throw error instanceof StoreUnreachable
      ? new ComponentUnreachable("cache", error, error.message)
      : error;
  }
  if (token === undefined) {
    throw new SessionLost();
  }
  return token;
}

/** Forget the session of the request, and no other of its account. */
export async function forgetRequestSession(): Promise<void> {
  const id = await requestSessionId();
  if (id !== undefined) {
    await forgetSession(id);
  }
}

/**
 * Close the sessions of the account of the request on all its workstations: the sign-out
 * (WF-SEC-0020), whatever the back channel of Keycloak says after. The cookie stays as it is: a
 * server action that changes a cookie has Next render the page again in its answer, which would
 * read the API without a session, and lead its screen to the sign-in page while the menu loads it
 * (#724). `/login`, where the sign-out leads, forgets it.
 */
export async function closeRequestSessions(): Promise<void> {
  const id = await requestSessionId();
  if (id === undefined) {
    return;
  }
  const session = await readSession(id);
  if (session !== undefined) {
    await forgetAccount(session.subject);
  }
}
