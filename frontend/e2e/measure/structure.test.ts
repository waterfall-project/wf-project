// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures of structure of the measure (`structure.ts`): the deletion of the task the journey
 * created and of no other, and a gesture refused for a stale version played again.
 */
import type { Locator, Page } from "@playwright/test";
import { describe, expect, it, vi } from "vitest";

import {
  attempt,
  ATTEMPTS,
  createdLabel,
  type Gesture,
  gesturesOf,
  givenBack,
  judgeDeletion,
  type Means,
  played,
  refusedStale,
  structure,
  STRUCTURE_STEPS,
  writtenPattern,
} from "./structure";
import { bounded, type Player } from "./steps";

vi.mock("./watched-scroll", () => ({ scrollToPosition: () => Promise.resolve() }));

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
      played({ page } as never, gesture, () => undefined, undefined, undefined, sent),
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
  const player = { page: pageOf(rendering(1)).page } as unknown as Player;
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
    await expect(played(player, gesture, refused, undefined, open, sent)).resolves.toEqual({
      start: 5,
      end: 9,
    });
    expect(refused).toHaveBeenCalledTimes(2);
    expect(open).toHaveBeenCalledTimes(2);
  });

  it("fails its step once refused too many times [US-5720]", async () => {
    const sent = vi.fn().mockResolvedValue("stale");
    await expect(
      played(player, gesture, () => undefined, undefined, reopened, sent),
    ).rejects.toThrow(`refused for a stale version ${String(ATTEMPTS)} times`);
    expect(sent).toHaveBeenCalledTimes(ATTEMPTS);
  });

  it("is played no more once the bound of its step is past [US-5720]", async () => {
    vi.useFakeTimers();
    const sent = vi.fn(
      () =>
        new Promise<"stale">((resolve) => {
          setTimeout(() => {
            resolve("stale");
          }, 1_000);
        }),
    );
    const open = vi.fn(reopened);
    const step = bounded(
      "planning.indent",
      (signal) => played(player, gesture, () => undefined, signal, open, sent),
      2_500,
    );
    const failed = expect(step).rejects.toThrow("planning.indent took more than 2.5 s");
    // The third attempt is under way at the bound: the step ends once it has, nothing after it.
    await vi.advanceTimersByTimeAsync(3_000);
    await failed;
    await vi.advanceTimersByTimeAsync(60_000);
    expect(sent).toHaveBeenCalledTimes(3);
    expect(open).toHaveBeenCalledTimes(2);
    vi.useRealTimers();
  });

  it("presses no key once aborted while the grid is watched [US-5720]", async () => {
    const aborting = new AbortController();
    const send = vi.fn(() => Promise.resolve());
    const page = {
      evaluate: () => {
        aborting.abort(new Error("past its bound"));
        return Promise.resolve();
      },
    } as unknown as Page;
    await expect(
      attempt(page, { grid: "Grille de planning" }, send, aborting.signal),
    ).rejects.toThrow("past its bound");
    expect(send).not.toHaveBeenCalled();
  });
});

/** What becomes of each gesture sent: shown, refused for a stale version, or never seen. */
type Fate = "shown" | "stale" | "unseen";

/** The gestures of structure played without a screen: what becomes of each, and the rows found. */
async function cleanup({
  fates = {},
  rows = 1,
  ready = true,
  unsettled,
}: {
  fates?: Partial<Record<(typeof STRUCTURE_STEPS)[number], Fate>>;
  rows?: number;
  ready?: boolean;
  /** The step after which the page does not settle. */
  unsettled?: (typeof STRUCTURE_STEPS)[number];
}) {
  const said = vi.spyOn(console, "log").mockImplementation(() => undefined);
  const sends: string[] = [];
  const grid = rendering(rows);
  const page = {
    ...pageOf(grid).page,
    url: () => "http://front.invalid/planning",
    evaluate: () => Promise.resolve([]),
  } as unknown as Page;
  const gestures: Means["gestures"] = (_player, _target, _label, lasting) =>
    Object.fromEntries(
      STRUCTURE_STEPS.map((step) => [
        step,
        {
          ready: () => {
            if (!ready) {
              return Promise.reject(new Error("no row"));
            }
            lasting?.("7 j");
            return Promise.resolve({ grid: "Grille de planning", row: { label: step } });
          },
          send: () => {
            sends.push(step);
            return Promise.resolve();
          },
        },
      ]),
    ) as unknown as ReturnType<Means["gestures"]>;
  const sent: Means["sent"] = async (_page, expected, send) => {
    await send();
    const fate = fates[expected.row?.label as (typeof STRUCTURE_STEPS)[number]] ?? "shown";
    if (fate === "unseen") {
      throw new Error("never shown");
    }
    return fate === "stale" ? "stale" : { start: 0, end: 1 };
  };
  const found = await structure({ page } as never, { position: 20, label: "Étude" }, "1u0", {
    gestures,
    open: () => Promise.resolve(grid),
    sent,
    settled: () =>
      sends.at(-1) === unsettled ? Promise.reject(new Error("never settled")) : Promise.resolve(),
  });
  said.mockRestore();
  return { found, sends };
}

