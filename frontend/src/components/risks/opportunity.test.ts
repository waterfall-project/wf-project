// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { isOpportunity } from "./opportunity";

describe("the reading of an opportunity", () => {
  it.each([
    ["-0.01", true],
    ["-12500.50", true],
    ["-0.00", false],
    ["-0", false],
    ["0.00", false],
    ["3.50", false],
  ])("reads the severity %s as an opportunity: %s [WF-RIS-0080]", (severity, expected) => {
    expect(isOpportunity(severity)).toBe(expected);
  });
});
