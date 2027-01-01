// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The duration that redates the plan (`redating.ts`): where it is played, and on which task. */
import type { Locator } from "@playwright/test";
import { describe, expect, it, vi } from "vitest";

import { projectCodes } from "./projects";
import {
  REDATING_LABEL,
  REDATING_STEP,
  redating,
  redatingPlayed,
  redatingTarget,
} from "./redating";
import { type Player, STEPS } from "./steps";
import { STRUCTURE_STEPS } from "./structure";
import { OPERATION_OF_STEP } from "./version";

const scrolled = vi.hoisted(() => ({ to: 0 }));
vi.mock("./watched-scroll", () => ({
  scrollToPosition: (_grid: unknown, position: number) => {
    scrolled.to = position;
    return Promise.resolve();
  },
}));

/** A planning of 80 tasks, rendering those around its scroll, `bearing` those with the label. */
function planning(bearing: readonly number[]) {
  const near = () => bearing.filter((position) => Math.abs(position - scrolled.to) <= 10);
  const found = {
    count: () => Promise.resolve(near().length),
    getAttribute: () => Promise.resolve(String((near()[0] ?? 0) + 1)),
    locator: () => ({ textContent: () => Promise.resolve(" 15 j ") }),
  };
  return {
    getAttribute: () => Promise.resolve("82"),
    locator: () => ({ filter: () => found }),
    page: () => ({ locator: () => ({ filter: () => ({}) }) }),
  } as unknown as Locator;
}

const PLAYER = { place: { code: "DA.2511-c01" } } as unknown as Player;

describe("the duration that redates the plan", () => {
  it("is a step of its own, that no report of a version takes [US-5380]", () => {
    expect([...STEPS, ...STRUCTURE_STEPS]).not.toContain(REDATING_STEP);
    expect(STEPS).toContain("planning.duration");
    expect(OPERATION_OF_STEP).not.toHaveProperty([REDATING_STEP]);
  });

  it("is played on DA.2511 and its clones, not on the witness nor elsewhere [US-5380]", () => {
    expect(redatingPlayed(projectCodes({ set: "standard" }, 25))).toBe(true);
    expect(redatingPlayed(["DA.2511"])).toBe(true);
    expect(redatingPlayed(projectCodes({}, 8))).toBe(false);
    expect(redatingPlayed(["PRJ-001"])).toBe(false);
    expect(redatingPlayed(["DA.2417"])).toBe(false);
  });

  it("is the duration of the journey played on its task, and no other step [US-5380]", async () => {
    const span = { start: 1, end: 5 };
    const target = { position: 61, label: REDATING_LABEL };
    const played = vi.fn(() =>
      Promise.resolve(STEPS.map((step) => ({ step, span, destination: "/planning" }))),
    );
    await expect(redating(PLAYER, target, "1r0", played)).resolves.toEqual([
      { step: REDATING_STEP, span, destination: "/planning" },
    ]);
    expect(played).toHaveBeenCalledExactlyOnceWith(PLAYER, target, "1r0");
  });

  it("finds its task by its label, wherever it lies [US-5380]", async () => {
    const open = () => Promise.resolve(planning([61]));
    await expect(redatingTarget(PLAYER, open)).resolves.toEqual({
      position: 61,
      label: REDATING_LABEL,
      duration: "15 j",
    });
  });

  it("fails naming the task and the project when the planning lacks it [US-5380]", async () => {
    await expect(redatingTarget(PLAYER, () => Promise.resolve(planning([])))).rejects.toThrow(
      `no task « ${REDATING_LABEL} » in the planning of DA.2511-c01`,
    );
    await expect(redatingTarget(PLAYER, () => Promise.resolve(planning([60, 61])))).rejects.toThrow(
      "2 tasks are labelled",
    );
  });
});
