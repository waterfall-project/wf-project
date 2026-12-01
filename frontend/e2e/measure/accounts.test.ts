// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import type { Browser } from "@playwright/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { LocalPerson } from "../service/realm";

const asked: string[] = [];

vi.mock("../service/realm", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../service/realm")>()),
  frontToken: vi.fn((_browser: unknown, person: { login: string }) => {
    asked.push(person.login);
    return Promise.resolve(`token-${String(asked.length)}`);
  }),
}));

import { renewedToken } from "./accounts";

const PERSON: LocalPerson = {
  id: "u1",
  login: "u1@example.org",
  email: "u1@example.org",
  password: "x",
  name: "U One",
};
const BROWSER = {} as Browser;

describe("the token of an account of the measure [WF-QUA-0060]", () => {
  beforeEach(() => {
    asked.length = 0;
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-28T10:00:00Z"));
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("asks the token once and gives it again while it is young", async () => {
    const token = renewedToken(BROWSER, PERSON);
    expect(await token()).toBe("token-1");
    vi.advanceTimersByTime(3 * 60_000);
    expect(await token()).toBe("token-1");
    expect(asked).toEqual(["u1@example.org"]);
  });

  it("asks it again once it is older than four minutes", async () => {
    const token = renewedToken(BROWSER, PERSON);
    expect(await token()).toBe("token-1");
    vi.advanceTimersByTime(4 * 60_000 + 1);
    expect(await token()).toBe("token-2");
    expect(await token()).toBe("token-2");
    expect(asked).toHaveLength(2);
  });

  it("keeps a token for each caller apart", async () => {
    const first = renewedToken(BROWSER, PERSON);
    const second = renewedToken(BROWSER, PERSON);
    expect(await first()).toBe("token-1");
    expect(await second()).toBe("token-2");
    expect(await first()).toBe("token-1");
  });
});
