// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import {
  type MarkNote,
  markNotes,
  markNumbers,
  type MarkText,
  NOTE_LINE_HEIGHT,
} from "./mark-labels";

/** Wide letters 12 px, narrow ones 3, any other 6. */
function measure(text: string): number {
  return Array.from(text).reduce(
    (sum, letter) => sum + ("WM".includes(letter) ? 12 : "il".includes(letter) ? 3 : 6),
    0,
  );
}

/** An image of 1280 px, the plot between its margins, the axis over sixty instants. */
const FRAME = { low: 0, high: 6000, width: 1280, left: 48, right: 144, bottom: 32 };

const marks = (...at: number[]): MarkText[] =>
  at.map((each, rank) => ({ at: each, text: `Référence avenant ${String(rank + 1)} 2026` }));

/** The pixels a note takes, from the bottom left corner of the plot, downwards. */
function box({ text, x, y, entry }: MarkNote) {
  const lines = text.split("\n");
  const width = Math.max(...lines.map(measure));
  const height = lines.length * NOTE_LINE_HEIGHT;
  const left = entry ? x : x - width / 2;
  const top = entry ? y : y - height;
  return { left, right: left + width, top, bottom: top + height };
}

/** The pairs of notes whose boxes meet. */
function overlaps(notes: readonly MarkNote[]): string[] {
  const boxes = notes.map(box);
  return boxes.flatMap((one, rank) =>
    boxes
      .slice(rank + 1)
      .flatMap((other, next) =>
        one.left < other.right &&
        other.left < one.right &&
        one.top < other.bottom &&
        other.top < one.bottom
          ? [`${notes[rank]?.text ?? ""} / ${notes[rank + next + 1]?.text ?? ""}`]
          : [],
      ),
  );
}

describe("the marks of the exported image [US-5540]", () => {
  it("numbers sixty monthly marks and lists their names of a hundred letters whole, each within the image, none over another", () => {
    const names = Array.from({ length: 60 }, (_, rank) =>
      `Avenant ${String(rank + 1)} ${"WM ".repeat(40)}`.slice(0, 100),
    );
    const { notes, foot } = markNotes(
      names.map((name, rank) => ({ at: 100 * rank, text: `${name} 2026` })),
      FRAME,
      measure,
    );
    const numbers = notes.filter((note) => !note.entry);
    const entries = notes.filter((note) => note.entry);
    expect(numbers.map((note) => note.text)).toEqual(names.map((_, rank) => String(rank + 1)));
    const spaceless = (text: string) => text.replace(/\s/g, "");
    expect(entries.map((note) => spaceless(note.text))).toEqual(
      names.map((name, rank) => spaceless(`${String(rank + 1)}. ${name} 2026`)),
    );
    for (const note of notes) {
      const { left, right, top, bottom } = box(note);
      // From one side of the image to the other, and, downwards, from within the plot to the
      // end of the image, which grows by the foot of the list.
      expect(left).toBeGreaterThanOrEqual(-FRAME.left);
      expect(right).toBeLessThanOrEqual(FRAME.width - FRAME.left);
      expect(top).toBeGreaterThanOrEqual(-200);
      expect(bottom).toBeLessThanOrEqual(FRAME.bottom + foot);
    }
    expect(overlaps(notes)).toEqual([]);
  });

  it("stands the numbers of marks too close on rows of their own, at their lines", () => {
    const { notes } = markNotes(marks(100, 100, 101, 3000), FRAME, measure);
    const numbers = notes.filter((note) => !note.entry);
    expect(numbers.map((note) => Math.abs(note.y))).toEqual([0, 14, 28, 0]);
    expect(numbers[0]?.x).toBeCloseTo((100 / 6000) * 1088);
    expect(overlaps(notes)).toEqual([]);
  });

  it("stands the numbers above the obstacles given, the list unchanged", () => {
    const name = { left: 0, right: 100, bottom: 0, top: 40 };
    const bare = markNotes(marks(100), FRAME, measure);
    const { notes, foot } = markNotes(marks(100), FRAME, measure, [name]);
    expect(notes.map((note) => note.y)[0]).toBe(-40);
    expect(notes.slice(1)).toEqual(bare.notes.slice(1));
    expect(foot).toBe(bare.foot);
  });

  it("takes no room without a mark", () => {
    expect(markNotes([], FRAME, measure)).toEqual({ notes: [], foot: 0 });
  });
});

describe("the numbers of the marks on the screen [US-5540]", () => {
  /** A drawing of 320 px: a plot of 128 px between its margins. */
  const narrow = { ...FRAME, width: 320 };
  /** The lines of thresholds at 31 and 35 px, the name of the upper one at the start. */
  const thresholds = [
    { left: -Infinity, right: Infinity, bottom: 29, top: 33 },
    { left: -Infinity, right: Infinity, bottom: 33, top: 37 },
    { left: 0, right: 90, bottom: 37, top: 55 },
  ];

  it("cover no other number, no threshold and no name of one, sixty marks in a narrow window", () => {
    const at = Array.from({ length: 60 }, (_, rank) => 100 * rank);
    const notes = markNumbers(marks(...at), narrow, measure, thresholds);
    expect(overlaps(notes)).toEqual([]);
    for (const note of notes) {
      const { left, right, top, bottom } = box(note);
      for (const each of thresholds) {
        const met =
          left < each.right && each.left < right && -bottom < each.top && each.bottom < -top;
        expect(met, `the number ${note.text}`).toBe(false);
      }
    }
  });

  it("step over a threshold rather than straddle it, marks at the same date", () => {
    const notes = markNumbers(marks(5000, 5000, 5000), narrow, measure, thresholds);
    expect(notes.map((note) => -note.y)).toEqual([0, 14, 37]);
  });

  it("follow the width: marks apart on a wide plot, on rows of their own on a narrow one", () => {
    const rows = (width: number) =>
      markNumbers(marks(3000, 3300), { ...FRAME, width }, measure).map((note) => Math.abs(note.y));
    expect(rows(1280)).toEqual([0, 0]);
    expect(rows(320)).toEqual([0, 14]);
  });
});
