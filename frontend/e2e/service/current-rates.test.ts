// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import type { APIRequestContext, Browser } from "@playwright/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const realm = vi.hoisted(() => ({
  accountAdministrator: vi.fn(),
  accountToken: vi.fn(),
  localAccount: vi.fn(),
}));

vi.mock("./realm", () => ({ API: "https://realm.example.org/api", ...realm }));

import { enterRatesOfTheRun, missingRates, yearsOfTheRun } from "./current-rates";

// The years the preparation rates, the instant of the run given, so that they hold whatever the
// year the test runs in.
describe("the years of the rates a run prepares", () => {
  it.each([
    ["in the middle of the year", "2040-06-15T12:00:00Z", [2040]],
    ["on the first day of a year, the year before too", "2041-01-01T07:00:00Z", [2040, 2041]],
    ["on the last day of a year, the year after too", "2040-12-31T23:00:00Z", [2040, 2041]],
  ])("is, %s, those of the day and of its neighbours [US-5410]", (_, now, years) => {
    expect(yearsOfTheRun(Date.parse(now))).toEqual(years);
  });
});

const rate = (category: string, year: number) => ({
  cost_category_id: category,
  year,
  amount: "85.00",
  lock_version: 1,
});

describe("the rates a run lacks", () => {
  it("are, on a first of January, those of the latest year, whose hole stays [US-5410]", () => {
    const cells = [rate("rated", 2025), rate("left", 2025), rate("rated", 2026)];
    const years = yearsOfTheRun(Date.parse("2027-01-01T07:00:00Z"));

    expect(missingRates(cells, years)).toEqual([rate("rated", 2027)]);
  });

  it("are those of the latest year for each year of the run after it [US-5410]", () => {
    expect(missingRates([rate("rated", 2038)], [2040, 2041])).toEqual([
      rate("rated", 2040),
      rate("rated", 2041),
    ]);
  });

  it("do not come from a column further ahead than the run [US-5410]", () => {
    const cells = [rate("rated", 2026), rate("added", 2089)];

    expect(missingRates(cells, [2027])).toEqual([rate("rated", 2027)]);
  });

  it("are none where no year is rated [US-5410]", () => {
    expect(missingRates([], [2027])).toEqual([]);
  });
});

// The account that enters the rates, the realm and the interface being stand-ins.
describe("the account that enters the rates of a run", () => {
  const browser = {} as Browser;
  const manager = { id: "u1", email: "manager@example.org" };
  const giveAlso = vi.fn();
  const retire = vi.fn();
  const answer = (status: number) => ({
    status: () => status,
    json: () => Promise.resolve({ rows: [{ cells: [rate("rated", 2040), null] }] }),
  });
  const calls = (status: number) => {
    const get = vi.fn(() => Promise.resolve(answer(status)));
    const put = vi.fn(() => Promise.resolve(answer(200)));
    return { get, put, context: { get, put } as unknown as APIRequestContext };
  };

  beforeEach(() => {
    vi.useFakeTimers({ now: Date.parse("2041-06-15T12:00:00Z") });
    realm.accountAdministrator.mockResolvedValue({ giveAlso, retire });
    realm.localAccount.mockResolvedValue(manager);
    realm.accountToken.mockResolvedValue("token");
    retire.mockResolvedValue(undefined);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.resetAllMocks();
  });

  it("waits for the pages of the realm as told, enters the rates, is retired [US-5410]", async () => {
    const { put, context } = calls(200);

    await enterRatesOfTheRun(browser, context, 30_000);

    expect(realm.localAccount).toHaveBeenCalledWith(browser, expect.anything(), 30_000);
    expect(put).toHaveBeenCalledWith(
      "https://realm.example.org/api/reference/cost-categories/rated/hourly-rates/2041",
      { headers: { Authorization: "Bearer token" }, data: { amount: "85.00" } },
    );
    expect(retire).toHaveBeenCalledWith(manager.email);
  });

  it("is retired when the entry fails [US-5410]", async () => {
    await expect(enterRatesOfTheRun(browser, calls(403).context)).rejects.toThrow(
      "GET hourly-rates",
    );
    expect(retire).toHaveBeenCalledWith(manager.email);
  });

  it("leaves the error of the entry when its retirement fails too [US-5410]", async () => {
    const warned = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const left = new Error("not retired");
    retire.mockRejectedValue(left);

    await expect(enterRatesOfTheRun(browser, calls(403).context)).rejects.toThrow(
      "GET hourly-rates",
    );
    expect(warned).toHaveBeenCalledWith(expect.any(String), left);
  });

  it("fails by its retirement when the rates were entered [US-5410]", async () => {
    retire.mockRejectedValue(new Error("not retired"));

    await expect(enterRatesOfTheRun(browser, calls(200).context)).rejects.toThrow("not retired");
  });
});
