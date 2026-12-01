// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The way in: `/login?next=<the screen aimed at>`, where a refusal for want of a session (401)
 * leads (`loginHref`). A route handler, not a page: Waterfall shows no sign-in screen and asks
 * for no password, the identity provider does (WF-ADM-0140).
 *
 * It starts the authorization code flow of the realm (US-0350): a state, a nonce and a PKCE
 * verifier, kept in Redis with the screen aimed at for fifteen minutes at most, the browser given
 * a cookie bound to the state — only it may open the session of the return (`signInCookie`) —,
 * and sent to the sign-in page of Keycloak. The screen is kept on the server, bound to the state
 * of the request, and only a path of this front is kept — another site leads home
 * (`returnTarget`); the return, `/auth/callback`, leads there.
 *
 * It forgets the cookie of the session the browser held, if any: the sign-out leads here once the
 * sessions are closed, without touching the cookie itself (#724), and a session lost or refused
 * has nothing more to give. With `sign_out` and the ticket the server action of the sign-out armed
 * (`signOutHref`), taken once and only by the browser whose cookie it is bound to, the sign-in is
 * the sign-out of a session the front lost (#689): silent (`prompt=none`), its return closes the
 * sessions of the account rather than open one. A ticket unknown, spent or too old — a link of
 * another site —, or armed for another cookie, or the browser holding none — a ticket a third
 * party armed for itself —, is a sign-in like any other. With `reauthenticate`, where a refusal
 * `SESSION_REVOKED` leads, the realm asks for the identifiers again (`prompt=login`), though its
 * session in the browser lives: a sign-in of that session would bring a token of the same sign-in,
 * which the API refuses again (#855). Redis out of reach, the browser is told the sign-in could not
 * be made, never a bare error (#687).
 *
 * On the fake back (`WATERFALL_AUTH=mock`), which grants the session the whole mock-up starts
 * from, there is nothing to sign in to: the route leads straight to the screen `next` names.
 */
import { isMockAuthentication } from "@/api/server";
import {
  NEXT_PARAMETER,
  REAUTHENTICATE_PARAMETER,
  returnTarget,
  SIGN_OUT_PARAMETER,
  signInUnavailableHref,
} from "@/navigation/login";
import { identityProvider, type SignInPrompt, signInChecks } from "@/session/provider";
import { rememberSignIn, StoreUnreachable, takeSignOut } from "@/session/store";
import { forgottenSessionCookie, sessionIdOf, signInCookie } from "@/session/tokens";

/** A redirect of the sign-in, never kept by a cache. */
function redirect(location: string, ...cookies: string[]): Response {
  const headers = new Headers({ Location: location, "Cache-Control": "no-store" });
  for (const cookie of cookies) {
    headers.append("Set-Cookie", cookie);
  }
  return new Response(null, { status: 307, headers });
}

/**
 * Start the sign-in, which comes back to the screen aimed at — or the sign-out of a lost session.
 */
export async function GET(request: Request): Promise<Response> {
  const { searchParams } = new URL(request.url);
  const target = returnTarget(searchParams.get(NEXT_PARAMETER));
  if (isMockAuthentication()) {
    // A relative address: behind a proxy, the address the request carries is not the browser's.
    return new Response(null, { status: 307, headers: { Location: target } });
  }
  const ticket = searchParams.get(SIGN_OUT_PARAMETER);
  const reauthenticate = searchParams.has(REAUTHENTICATE_PARAMETER);
  const session = sessionIdOf(request);
  const { state, nonce, verifier, challenge } = await signInChecks();
  let signOut: boolean;
  try {
    signOut = ticket !== null && session !== undefined && (await takeSignOut(ticket, session));
    await rememberSignIn(state, { verifier, nonce, target, signOut });
  } catch (error) {
    if (!(error instanceof StoreUnreachable)) {
      throw error;
    }
    console.error("A sign-in could not be started", error);
    // The cookie forgotten here too: the layout would read Redis for it, out of reach.
    // The sign-in offered again asks for the identifiers as this one would have.
    return redirect(signInUnavailableHref(target, reauthenticate), forgottenSessionCookie());
  }
  let prompt: SignInPrompt | undefined;
  if (signOut) {
    prompt = "none";
  } else if (reauthenticate) {
    prompt = "login";
  }
  const address = identityProvider().signInAddress(state, nonce, challenge, prompt);
  return redirect(address.toString(), signInCookie(state), forgottenSessionCookie());
}
