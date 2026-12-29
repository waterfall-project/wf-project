// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures of structure of the measure (`structure.ts`): the deletion of the task the journey
 * created and of no other, and a gesture refused for a stale version played again.
 */
import type { Locator, Page } from "@playwright/test";
import { describe, expect, it, vi } from "vitest";

import {
  ATTEMPTS,
  createdLabel,
  type Gesture,
  gesturesOf,
  judgeDeletion,
  played,
  refusedStale,
  writtenPattern,
} from "./structure";

vi.mock("../scroll", () => ({ scrollToPosition: () => Promise.resolve() }));

const LABEL = "Tâche de mesure 1u0-20";

/** What the grid renders of the rows that read a label: how many, a summary, focused. */
function rendering(rows: number, summary = false, focused = true) {
  const cell = {
    scrollIntoViewIfNeeded: () => Promise.resolve(),
    click: () => Promise.resolve(),
    evaluate: () => Promise.resolve(focused),
  };
  const found = {
    count: () => Promise.resolve(rows),
    locator: () => cell,
    getAttribute: () => Promise.resolve(summary ? "true" : null),
  };
  const grid = {
    locator: () => ({ filter: () => found }),
    page: () => ({ locator: () => ({ filter: () => ({}) }) }),
  };
  return grid as unknown as Locator;
}

/** A page whose keys are kept, its grid the one given. */
function pageOf(grid: Locator) {
  const press = vi.fn(() => Promise.resolve());
  const page = { keyboard: { press }, getByRole: () => grid } as unknown as Page;
  return { page, press };
}

/** The deletion of the task created, on a grid. */
function deletion(grid: Locator) {
  const { page, press } = pageOf(grid);
  const target = { position: 20, label: "Étude" };
  const gesture = gesturesOf({ page }, target, LABEL)["planning.delete"];
  return { page, press, gesture };
}

describe("the deletion of the task the journey created", () => {
  it("names the task before the key that deletes it [US-5720]", async () => {
    const said = vi.spyOn(console, "log").mockImplementation(() => undefined);
    const grid = rendering(1);
    const { gesture, press } = deletion(grid);
    await expect(gesture.ready(grid)).resolves.toMatchObject({
      row: { label: LABEL, gone: true },
    });
    expect(said).toHaveBeenCalledWith(`Deleting the task « ${LABEL} » the journey created`);
    expect(press).not.toHaveBeenCalled();
    await gesture.send();
    expect(press).toHaveBeenCalledWith("Control+Delete");
    said.mockRestore();
  });

  it.each([
    ["is not found", rendering(0)],
    ["is not found: 2 rows read its label", rendering(2)],
    ["bears subordinates", rendering(1, true)],
    ["does not hold the focus", rendering(1, false, false)],
  ])("sends no key when the task %s, and says so [US-5720]", async (why, grid) => {
    const { page, press, gesture } = deletion(grid);
    const sent = vi.fn(async (_page, _expected, send: () => Promise<void>) => {
      await send();
      return { start: 0, end: 1 };
    });
    await expect(
      played({ page } as never, gesture, () => undefined, undefined, sent),
    ).rejects.toThrow(`the task « ${LABEL} » the journey created ${why}: nothing is deleted`);
    expect(sent).not.toHaveBeenCalled();
    expect(press).not.toHaveBeenCalled();
  });

  it("accepts the one row that reads its label, a task alone with the focus [US-5720]", () => {
    expect(() => {
      judgeDeletion(LABEL, { rows: 1, summary: false, focused: true });
    }).not.toThrow();
  });
});

describe("a gesture refused for a stale version", () => {
  const gesture: Gesture = {
    ready: () => Promise.resolve({ grid: "Grille de planning" }),
    send: () => Promise.resolve(),
  };
  const player = { page: pageOf(rendering(1)).page } as never;
  const reopened = () => Promise.resolve(rendering(1));

  it("is read from the answer of the server action [US-5720]", () => {
    expect(refusedStale('1:{"problem":{"code":"STALE_LOCK_VERSION"}}')).toBe(true);
    expect(refusedStale('1:{"kind":"done"}')).toBe(false);
  });

  it("is played again on the planning read anew, each refusal counted [US-5720]", async () => {
    const open = vi.fn(reopened);
    const sent = vi
      .fn()
      .mockResolvedValueOnce("stale")
      .mockResolvedValueOnce("stale")
      .mockResolvedValueOnce({ start: 5, end: 9 });
    const refused = vi.fn();
    await expect(played(player, gesture, refused, open, sent)).resolves.toEqual({
      start: 5,
      end: 9,
    });
    expect(refused).toHaveBeenCalledTimes(2);
    expect(open).toHaveBeenCalledTimes(2);
  });

  it("fails its step once refused too many times [US-5720]", async () => {
    const sent = vi.fn().mockResolvedValue("stale");
    await expect(played(player, gesture, () => undefined, reopened, sent)).rejects.toThrow(
      `refused for a stale version ${String(ATTEMPTS)} times`,
    );
    expect(sent).toHaveBeenCalledTimes(ATTEMPTS);
  });
});

describe("the labels of the gestures of structure", () => {
  it("gives each user and pass a task of its own [US-5720]", () => {
    expect(createdLabel("4u1", 20)).not.toBe(createdLabel("4u1", 30));
    expect(createdLabel("4u1", 20)).not.toBe(createdLabel("4u2", 20));
  });

  it("finds the task written as the label step left it, and no other [US-5720]", () => {
    const pattern = writtenPattern("Étude (v1)");
    expect(pattern.test(" Étude (v1) ")).toBe(true);
    expect(pattern.test("Étude (v1) · 4u1")).toBe(true);
    expect(pattern.test("Étude (v1) bis")).toBe(false);
    expect(pattern.test("Étude v1")).toBe(false);
  });
});
