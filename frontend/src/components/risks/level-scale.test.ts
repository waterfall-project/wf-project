// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { HEADROOM, type Level, levelPosition, levelTop } from "./level-scale";

/** The levels of the severity of the example: 0, 1 %, 5 %, 10 % and over. */
const SEVERITY: readonly Level[] = [
  { level: 1, lower: "0", upper: "0.01" },
  { level: 2, lower: "0.01", upper: "0.05" },
  { level: 3, lower: "0.05", upper: "0.1" },
  { level: 4, lower: "0.1", upper: null },
];

/** The levels of the probability of the example: 0, 10 %, 30 %, 60 % and over. */
const PROBABILITY: readonly Level[] = [
  { level: 1, lower: "0", upper: "0.1" },
  { level: 2, lower: "0.1", upper: "0.3" },
  { level: 3, lower: "0.3", upper: "0.6" },
  { level: 4, lower: "0.6", upper: null },
];

describe("the scale by levels of the risk matrix", () => {
  it("gives each of the four levels a quarter of the axis whatever its bounds, a value placed in proportion between the bounds of its level [US-4350]", () => {
    // The first level, 1 point wide, and the third, 5 points wide, take one unit each.
    expect(levelPosition(0, SEVERITY, 0.15)).toBe(0);
    expect(levelPosition(0.005, SEVERITY, 0.15)).toBeCloseTo(0.5, 10);
    expect(levelPosition(0.01, SEVERITY, 0.15)).toBe(1);
    expect(levelPosition(0.03, SEVERITY, 0.15)).toBeCloseTo(1.5, 10);
    expect(levelPosition(0.075, SEVERITY, 0.15)).toBeCloseTo(2.5, 10);
    expect(levelPosition(0.1, SEVERITY, 0.15)).toBe(3);
    expect(levelPosition(0.125, SEVERITY, 0.15)).toBeCloseTo(3.5, 10);
    // The same bounds, other widths: other bounds, the same quarters.
    const wide: Level[] = [
      { level: 1, lower: "0", upper: "0.2" },
      { level: 2, lower: "0.2", upper: "0.4" },
      { level: 3, lower: "0.4", upper: "0.8" },
      { level: 4, lower: "0.8", upper: null },
    ];
    expect(levelPosition(0.1, wide, 1)).toBeCloseTo(0.5, 10);
    expect(levelPosition(0.6, wide, 1)).toBeCloseTo(2.5, 10);
    expect(levelPosition(0.9, wide, 1)).toBeCloseTo(3.5, 10);
  });

  it("lays out the levels in their order, whatever the order they come in [US-4350]", () => {
    expect(levelPosition(0.03, [...SEVERITY].reverse(), 0.15)).toBeCloseTo(1.5, 10);
  });

  it("puts a value under the first bound at the foot, one at or over the end at the top, one it cannot read at the foot [US-4350]", () => {
    expect(levelPosition(-0.0001, SEVERITY, 0.15)).toBe(0);
    expect(levelPosition(0.15, SEVERITY, 0.15)).toBe(4);
    expect(levelPosition(0.5, SEVERITY, 0.15)).toBe(4);
    expect(levelPosition(Number.NaN, SEVERITY, 0.15)).toBe(0);
    expect(levelPosition(0.5, [], 1)).toBe(0);
  });

  it("ends the last level, open above, a little over the highest value drawn: 15 % of its height above its lower bound [US-4350]", () => {
    // 17.07 %: 7.07 points over 10 %, the level ending 8.13 points over it.
    const top = levelTop(SEVERITY, 0.1707);
    expect(HEADROOM).toBe(1.15);
    expect(top).toBeCloseTo(0.1 + 0.0707 * 1.15, 10);
    expect(levelPosition(0.1707, SEVERITY, top)).toBeCloseTo(3 + 1 / 1.15, 10);
  });

  it("ends the last level as tall as the one before it when no value drawn passes its lower bound, or barely does [US-4350]", () => {
    expect(levelTop(SEVERITY, undefined)).toBeCloseTo(0.15, 10);
    expect(levelTop(SEVERITY, 0.03)).toBeCloseTo(0.15, 10);
    expect(levelTop(SEVERITY, 0.11)).toBeCloseTo(0.15, 10);
    expect(levelTop(SEVERITY, Number.NaN)).toBeCloseTo(0.15, 10);
  });

  it("ends the last level at its bound when the server gives one, at the ceiling of the axis otherwise — a probability ends at 100 % [US-4350]", () => {
    const bounded = SEVERITY.map((level) =>
      level.upper === null ? { ...level, upper: "0.2" } : level,
    );
    expect(levelTop(bounded, 0.5)).toBe(0.2);
    expect(levelTop(PROBABILITY, undefined, 1)).toBe(1);
    expect(levelPosition(0.8, PROBABILITY, 1)).toBeCloseTo(3.5, 10);
  });

  it("gives an axis of one level, or of bounds that do not rise, an end above its bound [US-4350]", () => {
    expect(levelTop([{ level: 1, lower: "0.2", upper: null }], undefined)).toBeCloseTo(0.4, 10);
    expect(levelTop([{ level: 1, lower: "0", upper: null }], undefined)).toBe(1);
    expect(
      levelTop(
        [
          { level: 1, lower: "0.3", upper: "0.3" },
          { level: 2, lower: "0.3", upper: null },
        ],
        undefined,
      ),
    ).toBeCloseTo(0.6, 10);
    expect(levelTop([], undefined)).toBe(1);
  });
});
