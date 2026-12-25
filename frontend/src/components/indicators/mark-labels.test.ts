// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { cutMark, type MarkText, wholeMarks } from "./mark-labels";

/** Wide letters 12 px, narrow ones 3, any other 6. */
function measure(text: string): number {
  return Array.from(text).reduce(
    (sum, letter) => sum + ("WM".includes(letter) ? 12 : "il".includes(letter) ? 3 : 6),
    0,
  );
}

/** An axis of 1000 px over instants 0 to 1000, the curve ending at 900, 120 px up each line. */
const FRAME = { low: 0, high: 1000, last: 900, width: 1000, room: 120 };

const marks = (...at: number[]): MarkText[] =>
  at.map((each, rank) => ({ at: each, text: `Référence avenant ${String(rank + 1)} 2026` }));

describe("the name of a mark on the screen [US-5540]", () => {
  it("is cut by the width of its letters, not by their number, its date left whole", () => {
    expect(cutMark("iiiiiiiiiiiiiiiiiiii", "2026", 120, measure)).toBe("iiiiiiiiiiiiiiiiiiii 2026");
    const wide = cutMark("WWWWWWWWWWWW", "2026", 120, measure);
    expect(wide).toBe("WWWWWWW… 2026");
    expect(measure(wide)).toBeLessThanOrEqual(120);
  });

  it("leaves the ellipsis and the date when no letter fits", () => {
    expect(cutMark("WWWW", "2026", 20, measure)).toBe("… 2026");
  });
});

describe("the names of the marks in the exported image [US-5540]", () => {
  it("writes each name whole, on lines no longer than the room up its line", () => {
    const name = `${"W".repeat(30)} 2026`;
    const [label] = wholeMarks([{ at: 100, text: name }], FRAME, measure);
    const lines = label?.text.split("\n") ?? [];
    expect(lines.join("").replace(" ", "")).toBe(name.replace(" ", ""));
    expect(Math.max(...lines.map(measure))).toBeLessThanOrEqual(FRAME.room);
  });

  it("writes two names of the same start apart, each on its own line", () => {
    const [first, second] = wholeMarks(marks(100, 500), FRAME, measure);
    expect(first?.text.replace("\n", " ")).toBe("Référence avenant 1 2026");
    expect(second?.text.replace("\n", " ")).toBe("Référence avenant 2 2026");
    expect([first?.left, second?.left]).toEqual([false, false]);
  });

  it("writes together, one after the other, the marks too close to write apart", () => {
    const [first, second, third] = wholeMarks(marks(100, 110, 130), FRAME, measure);
    expect([first, second]).toEqual([undefined, undefined]);
    expect(third?.text.replaceAll("\n", " ")).toBe(
      "Référence avenant 1 2026 Référence avenant 2 2026 Référence avenant 3 2026",
    );
  });

  it("writes on the left of its line a mark whose name would reach the end of the curve", () => {
    const [label] = wholeMarks(marks(890), FRAME, measure);
    expect(label?.left).toBe(true);
    // Two close ones there stand at the line of the first, leftwards.
    const [first, second] = wholeMarks(marks(880, 890), FRAME, measure);
    expect(first?.left).toBe(true);
    expect(second).toBeUndefined();
  });
});
