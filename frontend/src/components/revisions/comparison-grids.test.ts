// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { ProjectContext } from "@/navigation/context";

import { comparisonTargets } from "./comparison-grids";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const DRAFT = "01926f3a-7c00-7000-8000-000000000102";
const BASE = "01926f3a-7c00-7000-8000-000000000100";

/** The context of a screen of the project, reading the revision given, if any. */
function context(revisionId: string | undefined): ProjectContext {
  return {
    projectId: PROJECT,
    revisionId,
    revisionInPath: revisionId !== undefined,
    parameters: new URLSearchParams(),
  };
}

describe("the grids a revision can be compared in", () => {
  it("are the planning, the estimate and the remaining, in that order, whatever the order of the permissions [US-2370]", () => {
    const targets = comparisonTargets(context(DRAFT), BASE, [
      "remaining.read",
      "estimate.read",
      "planning.read",
    ]);
    expect(targets.map((target) => target.key)).toEqual(["planning", "estimate", "remaining"]);
    // Each grid at the address of the revision read, the revision of the row as its base.
    expect(targets.map((target) => target.href)).toEqual(
      ["planning", "estimate", "remaining"].map(
        (grid) => `/projects/${PROJECT}/revisions/${DRAFT}/${grid}?base_revision_id=${BASE}`,
      ),
    );
  });

  it("leave out a grid the session may not read [US-2370]", () => {
    expect(
      comparisonTargets(context(DRAFT), BASE, ["remaining.read", "planning.read"]).map(
        (target) => target.key,
      ),
    ).toEqual(["planning", "remaining"]);
  });

  it("are none when no revision is read, which no grid can be opened in: no target without an address [US-2370]", () => {
    expect(
      comparisonTargets(context(undefined), BASE, [
        "planning.read",
        "estimate.read",
        "remaining.read",
      ]),
    ).toEqual([]);
  });
});
