// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The client of `getMe` of `make measure` (US-2210): it asks once a second while a pass is played.
 * An asking without an answer of success is counted lost, with the first cause when it threw; an
 * answer 401 fails the pass instead (US-5470), for it says that the token of the client is
 * refused, and every asking after it would be lost in silence. So does a token the client cannot
 * renew. A pass may outlast a token — five minutes at the realm —: it is renewed during the pass,
 * by its refresh token, with no browser.
 */
import type { APIRequestContext } from "@playwright/test";

/** What the client of `getMe` saw in a pass: its round trips, in milliseconds, and its losses. */
export interface Probed {
  readonly roundTrips: number[];
  /** The askings that got no answer of success: an error, or no answer at all. */
  readonly lost: number;
  /**
   * The askings among the lost that threw, with the first cause: no answer, not an error answer.
   */
  readonly thrown: { readonly count: number; readonly first: string | undefined };
}

/** The tokens of an account, as the identity provider answers them. */
export interface Tokens {
  readonly access_token: string;
  /** What renews the access token, once (`revokeRefreshToken` at the realm). */
  readonly refresh_token: string;
  /** How long the access token lives, in seconds. */
  readonly expires_in: number;
}

/** How long before its end a token is renewed, in milliseconds. */
const RENEWED_BEFORE = 60_000;

/**
 * Renew the tokens of an account by its refresh token at `url`, the token endpoint of the realm, as
 * the client of the front; rejects when the identity provider refuses it.
 */
export async function renewedTokens(
  request: Pick<APIRequestContext, "post">,
  url: string,
  secret: string,
  refresh: string,
): Promise<Tokens> {
  const answer = await request.post(url, {
    form: {
      grant_type: "refresh_token",
      refresh_token: refresh,
      client_id: "waterfall-front",
      client_secret: secret,
    },
  });
  if (!answer.ok()) {
    throw new Error(
      `the identity provider answered ${String(answer.status())}: ${await answer.text()}`,
    );
  }
  return (await answer.json()) as Tokens;
}

/**
 * The access token of an account: `obtain`ed once, which opens a browser, then `renew`ed by the
 * refresh token before it expires, so that no pass opens one.
 */
export function renewedBearer(
  obtain: () => Promise<Tokens>,
  renew: (refresh: string) => Promise<Tokens>,
): () => Promise<string> {
  let kept: { tokens: Tokens; until: number } | undefined;
  return async () => {
    if (kept === undefined || Date.now() >= kept.until) {
      const asked = Date.now();
      const tokens = kept === undefined ? await obtain() : await renew(kept.tokens.refresh_token);
      kept = { tokens, until: asked + tokens.expires_in * 1000 - RENEWED_BEFORE };
    }
    return kept.tokens.access_token;
  };
}

/**
 * Ask `getMe` at `url` once every `every` milliseconds until stopped. Stopping gives what was
 * seen, or rejects when an asking was answered 401 or the token could not be had, after which
 * none was made.
 */
export function probeGetMe(
  request: Pick<APIRequestContext, "get">,
  url: string,
  token: () => Promise<string>,
  every: number,
): () => Promise<Probed> {
  const roundTrips: number[] = [];
  const state = {
    stopped: false,
    lost: 0,
    thrown: 0,
    first: undefined as string | undefined,
    failure: undefined as string | undefined,
  };
  // Never rejects: what fails the pass is kept for the stop, so that no rejection goes unhandled.
  const asking = (async () => {
    while (!state.stopped) {
      let bearer: string;
      try {
        bearer = await token();
      } catch (error) {
        state.failure =
          "The token of the client of getMe could not be renewed: " +
          `${messageOf(error)}. The pass fails rather than count its askings lost`;
        break;
      }
      try {
        const asked = performance.now();
        const answer = await request.get(url, { headers: { Authorization: `Bearer ${bearer}` } });
        if (answer.ok()) {
          roundTrips.push(performance.now() - asked);
        } else if (answer.status() === 401) {
          state.failure =
            "getMe answered 401 to the client of the measure: its token, renewed during the " +
            "pass, is refused. The pass fails rather than count its askings lost";
          break;
        } else {
          state.lost += 1;
        }
      } catch (error) {
        state.lost += 1;
        state.thrown += 1;
        state.first ??= messageOf(error);
      }
      await new Promise((resolve) => setTimeout(resolve, every));
    }
  })();
  return async () => {
    state.stopped = true;
    await asking;
    if (state.failure !== undefined) {
      throw new Error(state.failure);
    }
    return {
      roundTrips,
      lost: state.lost,
      thrown: { count: state.thrown, first: state.first },
    };
  };
}

/**
 * Play a pass while the client of `getMe` asks, then stop it: what it rejects fails the pass. When
 * both the pass and the client reject, both are said, the error of the pass first.
 */
export async function probedPass<T>(
  stop: () => Promise<Probed>,
  play: () => Promise<T>,
): Promise<{ readonly played: T; readonly probed: Probed }> {
  let played: T;
  try {
    played = await play();
  } catch (error) {
    const refused = await stop().then(() => undefined, messageOf);
    if (refused === undefined) {
      throw error;
    }
    throw new Error(`${messageOf(error)}\nAnd ${refused}`, { cause: error });
  }
  return { played, probed: await stop() };
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
