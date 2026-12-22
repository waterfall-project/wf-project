// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The read of a screen that finds its session lost leads to the sign-in page in a render, where
 * `cache` holds one value per request, and not outside it (#7063).
 */
import { describe, expect, it, vi } from "vitest";

import { createApiClient } from "@/api/client";

import { leadLostSessionOfRender } from "./request";
import { SessionLost } from "./tokens";

const render = vi.hoisted(() => ({ memoizing: false }));

// `cache` as the render of Next has it: one result per function, for the request.
vi.mock("react", async (original) => ({
  ...(await original<typeof import("react")>()),
  cache: <A extends unknown[], R>(compute: (...args: A) => R): ((...args: A) => R) => {
    let held: { readonly value: R } | undefined;
    return (...args: A) => {
      if (!render.memoizing) {
        return compute(...args);
      }
      held ??= { value: compute(...args) };
      return held.value;
    };
  },
}));

vi.mock("@/api/server", () => ({
  serverClient: () =>
    createApiClient({
      address: "http://api.invalid",
      bearer: () => Promise.reject(new SessionLost()),
    }),
}));

vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "x-waterfall-screen": "/account" })),
}));

describe("a session lost found by the read of a screen", () => {
  it("is led to the sign-in page by a redirect in a render [WF-SEC-0020-A]", async () => {
    render.memoizing = true;
    const error: unknown = await leadLostSessionOfRender().then(
      () => undefined,
      (thrown: unknown) => thrown,
    );
    expect(String((error as { digest?: unknown } | undefined)?.digest)).toBe(
      "NEXT_REDIRECT;replace;/login?next=%2Faccount;307;",
    );
  });

  it("is left as it is outside a render: an action says it itself [WF-SEC-0020-A]", async () => {
    render.memoizing = false;
    await expect(leadLostSessionOfRender()).resolves.toBeUndefined();
  });
});
