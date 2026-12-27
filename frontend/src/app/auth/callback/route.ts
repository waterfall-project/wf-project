// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The return of the sign-in (US-0350): Keycloak sends the browser back here with the code of the
 * authorization and the state of the request `/login` made. Only the browser that asked for it may
 * come back: it holds the cookie `/login` bound to the state (`signInCookie`), or the sign-in
 * starts again, the request untouched (RFC 9700, §4.7) — a return brought to another browser, the
 * attacker's own, opens no session there. The state is then taken once from Redis — unknown,
 * already used or older than fifteen minutes, the sign-in starts again —, the code is exchanged
 * with its PKCE verifier, the ID token checked against its nonce, and the session of the front
 * opened: its tokens in Redis, its opaque identifier alone in the cookie `__Host-wf_session` —
 * `HttpOnly`, `Secure`, `SameSite=Lax` —, so that the browser holds no token (WF-ARC-0030). The
 * browser goes on to the screen the request aimed at, its address whole, query included.
 *
 * A sign-in the realm refused — an error in the return, a code refused, a wrong nonce — opens no
 * session, forgets the cookie of the one it replaced, and leads home: not to `/login`, which the
 * session of Keycloak would answer at once with the same refusal, again and again. It leaves a
 * short cookie (`signInRefusedCookie`, #2914): home, without a session, then offers the sign-in
 * page and goes nowhere by itself (`requestBearer`), where any other screen opened without a
 * session leads to it. A sign-in that succeeds forgets that cookie.
 *
 * A return that is no refusal is not treated as one (#3070): the page of the realm left open in
 * another tab, when a sign-in ended in another one, comes back with `temporarily_unavailable` and
 * `authentication_expired` — the browser is signed in at the realm. That return, and it alone,
 * both parameters exact, touches no cookie but that of its own sign-in: it does not forget the
 * session opened since in the other tab, which is no session it replaced, and leaves no cookie of a
 * refusal. It leads to the screen its request aimed at, where that session serves; without one, the
 * screen leads to the sign-in by itself, once (WF-SEC-0020): a request made anew, which the realm
 * answers with a code, its page or a refusal — never with this error, which it gives only to a
 * gesture on a page of its own whose request is over —, so that nothing loops. The silent sign-in
 * of a sign-out shows no page, and comes back as before whatever it brings: closing the sessions
 * is what it is for.
 *
 * The sign-out of a session the front lost (`signOut`, #689) comes back here from its silent
 * sign-in: its token closes the sessions of the account on all its workstations
 * (`closeMySessions`, WF-SEC-0020), the front forgets those it keeps, and the browser goes on to
 * the sign-in, which the realm asks for anew. Refused, the realm holding no session for the
 * browser, there is no workstation left to close: the browser goes on to the sign-in all the same.
 * Should the API not close them, the browser ends at least its own session at the realm.
 *
 * The realm or Redis out of reach, or the realm silent past its time or answering by a server error
 * (#7458), the browser is told the sign-in could not be made, never a bare error (#687).
 *
 * Nothing to return to on the fake back (`WATERFALL_AUTH=mock`), which signs nobody in.
 */
import { randomBytes } from "node:crypto";

import { reach } from "@/api/problem";
import { isMockAuthentication, tokenClient } from "@/api/server";
import { HOME } from "@/navigation/home";
import { asksIdentifiers, LOGIN_ROUTE, loginHref, signInUnavailableHref } from "@/navigation/login";
import { identityProvider, RealmUnreachable, type SignedIn } from "@/session/provider";
import { hasPublicAccount, isPublicAccount } from "@/session/public-account";
import {
  forgetAccount,
  openSession,
  type SignIn,
  StoreUnreachable,
  takeSignIn,
} from "@/session/store";
import {
  forgottenSessionCookie,
  forgottenSignInRefusedCookie,
  holdsSignIn,
  sessionCookie,
  signInRefusedCookie,
  spentSignInCookie,
} from "@/session/tokens";

/** A redirect of the return, never kept by a cache: it carries the cookie of one session. */
function redirect(location: string, ...cookies: string[]): Response {
  const headers = new Headers({ Location: location, "Cache-Control": "no-store" });
  for (const cookie of cookies) {
    headers.append("Set-Cookie", cookie);
  }
  return new Response(null, { status: 303, headers });
}

/** Whether the API refused a token as of a sign-in that precedes the closing of the sessions. */
function isRevoked(error: unknown): boolean {
  return (
    typeof error === "object" && error !== null && "code" in error && asksIdentifiers(error.code)
  );
}

/** Whether a token is that of the public account of a demonstration. */
async function ofPublicAccount(token: string): Promise<boolean> {
  if (!hasPublicAccount()) {
    return false;
  }
  const answer = await reach(() => tokenClient(token).GET("/me"));
  return answer?.data !== undefined && isPublicAccount(answer.data.email);
}

/**
 * Close the sessions of the account a silent sign-in found, on all its workstations, and lead to
 * the sign-in — asking for the identifiers again when its token was of a session closed already —,
 * or, the API not closing them, end at least the session of this browser at the realm.
 */
async function closeEverywhere(signedIn: SignedIn, spent: string): Promise<Response> {
  // The public account closes only the session of this browser: its visitors share it.
  if (await ofPublicAccount(signedIn.accessToken)) {
    return redirect(identityProvider().signOutAddress().href, spent);
  }
  const answer = await reach(() => tokenClient(signedIn.accessToken).DELETE("/me/sessions"));
  await forgetAccount(signedIn.subject);
  if (answer?.response.status === 401 && isRevoked(answer.error)) {
    return redirect(loginHref(HOME, true), spent);
  }
  if (answer?.response.ok !== true) {
    console.error("The sign-out of a lost session did not close it", answer?.response.status);
    return redirect(identityProvider().signOutAddress().href, spent);
  }
  return redirect(LOGIN_ROUTE, spent);
}

/**
 * Whether a return is that of a page of the realm left open while the sign-in ended in another tab
 * (#3070): no refusal, the browser signed in at the realm. Both parameters exact, or it is one.
 */
function isOutdated(search: string): boolean {
  const query = new URLSearchParams(search);
  return (
    query.get("error") === "temporarily_unavailable" &&
    query.get("error_description") === "authentication_expired"
  );
}

/** Exchange the code of a return; the browser leads where the sign-in ends. */
async function returned(search: string, state: string, signIn: SignIn): Promise<Response> {
  const spent = spentSignInCookie(state);
  const signedIn = await identityProvider().exchange(search, state, signIn.nonce, signIn.verifier);
  if (signedIn === undefined && !signIn.signOut && isOutdated(search)) {
    // Outdated, not refused: the session opened in the other tab stays, and the screen aimed at
    // serves it, or leads to the sign-in by itself (#3070).
    return redirect(signIn.target, spent);
  }
  if (signedIn === undefined) {
    // Refused: home, which offers the sign-in — or, signing out, the sign-in, nothing left to
    // close. A short cookie says so, for home not to lead to the sign-in by itself (#2914).
    return signIn.signOut
      ? redirect(LOGIN_ROUTE, forgottenSessionCookie(), spent)
      : redirect(HOME, forgottenSessionCookie(), signInRefusedCookie(), spent);
  }
  if (signIn.signOut) {
    return closeEverywhere(signedIn, spent);
  }
  const { lifetime, ...session } = signedIn;
  const id = randomBytes(32).toString("base64url");
  await openSession(id, session, lifetime);
  // Relative, as the target is: behind a proxy, the address of the request is not the browser's.
  return redirect(signIn.target, sessionCookie(id), forgottenSignInRefusedCookie(), spent);
}

/** Whether a failure is the realm or Redis out of reach: the sign-in could not be made. */
function isUnavailable(error: unknown): boolean {
  return error instanceof RealmUnreachable || error instanceof StoreUnreachable;
}

/** Open the session of a sign-in that comes back, and lead to the screen it aimed at. */
export async function GET(request: Request): Promise<Response> {
  if (isMockAuthentication()) {
    return new Response(null, { status: 404 });
  }
  const { search, searchParams } = new URL(request.url);
  const state = searchParams.get("state");
  if (state === null || !(await holdsSignIn(state))) {
    return redirect(LOGIN_ROUTE);
  }
  let target = HOME;
  try {
    const signIn = await takeSignIn(state);
    if (signIn === undefined) {
      return redirect(LOGIN_ROUTE, spentSignInCookie(state));
    }
    target = signIn.target;
    return await returned(search, state, signIn);
  } catch (error) {
    if (!isUnavailable(error)) {
      throw error;
    }
    console.error("A sign-in could not be made", error);
    // The cookie forgotten too: the layout of the page would read Redis for it, out of reach. Not
    // asked again: a return that followed `prompt=login` comes after the realm signed her in anew,
    // which renewed `auth_time`; any other return loses nothing, a token of a session closed since
    // being refused `SESSION_REVOKED`, whose sign-in asks for the identifiers (#855).
    return redirect(
      signInUnavailableHref(target),
      forgottenSessionCookie(),
      spentSignInCookie(state),
    );
  }
}
