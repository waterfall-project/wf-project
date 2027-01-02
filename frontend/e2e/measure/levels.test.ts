// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The numbers the environment gives `make measure` (`levels.ts`), and what is refused. */
import { describe, expect, it } from "vitest";

import { one, userLevels } from "./levels";

describe("userLevels", () => {
  it("takes one, four and eight users when the environment names none [US-5470]", () => {
    expect(userLevels({})).toEqual([1, 4, 8]);
    expect(userLevels({ E2E_MEASURE_USERS: "" })).toEqual([1, 4, 8]);
  });

  it("takes the levels named, a single user among them [US-5470]", () => {
    expect(userLevels({ E2E_MEASURE_USERS: " 8  1 " })).toEqual([8, 1]);
  });

  it("refuses a list without 1, naming the variable [US-5470]", () => {
    expect(() => userLevels({ E2E_MEASURE_USERS: "4 8" })).toThrow(
      "E2E_MEASURE_USERS must name 1: only a user alone can fail the measure, 4 8 never would",
    );
  });

  it("refuses what is no whole number of 1 or more [US-5470]", () => {
    for (const named of ["0 1", "1 2.5", "1 x"]) {
      expect(() => userLevels({ E2E_MEASURE_USERS: named })).toThrow(
        `E2E_MEASURE_USERS must be whole numbers of 1 or more: ${named}`,
      );
    }
  });
});

describe("one", () => {
  it("refuses several numbers rather than take the first [US-5470]", () => {
    expect(one({}, "E2E_MEASURE_PASSES", "5")).toBe(5);
    expect(() => one({ E2E_MEASURE_PASSES: "2 3" }, "E2E_MEASURE_PASSES", "5")).toThrow(
      "E2E_MEASURE_PASSES must be one whole number of 1 or more: 2 3",
    );
  });
});
