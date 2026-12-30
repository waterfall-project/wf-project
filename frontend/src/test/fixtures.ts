// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The examples of the contract, for the unit tests of the front: the same data the fake back
 * serves (`fixtures/api/`), so that a page is tested on what it will receive.
 *
 * `fakeClient` is the generated client itself, with a middleware that answers each call
 * from those examples before it reaches the network: the paths, parameters and bodies a
 * page sends go through openapi-fetch as they would in production, and the test reads them
 * back from `calls`. An answer is typed by the operation it answers: only a status the
 * contract declares for it, with a body only when that status has one, and of its kind — a
 * fixture only among the examples the contract gives that status of that operation
 * (`generated/examples.d.ts`, which `make generate-client` writes).
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { API_PREFIX, type ApiClient, type Bearer, createApiClient } from "@/api/client";
import type { Examples } from "@/api/generated/examples";
import type { paths } from "@/api/generated/schema";
import type { ServedProblem } from "@/api/problem";

// From the directory of this file: under a document, `import.meta.url` is not a file URL.
const FIXTURES = join(import.meta.dirname, "../../../fixtures/api/");

// Never reached: the middleware answers every call, or fails it.
const ADDRESS = "http://fake.invalid";

/** Read the value of an example of the contract, by the name of its fixture. */
export function example(name: string): unknown {
  const text = readFileSync(`${FIXTURES}${name}.json`, "utf-8");
  return (JSON.parse(text) as { value: unknown }).value;
}

/**
 * The version of the structure an example of the contract answers (`structure_lock_version`), read
 * from the example: a name whose example carries none fails, rather than reading `undefined`.
 */
export function reached(name: string): number {
  const version = (example(name) as { structure_lock_version?: unknown }).structure_lock_version;
  if (typeof version !== "number") {
    throw new Error(`The example ${name} carries no structure_lock_version.`);
  }
  return version;
}

/** The methods of the generated client that call an operation of the contract. */
export type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

/** An operation of the contract, as its method and path template: `GET /projects/{project_id}`. */
export type Route = {
  [P in keyof paths]: {
    [M in Method]: undefined extends paths[P][Lowercase<M>] ? never : `${M} ${P}`;
  }[Method];
}[keyof paths];

/**
 * The error envelope of a test (WF-ARC-0110): the one the API serves (`ServedProblem`), whose
 * `correlation_id` the test need not give — the fake client adds the one of `FAKE_CORRELATION`, as
 * the service gives one to each of its answers, unless the test gives its own.
 */
export type Problem = Omit<ServedProblem, "correlation_id"> & {
  readonly correlation_id?: string | undefined;
};

/** The correlation identifier the fake client gives an envelope that has none (WF-OBS-0020). */
export const FAKE_CORRELATION = "00000000-0000-4000-8000-000000000000";

/** The responses the contract declares for an operation, by status. */
type Responses<R extends Route> =
  R extends `${infer M extends Method} ${infer P extends keyof paths}`
    ? paths[P][Lowercase<M>] extends { responses: infer X }
      ? X
      : never
    : never;

/** The fixtures the contract cites as examples of one status of an operation; none, never. */
type Cited<R extends Route, S> = R extends keyof Examples
  ? S extends keyof Examples[R]
    ? Examples[R][S]
    : never
  : never;

/**
 * The answers to one declared status, by what its body is. A JSON body answers the name of a
 * fixture of `fixtures/api/` the contract cites for it (`E`) — alone for 200; a Problem body, a
 * `Problem` carrying that status; any other body — an image, an archive, text — a `Blob` or a
 * string, served with one of the media types the status declares and the headers it declares,
 * whose values the test takes from their examples; a status without a body answers the status
 * alone.
 */
type StatusAnswer<X, S extends keyof X & number, E> = X[S] extends { content: infer C }
  ? "application/json" extends keyof C
    ? | (S extends 200 ? E : never)
      | (Keys<"example" | "status"> & { readonly example: E; readonly status: S })
    : "application/problem+json" extends keyof C
      ? Keys<"problem"> & { readonly problem: Problem & { readonly status: S } }
      : Keys<"body" | "type" | "status" | "headers"> & {
          readonly body: Blob | string;
          readonly type: keyof C & string;
          readonly status: S;
        } & DeclaredHeaders<X[S]>
  : Keys<"status"> & { readonly status: S };

/**
 * The headers a response declares, each a string — none when it declares none: the index
 * signature the generated types add is not one of them, nor is the correlation identifier, which
 * every response of the contract carries and no test has to repeat (#6815).
 */
type DeclaredHeaders<R> = R extends { headers: infer H }
  ? keyof Named<H> extends never
    ? { readonly headers?: never }
    : { readonly headers: { readonly [K in keyof Named<H>]: string } }
  : { readonly headers?: never };

/** The named keys of the headers, without the index signature nor the correlation identifier. */
type Named<H> = {
  [K in keyof H as string extends K ? never : K extends "X-Correlation-ID" ? never : K]: H[K];
};

