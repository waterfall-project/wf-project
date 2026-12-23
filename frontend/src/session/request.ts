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

/** When each account was asked of the API, on the clock of this server. */
const readings = new WeakMap<Account, number>();

/**
 * When the account was read, its display preferences with it, or `undefined` without a session: a
 * page rendered before a write of a preference ended brings an older one than the screen holds
 * (`src/components/grid/kept-values.ts`).
 */
export function readAtOf(account: Account | undefined): number | undefined {
  return account === undefined ? undefined : readings.get(account);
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
 * A read the root layout makes beside the session's, led by it when the session is lost (#7063).
 * The layout reads the account, the installation and the rest at once (`Promise.all`), and the
 * first to fail is what Next serves: the installation fails with `SessionLost` as the account's
 * read is redirected, and it came first on the platform of service — the 500 of the screen of
 * failure, not the 307. Its `SessionLost` waits for the state of the session, whose redirect it
 * gives instead. The render says so where it reads, and the client of the API does not: an action
 * keeps the `SessionLost` it says itself, as the sign-out does, whose silent sign-in it arms
 * (#689). One narrow case stays as it was before (#7142): a token refreshed between the
 * installation's read and the account's makes `/me` answer "open", and the `SessionLost` of the
 * installation is rethrown (a 500); no code covers it.
 */
export async function ledBySession<T>(read: Promise<T>): Promise<T> {
  try {
    return await read;
  } catch (error) {
    if (error instanceof SessionLost) {
      await requestSessionState();
    }
    throw error;
  }
}

/** The state of the session of the request, read once per request, however many ask. */
export const requestSessionState = cache(async (): Promise<SessionState> => {
  // Taken before the call: what the API answers is at least as fresh.
  const readAt = Date.now();
  let answer;
  try {
    answer = await reach(() => serverClient({ session: "optional" }).GET("/me"));
  } catch (error) {
    if (error instanceof SessionLost) {
      return await leadToSignIn();
    }
    throw error;
  }
  if (answer?.data !== undefined) {
    readings.set(answer.data, readAt);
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
