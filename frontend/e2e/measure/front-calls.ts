// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The requests the server of Next makes of the API, as it sees them (US-5430): loaded into that
 * server by `--import` for the ventilation of `make measure-version` alone
 * (`playwright.config.ts`),
 * it writes one line of JSON for each request answered or failed, to the file `E2E_FRONT_CALLS`
 * names, which the measure empties as it starts. The
 * log of the API times a request from the moment the API takes it up: the front sees it from the
 * moment it asks, its wait for the API included. Node's own `fetch` tells them on the diagnostics
 * channels of undici, which change nothing of what the server does.
 */
import { subscribe } from "node:diagnostics_channel";
import { appendFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";

/** A request as undici tells it on its channels. */
interface Asked {
  readonly method: string;
  readonly path: string;
}

/** The headers of an answer, names and values in turn, as undici hands them. */
interface Answered {
  readonly request: Asked;
  readonly response: { readonly headers: readonly Buffer[] };
}

/** A request of the API the front made, on the clock of the workstation, in milliseconds. */
export interface FrontCall {
  readonly method: string;
  readonly path: string;
  readonly start: number;
  readonly end: number;
  readonly correlation: string;
  /** The request ended in an error, not in an answer: `end` is when it failed. */
  readonly failed?: true;
}

/** The value of a header among names and values in turn; empty when it is absent. */
function headerOf(headers: readonly Buffer[], name: string): string {
  for (let at = 0; at + 1 < headers.length; at += 2) {
    if (headers[at]?.toString().toLowerCase() === name) {
      return headers[at + 1]?.toString() ?? "";
    }
  }
  return "";
}

/** Keep each request of the API from its creation to the end of its answer, or to its failure. */
export function recorder(keep: (call: FrontCall) => void, now: () => number) {
  const started = new WeakMap<Asked, { start: number; correlation: string }>();
  const ended = ({ request }: { request: Asked }, failed: boolean): void => {
    const one = started.get(request);
    if (one !== undefined) {
      started.delete(request);
      const { method, path } = request;
      const { start, correlation } = one;
      keep({ method, path, start, end: now(), correlation, ...(failed ? { failed } : {}) });
    }
  };
  return {
    create: ({ request }: { request: Asked }): void => {
      if (request.path.startsWith("/api/v1/")) {
        started.set(request, { start: now(), correlation: "" });
      }
    },
    headers: ({ request, response }: Answered): void => {
      const one = started.get(request);
      if (one !== undefined) {
        one.correlation = headerOf(response.headers, "x-correlation-id");
      }
    },
    trailers: (message: { request: Asked }): void => {
      ended(message, false);
    },
    error: (message: { request: Asked }): void => {
      ended(message, true);
    },
  };
}

const file = process.env.E2E_FRONT_CALLS;
if (file !== undefined && file !== "") {
  mkdirSync(dirname(file), { recursive: true });
  const on = recorder(
    (call) => {
      appendFileSync(file, `${JSON.stringify(call)}\n`);
    },
    () => performance.timeOrigin + performance.now(),
  );
  subscribe("undici:request:create", (message) => {
    on.create(message as { request: Asked });
  });
  subscribe("undici:request:headers", (message) => {
    on.headers(message as Answered);
  });
  subscribe("undici:request:trailers", (message) => {
    on.trailers(message as { request: Asked });
  });
  subscribe("undici:request:error", (message) => {
    on.error(message as { request: Asked });
  });
}
