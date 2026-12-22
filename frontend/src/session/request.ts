// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The session of the request being rendered, which is the account it opens (`getMe`), read on
 * the server once per request, however many components ask: the account carries the display
 * preferences — the language and the mode of the interface — and its permissions, what the
 * navigation offers. Both are projections of the one answer: the account is never read a
 * second time.
 *
 * Without a session — none open, or an API out of reach — the session is `undefined`: the
 * page renders without preferences, and the shell offers no selectors. Its state tells the
 * two apart for the navigation: none open (a 401), it offers no function; none that can be
 * read, the status screen still (WF-ADM-0130). A session the cookie names and that lives no more
 * is neither: the read fails with `SessionLost`, which leads to the sign-in page
 * (`src/session/tokens.ts`).
 */
import "server-only";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import type { components } from "@/api/generated/schema";
import { reach } from "@/api/problem";
import { ACCOUNT_REFUSALS, accountRefusalOf } from "@/api/problem-kind";
import { serverClient } from "@/api/server";
import { asksIdentifiers, loginHref, SCREEN_HEADER } from "@/navigation/login";

import { SessionLost } from "./tokens";

/** The account of the request, with its display preferences and its effective permissions. */
export type Account = components["schemas"]["UserSelf"];

/** A permission of the catalogue (WF-ADM-0100). */
export type Permission = components["schemas"]["PermissionCode"];

/**
 * What a request knows of its session: `open`, with its account and its permissions; the four
 * refusals of the API (401), which name the failures of the screen of failure alike
 * (`src/components/system/failure.ts`) — `signed_out`, there is none, or one that expired;
 * `revoked`, one of a sign-in that precedes the closing of the sessions of the account
 * (`SESSION_REVOKED`, #855), whose sign-in asks for the identifiers again; `deactivated` and
 * `not_admitted`, the account refused itself (`ACCOUNT_DEACTIVATED`, `ACCOUNT_NOT_ADMITTED`: not
 * led back to the sign-in page, which would loop, the screen says it) —; `unreadable`, when there
 * is none to read — the API out of reach, or an answer that is neither.
 */
export type SessionState =
  | { readonly kind: "open"; readonly account: Account }
  | {
      readonly kind: "signed_out" | "revoked" | "deactivated" | "not_admitted" | "unreadable";
    };

/** The state a 401 says, by its code: a refusal of the account, a session closed, or none. */
function refusedState(code: unknown): SessionState {
  const refusal = accountRefusalOf(401, code);
  if (refusal !== undefined) {
    return { kind: ACCOUNT_REFUSALS[refusal] };
  }
  return { kind: asksIdentifiers(code) ? "revoked" : "signed_out" };
}

/**
 * Lead the browser to the sign-in page, which comes back to the screen asked for: the session its
 * cookie names lives no more. The server answers 307, before any of the page is sent, and not the
 * 500 the screen of failure of the root layout was served with (#7063) — a state the user is led
 * out of is no failure of the server. The screen asked for is the one the proxy wrote down
 * (`SCREEN_HEADER`); none, the sign-in goes home.
 */
async function leadToSignIn(): Promise<never> {
  redirect(loginHref((await headers()).get(SCREEN_HEADER) ?? ""));
}

/**
 * What the render of a screen holds once per request, and an action or a route does not: `cache`
 * gives the same value to every caller of one render, and a new one outside it.
 */
const renderMark = cache(() => ({}));

/**
 * Lead to the sign-in page the read of a screen that finds its session lost, as the layout does
 * (#7063). The layout reads the API for the account, the installation and the rest at once, and the
 * page beside it: the read that is not the account's fails with `SessionLost` as the account's own
 * is redirected, and its error may reach Next first — the screen is then served with the 500 of
 * the screen of failure, not the 307 of the layout. The order depends on the timing: the platform
 * of service, whose reads answer in other times than a fake back, served the 500 every time
 * (`Promise.all` of the root layout, the installation). A read that fails so, in a render, waits for
 * the session of the request, whose state redirects. An action and a route handler, which render
 * nothing — `cache` holds nothing there —, keep the `SessionLost` they say themselves.
 */
export async function leadLostSessionOfRender(): Promise<void> {
  if (renderMark() === renderMark()) {
    await requestSessionState();
  }
}

/** The state of the session of the request, read once per request, however many ask. */
export const requestSessionState = cache(async (): Promise<SessionState> => {
  let answer;
  try {
    answer = await reach(() =>
      serverClient({ session: "optional", readsSession: true }).GET("/me"),
    );
  } catch (error) {
    if (error instanceof SessionLost) {
      return await leadToSignIn();
    }
    throw error;
  }
  if (answer?.data !== undefined) {
    return { kind: "open", account: answer.data };
  }
  const status = answer?.response.status;
  if (status !== 401) {
    return { kind: "unreadable" };
  }
  // A 401 may come without the envelope (a proxy): then it is no session, not a refused account.
  const body: unknown = answer?.error;
  return refusedState(
    typeof body === "object" && body !== null && "code" in body ? body.code : undefined,
  );
});

/**
 * The session of the request, its permissions evaluated by the API at every request
 * (WF-ADM-0110), or `undefined` without one.
 */
export const requestSession = cache(async (): Promise<Account | undefined> => {
  const state = await requestSessionState();
  return state.kind === "open" ? state.account : undefined;
});
