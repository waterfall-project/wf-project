// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { type Bounds, GAP, type Place, type SpreadBubble, spreadBubbles } from "./bubble-spread";

/** The matrix, four levels each way. */
const MATRIX: Bounds = { left: 0, right: 4, bottom: 0, top: 4 };

/** The scale of the least room the chart is laid out in: 115 pixels a level across, 38 up. */
const SCALE = { x: 115, y: 38 } as const;

/** A bubble of the matrix, in the cell of its exact value. */
function bubble(id: string, x: number, y: number, diameter: number): SpreadBubble {
  const column = Math.min(Math.floor(x), 3);
  const row = Math.min(Math.floor(y), 3);
  return {
    id,
    x,
    y,
    diameter,
    region: MATRIX,
    cell: { left: column, right: column + 1, bottom: row, top: row + 1 },
  };
}

/** How far apart two places are, in pixels. */
function apart(a: Place | undefined, b: Place | undefined): number {
  if (a === undefined || b === undefined) {
    throw new Error("a bubble has no place");
  }
  return Math.hypot((a.x - b.x) * SCALE.x, (a.y - b.y) * SCALE.y);
}

/** Every two bubbles placed apart by the sum of their radii and the gap, at least. */
function expectNoneCovered(bubbles: readonly SpreadBubble[], places: ReadonlyMap<string, Place>) {
  for (const [rank, one] of bubbles.entries()) {
    for (const other of bubbles.slice(rank + 1)) {
      expect(apart(places.get(one.id), places.get(other.id))).toBeGreaterThanOrEqual(
        (one.diameter + other.diameter) / 2 + GAP - 1e-9,
      );
    }
  }
}

describe("the bubbles of the risk matrix moved apart", () => {
  it("leaves every bubble at its exact place when none covers another [US-4350]", () => {
    const bubbles = [bubble("a", 0.5, 0.5, 40), bubble("b", 2.5, 2.5, 40)];
    const places = spreadBubbles(bubbles, SCALE);
    expect(places.get("a")).toEqual({ x: 0.5, y: 0.5 });
    expect(places.get("b")).toEqual({ x: 2.5, y: 2.5 });
  });

  it("keeps the largest of two bubbles at the same value in place, and moves the smaller apart, within their cell [US-4350]", () => {
    const bubbles = [bubble("small", 1.5, 1.5, 12), bubble("large", 1.5, 1.5, 30)];
    const places = spreadBubbles(bubbles, SCALE);
    expect(places.get("large")).toEqual({ x: 1.5, y: 1.5 });
    const small = places.get("small");
    expect(small).not.toEqual({ x: 1.5, y: 1.5 });
    expectNoneCovered(bubbles, places);
    // Moved within the cell of its value, the second level each way.
    expect(small?.x).toBeGreaterThanOrEqual(1);
    expect(small?.x).toBeLessThanOrEqual(2);
    expect(small?.y).toBeGreaterThanOrEqual(1);
    expect(small?.y).toBeLessThanOrEqual(2);
  });

  it("gives the same places whatever the order the bubbles come in, two of the same size told apart by their identifier [US-4350]", () => {
    const bubbles = Array.from({ length: 8 }, (_, rank) =>
      bubble(`risk-${String(rank)}`, 2.3, 1.2, rank % 2 === 0 ? 20 : 14),
    );
    const forward = spreadBubbles(bubbles, SCALE);
    const backward = spreadBubbles([...bubbles].reverse(), SCALE);
    expect([...backward].sort()).toEqual([...forward].sort());
    expect(forward.get("risk-0")).toEqual({ x: 2.3, y: 1.2 });
  });

  it("sets apart every bubble of a crowd at one value, each of them seen and within reach of the pointer [US-4350]", () => {
    const bubbles = Array.from({ length: 20 }, (_, rank) =>
      bubble(`risk-${String(rank).padStart(2, "0")}`, 1.5, 2.5, 12 + rank),
    );
    const places = spreadBubbles(bubbles, SCALE);
    expectNoneCovered(bubbles, places);
    for (const place of places.values()) {
      expect(place.x).toBeGreaterThanOrEqual(0);
      expect(place.x).toBeLessThanOrEqual(4);
      expect(place.y).toBeGreaterThanOrEqual(0);
      expect(place.y).toBeLessThanOrEqual(4);
    }
  });

  it("moves a bubble out of its cell when the cell has no room left, never out of its region [US-4350]", () => {
    // A thin band, a cell of which holds one bubble of 30 pixels: the second goes into the next.
    const band: Bounds = { left: 0, right: 4, bottom: -0.8, top: -0.2 };
    const inBand = (id: string, diameter: number): SpreadBubble => ({
      id,
      x: 0.1,
      y: -0.5,
      diameter,
      region: band,
      cell: { ...band, left: 0, right: 0.3 },
    });
    const bubbles = [inBand("first", 30), inBand("second", 28)];
    const places = spreadBubbles(bubbles, SCALE);
    expectNoneCovered(bubbles, places);
    const second = places.get("second");
    expect(second?.x).toBeGreaterThan(0.3);
    expect(second?.y).toBeGreaterThanOrEqual(-0.8);
    expect(second?.y).toBeLessThanOrEqual(-0.2);
  });

  it("puts a bubble where it covers the others least when no place is free, within its region [US-4350]", () => {
    // A region of a single pixel square: no room for two bubbles, and both stay in it.
    const tiny: Bounds = { left: 0, right: 0.01, bottom: 0, top: 0.01 };
    const bubbles = ["a", "b"].map((id) => ({
      id,
      x: 0.005,
      y: 0.005,
      diameter: 20,
      region: tiny,
      cell: tiny,
    }));
    const places = spreadBubbles(bubbles, SCALE);
    expect(places.get("a")).toEqual({ x: 0.005, y: 0.005 });
    expect(places.get("b")).toEqual({ x: 0.005, y: 0.005 });
    expect(spreadBubbles([], SCALE).size).toBe(0);
  });
});
