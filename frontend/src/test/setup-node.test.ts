// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it, vi } from "vitest";

import { refuseStderr, takeStderr, watchStderr } from "./stderr";

describe("the error output of a logic test", () => {
  it("is watched: what a test writes there is kept, to fail the test once it ends [US-3430]", () => {
    // A console of its own, watched as the console of the tests is, which writes nowhere.
    const [error, warn] = [vi.fn(), vi.fn()];
    const own = { error, warn, trace: vi.fn() };
    watchStderr(own);
    own.warn("Each child in a list should have a unique key.");
    own.error("an error", { code: 42 });
    // Each line still goes out.
    expect(warn).toHaveBeenCalledWith("Each child in a list should have a unique key.");
    expect(error).toHaveBeenCalledWith("an error", { code: 42 });
    // Taken here, so that this test passes: the setup takes it after each test, and fails it.
    const test = expect.getState().currentTestName ?? "";
    expect(takeStderr()).toEqual([
      `${test} › console.warn: Each child in a list should have a unique key.`,
      `${test} › console.error: an error { code: 42 }`,
    ]);
    expect(takeStderr()).toEqual([]);
  });

  it("is refused when taken: a test that wrote there fails, each line told under its test [US-3430]", () => {
    const own = { error: vi.fn(), warn: vi.fn(), trace: vi.fn() };
    watchStderr(own);
    own.error("written aside");
    const test = expect.getState().currentTestName ?? "";
    expect(refuseStderr).toThrow(
      `A test wrote on the error output:\n${test} › console.error: written aside`,
    );
    // Taken by the refusal: the setup finds nothing left, and this test passes.
    expect(takeStderr()).toEqual([]);
  });

  it("leaves to a test what it catches by a spy on the console, which writes nothing [US-3430]", () => {
    const told = vi.spyOn(console, "error").mockImplementation(() => undefined);
    console.error("an error the test proves is told");
    expect(told).toHaveBeenCalledOnce();
    told.mockRestore();
    expect(takeStderr()).toEqual([]);
  });
});

describe("a line written on the error output after its test", () => {
  // A console of its own, watched as the console of the tests is, which writes nowhere.
  const own = { error: vi.fn(), warn: vi.fn(), trace: vi.fn() };
  watchStderr(own);
  let written: readonly string[] = [];
  let running: string | undefined;

  it("is left to a timer the test does not wait for [US-3430]", () => {
    setTimeout(() => {
      running = expect.getState().currentTestName;
      own.warn("written late");
      // Taken as it is written, so that the setup does not fail the test it lands in.
      written = takeStderr();
    }, 0);
  });

  it("is told under the name of the test running as it was written [US-3430]", async () => {
    await vi.waitFor(() => {
      expect(written).toHaveLength(1);
    });
    expect(written).toEqual([`${running ?? "(before any test)"} › console.warn: written late`]);
  });
});
