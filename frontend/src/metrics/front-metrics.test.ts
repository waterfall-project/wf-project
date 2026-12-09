// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { randomUUID } from "node:crypto";
import { createServer } from "node:net";

import { describe, expect, it, vi } from "vitest";

import { closeStore, forgetSession, openSession } from "@/session/store";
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

describe("waterfall_front_open_sessions", () => {
  it("counts the sessions the store holds at each collection, under no label [US-4420]", async () => {
    const metrics = new FrontMetrics();
    const before = value(await metrics.expose());
    const ids = [randomUUID(), randomUUID(), randomUUID()];
    for (const id of ids) {
      await openSession(id, TOKENS, 60);
    }
    const after = await metrics.expose();
    expect(line(after)).toBe(`${OPEN_SESSIONS} ${String(before + 3)}`);
    await forgetSession(ids[0] ?? "");
    expect(value(await metrics.expose())).toBe(before + 2);
    for (const id of ids.slice(1)) {
      await forgetSession(id);
    }
  });

  it("gives the same value to two fronts that read the one store [US-4420]", async () => {
    const id = randomUUID();
    await openSession(id, TOKENS, 60);
    const first = value(await new FrontMetrics().expose());
    const second = value(await new FrontMetrics().expose());
    expect(first).toBe(second);
    await forgetSession(id);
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
    const body = await new FrontMetrics(() => Promise.reject(new Error("defect"))).expose();
    expect(line(body)).toBeUndefined();
    expect(logged).toHaveBeenCalled();
    logged.mockRestore();
  });
});
