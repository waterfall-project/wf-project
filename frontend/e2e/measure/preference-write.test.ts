// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The write of the preferences of a grid, told by what it writes (`preference-write.ts`). */
import { describe, expect, it } from "vitest";

import { writesHidden } from "./preference-write";

const body = (grid: string, hidden: string[]) =>
  JSON.stringify([grid, { known_columns: ["progress"], hidden_columns: hidden }]);

describe("writesHidden", () => {
  it("takes the write that hides the column in the grid [US-5470]", () => {
    expect(writesHidden(body("planning", ["note", "progress"]), "planning", "progress")).toBe(true);
  });

  it("refuses the write that shows it, which knows it all the same [US-5470]", () => {
    expect(writesHidden(body("planning", ["note"]), "planning", "progress")).toBe(false);
  });

  it("refuses another grid, another action and no body [US-5470]", () => {
    expect(writesHidden(body("estimate", ["progress"]), "planning", "progress")).toBe(false);
    expect(writesHidden('[{"hidden_columns":["progress"]}]', "planning", "progress")).toBe(false);
    expect(writesHidden('["planning",null]', "planning", "progress")).toBe(false);
    expect(writesHidden("not JSON", "planning", "progress")).toBe(false);
    expect(writesHidden(null, "planning", "progress")).toBe(false);
  });
});
