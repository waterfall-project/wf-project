// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a mark of a marked revision writes (`index-chart.tsx`, #7239): on the screen, where the
 * table of the marks names it whole, its version name and date up its line, from the foot of the
 * plot, cut to the measured width of their text, under the lowest threshold, whose name they would
 * otherwise cross; in the exported image, which has no table, a number at the foot of its line,
 * and under the plot the numbered list of the names and dates, whole, the image growing by its
 * height, however many the marks. Layout only: nothing here is a figure the screen shows.
 */
"use client";

import { wrapLines } from "@/components/chart/chart";
import type { Measure } from "@/components/chart/legend";

/** The letters of a name the screen keeps before its date: below, the date is left out. */
const LEAST_LETTERS = 3;

/**
 * A version name and its date in the room given: both whole when they fit, else the name cut
 * short, an ellipsis after it, and the date whole. When the date leaves the name fewer than
 * `LEAST_LETTERS`, the date is left out, which the table of the marks says, and the name takes
 * the room.
 */
export function cutMark(name: string, date: string, room: number, measure: Measure): string {
  const whole = `${name} ${date}`;
  if (measure(whole) <= room) {
    return whole;
  }
  const letters = Array.from(name);
  const cut = (kept: number) => `${letters.slice(0, kept).join("").trimEnd()}…`;
  for (let kept = letters.length - 1; kept >= LEAST_LETTERS; kept -= 1) {
    const text = `${cut(kept)} ${date}`;
    if (measure(text) <= room) {
      return text;
    }
  }
  if (measure(name) <= room) {
    return name;
  }
  let kept = letters.length - 1;
  while (kept > 0 && measure(cut(kept)) > room) {
    kept -= 1;
  }
  return cut(kept);
}

/** The height of a line of a number or of the list in the image, in pixels. */
export const NOTE_LINE_HEIGHT = 14;
/** The space between two numbers of a row, and the space around the list. */
const NUMBER_GAP = 4;
const LIST_GAP = 12;
/** The columns of the list, the space between them and on the sides of the image. */
const COLUMNS = 2;
const COLUMN_GAP = 24;
const SIDE = 16;

/** A mark of the image: the instant of its line, in milliseconds, its name and date. */
export interface MarkText {
  readonly at: number;
  readonly text: string;
}

/** The plot of the image: its axis of time, its margins and the width of the whole image. */
export interface MarkFrame {
  /** The first and last ticks of the axis, in milliseconds. */
  readonly low: number;
  readonly high: number;
  /** The width of the image, and the margins of the plot on its left, right and bottom. */
  readonly width: number;
  readonly left: number;
  readonly right: number;
  readonly bottom: number;
}

/**
 * A text of the image, placed in pixels from the bottom left corner of the plot, downwards: a
 * number by the middle of its bottom edge, an entry of the list by its top left corner.
 */
export interface MarkNote {
  readonly text: string;
  readonly x: number;
  readonly y: number;
  readonly entry: boolean;
}

/**
 * The number of each mark at the foot of its line, on the first row where it touches no other,
 * and under the axis the list « n. name date » in columns, each whole, on as many lines as it
 * needs; `foot`, the pixels the list takes below the margin of the plot. The marks come in the
 * order of their instants.
 */
export function markNotes(
  marks: readonly MarkText[],
  { low, high, width, left, right, bottom }: MarkFrame,
  measure: Measure,
): { readonly notes: readonly MarkNote[]; readonly foot: number } {
  const plot = width - left - right;
  /** Where the last number of each row ends. */
  const rows: number[] = [];
  const numbers = marks.map(({ at }, rank): MarkNote => {
    const text = String(rank + 1);
    const x = ((at - low) / (high - low)) * plot;
    const half = measure(text) / 2;
    const free = rows.findIndex((end) => x - half >= end);
    const row = free === -1 ? rows.length : free;
    rows[row] = x + half + NUMBER_GAP;
    return { text, x, y: -row * NOTE_LINE_HEIGHT, entry: false };
  });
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
