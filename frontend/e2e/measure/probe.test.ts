// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The client of `getMe` of `make measure` (`probe.ts`): its losses, the renewal of its token, and
 * what fails the pass.
 */
import type { APIRequestContext } from "@playwright/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { probedPass, probeGetMe, renewedBearer, renewedTokens, type Tokens } from "./probe";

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

/**
 * An identity provider whose tokens live five minutes and are renewed once each, and an API that
 * answers 401 to one past its end.
 */
function realm() {
  const ends = new Map<string, number>();
  const spent: string[] = [];
  let issued = 0;
  const issue = (): Promise<Tokens> => {
    issued += 1;
    ends.set(`access${String(issued)}`, Date.now() + 300_000);
    return Promise.resolve({
      access_token: `access${String(issued)}`,
      refresh_token: `refresh${String(issued)}`,
      expires_in: 300,
    });
  };
  const renew = vi.fn((refresh: string) => {
    if (refresh !== `refresh${String(issued)}`) {
      return Promise.reject(new Error(`spent refresh token: ${refresh}`));
    }
    spent.push(refresh);
    return issue();
  });
  const get = vi.fn((_url: string, options?: { headers?: { Authorization?: string } }) => {
    const bearer = options?.headers?.Authorization?.replace("Bearer ", "") ?? "";
    const status = Date.now() < (ends.get(bearer) ?? 0) ? 200 : 401;
    return Promise.resolve({ ok: () => status < 300, status: () => status });
  });
  const obtain = vi.fn(issue);
  const request = { get } as unknown as Pick<APIRequestContext, "get">;
  return { obtain, renew, spent, get, request };
}

describe("the token of the client of getMe", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  /** Play a pass of `minutes`, the client asking meanwhile. */
  async function played(
    request: Pick<APIRequestContext, "get">,
    bearer: () => Promise<string>,
    minutes: number,
  ) {
    const stop = probeGetMe(request, "/me", bearer, 1_000);
    const pass = probedPass(stop, async () => {
      await new Promise((resolve) => setTimeout(resolve, minutes * 60_000));
    });
    pass.catch(() => undefined);
    await vi.advanceTimersByTimeAsync(minutes * 60_000 + 1_000);
    return pass;
  }

  it("is renewed by its refresh token through a pass of 12 minutes [US-5470]", async () => {
    const { obtain, renew, spent, request } = realm();
    const { probed } = await played(request, renewedBearer(obtain, renew), 12);
    expect(probed.lost).toBe(0);
    expect(probed.roundTrips.length).toBeGreaterThanOrEqual(720);
    expect(obtain).toHaveBeenCalledTimes(1);
    expect(spent).toEqual(["refresh1", "refresh2"]);
  });

  it("is kept from one pass to the next, and renewed once it nears its end [US-5470]", async () => {
    const { obtain, renew } = realm();
    const bearer = renewedBearer(obtain, renew);
    await expect(bearer()).resolves.toBe("access1");
    await vi.advanceTimersByTimeAsync(239_000);
    await expect(bearer()).resolves.toBe("access1");
    await vi.advanceTimersByTimeAsync(1_000);
    await expect(bearer()).resolves.toBe("access2");
    expect(obtain).toHaveBeenCalledTimes(1);
  });

  it("still fails the pass on a 401 it gets though renewed [US-5470]", async () => {
    const { obtain, renew, get, request } = realm();
    get.mockImplementation(() =>
      Promise.resolve(
        renew.mock.calls.length === 0
          ? { ok: () => true, status: () => 200 }
          : { ok: () => false, status: () => 401 },
      ),
    );
    await expect(played(request, renewedBearer(obtain, renew), 6)).rejects.toThrow(
      /getMe answered 401 .* renewed during the pass, is refused\. The pass fails/,
    );
    expect(renew).toHaveBeenCalledTimes(1);
  });

  it("fails the pass when its renewal is refused, counting nothing lost [US-5470]", async () => {
    const { obtain, renew, get, request } = realm();
    renew.mockRejectedValue(new Error("the identity provider answered 400: invalid_grant"));
    await expect(played(request, renewedBearer(obtain, renew), 6)).rejects.toThrow(
      /could not be renewed: the identity provider answered 400: invalid_grant\. The pass fails/,
    );
    expect(renew).toHaveBeenCalledTimes(1);
    expect(get.mock.calls.length).toBeLessThanOrEqual(241);
  });
});

describe("renewedTokens", () => {
  /** An identity provider that answers one status to the renewal, and its body. */
  function provider(status: number, body: string) {
    const post = vi.fn(() =>
      Promise.resolve({
        ok: () => status < 300,
        status: () => status,
        text: () => Promise.resolve(body),
        json: () => Promise.resolve(JSON.parse(body) as unknown),
      }),
    );
    return { post, request: { post } as unknown as Pick<APIRequestContext, "post"> };
  }

  it("spends the refresh token as the client of the front [US-5470]", async () => {
    const tokens = { access_token: "a", refresh_token: "r2", expires_in: 300 };
    const { post, request } = provider(200, JSON.stringify(tokens));
    await expect(renewedTokens(request, "/token", "secret", "r1")).resolves.toEqual(tokens);
    expect(post).toHaveBeenCalledWith("/token", {
      form: {
        grant_type: "refresh_token",
        refresh_token: "r1",
        client_id: "waterfall-front",
        client_secret: "secret",
      },
    });
  });

  it("rejects what the identity provider refuses, saying its answer [US-5470]", async () => {
    const { request } = provider(400, '{"error":"invalid_grant"}');
    await expect(renewedTokens(request, "/token", "secret", "r1")).rejects.toThrow(
      'the identity provider answered 400: {"error":"invalid_grant"}',
    );
  });
});
