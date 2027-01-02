// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The scroll of a grid in the measure (`watched-scroll.ts`): its bound, and why it failed. */
import type { BrowserContext, Locator } from "@playwright/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LOADED } from "../bounds";
import { scrollToPosition as scrollOfPaths } from "../scroll";
import { nameUser, scrollToPosition, SLOW, TRACES } from "./watched-scroll";

const poll = vi.hoisted(() => vi.fn<(read: unknown, options: unknown) => Promise<void>>());

// The wait of the scroll alone: what it is given, and when it ends.
vi.mock("@playwright/test", () => ({
  expect: {
    poll: (read: unknown, options: unknown) => ({ toBe: () => poll(read, options) }),
  },
}));

const FAILURE = new Error("Timeout 40000ms exceeded while waiting on the predicate");

/** A wait that ends after `milliseconds`, failing or not. */
function ending(milliseconds: number, failure?: Error) {
  poll.mockImplementation(
    () =>
      new Promise((resolve, reject) => {
        setTimeout(() => {
          if (failure === undefined) {
            resolve();
          } else {
            reject(failure);
          }
        }, milliseconds);
      }),
  );
}

/** A row of a fake grid at a position, its top where given. */
function rowOf(position: number, top: number) {
  return {
    getAttribute: () => String(position + 1),
    getBoundingClientRect: () => ({ top, bottom: top + 30 }),
  };
}

/** A grid that renders the rows given, in a box 100 to 600 high, and its context. */
function gridOf(rows: readonly ReturnType<typeof rowOf>[]) {
  const tracing = {
    start: vi.fn<(options: object) => Promise<void>>(() => Promise.resolve()),
    stop: vi.fn<(options?: { path: string }) => Promise<void>>(() => Promise.resolve()),
  };
  const context = { tracing } as unknown as BrowserContext;
  const element = {
    parentElement: {
      getBoundingClientRect: () => ({ top: 100, bottom: 600 }),
      scrollTop: 0,
      scrollHeight: 30_000,
      clientHeight: 500,
    },
    querySelectorAll: () => rows,
    getAttribute: (name: string) => (name === "aria-rowcount" ? "1002" : null),
  };
  const grid = {
    page: () => ({ context: () => context }),
    locator: () => ({}),
    getByRole: () => ({ and: () => ({}) }),
    evaluate: (read: (of: unknown, target: number) => unknown, target: number) =>
      Promise.resolve(read(element, target)),
  } as unknown as Locator;
  nameUser(context, "user-7@waterfall.test");
  return { grid, tracing, context };
}

/** The lines logged, as one text. */
function logged() {
  return vi.mocked(console.log).mock.calls.join("\n");
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("window", { innerHeight: 800 });
  vi.spyOn(console, "log").mockImplementation(() => undefined);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  poll.mockReset();
});

describe("the bound of the scroll before a gesture of the measure", () => {
  it("is that of the other waits of the measure [US-5840]", async () => {
    ending(0);
    const done = scrollToPosition(gridOf([]).grid, 42);
    await vi.runAllTimersAsync();
    await done;
    expect(poll).toHaveBeenCalledWith(expect.anything(), { timeout: LOADED });
  });

  it("is left to the paths as it was [US-5840]", async () => {
    ending(0);
    const done = scrollOfPaths(gridOf([]).grid, 42);
    await vi.runAllTimersAsync();
    await done;
    expect(poll).toHaveBeenCalledWith(expect.anything(), {});
  });

  it("records no trace of a scroll that ends at once [US-5840]", async () => {
    ending(SLOW - 1);
    const { grid, tracing } = gridOf([]);
    const done = scrollToPosition(grid, 42);
    await vi.runAllTimersAsync();
    await done;
    expect(tracing.start).not.toHaveBeenCalled();
    expect(tracing.stop).not.toHaveBeenCalled();
    expect(logged()).toBe("");
  });

  it("throws away the trace of a slow scroll that ends [US-5840]", async () => {
    ending(SLOW + 1);
    const { grid, tracing } = gridOf([]);
    const done = scrollToPosition(grid, 42);
    await vi.runAllTimersAsync();
    await done;
    expect(tracing.start.mock.calls).toEqual([[{ screenshots: true, snapshots: true }]]);
    expect(tracing.stop.mock.calls).toEqual([[]]);
  });

  it("says that a trace is recorded, then how long the slow scroll took [US-5840]", async () => {
    ending(SLOW + 2_300);
    const done = scrollToPosition(gridOf([]).grid, 42);
    await vi.advanceTimersByTimeAsync(SLOW);
    expect(logged()).toBe(
      "Recording a trace of the scroll to position 42 for the user user-7@waterfall.test, " +
        "slow to end",
    );
    await vi.runAllTimersAsync();
    await done;
    expect(logged()).toContain(
      "The scroll to position 42 for the user user-7@waterfall.test ended after 7.3 s",
    );
  });

  it("stops a trace that starts past the bound of the diagnosis [US-5840]", async () => {
    ending(SLOW + 1);
    const { grid, tracing } = gridOf([]);
    tracing.start.mockImplementation(() => new Promise((resolve) => setTimeout(resolve, 15_000)));
    const done = scrollToPosition(grid, 42);
    await vi.advanceTimersByTimeAsync(SLOW + 14_999);
    await done;
    expect(logged()).toContain("the trace is not started: Error: no answer within 10 s");
    expect(tracing.stop).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(tracing.stop.mock.calls).toEqual([[]]);
  });

  it("stops no trace that fails to start past the bound of the diagnosis [US-5840]", async () => {
    ending(SLOW + 1);
    const { grid, tracing } = gridOf([]);
    tracing.start.mockImplementation(
      () =>
        new Promise((_, reject) =>
          setTimeout(() => {
            reject(new Error("context closed"));
          }, 15_000),
        ),
    );
    const done = scrollToPosition(grid, 42);
    await vi.advanceTimersByTimeAsync(SLOW + 15_000);
    await done;
    expect(tracing.stop).not.toHaveBeenCalled();
    expect(logged()).not.toContain("the late trace is not stopped");
  });

  it("says that a trace that starts late is not stopped [US-5840]", async () => {
    ending(SLOW + 1);
    const { grid, tracing } = gridOf([]);
    tracing.start.mockImplementation(() => new Promise((resolve) => setTimeout(resolve, 15_000)));
    tracing.stop.mockRejectedValue(new Error("context closed"));
    const done = scrollToPosition(grid, 42);
    await vi.advanceTimersByTimeAsync(SLOW + 15_000);
    await done;
    expect(logged()).toContain("the late trace is not stopped: Error: context closed");
  });

  it("stops no trace that did not start [US-5840]", async () => {
    ending(SLOW + 1);
    const { grid, tracing } = gridOf([]);
    tracing.start.mockRejectedValue(new Error("already started"));
    const done = scrollToPosition(grid, 42);
    await vi.runAllTimersAsync();
    await done;
    expect(logged()).toContain("the trace is not started: Error: already started");
    expect(tracing.stop).not.toHaveBeenCalled();
  });
});

