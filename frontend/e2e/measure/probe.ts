// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The client of `getMe` of `make measure` (US-2210): it asks once a second while a pass is played.
 * An asking without an answer of success is counted lost, with the first cause when it threw; an
 * answer 401 fails the pass instead (US-5470), for it says that the token of the client has
 * expired, and every asking after it would be lost in silence.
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

/**
 * The token of an account, asked anew when `renewing`, and kept otherwise: a renewal opens a
 * browser connection, which a pass must not do. Renewed before each pass, it has the whole of its
 * lifetime — five minutes at the realm — for the pass it opens.
 */
export function freshToken(obtain: () => Promise<string>): (renewing: boolean) => Promise<string> {
  let kept: string | undefined;
  return async (renewing) => {
    if (kept === undefined || renewing) {
      kept = await obtain();
    }
    return kept;
  };
}

/**
 * Ask `getMe` at `url` once every `every` milliseconds until stopped. Stopping gives what was
 * seen, or rejects when an asking was answered 401, after which none was made.
 */
export function probeGetMe(
  request: Pick<APIRequestContext, "get">,
  url: string,
  token: (renewing: boolean) => Promise<string>,
  every: number,
): () => Promise<Probed> {
  const roundTrips: number[] = [];
  const state = {
    stopped: false,
    lost: 0,
    thrown: 0,
    first: undefined as string | undefined,
    unauthorised: false,
  };
  // Never rejects: a 401 is kept for the stop, so that no rejection goes unhandled meanwhile.
  const asking = (async () => {
    while (!state.stopped && !state.unauthorised) {
      try {
        const bearer = await token(false);
        const asked = performance.now();
        const answer = await request.get(url, { headers: { Authorization: `Bearer ${bearer}` } });
        if (answer.ok()) {
          roundTrips.push(performance.now() - asked);
        } else if (answer.status() === 401) {
          state.unauthorised = true;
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
    if (state.unauthorised) {
      throw new Error(
        "getMe answered 401 to the client of the measure: its token, taken before the pass, " +
          "has expired or is refused. The pass fails rather than count its askings lost",
      );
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
