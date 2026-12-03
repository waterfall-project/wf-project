// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { ProjectState } from "@/api/project-state";

import { isTerminalState } from "./exits";

describe("isTerminalState", () => {
  // WF-CYC-0080, WF-CYC-0100: completed, lost and abandoned are the terminal states.
  const expected: Record<ProjectState, boolean> = {
    created: false,
    pricing: false,
    in_progress: false,
    completed: true,
    lost: true,
    abandoned: true,
  };

  it.each(Object.entries(expected))("%s -> %s", (state, terminal) => {
    expect(isTerminalState(state)).toBe(terminal);
  });
});
