// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import type { APIRequestContext, Browser, Page } from "@playwright/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const realm = vi.hoisted(() => ({
  openLink: vi.fn(),
  setPassword: vi.fn(),
  expectPasswordSet: vi.fn(),
  localAccount: vi.fn(),
  accountAdministrator: vi.fn(),
}));

vi.mock("../service/realm", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../service/realm")>()),
  ADMINISTRATOR: { email: "admin@example.org", login: "admin", password: "x", name: "Admin" },
  ...realm,
}));

import { administratorReady, MEASURE_REALM_PAGE, measureUsers } from "./accounts";

const PAGE = { close: vi.fn() } as unknown as Page;
const BROWSER = { newPage: vi.fn(() => Promise.resolve(PAGE)) } as unknown as Browser;

/**
 * The wait of 30 s of a page of the realm (`MEASURE_REALM_PAGE`) is the one the functions of
 * `e2e/service/realm.ts` receive: on a realm restored and busy, the measure of a version failed
 * under the 5 s of `expect` (2026-11-28), and nothing else would redden if the wait stopped there.
 */
describe("the wait of the pages of the realm, in the measure [US-4770]", () => {
  beforeEach(() => {
    vi.stubEnv("E2E_INSTALLATION_LINK", "https://realm.example.org/link");
    realm.accountAdministrator.mockResolvedValue({ giveAlso: vi.fn() });
    realm.localAccount.mockResolvedValue({ id: "u1" });
  });
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.clearAllMocks();
  });

  it("is 30 s", () => {
    expect(MEASURE_REALM_PAGE).toBe(30_000);
  });

  it("reaches the three functions that set the password of the administrator", async () => {
    await administratorReady(BROWSER);
    expect(realm.openLink).toHaveBeenCalledWith(
      PAGE,
      "https://realm.example.org/link",
      MEASURE_REALM_PAGE,
    );
    expect(realm.setPassword).toHaveBeenCalledWith(PAGE, expect.any(String), MEASURE_REALM_PAGE);
    expect(realm.expectPasswordSet).toHaveBeenCalledWith(PAGE, MEASURE_REALM_PAGE);
  });

  it("reaches the function that makes each account of the measure, and its probe", async () => {
    await measureUsers(BROWSER, {} as APIRequestContext, 2);
    expect(realm.localAccount).toHaveBeenCalledTimes(3);
    for (const call of realm.localAccount.mock.calls) {
      expect(call[2]).toBe(MEASURE_REALM_PAGE);
    }
  });
});
