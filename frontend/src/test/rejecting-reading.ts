// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The fake back with the reading of the revision opened rejected, as an action of Next that fails
 * rejects (US-4910): every other call goes to the client given.
 */
import type { ApiClient } from "@/api/client";

const READ_ROUTE = "/projects/{project_id}/revisions/{revision_id}";

/** The client given, whose `GET` of a revision rejects. */
export function rejectingReading(client: ApiClient): ApiClient {
  return new Proxy(client, {
    get: (target, key) =>
      key === "GET"
        ? (route: string, ...rest: unknown[]) =>
            route === READ_ROUTE
              ? Promise.reject(new Error("the server of Next fails"))
              : (target.GET as (...args: unknown[]) => unknown)(route, ...rest)
        : (Reflect.get(target, key) as unknown),
  });
}