/** The keys of an answer: it must have none of the others, or a type would take any extra key. */
type Keys<K extends AnswerKey> = Partial<Readonly<Record<Exclude<AnswerKey, K>, never>>>;
type AnswerKey = "example" | "problem" | "body" | "type" | "status" | "headers";

/** What the fake client may answer to one call of an operation. */
export type FakeAnswer<R extends Route> = {
  [S in keyof Responses<R> & number]: StatusAnswer<Responses<R>, S, Cited<R, S>>;
}[keyof Responses<R> & number];

/**
 * The answers of a fake client, by route. A sequence answers the calls of its route in turn
 * — `running`, then `succeeded` — and its last answer repeats.
 */
export type FakeAnswers = {
  readonly [R in Route]?: FakeAnswer<R> | readonly FakeAnswer<R>[];
};

/** An answer, whatever its operation: what the middleware serves. */
type AnyAnswer =
  | string
  | { readonly example: string; readonly status: number }
  | { readonly problem: Problem }
  | {
      readonly body: Blob | string;
      readonly type: string;
      readonly status: number;
      readonly headers?: Readonly<Record<string, string>>;
    }
  | { readonly status: number };

/** A call the fake client received. */
export interface FakeCall {
  /** The operation the call named, as openapi-fetch received it. */
  readonly route: string;
  /** The path called, its parameters filled in, without the prefix of the contract. */
  readonly path: string;
  /** The query string the client serialized. */
  readonly query: URLSearchParams;
  /** The body: parsed when JSON, a `FormData` when multipart, a `Blob` otherwise. */
  readonly body: unknown;
  /** The `Authorization` header the call carried: none unless the client was given a bearer. */
  readonly authorization: string | null;
}

/** A client of the API that answers from the examples of the contract, and records its calls. */
export type FakeClient = ApiClient & { readonly calls: readonly FakeCall[] };

/** Read the body of a request the way a test inspects it. */
async function bodyOf(request: Request): Promise<unknown> {
  if (request.body === null) {
    return undefined;
  }
  const type = request.headers.get("content-type") ?? "";
  if (type.includes("json")) {
    const value: unknown = JSON.parse(await request.text());
    return value;
  }
  return type.startsWith("multipart/form-data") ? request.formData() : request.blob();
}

/** Make the response of one answer. */
function respond(answer: AnyAnswer): Response {
  if (typeof answer === "string") {
    return Response.json(example(answer));
  }
  if ("example" in answer) {
    return Response.json(example(answer.example), { status: answer.status });
  }
  if ("problem" in answer) {
    const headers = { "content-type": "application/problem+json" };
    const problem = { correlation_id: FAKE_CORRELATION, ...answer.problem };
    return Response.json(problem, { status: problem.status, headers });
  }
  if ("body" in answer) {
    const headers = { ...answer.headers, "content-type": answer.type };
    return new Response(answer.body, { status: answer.status, headers });
  }
  return new Response(null, { status: answer.status });
}

/** Whether an answer is a sequence of answers. */
function isSequence(answer: AnyAnswer | readonly AnyAnswer[]): answer is readonly AnyAnswer[] {
  return Array.isArray(answer);
}

/** Refuse the network: a call the middleware let through would be a defect of the fake. */
function refuse(request: Request): Promise<Response> {
  return Promise.reject(
    new Error(`fakeClient: ${request.method} ${request.url} reached the network`),
  );
}

/** How a fake client answers besides what: when. */
export interface FakeTiming {
  /**
   * Hold the answer to a call until the promise given settles — two calls in flight, the
   * second answered first —; nothing, and the call is answered at once. The call is recorded
   * before it is held; `index` counts the calls of its route, from 0.
   */
  readonly hold?: (route: string, index: number) => Promise<unknown> | undefined;
}

/**
 * Hold every call of a fake client until the function given back is called (`timing`); `until`
 * settles then too, for what a test holds besides — a server action that rejects once it settles.
 */
export function held(): {
  readonly timing: FakeTiming;
  readonly until: Promise<void>;
  readonly release: () => void;
} {
  const settles: (() => void)[] = [];
  const until = new Promise<void>((settle) => {
    settles.push(settle);
  });
  return {
    timing: { hold: () => until },
    until,
    release: () => {
      for (const settle of settles) {
        settle();
      }
    },
  };
}

/** The answers of fake clients replaced by those of the service behind the contract, by route. */
const behind = new WeakMap<ApiClient, Map<string, AnyAnswer>>();

/**
 * Make a client that answers each route from the examples of the contract. A call to a route
 * it has no answer for fails the test: an unexpected call is a defect, not an empty page. A
 * table keyed by any string — a `Record<string, string>` — is refused: it would name no
 * operation, and its examples would escape the typing of each. Given a bearer — the session of the
 * front —, each call carries the token it gives, which `calls` records.
 */
