// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The lanes a frieze holds against those its account keeps, over the page read anew [US-4820]. */
import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import type { Dated } from "@/api/problem";
import { useKeptWriter } from "@/components/grid/settings";

import { useKeptLanes } from "./kept-lanes";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

const TASK = "01926f3a-7c00-7000-8000-000000000101";

const LOST: Dated = { kind: "unreachable", sent: true };
const DONE: Dated = { kind: "done", data: null };
const REFUSED: Dated = {
  kind: "refused",
  problem: { code: "VALIDATION_FAILED", status: 422 },
  conflictingObjectId: null,
};

/**
 * The lanes of a frieze and their writer, over a service whose every write waits to be ended by
 * the test: the account kept the task in the lane 0.
 */
function frieze() {
  const writes: { end: (r: Dated) => void }[] = [];
  const write = () =>
    new Promise<Dated>((end) => {
      writes.push({ end });
    });
  const { result } = renderHook(() => {
    const lanes = useKeptLanes({ [TASK]: 0 });
    const writer = useKeptWriter<TimelinePreferences>("steering", write, lanes.settled);
    return { ...lanes, writer };
  });
  return {
    move: (lane: number) => {
      act(() => {
        result.current.setPlaced({ [TASK]: lane });
        result.current.writer.writeNow({ lanes: { [TASK]: lane } });
      });
    },
    end: async (rank: number, answer: Dated) => {
      await act(async () => {
        writes[rank - 1]?.end(answer);
        await Promise.resolve();
      });
    },
    read: (lane: number) => {
      act(() => {
        result.current.reread({ [TASK]: lane }, Date.now(), result.current.writer.pending());
      });
    },
    shown: () => result.current.placed?.[TASK],
  };
}

describe("the lanes a frieze holds over a page read anew [US-4820]", () => {
  it("takes a lane put back elsewhere after a write accepted [US-4820]", async () => {
    const at = frieze();
    at.move(1);
    await at.end(1, DONE);
    at.read(0);
    expect(at.shown()).toBe(0);
  });

  it("takes what the page brings after a write without answer [US-4820]", async () => {
    const at = frieze();
    at.move(1);
    await at.end(1, LOST);
    expect(at.shown()).toBe(1);
    at.read(0);
    expect(at.shown()).toBe(0);
  });

  it("keeps a move in flight over the page read anew, then holds what it wrote [US-4820]", async () => {
    const at = frieze();
    at.move(1);
    at.read(2);
    expect(at.shown()).toBe(1);
    await at.end(1, DONE);
    expect(at.shown()).toBe(1);
    // Moved elsewhere again where the page had read it: new against what was written since.
    at.read(2);
    expect(at.shown()).toBe(2);
  });

  it("goes back to the lanes read during a write that is refused [US-4820]", async () => {
    const at = frieze();
    at.move(1);
    at.read(2);
    await at.end(1, REFUSED);
    expect(at.shown()).toBe(2);
  });

  it("leaves a move refused on the screen when no page was read while it waited [US-4820]", async () => {
    const at = frieze();
    at.move(1);
    await at.end(1, DONE);
    at.move(2);
    await at.end(2, REFUSED);
    expect(at.shown()).toBe(2);
  });

  it("forgets a reading once a later write is accepted [US-4820]", async () => {
    const at = frieze();
    at.move(1);
    at.read(2);
    await at.end(1, DONE);
    at.move(3);
    await at.end(2, REFUSED);
    expect(at.shown()).toBe(3);
  });
});
