// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a mark of a marked revision writes (`index-chart.tsx`, #7239, #7388): a number at the foot
 * of its line, on the screen as in the exported image, placed so that it covers no other number
 * and, where the obstacles of the thresholds are given, neither their lines nor their names. The
 * names are in the table of the marks on the screen; in the image, which has no table, the
 * numbered list of the names and dates is written whole under the plot, the image growing by its
 * height, however many the marks. Layout only: nothing here is a figure the screen shows.
 *
 * The numbers of marks too close stand one above the other, without a ceiling, and nothing groups
 * them: on the screen, whose drawing reaches 256 px above the foot of its plot (232 px of plot and
 * 24 of margin), 18 numbers at one date hold when nothing is in their way, fewer for each
 * threshold or name they step over; the next ones leave the drawing. The table of the marks
 * lists them all.
 */
"use client";

import { wrapLines } from "@/components/chart/chart";
import type { Measure } from "@/components/chart/legend";

/** The height of a line of a number, of a name of a threshold or of the list, in pixels. */
export const NOTE_LINE_HEIGHT = 14;
/** The space between two numbers of a row, and the space around the list. */
const NUMBER_GAP = 4;
const LIST_GAP = 12;
/** The columns of the list, the space between them and on the sides of the image. */
const COLUMNS = 2;
const COLUMN_GAP = 24;
const SIDE = 16;

/** A mark: the instant of its line, in milliseconds, its name and date. */
export interface MarkText {
  readonly at: number;
  readonly text: string;
}

/** The plot: its axis of time, its margins and the width of the whole drawing. */
export interface MarkFrame {
  /** The first and last ticks of the axis, in milliseconds. */
  readonly low: number;
  readonly high: number;
  /** The width of the drawing, and the margins of the plot on its left, right and bottom. */
  readonly width: number;
  readonly left: number;
  readonly right: number;
  readonly bottom: number;
}

/**
 * A box a number stays out of, in pixels from the bottom left corner of the plot: across, then
 * upwards from the axis of time.
 */
export interface Obstacle {
  readonly left: number;
  readonly right: number;
  readonly bottom: number;
  readonly top: number;
}

/**
 * A text of the drawing, placed in pixels from the bottom left corner of the plot, downwards: a
 * number by the middle of its bottom edge, an entry of the list by its top left corner.
 */
export interface MarkNote {
  readonly text: string;
  readonly x: number;
  readonly y: number;
  readonly entry: boolean;
}

/**
 * The number of each mark at the foot of its line, as low as it covers neither an earlier number
 * nor an obstacle. The marks come in the order of their instants.
 */
export function markNumbers(
  marks: readonly MarkText[],
  { low, high, width, left, right }: MarkFrame,
  measure: Measure,
  obstacles: readonly Obstacle[] = [],
): readonly MarkNote[] {
  const plot = width - left - right;
  const taken: Obstacle[] = [...obstacles];
  return marks.map(({ at }, rank): MarkNote => {
    const text = String(rank + 1);
    const x = ((at - low) / (high - low)) * plot;
    const half = measure(text) / 2;
    let foot = 0;
    const covered = () =>
      taken.find(
        (box) =>
          x - half < box.right &&
          box.left < x + half &&
          foot < box.top &&
          box.bottom < foot + NOTE_LINE_HEIGHT,
      );
    for (let box = covered(); box !== undefined; box = covered()) {
      foot = box.top;
    }
    taken.push({
      left: x - half - NUMBER_GAP,
      right: x + half + NUMBER_GAP,
      bottom: foot,
      top: foot + NOTE_LINE_HEIGHT,
    });
    return { text, x, y: -foot, entry: false };
  });
}

/**
 * The numbers of the exported image, and under its axis the list « n. name date » in columns, each
 * whole, on as many lines as it needs; `foot`, the pixels the list takes below the margin of the
 * plot. The numbers stay out of the obstacles given.
 */
export function markNotes(
  marks: readonly MarkText[],
  frame: MarkFrame,
  measure: Measure,
  obstacles: readonly Obstacle[] = [],
): { readonly notes: readonly MarkNote[]; readonly foot: number } {
  const { width, left, bottom } = frame;
  const numbers = markNumbers(marks, frame, measure, obstacles);
  const column = (width - 2 * SIDE - (COLUMNS - 1) * COLUMN_GAP) / COLUMNS;
  const each = Math.ceil(marks.length / COLUMNS);
  /** The lines written in each column. */
  const written: number[] = [];
  const entries = marks.map(({ text }, rank): MarkNote => {
    const at = Math.floor(rank / each);
    const lines = wrapLines(`${String(rank + 1)}. ${text}`, column, measure);
    const before = written[at] ?? 0;
    written[at] = before + lines.length;
    return {
      text: lines.join("\n"),
      x: SIDE - left + at * (column + COLUMN_GAP),
      y: bottom + before * NOTE_LINE_HEIGHT,
      entry: true,
    };
  });
  const foot = Math.max(0, ...written) * NOTE_LINE_HEIGHT;
  return { notes: [...numbers, ...entries], foot: foot === 0 ? 0 : foot + LIST_GAP };
}
