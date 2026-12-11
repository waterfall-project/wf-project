// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The bubbles of the risk matrix that would cover one another, moved apart (US-4350): every bubble
 * stays seen and within reach of the pointer, and the chart links a bubble moved to its exact value
 * by a thin line. The layout is deterministic — the same bubbles give the same places, whatever the
 * order they come in — and computed, not searched at random:
 *
 * - the bubbles are placed one after the other, the largest first, then by their identifier: a
 *   large bubble keeps its exact place, a smaller one goes around it;
 * - a bubble that covers none already placed keeps its exact place; otherwise it is tried on rings
 *   around it, each ring further by its radius, at angles spread evenly from straight up, and takes
 *   the first place that covers none, within its cell if one is free there, within its region (the
 *   matrix, or the band of the opportunities) otherwise;
 * - when no place is free on any ring — a crowd too dense for the plot —, it takes the place that
 *   covers the others least.
 *
 * Positions are in the units of the axes (a level is one unit); covering is measured in pixels, by
 * the scale of the axes given, the bubbles' diameters being pixels.
 */

/** A rectangle in the units of the axes. */
export interface Bounds {
  readonly left: number;
  readonly right: number;
  readonly bottom: number;
  readonly top: number;
}

/** A bubble to place: its exact position, its diameter in pixels, its region and its cell. */
export interface SpreadBubble {
  readonly id: string;
  readonly x: number;
  readonly y: number;
  readonly diameter: number;
  /** Where its centre may go: the matrix, or the band of the opportunities. */
  readonly region: Bounds;
  /** Where its centre goes first: the cell of its exact value. */
  readonly cell: Bounds;
}

/** How many pixels a unit of each axis measures. */
export interface Scale {
  readonly x: number;
  readonly y: number;
}

/** The place of a bubble, in the units of the axes. */
export interface Place {
  readonly x: number;
  readonly y: number;
}

/** The space left between two bubbles side by side, in pixels. */
export const GAP = 2;

/** How many rings are tried around the exact place of a bubble. */
const RINGS = 12;

/** The least step from a ring to the next, in pixels. */
const STEP = 6;

/** A bubble placed, in pixels. */
interface Placed {
  readonly x: number;
  readonly y: number;
  readonly radius: number;
}

/** Whether a point is within a rectangle, its sides included. */
function inside(bounds: Bounds, x: number, y: number): boolean {
  return x >= bounds.left && x <= bounds.right && y >= bounds.bottom && y <= bounds.top;
}

/**
 * The bubbles placed so far, in squares of a side of the largest distance at which two can cover
 * each other: those that may cover a place are in its square and the eight around it.
 */
class Crowd {
  readonly #squares = new Map<string, Placed[]>();

  constructor(readonly side: number) {}

  #key(column: number, row: number): string {
    return `${String(column)}:${String(row)}`;
  }

  add(bubble: Placed): void {
    const key = this.#key(Math.floor(bubble.x / this.side), Math.floor(bubble.y / this.side));
    const square = this.#squares.get(key);
    if (square === undefined) {
      this.#squares.set(key, [bubble]);
    } else {
      square.push(bubble);
    }
  }

  /** How deep a bubble of this radius at this place would cover the ones placed, summed. */
  covering(x: number, y: number, radius: number): number {
    const column = Math.floor(x / this.side);
    const row = Math.floor(y / this.side);
    let depth = 0;
    for (let across = column - 1; across <= column + 1; across += 1) {
      for (let up = row - 1; up <= row + 1; up += 1) {
        for (const other of this.#squares.get(this.#key(across, up)) ?? []) {
          const reach = radius + other.radius + GAP - Math.hypot(x - other.x, y - other.y);
          if (reach > 0) {
            depth += reach;
          }
        }
      }
    }
    return depth;
  }
}

/**
 * The places tried for a bubble, in pixels, nearest first: its exact place, then the rings around
 * it.
 */
function candidates(
  exact: readonly [number, number],
  radius: number,
): (readonly [number, number])[] {
  const places: (readonly [number, number])[] = [exact];
  const [x, y] = exact;
  const step = Math.max(radius, STEP);
  for (let ring = 1; ring <= RINGS; ring += 1) {
    const count = 6 * ring;
    for (let rank = 0; rank < count; rank += 1) {
      const angle = Math.PI / 2 + (2 * Math.PI * rank) / count;
      places.push([x + ring * step * Math.cos(angle), y + ring * step * Math.sin(angle)]);
    }
  }
  return places;
}

/** The place of each bubble, by its identifier, moved apart from the others where they covered. */
export function spreadBubbles(
  bubbles: readonly SpreadBubble[],
  scale: Scale,
): ReadonlyMap<string, Place> {
  const order = [...bubbles].sort(
    (a, b) => b.diameter - a.diameter || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
  );
  const largest = Math.max(0, ...bubbles.map(({ diameter }) => diameter));
  const crowd = new Crowd(Math.max(1, largest + GAP));
  const places = new Map<string, Place>();
  for (const bubble of order) {
    const radius = bubble.diameter / 2;
    let free: readonly [number, number] | undefined;
    let freeOut: readonly [number, number] | undefined;
    let least: { readonly at: readonly [number, number]; readonly depth: number } | undefined;
    const exact = [bubble.x * scale.x, bubble.y * scale.y] as const;
    for (const candidate of candidates(exact, radius)) {
      const [x, y] = candidate;
      const unitX = x / scale.x;
      const unitY = y / scale.y;
      if (!inside(bubble.region, unitX, unitY)) {
        continue;
      }
      const depth = crowd.covering(x, y, radius);
      if (depth === 0) {
        if (inside(bubble.cell, unitX, unitY)) {
          free = candidate;
          break;
        }
        freeOut ??= candidate;
      } else if (least === undefined || depth < least.depth) {
        least = { at: candidate, depth };
      }
    }
    const chosen = free ?? freeOut ?? least?.at ?? exact;
    const [x, y] = chosen;
    crowd.add({ x, y, radius });
    // The exact place is given back as it came, not through the pixels: a bubble not moved has no
    // line to draw.
    places.set(
      bubble.id,
      chosen === exact ? { x: bubble.x, y: bubble.y } : { x: x / scale.x, y: y / scale.y },
    );
  }
  return places;
}
