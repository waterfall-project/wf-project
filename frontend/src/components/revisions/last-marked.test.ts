// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { lastMarkedOf } from "./last-marked";

type One = Parameters<typeof lastMarkedOf>[0][number];

function revision(id: string, name: string | null, markedAt: string | null, status = "marked") {
  return {
    revision_id: id,
    version_name: name,
    marked_at: markedAt,
    status,
  } as One;
}

describe("the last revision marked of a project", () => {
  it("is the one marked last, whatever the order of the history [US-4220]", () => {
    expect(
      lastMarkedOf([
        revision("b", "V2", "2026-03-01T10:00:00Z"),
        revision("c", "V3", "2026-05-01T10:00:00Z"),
        revision("a", "V1", "2026-01-01T10:00:00Z"),
      ]),
    ).toEqual({ revisionId: "c", versionName: "V3" });
  });

  it("compares instants, not texts: two offsets of the instants order by the instant [US-4220]", () => {
    // 10:00+05:00 is 05:00Z, before 08:00Z, though the text « 10:00 » follows « 08:00 ».
    expect(
      lastMarkedOf([
        revision("a", "V1", "2026-03-01T10:00:00+05:00"),
        revision("b", "V2", "2026-03-01T08:00:00Z"),
      ]),
    ).toEqual({ revisionId: "b", versionName: "V2" });
  });

  it("is undefined when none is marked [US-4220]", () => {
    expect(lastMarkedOf([])).toBeUndefined();
    expect(lastMarkedOf([revision("a", null, null, "draft")])).toBeUndefined();
  });
});