describe("a scroll of the measure that fails", () => {
  /** The scroll to position 42 of a grid, failed after `milliseconds`, its bound by default. */
  async function failing(grid: Locator, milliseconds = LOADED) {
    ending(milliseconds, FAILURE);
    const done = expect(scrollToPosition(grid, 42)).rejects.toBe(FAILURE);
    await vi.runAllTimersAsync();
    await done;
  }

  it("says the row aimed at and the rows rendered, the trace kept [US-5840]", async () => {
    const { grid, tracing } = gridOf([rowOf(3, 190), rowOf(1, 130), rowOf(2, 160)]);
    await failing(grid);
    expect(logged()).toContain(
      "The scroll to position 42 failed for the user user-7@waterfall.test: " +
        "its row is not rendered; rows rendered at positions 1-3; " +
        "scrolled 0 of 30000, height 500; aria-rowcount 1002, aria-busy none",
    );
    const path = tracing.stop.mock.calls[0]?.[0]?.path ?? "";
    expect(path.startsWith(`${TRACES}/user-7_waterfall.test-position-42-`)).toBe(true);
    expect(logged()).toContain(`The trace of that scroll: ${path}`);
  });

  it("says a row rendered out of the view [US-5840]", async () => {
    await failing(gridOf([rowOf(1, 130), rowOf(42, 900)]).grid);
    expect(logged()).toContain(
      "its row is rendered, out of view (top/bottom 900/930, view 100/600); " +
        "rows rendered at positions 1, 42",
    );
  });

  it("keeps the error of the scroll when the diagnosis fails too [US-5840]", async () => {
    const { grid, tracing } = gridOf([]);
    tracing.stop.mockRejectedValue(new Error("disk full"));
    vi.spyOn(grid, "evaluate").mockRejectedValue(new Error("page closed"));
    await failing(grid);
    expect(logged()).toContain("the grid is not read: Error: page closed");
    expect(logged()).toContain("the trace is not kept: Error: disk full");
  });

  it("keeps the error of the scroll when the diagnosis never answers [US-5840]", async () => {
    const { grid, tracing } = gridOf([]);
    tracing.stop.mockReturnValue(new Promise(() => undefined));
    vi.spyOn(grid, "evaluate").mockReturnValue(new Promise(() => undefined));
    await failing(grid);
    expect(logged()).toContain("the grid is not read: Error: no answer within 10 s");
    expect(logged()).toContain("the trace is not kept: Error: no answer within 10 s");
    expect(logged()).not.toContain("The trace of that scroll");
  });

  it("says that no trace is recorded of a scroll that fails at once [US-5840]", async () => {
    const { grid, tracing } = gridOf([]);
    await failing(grid, SLOW - 1);
    expect(tracing.start).not.toHaveBeenCalled();
    expect(tracing.stop).not.toHaveBeenCalled();
    expect(logged()).toContain("No trace of that scroll was recorded");
  });

  it("says that no trace is recorded when it does not start [US-5840]", async () => {
    const { grid, tracing } = gridOf([]);
    tracing.start.mockRejectedValue(new Error("already started"));
    await failing(grid);
    expect(logged()).toContain("No trace of that scroll was recorded");
    expect(tracing.stop).not.toHaveBeenCalled();
  });
});
