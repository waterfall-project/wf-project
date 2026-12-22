// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The sessions of the front, in Redis (US-0350, WF-ARC-0090): the one place where the tokens of a
 * person live, under the opaque identifier the browser holds in its cookie, and nothing a sign-in
 * cannot rebuild.
 *
 * - a sign-in under way, by the `state` of its request: the PKCE verifier, the nonce and the
 *   screen aimed at, fifteen minutes at most, taken once;
 * - the sign-out of a session the front lost, armed by the server action of the sign-out under a
 *   ticket drawn at random and bound to the cookie of the browser that asked for it, which
 *   `/login` takes once, for that cookie only, a minute at most (#689): a link of another site,
 *   or a ticket another armed, cannot sign anyone out;
 * - a session, by its identifier: the tokens, living as long as the session of Keycloak does —
 *   the lifetime of the refresh token, which each refresh gives anew;
 * - the sessions of an account, by its subject, which the back channel of Keycloak closes
 *   together;
 * - the lock of the refresh of a session, so that two requests never present the same refresh
 *   token, which the realm refuses the second time (`refreshTokenMaxReuse` 0).
 *
 * The one module that reaches Redis: ESLint refuses its client anywhere else.
 */
import "server-only";

import { randomBytes } from "node:crypto";

import {
  ClientClosedError,
  ClientOfflineError,
  ConnectionTimeoutError,
  createClient,
  ErrorReply,
  ReconnectStrategyError,
  SocketClosedUnexpectedlyError,
  SocketTimeoutError,
  TimeoutError,
  TimeoutReadError,
} from "@redis/client";

import { LOST_CONNECTION, UNMADE_CONNECTION } from "./network";
import { redisAddress } from "./settings";

/** How long a sign-in may take, from the request to the return: fifteen minutes, in seconds. */
export const SIGN_IN_LIFETIME = 15 * 60;

/** How long an armed sign-out waits for the browser to load the sign-in: a minute, in seconds. */
export const SIGN_OUT_LIFETIME = 60;

/** A sign-in under way: what the return checks, and where it leads. */
export interface SignIn {
  /** The PKCE verifier of the request (S256). */
  readonly verifier: string;
  /** The nonce the ID token must carry back. */
  readonly nonce: string;
  /** The screen aimed at, a path of this front with its query (`returnTarget`). */
  readonly target: string;
  /**
   * Whether the sign-in is the sign-out of a session the front lost (#689): silent, it obtains a
   * token only to close the sessions of the account, on all its workstations.
   */
  readonly signOut: boolean;
}

/** The tokens of a session, and whose they are. */
export interface FrontSession {
  readonly accessToken: string;
  readonly refreshToken: string;
  /** When the access token expires, in milliseconds since the epoch. */
  readonly expiresAt: number;
  /** The subject of the account, `sub`, by which the back channel names it. */
  readonly subject: string;
}

const SIGN_IN = "wf:sign-in:";
const SIGN_OUT = "wf:sign-out:";
const SESSION = "wf:session:";
const ACCOUNT = "wf:account:";
const REFRESH = "wf:refresh:";

// Deletes a key only if it still holds the value given: an expired lock taken by another is theirs,
// and a ticket of the sign-out is taken by the browser it is bound to only.
const DELETE_HELD =
  'if redis.call("get", KEYS[1]) == ARGV[1] then return redis.call("del", KEYS[1]) end return 0';

// Deletes the sessions of an account and its index at once: a session filed meanwhile is either
// closed with the others, or filed after them, never left out of an index already deleted.
const FORGET_ACCOUNT = `
local ids = redis.call("smembers", KEYS[1])
for _, id in ipairs(ids) do redis.call("del", ARGV[1] .. id) end
return redis.call("del", KEYS[1])`;

/** How many times a lost connection is tried again, a tenth of a second apart, before it fails. */
const RECONNECTIONS = 5;

/**
 * How long a command may wait for its reply, in milliseconds, once sent. Past it the command fails
 * as Redis out of reach: a step of the scan that never answers ends the count of the open sessions
 * (`waterfall_front_open_sessions`) within this delay, and the gauge is absent, instead of waiting
 * for the reply. Under the 3 seconds the whole count is given (`SESSIONS_TIMEOUT_MS`). The delay
 * frees the caller, not the connection: a command without a reply stays in flight in its queue,
 * the next ones pass behind it, and `closeStore()` waits for it; a process stopping should prefer
 * `destroy()`.
 */
export const COMMAND_TIMEOUT_MS = 2000;

/**
 * The client of the Redis of the platform at its address, not connected yet. An address the client
 * cannot read fails naming the variable, and only it: the failure of the client quotes the address,
 * password included, and the log of the server would keep it (WF-SEC-0010).
 */
function clientOf(address: string) {
  try {
    return createClient({
      url: address,
      // A command fails at once while Redis is out of reach, rather than wait in a queue; and a
      // connection that cannot be made fails, rather than keep the request waiting for ever.
      disableOfflineQueue: true,
      // Without `rejectInFlight` the timeout holds only while a command waits to be sent.
      commandOptions: { timeout: COMMAND_TIMEOUT_MS, rejectInFlight: true },
      socket: {
        reconnectStrategy: (retries: number, cause: Error) =>
          retries < RECONNECTIONS ? 100 : cause,
      },
    });
  } catch {
    throw new Error("WATERFALL_REDIS_URL is not a valid Redis address");
  }
}

/** Connect to the Redis of the platform, at its address. */
function connect(address: string) {
  const client = clientOf(address);
  client.on("error", (error: unknown) => {
    console.error("The sessions of the front cannot reach Redis", error);
  });
  return client.connect();
}

type Redis = Awaited<ReturnType<typeof connect>>;

let connection: Promise<Redis> | undefined;

/** Connect anew, the connection forgotten if it fails: the next command tries again. */
function reconnect(address: string): Promise<Redis> {
  const attempt: Promise<Redis> = connect(address).catch((error: unknown) => {
    if (connection === attempt) {
      connection = undefined;
    }
    throw error;
  });
  connection = attempt;
  return attempt;
}

/**
 * The client of the Redis of the platform at its address, connected at its first use, and again
 * once lost.
 */
async function redis(address: string): Promise<Redis> {
  const current = connection ?? reconnect(address);
  const client = await current;
  if (client.isOpen) {
    return client;
  }
  return connection === current ? reconnect(address) : (connection ?? reconnect(address));
}

/** The failures of the client that say Redis out of reach, rather than a defect. */
const CONNECTION_FAILURES = [
  ConnectionTimeoutError,
  ClientClosedError,
  ClientOfflineError,
  SocketClosedUnexpectedlyError,
  SocketTimeoutError,
  TimeoutError,
  TimeoutReadError,
];

/**
 * The errors of the system that say the network failed: a connection not made, or lost once made —
 * a command in flight fails with the error of its socket, as it is.
 */
const NETWORK_FAILURES: ReadonlySet<unknown> = new Set([...UNMADE_CONNECTION, ...LOST_CONNECTION]);

/**
 * The refusals of Redis that say it cannot serve for now, not that the request is wrong: it loads
 * its data (`LOADING`), has become a replica (`READONLY`), has lost its master (`MASTERDOWN`), or
 * has no place for one more connection (`ERR max number of clients reached`).
 */
const UNAVAILABLE_REPLY = /^(?:LOADING|READONLY|MASTERDOWN)\b|^ERR max number of clients reached/;

/** How deep the causes of an error are looked into: a chain that loops ends there. */
const CAUSES = 8;

/**
 * Whether an error says Redis out of reach: a failure of the connection of the client, or an error
 * of the network — the error itself, one of its causes, or one of the errors it gathers (Node tries
 * each address of a host, and gathers their refusals). A connection given up after its retries is
 * judged by the failure of its last attempt. Anything else — a variable missing, an address badly
 * written, a refusal of Redis such as a password or a database it does not know, a certificate not
 * trusted, a defect — is not (but for the replies of a Redis that cannot serve for now, see
 * `UNAVAILABLE_REPLY`), and is thrown as it is.
 */
export function unreached(error: unknown, depth = 0): boolean {
  if (!(error instanceof Error) || depth > CAUSES) {
    return false;
  }
  if (error instanceof ErrorReply) {
    return UNAVAILABLE_REPLY.test(error.message);
  }
  if (error instanceof ReconnectStrategyError) {
    return unreached(error.socketError, depth + 1);
  }
  if (CONNECTION_FAILURES.some((failure) => error instanceof failure)) {
    return true;
  }
  if ("code" in error && NETWORK_FAILURES.has(error.code)) {
    return true;
  }
  const gathered = error instanceof AggregateError ? (error.errors as unknown[]) : [];
  return [error.cause, ...gathered].some((inner) => unreached(inner, depth + 1));
}

/**
 * Redis could not be reached — a connection refused, lost, or not made in time, or a command
 * without a reply within its delay —: nothing was read, and nothing written but, perhaps, a write
 * in flight when the connection was lost, or one applied while the connection stayed alive and the
 * reply did not come in time (any command that is not idempotent). A refusal of Redis itself, an
 * answer — a password or a database refused at the connection included —, is not this but a defect,
 * except the replies of a Redis that cannot serve for now (`UNAVAILABLE_REPLY`); nor is an address
 * missing or badly written.
 */
export class StoreUnreachable extends Error {
  /** The failure of the client, kept as the cause. */
  constructor(cause: unknown) {
    super("the sessions of the front cannot reach Redis", { cause });
    this.name = "StoreUnreachable";
  }
}

/**
 * Run commands on Redis, the failure to reach it marked as such (`StoreUnreachable`), and only it:
 * its address read first, a variable missing fails naming it.
 */
async function reaching<T>(commands: (client: Redis) => Promise<T>): Promise<T> {
  const address = redisAddress();
  try {
    return await commands(await redis(address));
  } catch (error) {
    throw unreached(error) ? new StoreUnreachable(error) : error;
  }
}

/** Close the connection, if any: the end of the process, or of a test. */
export async function closeStore(): Promise<void> {
  const open = connection;
  connection = undefined;
  if (open !== undefined) {
    await (await open).close();
  }
}

/** Keep a sign-in under way, until its return or for fifteen minutes. */
export async function rememberSignIn(state: string, signIn: SignIn): Promise<void> {
  await reaching((client) =>
    client.set(`${SIGN_IN}${state}`, JSON.stringify(signIn), {
      expiration: { type: "EX", value: SIGN_IN_LIFETIME },
    }),
  );
}

/** Take a sign-in under way by its state: once, and never after fifteen minutes. */
export async function takeSignIn(state: string): Promise<SignIn | undefined> {
  const text = await reaching((client) => client.getDel(`${SIGN_IN}${state}`));
  return text === null ? undefined : (JSON.parse(text) as SignIn);
}

/**
 * Arm the sign-out of a session the front lost: the ticket, drawn at random, that `/login` takes
 * once to sign in silently and close the sessions of the account (#689), for a minute at most —
 * bound to the identifier the cookie of the browser holds, so that only this browser may take it.
 */
export async function armSignOut(session: string): Promise<string> {
  const ticket = randomBytes(32).toString("base64url");
  await reaching((client) =>
    client.set(`${SIGN_OUT}${ticket}`, session, {
      expiration: { type: "EX", value: SIGN_OUT_LIFETIME },
    }),
  );
  return ticket;
}

/**
 * Take an armed sign-out by its ticket, for the identifier the cookie of the browser holds: once,
 * never after its minute, and only by the browser it is bound to — another leaves it in place.
 */
export async function takeSignOut(ticket: string, session: string): Promise<boolean> {
  const taken = await reaching((client) =>
    client.eval(DELETE_HELD, { keys: [`${SIGN_OUT}${ticket}`], arguments: [session] }),
  );
  return taken === 1;
}

/**
 * Open a session for as long as Keycloak keeps it, in seconds, filed under its account.
 *
 * It may be written although this fails (#6135). Past `COMMAND_TIMEOUT_MS` the caller is told
 * Redis out of reach (`StoreUnreachable`), but once a part of the transaction is sent the client
 * still writes the rest, `EXEC` included, for Redis not to stay within `MULTI`; only a transaction
 * no part of which was sent is dropped whole. The session is then an orphan: the caller sets no
 * cookie after a failure, its identifier, drawn at random, is given to no one, and nothing reads
 * it. It counts among the open sessions until it ends: it is never renewed, so it expires with its
 * `lifetime`, or before, closed with the account, whose index the same transaction files it in
 * (`forgetAccount`).
 */
export async function openSession(id: string, session: FrontSession, lifetime: number) {
  const account = `${ACCOUNT}${session.subject}`;
  await reaching((client) =>
    client
      .multi()
      .set(`${SESSION}${id}`, JSON.stringify(session), {
        expiration: { type: "EX", value: lifetime },
      })
      .sAdd(account, id)
      // The index lives as long as the longest of its sessions.
      .expire(account, lifetime, "NX")
      .expire(account, lifetime, "GT")
      .exec(),
  );
}

/** The session of an identifier, if it lives. */
export async function readSession(id: string): Promise<FrontSession | undefined> {
  const text = await reaching((client) => client.get(`${SESSION}${id}`));
  return text === null ? undefined : (JSON.parse(text) as FrontSession);
}

/**
 * Keep the tokens a refresh gave, for as long as Keycloak keeps the session — only if the session
 * still lives: one the back channel closed during the refresh stays closed.
 */
export async function renewSession(id: string, session: FrontSession, lifetime: number) {
  await reaching(async (client) => {
    await client.set(`${SESSION}${id}`, JSON.stringify(session), {
      expiration: { type: "EX", value: lifetime },
      condition: "XX",
    });
    await client.expire(`${ACCOUNT}${session.subject}`, lifetime, "GT");
  });
}

/** How many keys one step of the scan asks Redis for. */
const SCAN_STEP = 1000;

/** The most sessions the count goes up to: a scan is bounded, and says no more than this. */
export const OPEN_SESSIONS_LIMIT = 100_000;

/**
 * The most steps one count takes: `MATCH` filters after the walk, so the keys found do not bound
 * the work, the steps do. With `SCAN_STEP` keys a step, this walks two million keys.
 */
export const OPEN_SESSIONS_MAX_STEPS = 2000;

/** The count walked `OPEN_SESSIONS_MAX_STEPS` steps and the store was not done: it says nothing. */
export class CountTooLong extends Error {
  constructor() {
    super(`the open sessions are not counted in ${String(OPEN_SESSIONS_MAX_STEPS)} steps of scan`);
    this.name = "CountTooLong";
  }
}

/** What the count needs of the client: one step of a scan. */
export interface Scanner {
  scan(
    cursor: string,
    options: { MATCH: string; COUNT: number },
  ): Promise<{ cursor: string; keys: string[] }>;
}

/**
 * Count the keys of the sessions by a scan in steps (never `KEYS`, which stops Redis while it walks
 * them all), bounded twice: up to `OPEN_SESSIONS_LIMIT` keys, and `maxSteps` steps — past which it
 * fails (`CountTooLong`) rather than give a figure that is not one. A key the scan meets twice
 * counts once. The `signal`, checked at each step, stops the walk: it is how a count given up on
 * stops loading the store.
 */
export async function scanSessions(
  client: Scanner,
  maxSteps = OPEN_SESSIONS_MAX_STEPS,
  signal?: AbortSignal,
): Promise<number> {
  const found = new Set<string>();
  let cursor = "0";
  for (let steps = 0; ; steps += 1) {
    signal?.throwIfAborted();
    if (steps >= maxSteps) {
      throw new CountTooLong();
    }
    const step = await client.scan(cursor, { MATCH: `${SESSION}*`, COUNT: SCAN_STEP });
    cursor = step.cursor;
    for (const key of step.keys) {
      found.add(key);
    }
    if (cursor === "0" || found.size >= OPEN_SESSIONS_LIMIT) {
      return Math.min(found.size, OPEN_SESSIONS_LIMIT);
    }
  }
}

/** How many sessions are open: `scanSessions` on the store. Every front gives the same figure. */
export async function countOpenSessions(signal?: AbortSignal): Promise<number> {
  return reaching((client) => scanSessions(client, OPEN_SESSIONS_MAX_STEPS, signal));
}

/** Close a session. */
export async function forgetSession(id: string): Promise<void> {
  await reaching((client) => client.del(`${SESSION}${id}`));
}

/** Close every session of an account: on all its workstations (WF-SEC-0020). */
export async function forgetAccount(subject: string): Promise<void> {
  await reaching((client) =>
    client.eval(FORGET_ACCOUNT, { keys: [`${ACCOUNT}${subject}`], arguments: [SESSION] }),
  );
}

/**
 * Take the lock of the refresh of a session for a while, in milliseconds, unless another holds it.
 */
export async function holdRefresh(id: string, holder: string, lifetime: number): Promise<boolean> {
  const taken = await reaching((client) =>
    client.set(`${REFRESH}${id}`, holder, {
      expiration: { type: "PX", value: lifetime },
      condition: "NX",
    }),
  );
  return taken !== null;
}

/** Give the lock of the refresh of a session back, if its holder still holds it. */
export async function releaseRefresh(id: string, holder: string): Promise<void> {
  await reaching((client) =>
    client.eval(DELETE_HELD, { keys: [`${REFRESH}${id}`], arguments: [holder] }),
  );
}
