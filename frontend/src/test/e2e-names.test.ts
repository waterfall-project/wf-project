// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { FOLLOWING_ONE, beginning } from "../../e2e/names";

describe("the names of the controls", () => {
  it("beginning is anchored at the start of the name (#3969)", () => {
    expect(beginning("Tâches").test("Tâches et messages")).toBe(true);
    expect(beginning("Tâches").test("Mes Tâches")).toBe(false);
  });

  it("FOLLOWING_ONE knows one task followed, not two (#5051)", () => {
    expect(FOLLOWING_ONE.test("Tâches et messages\u00a0: 1 tâche suivie")).toBe(true);
    expect(FOLLOWING_ONE.test("Tâches et messages\u00a0: 2 tâches suivies")).toBe(false);
  });
});
