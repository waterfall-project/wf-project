// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a mark of a marked revision writes up its line (`index-chart.tsx`, #7239): its version name
 * and its date, from the foot of the plot, under the lowest threshold, whose name it would
 * otherwise cross. On the screen, where the table of the marks names it whole, the name is cut to
 * the measured width of its text; in the exported image, which has no table, it is written whole,
 * on as many lines as it needs. Layout only: nothing here is a figure the screen shows.
 */
"use client";

import { wrapLines } from "@/components/chart/chart";
import type { Measure } from "@/components/chart/legend";

/** The height of a line of a name in the image, and the gap between a mark and its text, in px. */
export const MARK_LINE_HEIGHT = 14;
const MARK_GAP = 5;

/**
 * A version name and its date in the room given: both whole when they fit, else the name cut
 * short, as many of its letters as leave the date whole, an ellipsis after them.
 */
export function cutMark(name: string, date: string, room: number, measure: Measure): string {
  const letters = Array.from(name);
  let text = `${name} ${date}`;
  for (let kept = letters.length - 1; kept >= 0 && measure(text) > room; kept -= 1) {
    text = `${letters.slice(0, kept).join("").trimEnd()}… ${date}`;
  }
  return text;
}

/** A mark to write whole: the instant of its line, in milliseconds, its name and date. */
export interface MarkText {
  readonly at: number;
  readonly text: string;
}

/** The plot of the image: its axis of time, its size, and the room of a text up a line. */
export interface MarkFrame {
  /** The first and last ticks of the axis, in milliseconds. */
  readonly low: number;
  readonly high: number;
  /** The instant of the last point of the curve, on the right of which its name is written. */
  readonly last: number;
  readonly width: number;
  readonly room: number;
}

/** What one mark writes: its lines, and the side of its line they stand on. */
export interface MarkLabel {
  readonly text: string;
  readonly left: boolean;
}

/** Marks whose texts stand together, and the pixels they take along the axis. */
interface Block {
  readonly ranks: readonly number[];
  readonly lines: string;
  readonly left: boolean;
  readonly from: number;
  readonly to: number;
}

/**
 * The whole text of each mark, none written over another: each on the right of its line, or on its
 * left when it would otherwise reach the name at the end of the curve; a mark too close to the one
 * before to leave it its width is written with it, on further lines of one label — on the line
 * of the last of them when it is written rightwards, of the first leftwards, so that no line of
 * the others crosses it. A mark whose text is written by another has none. The marks come in the
 * order of their instants.
 */
export function wholeMarks(
  marks: readonly MarkText[],
  { low, high, last, width, room }: MarkFrame,
  measure: Measure,
): readonly (MarkLabel | undefined)[] {
  const pixel = (at: number) => ((at - low) / (high - low)) * width;
  const block = (ranks: readonly number[]): Block => {
    const wrapped = ranks.flatMap((rank) => wrapLines(marks[rank]?.text ?? "", room, measure));
    const taken = wrapped.length * MARK_LINE_HEIGHT + MARK_GAP;
    const first = pixel(marks[ranks[0] ?? 0]?.at ?? low);
    const end = pixel(marks[ranks.at(-1) ?? 0]?.at ?? low);
    const left = end + taken > pixel(last) && first >= taken;
    const [from, to] = left ? [first - taken, first] : [end, end + taken];
    return { ranks, lines: wrapped.join("\n"), left, from, to };
  };
  const blocks: Block[] = [];
  marks.forEach((_, rank) => {
    let next = block([rank]);
    for (let before = blocks.at(-1); before !== undefined && next.from < before.to;) {
      blocks.pop();
      next = block([...before.ranks, ...next.ranks]);
      before = blocks.at(-1);
    }
    blocks.push(next);
  });
  const labels: (MarkLabel | undefined)[] = marks.map(() => undefined);
  for (const { ranks, lines, left } of blocks) {
    const anchor = (left ? ranks[0] : ranks.at(-1)) ?? 0;
    labels[anchor] = { text: lines, left };
  }
  return labels;
}