describe("the cleanup of the task the journey created", () => {
  it("has nothing to do once the task is deleted by its step [US-5720]", async () => {
    const { found, sends } = await cleanup({});
    expect(found.left).toBeUndefined();
    expect(found.duration).toBe("7 j");
    expect(found.inserted).toBe(true);
    expect(sends).toEqual([...STRUCTURE_STEPS]);
  });

  it("has nothing to do once the task is gone, the page never settled [US-5720]", async () => {
    const { found, sends } = await cleanup({ unsettled: "planning.delete", rows: 1 });
    expect(found.timed.at(-1)).toMatchObject({ step: "planning.delete", span: undefined });
    expect(found.left).toBeUndefined();
    expect(sends).toEqual([...STRUCTURE_STEPS]);
  });

  it("deletes the task left by a step that does not reach its end [US-5720]", async () => {
    const { found, sends } = await cleanup({ fates: { "planning.indent": "unseen" } });
    expect(found.left).toBeUndefined();
    expect(sends).toEqual(["planning.insert", "planning.indent", "planning.delete"]);
  });

  it.each([
    ["inserted then not found", { "planning.indent": "unseen" }],
    ["sent, its answer never seen, then not found", { "planning.insert": "unseen" }],
    ["deleted by a step never shown", { "planning.delete": "unseen" }],
  ] as const)("fails the measure with the name of a task %s [US-5720]", async (_, fates) => {
    const { found } = await cleanup({ fates, rows: 0 });
    expect(found.left).toBe(createdLabel("1u0", 20));
  });

  it("fails the measure with the name of a task it cannot delete [US-5720]", async () => {
    const { found } = await cleanup({
      fates: { "planning.indent": "unseen", "planning.delete": "unseen" },
    });
    expect(found.left).toBe(createdLabel("1u0", 20));
  });

  it.each([
    ["never sent", { ready: false, rows: 0 }],
    ["refused for a stale version every time", { fates: { "planning.insert": "stale" }, rows: 0 }],
  ] as const)("has nothing to delete when the insertion was %s [US-5720]", async (_, given) => {
    const { found, sends } = await cleanup(given);
    expect(found.left).toBeUndefined();
    expect(found.inserted).toBeUndefined();
    expect(sends).not.toContain("planning.delete");
  });
});

describe("the duration given back to the task written", () => {
  const playing = [{ player: {} as never, target: { position: 20, label: "Étude" } }];

  it.each([
    ["given back", true, []],
    ["not given back", false, ["Étude"]],
  ])("names the task when its duration is %s [US-5720]", async (_, done, kept) => {
    const restore = vi.fn(() => Promise.resolve(done));
    const gestures = [{ timed: [], duration: "7 j", inserted: true }];
    await expect(givenBack(playing, gestures, restore)).resolves.toEqual(kept);
    expect(restore).toHaveBeenCalledWith(playing[0]?.player, playing[0]?.target, "7 j");
  });

  it("names the project of a task of a user placed on one [US-5720]", async () => {
    const placed = [
      { player: { place: { code: "DA.2511-c03" } } as never, target: playing[0]?.target as never },
    ];
    const restore = vi.fn(() => Promise.resolve(false));
    await expect(givenBack(placed, [{ timed: [], duration: "7 j" }], restore)).resolves.toEqual([
      "Étude (DA.2511-c03)",
    ]);
  });

  it("fails, saying so, a duration not read before an insertion sent [US-5720]", async () => {
    const said = vi.spyOn(console, "log").mockImplementation(() => undefined);
    const restore = vi.fn(() => Promise.resolve(true));
    const gestures = [{ timed: [], inserted: true }];
    await expect(givenBack(playing, gestures, restore)).resolves.toEqual(["Étude"]);
    expect(said).toHaveBeenCalledWith(
      "The duration of « Étude » is not given back: it was not read before the insertion",
    );
    expect(restore).not.toHaveBeenCalled();
    said.mockRestore();
  });

  it("has nothing to give back when no insertion left [US-5720]", async () => {
    const restore = vi.fn(() => Promise.resolve(true));
    await expect(givenBack(playing, [{ timed: [] }], restore)).resolves.toEqual([]);
    expect(restore).not.toHaveBeenCalled();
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
