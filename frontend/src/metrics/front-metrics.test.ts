// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { randomUUID } from "node:crypto";
import { createServer } from "node:net";

import { describe, expect, it, vi } from "vitest";

import {
  closeStore,
  CountTooLong,
  forgetSession,
  openSession,
  OPEN_SESSIONS_MAX_STEPS,
  scanSessions,
} from "@/session/store";
import { withTestRedis } from "@/test/session";

import { FrontMetrics, OPEN_SESSIONS } from "./front-metrics";

withTestRedis();

const TOKENS = {
  accessToken: "a",
  refreshToken: "r",
  expiresAt: 0,
  subject: `sub-${randomUUID()}`,
};

/** The line of the gauge in an exposition, if any. */
function line(body: string): string | undefined {
  return body.split("\n").find((text) => text.startsWith(OPEN_SESSIONS));
}

/** The value of the gauge in an exposition. */
function value(body: string): number {
  return Number(line(body)?.split(" ")[1]);
}

/** A count that gives these figures one after the other, and how many times it was asked. */
function counts(...figures: number[]): { count: () => Promise<number>; calls: () => number } {
  let calls = 0;
  return {
    count: () => {
      calls += 1;
      return Promise.resolve(figures[Math.min(calls, figures.length) - 1] ?? 0);
    },
    calls: () => calls,
  };
}

