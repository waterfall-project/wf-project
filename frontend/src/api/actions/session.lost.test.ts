// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The sign-out of a session the front lost, with the client of the API, the session of the request
 * and the `cache` of React as the server of Next has them — no double of any (#689, #7063): a
 * session lost leads the root layout to the sign-in page by a redirect, and the sign-out, an
 * action, is not led there; it arms the silent sign-in that closes every workstation.
 */
import { randomUUID } from "node:crypto";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { takeSignOut } from "@/session/store";
import { SESSION_COOKIE } from "@/session/tokens";
import { type CookieJar, cookieJar, withTestRedis } from "@/test/session";

import { signOut } from "./session";

const request = vi.hoisted(() => ({ jar: undefined as CookieJar | undefined }));

// The cookies of the request and the screen the proxy wrote down: what the server of Next gives.
vi.mock("next/headers", () => ({
  cookies: () => Promise.resolve(request.jar),
  headers: () => Promise.resolve(new Headers({ "x-waterfall-screen": "/account" })),
}));

withTestRedis();

beforeEach(() => {
  vi.stubEnv("WATERFALL_AUTH", undefined);
  vi.stubEnv("WATERFALL_API_ADDRESS", "http://api.test");
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("the sign-out of a session the front lost", () => {
  it("arms the silent sign-in that closes every workstation, not led to the sign-in page as a screen is, the request not leaving (#689, #7063) [WF-SEC-0020-A]", async () => {
    const lost = randomUUID();
    request.jar = cookieJar({ [SESSION_COOKIE]: lost });
    const sent: unknown[] = [];
    vi.stubGlobal("fetch", (input: unknown) => {
      sent.push(input);
      return Promise.resolve(new Response(null, { status: 204 }));
    });

    const left = await signOut();

    expect(left.kind).toBe("left");
    const address = new URL(left.kind === "left" ? left.address : "", "https://front.test");
    expect(address.pathname).toBe("/login");
    expect(address.searchParams.get("next")).toBeNull();
    const ticket = address.searchParams.get("sign_out") ?? "";
    expect(await takeSignOut(ticket, lost)).toBe(true);
    expect(sent).toEqual([]);
  });
});
