// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { aimless, type Step } from "./undo-aims";

const CHANGE: Step = { kind: "change" };
const VOID: Step = { kind: "change", failed: true };
const UNDO: Step = { kind: "undo" };
const REFUSED_UNDO: Step = { kind: "undo", failed: true };
const REDO: Step = { kind: "redo" };
const REFUSED_REDO: Step = { kind: "redo", failed: true };

describe("the undos and the redos that have nothing to undo or redo [US-5740]", () => {
  it.each<[string, readonly Step[], readonly number[]]>([
    ["an undo of the history of before", [UNDO, UNDO], []],
    ["an undo of the change that wrote nothing", [VOID, UNDO], [1]],
    ["the undo that follows it, aimed at the history of before", [VOID, UNDO, UNDO], [1]],
    ["an undo of a change asked after it", [VOID, CHANGE, UNDO], []],
    ["the second of two undos, aimed at it", [VOID, CHANGE, UNDO, UNDO], [3]],
    ["an undo of the last change, which wrote nothing", [CHANGE, VOID, UNDO, UNDO], [2]],
    ["a redo of the undo given up", [VOID, UNDO, REDO], [1, 2]],
    ["a redo of an undo done", [VOID, CHANGE, UNDO, REDO], []],
    ["a redo asked after the change that wrote nothing", [VOID, REDO], [1]],
    [
      "the undos behind an undo refused, whose change is in the way",
      [CHANGE, REFUSED_UNDO, UNDO, UNDO],
      [1, 2, 3],
    ],
    ["a redo of an undo refused", [REFUSED_UNDO, REDO], [0, 1]],
    ["an undo of a change asked after an undo refused", [REFUSED_UNDO, CHANGE, UNDO], [0]],
    ["an undo of a redo refused", [UNDO, REFUSED_REDO, UNDO], [1, 2]],
  ])("are, for %s, those expected [US-5740]", (_, steps, expected) => {
    // Each its own step, as in the queue.
    const asked = steps.map((step) => ({ ...step }));
    const lost = aimless(asked);
    expect(asked.flatMap((step, at) => (lost.has(step) ? [at] : []))).toEqual(expected);
  });
});