describe("waterfall_front_open_sessions", () => {
  it("counts the sessions the store holds at each collection, under no label [US-4420]", async () => {
    const counted = counts(4, 3);
    const metrics = new FrontMetrics({ countSessions: counted.count, cacheMs: 0 });
    expect(line(await metrics.expose())).toBe(`${OPEN_SESSIONS} 4`);
    expect(line(await metrics.expose())).toBe(`${OPEN_SESSIONS} 3`);
  });

  it("counts the real sessions of the store, at least those this test opened [US-4420]", async () => {
    const ids = [randomUUID(), randomUUID(), randomUUID()];
    for (const id of ids) {
      await openSession(id, TOKENS, 60);
    }
    try {
      // Other files open sessions in the same Redis: a lower bound, never an exact figure.
      expect(value(await new FrontMetrics().expose())).toBeGreaterThanOrEqual(3);
    } finally {
      for (const id of ids) {
        await forgetSession(id);
      }
    }
  });

  it("gives the same value to two fronts that read the one store [US-4420]", async () => {
    const counted = counts(7);
    const first = value(await new FrontMetrics({ countSessions: counted.count }).expose());
    const second = value(await new FrontMetrics({ countSessions: counted.count }).expose());
    expect(first).toBe(second);
  });

  it("walks a bounded number of steps and then gives no figure [US-4420]", async () => {
    let steps = 0;
    const endless = {
      scan: () => {
        steps += 1;
        return Promise.resolve({ cursor: "17", keys: [] });
      },
    };
    await expect(scanSessions(endless)).rejects.toBeInstanceOf(CountTooLong);
    expect(steps).toBe(OPEN_SESSIONS_MAX_STEPS);
  });

  it("is absent and logged when the walk is too long [US-4420]", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const body = await new FrontMetrics({
        countSessions: () => Promise.reject(new CountTooLong()),
      }).expose();
      expect(line(body)).toBeUndefined();
      expect(logged).toHaveBeenCalled();
    } finally {
      logged.mockRestore();
    }
  });

  it("counts once for two collections close together [US-4420]", async () => {
    const counted = counts(5, 6);
    const metrics = new FrontMetrics({ countSessions: counted.count });
    await metrics.expose();
    expect(line(await metrics.expose())).toBe(`${OPEN_SESSIONS} 5`);
    expect(counted.calls()).toBe(1);
  });

  it("counts once for two collections at the same time [US-4420]", async () => {
    const counted = counts(5, 6);
    const metrics = new FrontMetrics({ countSessions: counted.count, cacheMs: 0 });
    const [first, second] = await Promise.all([metrics.expose(), metrics.expose()]);
    expect(counted.calls()).toBe(1);
    expect(line(first)).toBe(`${OPEN_SESSIONS} 5`);
    expect(line(second)).toBe(`${OPEN_SESSIONS} 5`);
  });

  it("is absent, logged, before long when the count never settles [US-4420]", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const metrics = new FrontMetrics({
        countSessions: () => new Promise<number>(() => undefined),
        timeoutMs: 50,
      });
      const body = await metrics.expose();
      expect(line(body)).toBeUndefined();
      expect(logged).toHaveBeenCalled();
    } finally {
      logged.mockRestore();
    }
  });

  it("starts no second count while one given up on still walks [US-4420]", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      let calls = 0;
      const metrics = new FrontMetrics({
        countSessions: () => {
          calls += 1;
          return new Promise<number>(() => undefined);
        },
        timeoutMs: 20,
        cacheMs: 0,
      });
      expect(line(await metrics.expose())).toBeUndefined();
      expect(line(await metrics.expose())).toBeUndefined();
      expect(calls).toBe(1);
    } finally {
      logged.mockRestore();
    }
  });

  it("keeps a failure for the time of the cache, and counts once [US-4420]", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      let calls = 0;
      const metrics = new FrontMetrics({
        countSessions: () => {
          calls += 1;
          return Promise.reject(new CountTooLong());
        },
      });
      expect(line(await metrics.expose())).toBeUndefined();
      expect(line(await metrics.expose())).toBeUndefined();
      expect(calls).toBe(1);
    } finally {
      logged.mockRestore();
    }
  });

  it("aborts the walk at the delay [US-4420]", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      let aborted = false;
      const metrics = new FrontMetrics({
        countSessions: (signal) =>
          new Promise<number>((_, reject) => {
            signal.addEventListener("abort", () => {
              aborted = true;
              reject(new Error("aborted"));
            });
          }),
        timeoutMs: 20,
      });
      await metrics.expose();
      expect(aborted).toBe(true);
    } finally {
      logged.mockRestore();
    }
  });

  it("stops a scan at the signal [US-4420]", async () => {
    const controller = new AbortController();
    let steps = 0;
    const endless = {
      scan: () => {
        steps += 1;
        if (steps === 3) {
          controller.abort();
        }
        return Promise.resolve({ cursor: "17", keys: [] });
      },
    };
    await expect(
      scanSessions(endless, OPEN_SESSIONS_MAX_STEPS, controller.signal),
    ).rejects.toThrow();
    expect(steps).toBe(3);
  });

  it("is absent, not zero, while the store cannot be reached, and the collection goes on [US-4420]", async () => {
    const free = createServer();
    await new Promise<void>((resolve) => free.listen(0, "127.0.0.1", resolve));
    const address = free.address();
    const port = typeof address === "object" && address !== null ? address.port : 0;
    await new Promise<void>((resolve) =>
      free.close(() => {
        resolve();
      }),
    );
    const kept = process.env.WATERFALL_REDIS_URL;
    process.env.WATERFALL_REDIS_URL = `redis://127.0.0.1:${String(port)}`;
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      await closeStore();
      const body = await new FrontMetrics().expose();
      expect(body).toContain(`# TYPE ${OPEN_SESSIONS} gauge`);
      expect(line(body)).toBeUndefined();
    } finally {
      vi.restoreAllMocks();
      process.env.WATERFALL_REDIS_URL = kept;
      await closeStore();
    }
  });

  it("is absent too when the count fails for another reason, written to the log [US-4420]", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const body = await new FrontMetrics({
        countSessions: () => Promise.reject(new Error("defect")),
      }).expose();
      expect(line(body)).toBeUndefined();
      expect(logged).toHaveBeenCalled();
    } finally {
      logged.mockRestore();
    }
  });
});
