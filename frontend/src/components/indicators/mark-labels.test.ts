// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { cutMark, type MarkNote, markNotes, type MarkText, NOTE_LINE_HEIGHT } from "./mark-labels";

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

describe("the name of a mark on the screen [US-5540]", () => {
  it("is cut by the width of its letters, not by their number, its date left whole", () => {
    expect(cutMark("iiiiiiiiiiiiiiiiiiii", "2026", 120, measure)).toBe("iiiiiiiiiiiiiiiiiiii 2026");
    const wide = cutMark("WWWWWWWWWWWW", "2026", 120, measure);
    expect(wide).toBe("WWWWWWW… 2026");
    expect(measure(wide)).toBeLessThanOrEqual(120);
  });

  it("keeps letters and leaves the date out when the room is barely that of the date", () => {
    const date = "12 févr. 2026";
    const room = measure(date) + 14;
    const written = cutMark("Référence initiale", date, room, measure);
    expect(written).toMatch(/^Référence.*…$/);
    expect(measure(written)).toBeLessThanOrEqual(room);
    // A short name is written whole.
    expect(cutMark("V1", date, room - 8, measure)).toBe("V1");
  });

  it("leaves the ellipsis alone when no letter fits", () => {
    expect(cutMark("WWWW", "2026", 10, measure)).toBe("…");
  });
});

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

  it("takes no room without a mark", () => {
    expect(markNotes([], FRAME, measure)).toEqual({ notes: [], foot: 0 });
  });
});
