// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The client of `getMe` of `make measure` (`probe.ts`): its losses, and the 401 that fails. */
import type { APIRequestContext } from "@playwright/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { freshToken, probedPass, probeGetMe } from "./probe";

/** A client of the API that answers the statuses in turn, then 200; an error is thrown. */
function answering(...answers: (number | Error)[]) {
  const get = vi.fn(() => {
    const next = answers.shift() ?? 200;
    return next instanceof Error
      ? Promise.reject(next)
      : Promise.resolve({ ok: () => next < 300, status: () => next });
  });
  return { get, request: { get } as unknown as Pick<APIRequestContext, "get"> };
}

const token = () => Promise.resolve("t");

describe("probeGetMe", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("counts lost what is not a success, keeping the first cause thrown [US-5470]", async () => {
    const { request } = answering(200, 503, new Error("reset"), new Error("again"));
    const stop = probeGetMe(request, "/me", token, 1_000);
    await vi.advanceTimersByTimeAsync(3_500);
    const seen = stop();
    await vi.advanceTimersByTimeAsync(1_000);
    const probed = await seen;
    expect(probed.roundTrips).toHaveLength(1);
    expect(probed.lost).toBe(3);
    expect(probed.thrown).toEqual({ count: 2, first: "reset" });
  });

  it("asks no more after a first 401, and fails the pass when it ends [US-5470]", async () => {
    const { get, request } = answering(200, 401);
    const stop = probeGetMe(request, "/me", token, 1_000);
    let played = false;
    const pass = probedPass(stop, async () => {
      await new Promise((resolve) => setTimeout(resolve, 10_000));
      played = true;
    });
    const failed = expect(pass).rejects.toThrow(/getMe answered 401 .* The pass fails/);
    await vi.advanceTimersByTimeAsync(11_000);
    await failed;
    expect(played).toBe(true);
    expect(get).toHaveBeenCalledTimes(2);
  });

  it("leaves the error of a pass as it is when the client is well [US-5470]", async () => {
    const { request } = answering();
    const stop = probeGetMe(request, "/me", token, 1_000);
    const broken = new Error("the link was renamed");
    const failed = expect(probedPass(stop, () => Promise.reject(broken))).rejects.toBe(broken);
    await vi.advanceTimersByTimeAsync(1_000);
    await failed;
  });

  it("says the error of a pass before that of a 401 [US-5470]", async () => {
    const { request } = answering(401);
    const stop = probeGetMe(request, "/me", token, 1_000);
    const pass = probedPass(stop, async () => {
      await new Promise((resolve) => setTimeout(resolve, 2_000));
      throw new Error("the link was renamed");
    });
    const failed = expect(pass).rejects.toThrow(
      /^the link was renamed\nAnd getMe answered 401 .* The pass fails/,
    );
    await vi.advanceTimersByTimeAsync(3_000);
    await failed;
  });

  it("gives the pass what it played and what was seen when all is well [US-5470]", async () => {
    const { request } = answering();
    const stop = probeGetMe(request, "/me", token, 1_000);
    const pass = probedPass(stop, () => Promise.resolve("timed"));
    await vi.advanceTimersByTimeAsync(1_000);
    await expect(pass).resolves.toMatchObject({ played: "timed", probed: { lost: 0 } });
  });
});

describe("freshToken", () => {
  it("takes a token anew before each pass, and keeps it during one [US-5470]", async () => {
    let taken = 0;
    const bearer = freshToken(() => Promise.resolve(`t${String((taken += 1))}`));
    await expect(bearer(true)).resolves.toBe("t1");
    await expect(bearer(false)).resolves.toBe("t1");
    await expect(bearer(true)).resolves.toBe("t2");
  });
});
