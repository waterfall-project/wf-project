// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { yearsOfTheRun } from "./current-rates";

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