export function fakeClient<const A extends FakeAnswers>(
  answers: string extends keyof A ? never : A,
  timing: FakeTiming = {},
  bearer?: Bearer,
): FakeClient {
  const table: Readonly<Record<string, AnyAnswer | readonly AnyAnswer[] | undefined>> = answers;
  const served = new Map<string, number>();
  const calls: { -readonly [K in keyof FakeCall]: FakeCall[K] }[] = [];
  const client = createApiClient({
    address: ADDRESS,
    fetch: refuse,
    ...(bearer === undefined ? {} : { bearer }),
  });

  client.use({
    async onRequest({ request, schemaPath }) {
      const route = `${request.method} ${schemaPath}`;
      const given = table[route] ?? [];
      const sequence = isSequence(given) ? given : [given];
      const index = served.get(route) ?? 0;
      const answer = sequence[Math.min(index, sequence.length - 1)];
      if (answer === undefined) {
        throw new Error(`fakeClient: no answer for ${route}`);
      }
      served.set(route, index + 1);
      // The call takes its place before the first await: calls made together are recorded
      // in the order they were made, whatever their bodies take to read.
      const url = new URL(request.url);
      const call = {
        route,
        path: url.pathname.slice(API_PREFIX.length),
        query: url.searchParams,
        body: undefined as unknown,
        authorization: request.headers.get("Authorization"),
      };
      calls.push(call);
      call.body = await bodyOf(request);
      await timing.hold?.(route, index);
      const response = respond(behind.get(client)?.get(route) ?? answer);
      const change = reshaping.get(client)?.get(route);
      return change === undefined ? response : reshape(response, change, route);
    },
  });

  return Object.assign(client, { calls });
}

/** The JSON bodies the contract declares for an operation, whatever the status. */
type JsonBody<R extends Route> = {
  [S in keyof Responses<R>]: Responses<R>[S] extends {
    content: { "application/json": infer B };
  }
    ? B
    : never;
}[keyof Responses<R>];

/** The changes a test makes to the JSON an example gives, by client and route. */
const reshaping = new WeakMap<ApiClient, Map<string, (body: never) => unknown>>();

/** Serve the `application/json` response with its body changed, its status and headers kept. */
async function reshape(
  response: Response,
  change: (body: never) => unknown,
  route: string,
): Promise<Response> {
  const type = response.headers.get("content-type") ?? "";
  if (response.body === null || type !== "application/json") {
    throw new Error(`fakeClient: ${route} has no JSON body to reshape (${type || "no body"})`);
  }
  const body = JSON.stringify(change((await response.json()) as never));
  const headers = new Headers(response.headers);
  headers.delete("content-length");
  return new Response(body, { status: response.status, headers });
}

/**
 * Change the JSON body a fake client answers one route, whatever the example that gives it: for the
 * answer of the contract that no example holds — a revision whose offers lack a command, say —,
 * which the test derives from the example it would serve. The change gets the body as the route
 * declares it and returns one of the same type, so that the answer stays one of the contract; the
 * status and the headers of the example are kept, and an answer that is not `application/json` —
 * an error envelope, a route without a body — is refused.
 */
export function reshaped<R extends Route>(
  client: FakeClient,
  route: R,
  change: (body: JsonBody<R>) => JsonBody<R>,
): void {
  const changes = reshaping.get(client) ?? new Map<string, (body: never) => unknown>();
  changes.set(route, change);
  reshaping.set(client, changes);
}

/**
 * Make a fake client answer one operation as the service does where it is behind the contract: a
 * refusal the contract no longer declares for it — the 404 of a read it does not serve yet —,
 * which `fakeClient` refuses to type. The call
 * still needs an answer of the contract, and is recorded as any other, but is answered the
 * envelope given. Only for a screen that must stand against the service as it is: an answer the
 * contract declares goes through `fakeClient`.
 */
export function behindTheContract(client: FakeClient, route: Route, problem: Problem): FakeClient {
  const replaced = behind.get(client) ?? new Map<string, AnyAnswer>();
  replaced.set(route, { problem });
  behind.set(client, replaced);
  return client;
}

/**
 * Make a fake client answer one operation with a variant of an example of the contract: the body
 * of the example with the fields given, in the status of the example. The counterfactual of a
 * value the generated examples do not hold — a severity computed from a line entered, which the
 * service alone computes (#6901). The shape is the example's: only values change.
 */
export function varying(
  client: FakeClient,
  route: Route,
  name: string,
  status: number,
  changes: Readonly<Record<string, unknown>>,
): FakeClient {
  const replaced = behind.get(client) ?? new Map<string, AnyAnswer>();
  const body = JSON.stringify({ ...(example(name) as object), ...changes });
  replaced.set(route, { body, type: "application/json", status });
  behind.set(client, replaced);
  return client;
}

/**
 * The rejection of `fetch` when the service is down, as undici makes it: the connection refused
 * (`ECONNREFUSED`), so that a write is known not to have left — a rejection that names no code is a
 * write that may have (`Dropped`, US-2240).
 */
export function refusedConnection(): TypeError {
  const code = "ECONNREFUSED";
  return new TypeError("fetch failed", { cause: Object.assign(new Error(code), { code }) });
}

/**
 * Make a client of the API whose every call finds the API out of reach: `fetch` rejects, as when
 * the service is down, and the client marks it `Unreachable` — what the decoder says as such.
 */
export function unreachable(): ApiClient {
  return createApiClient({
    address: ADDRESS,
    fetch: () => Promise.reject(refusedConnection()),
  });
}
