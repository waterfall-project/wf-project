// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { followsSize } from "./follows-size";

describe("whether a chart is drawn anew at each size", () => {
  it("is so for an option that says it places something by the width, even with no curve named [US-5540]", () => {
    expect(followsSize({ series: [{ type: "line" }] })).toBe(false);
    expect(followsSize({ series: [{ type: "line" }], followsWidth: true })).toBe(true);
  });
});
