// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The scale by levels of the risk matrix (US-4350, #5684): each level of an axis takes the same
 * share of it, whatever its bounds (WF-REF-0160), so that the sixteen cells of the matrix are the
 * same size; within its level, a value is placed in proportion between the two bounds of the level.
 * An axis of four levels runs from 0 to 4: the first level from 0 to 1, the last from 3 to 4.
 *
 * The positions are layout, never a figure: the values the screen gives — the tooltip, the table of
 * the counts — are the server's, as it rendered them (WF-ARC-0020); and the bounds are the ones the
 * server sends with the matrix, read here to lay it out, never to class a risk.
 */
import type { components } from "@/api/generated/schema";

/** A level of an axis of the matrix and its bounds, as the contract gives it. */
export type Level = components["schemas"]["RiskMatrixLevel"];

/**
 * How far above the highest value drawn in the last level the axis ends: 15 % of its height above
 * the lower bound of the level, so that the highest bubble sits at 87 % of the last level and stays
 * whole inside the frame.
 */
export const HEADROOM = 1.15;

/** The bounds of the levels as numbers, in the order of the levels, for the layout alone. */
function boundsOf(levels: readonly Level[]): readonly (readonly [number, number | null])[] {
  // Layout: the bounds place a position, they are no figure shown.
  return [...levels]
    .sort((a, b) => a.level - b.level)
    .map(({ lower, upper }) => [Number(lower), upper === null ? null : Number(upper)] as const);
}

/**
 * Where the last level of an axis ends, its upper bound being open (WF-REF-0160): at its bound
 * when the server gives one; at the ceiling of the axis when it has one — a probability never
 * passes 1 —; otherwise a little above the highest value drawn (`HEADROOM`), and never lower than
 * the last level as tall as the one before it, which is where it ends when no value drawn passes
 * its lower bound.
 */
export function levelTop(
  levels: readonly Level[],
  highest: number | undefined,
  ceiling?: number,
): number {
  const bounds = boundsOf(levels);
  const last = bounds.at(-1);
  if (last === undefined) {
    return 1;
  }
  const [lower, upper] = last;
  if (upper !== null && upper > lower) {
    return upper;
  }
  if (ceiling !== undefined && ceiling > lower) {
    return ceiling;
  }
  const before = bounds.at(-2)?.[0];
  // The height of the level before; an axis of one level, or of bounds that do not rise, takes the
  // lower bound itself, or 1.
  const step = before !== undefined && lower > before ? lower - before : lower > 0 ? lower : 1;
  const plain = lower + step;
  return highest !== undefined && Number.isFinite(highest) && highest > lower
    ? Math.max(plain, lower + (highest - lower) * HEADROOM)
    : plain;
}

/**
 * The position of a value on an axis of levels ending at `top`: the rank of its level, plus its
 * share of the way between the two bounds of the level. A value under the first bound is at 0, one
 * at or over the top at the end of the axis; a value that cannot be read is at 0.
 */
export function levelPosition(value: number, levels: readonly Level[], top: number): number {
  const bounds = boundsOf(levels);
  if (!Number.isFinite(value) || bounds.length === 0) {
    return 0;
  }
  let rank = 0;
  for (const [lower, upper] of bounds) {
    const end = upper ?? top;
    if (value < end || rank === bounds.length - 1) {
      if (value <= lower) {
        return rank;
      }
      const share = end > lower ? (value - lower) / (end - lower) : 0;
      return rank + Math.min(1, share);
    }
    rank += 1;
  }
  return bounds.length;
}
