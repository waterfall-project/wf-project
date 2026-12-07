// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  broughtBack,
  dismissLeftRefusals,
  gestureBegun,
  heldClick,
  holdNavigation,
  onLeftRefusals,
  onWritesHeld,
  refusedLeft,
  writesHeld,
} from "./held-writes";

/** A write under way, and the way to answer it. */
function underWay(): { write: Promise<boolean>; answer: (applied: boolean) => void } {
  let answer: (applied: boolean) => void = () => undefined;
  const write = new Promise<boolean>((resolve) => {
    answer = resolve;
  });
  return { write, answer };
}

/** Every promise under way settled. */
function settled(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

beforeEach(() => {
  gestureBegun();
  dismissLeftRefusals();
});

describe("the writes a navigation waits for (#688)", () => {
  it("are none at first: a click goes at once", () => {
    expect(heldClick()).toBeUndefined();
  });

  it("are all waited for, those started meanwhile included, one refused enough to hold the navigation", async () => {
    const first = underWay();
    holdNavigation(first.write);
    const waited = heldClick();
    const second = underWay();
    holdNavigation(second.write);
    first.answer(true);
    await settled();
    second.answer(false);
    expect(await waited).toBe(false);
    gestureBegun();
    expect(heldClick()).toBeUndefined();
  });

  it("take a write that failed without an outcome for one not applied", async () => {
    holdNavigation(Promise.reject(new Error("the server of Next out of reach")));
    expect(await heldClick()).toBe(false);
  });

  it("hold the click of the gesture a write left in, though refused before the click arrives — not the click of a gesture begun after the refusal was told", async () => {
    const write = underWay();
    holdNavigation(write.write);
    write.answer(false);
    await settled();
    expect(await heldClick()).toBe(false);
    // The same gesture, its click made again, waits for nothing more.
    expect(heldClick()).toBeUndefined();
    holdNavigation(Promise.resolve(false));
    await settled();
    gestureBegun();
    expect(heldClick()).toBeUndefined();
  });

  it("let a click go at once when the writes of its gesture were all applied", async () => {
    holdNavigation(Promise.resolve(true));
    await settled();
    expect(heldClick()).toBeUndefined();
  });

  it("hold nothing once released by the screen that made them, under way or refused", async () => {
    const write = underWay();
    const release = holdNavigation(write.write);
    const waited = heldClick();
    release();
    expect(await waited).toBe(true);
    const refused = holdNavigation(Promise.resolve(false));
    await settled();
    refused();
    expect(heldClick()).toBeUndefined();
  });
});

describe("the writes refused once their screen is gone (#863)", () => {
  it("are told when still under way as the screen went, refused or failed after — never when applied", async () => {
    const told = vi.fn();
    const stop = onLeftRefusals(told);
    const refused = underWay();
    const applied = underWay();
    let fail: (error: Error) => void = () => undefined;
    const failed = new Promise<boolean>((_, reject) => {
      fail = reject;
    });
    holdNavigation(refused.write)();
    holdNavigation(applied.write)();
    holdNavigation(failed)();
    expect(refusedLeft().length).toBe(0);
    refused.answer(false);
    applied.answer(true);
    fail(new Error("the server of Next out of reach"));
    await settled();
    expect(refusedLeft().length).toBe(2);
    expect(told).toHaveBeenCalledTimes(2);
    dismissLeftRefusals();
    expect(refusedLeft().length).toBe(0);
    expect(told).toHaveBeenCalledTimes(3);
    stop();
  });

  it("leave out a write refused before its screen went, which told it", async () => {
    const release = holdNavigation(Promise.resolve(false));
    await settled();
    release();
    await settled();
    expect(refusedLeft().length).toBe(0);
  });

  it("keep a write refused while its screen is away, whatever its asker tells, released or not — not one refused once its screen is back", async () => {
    const screen = { away: true };
    const away = () => screen.away;
    const kept = underWay();
    const released = underWay();
    const back = underWay();
    holdNavigation(kept.write, () => true, undefined, away);
    holdNavigation(released.write, () => true, undefined, away)();
    holdNavigation(back.write, () => true, undefined, away);
    kept.answer(false);
    released.answer(false);
    await settled();
    expect(refusedLeft().length).toBe(2);
    screen.away = false;
    back.answer(false);
    await settled();
    expect(refusedLeft().length).toBe(2);
  });

  it("take back from the bar a write refused while its screen was away once the screen is brought back telling it, not one it tells no more (#1476)", async () => {
    const screen = { away: true };
    const away = () => screen.away;
    const elsewhere = () => true;
    const held = underWay();
    const asked = underWay();
    const untold = underWay();
    const other = underWay();
    // Held still by its screen; released, its dialog telling it; released, told by nothing more;
    // and a write of another screen, away still.
    holdNavigation(held.write, undefined, undefined, away);
    holdNavigation(asked.write, () => true, undefined, away)();
    holdNavigation(untold.write, () => false, undefined, away)();
    holdNavigation(other.write, () => true, undefined, elsewhere);
    for (const write of [held, asked, untold, other]) {
      write.answer(false);
    }
    await settled();
    expect(refusedLeft().length).toBe(4);
    screen.away = false;
    broughtBack(away);
    expect(refusedLeft().length).toBe(2);
    // Nothing more to take back: the same list.
    const left = refusedLeft();
    broughtBack(away);
    expect(refusedLeft()).toBe(left);
  });

  it("keep once a write refused while its screen is away, released after", async () => {
    const write = underWay();
    const release = holdNavigation(write.write, undefined, undefined, () => true);
    write.answer(false);
    release();
    await settled();
    release();
    await settled();
    expect(refusedLeft().length).toBe(1);
  });

  it("count a write once, however many times its screen releases it", async () => {
    const write = underWay();
    const release = holdNavigation(write.write);
    release();
    release();
    write.answer(false);
    await settled();
    expect(refusedLeft().length).toBe(1);
  });
});

describe("whether a write is under way, which the closing of the tab is confirmed by (FGR-08)", () => {
  it("is told as it changes only: the first write held, the last answered or released [US-3900]", async () => {
    const told = vi.fn();
    const stop = onWritesHeld(told);
    try {
      expect(writesHeld()).toBe(false);
      const first = underWay();
      const second = underWay();
      holdNavigation(first.write);
      const release = holdNavigation(second.write);
      expect(writesHeld()).toBe(true);
      expect(told).toHaveBeenCalledOnce();
      first.answer(true);
      await settled();
      expect(writesHeld()).toBe(true);
      expect(told).toHaveBeenCalledOnce();
      release();
      expect(writesHeld()).toBe(false);
      expect(told).toHaveBeenCalledTimes(2);
    } finally {
      stop();
    }
  });
});
