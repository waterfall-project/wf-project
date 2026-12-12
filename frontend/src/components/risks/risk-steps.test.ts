// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { example } from "@/test/fixtures";

import type { RiskStop } from "./risk-sheet";
import { type ReadWindow, readRiskSteps } from "./risk-steps";

/** The risks of an example of the list of the contract, in its order, as the sheet goes through. */
function registerOf(name: string): readonly RiskStop[] {
  const list = example(name) as { items: components["schemas"]["Risk"][] };
  return list.items.map((each) => ({ id: each.risk_id, label: each.label }));
}

/** The four risks of the example `risks_opportunity`. */
const REGISTER = registerOf("risks_opportunity");

/** A risk of the register, by its place. */
function at(place: number): RiskStop {
  const stop = REGISTER[place];
  if (stop === undefined) {
    throw new Error(`no risk at ${place.toString()}`);
  }
  return stop;
}

/** The windows a read was asked, `[offset, limit]`. */
type Asked = [number, number][];

/**
 * A server that answers each window of a register as asked — from its offset, at most its limit —,
 * and records what it was asked; the register can change between two reads.
 */
function serving(asked: Asked, register: () => readonly RiskStop[] = () => REGISTER): ReadWindow {
  return (offset, limit) => {
    asked.push([offset, limit]);
    return Promise.resolve(register().slice(offset, offset + limit));
  };
}

/** The page of the screen: `count` risks of the register from a place, and its total. */
function pageOf(offset: number, count: number) {
  return { offset, items: REGISTER.slice(offset, offset + count), total: REGISTER.length };
}

describe("the neighbours of a risk in the whole register", () => {
  it("takes them from the page when it holds them, and reads nothing [US-4360]", async () => {
    const asked: Asked = [];
    const steps = await readRiskSteps({
      risk: at(1).id,
      page: pageOf(0, 4),
      read: serving(asked),
    });
    expect(steps).toEqual({ previous: at(0), next: at(2) });
    expect(asked).toEqual([]);
  });

  it("situates a risk beyond the page by reading the windows the page does not hold, all at once [US-4360]", async () => {
    const asked: Asked = [];
    const settles: (() => void)[] = [];
    const gate = new Promise<void>((settle) => {
      settles.push(settle);
    });
    const server = serving(asked);
    const reading = readRiskSteps({
      risk: at(2).id,
      page: pageOf(0, 1),
      read: async (offset, limit) => {
        const read = server(offset, limit);
        await gate;
        return read;
      },
      window: 1,
    });
    // Every window is asked before the first is answered: they are read in parallel.
    await Promise.resolve();
    expect(asked).toEqual([
      [1, 1],
      [2, 1],
      [3, 1],
    ]);
    settles.forEach((settle) => {
      settle();
    });
    expect(await reading).toEqual({ previous: at(1), next: at(3) });
    // The neighbours were in the windows read: nothing read again.
    expect(asked).toHaveLength(3);
  });

  it("reads the place beside a risk the page holds at its edge, and nothing at either end of the register [US-4360]", async () => {
    const first: Asked = [];
    expect(
      await readRiskSteps({ risk: at(0).id, page: pageOf(0, 1), read: serving(first) }),
    ).toEqual({ previous: undefined, next: at(1) });
    expect(first).toEqual([[1, 1]]);
    const last: Asked = [];
    expect(
      await readRiskSteps({ risk: at(3).id, page: pageOf(2, 2), read: serving(last) }),
    ).toEqual({ previous: at(2), next: undefined });
    expect(last).toEqual([]);
  });

  it("leaves both commands unavailable for a risk the register does not hold, the register read once [US-4360]", async () => {
    const asked: Asked = [];
    // The risk the example `risk_created` declares, which the register does not hold.
    const created = (example("risk_created") as components["schemas"]["Risk"]).risk_id;
    expect(REGISTER.map((each) => each.id)).not.toContain(created);
    const steps = await readRiskSteps({
      risk: created,
      page: pageOf(0, 1),
      read: serving(asked),
      window: 2,
    });
    expect(steps).toEqual({});
    expect(asked).toEqual([
      [0, 2],
      [2, 2],
    ]);
  });

  it("reads no window of a register larger than the windows it may read [US-4360]", async () => {
    const asked: Asked = [];
    const steps = await readRiskSteps({
      risk: at(3).id,
      page: pageOf(0, 1),
      read: serving(asked),
      window: 1,
      windows: 3,
    });
    expect(steps).toEqual({});
    expect(asked).toEqual([]);
  });

  it("leaves both commands unavailable when the server refuses a window, the others read [US-4360]", async () => {
    const refusing = (refused: number): ReadWindow => {
      const server = serving([]);
      return (offset, limit) =>
        offset === refused ? Promise.resolve(undefined) : server(offset, limit);
    };
    expect(
      await readRiskSteps({ risk: at(2).id, page: pageOf(0, 1), read: refusing(3), window: 1 }),
    ).toEqual({});
    // The read beside a risk of the page, refused as well.
    expect(await readRiskSteps({ risk: at(1).id, page: pageOf(0, 2), read: refusing(2) })).toEqual(
      {},
    );
  });

  it("lets what the server cannot answer through, as the page does for its own reads [US-4360]", async () => {
    const failure = new Error("unreachable");
    await expect(
      readRiskSteps({
        risk: at(2).id,
        page: pageOf(0, 2),
        read: () => Promise.reject(failure),
      }),
    ).rejects.toBe(failure);
  });

  it("never gives the risk itself as its own neighbour when the register moved between the reads [US-4360]", async () => {
    // The page holds the second risk; the register is then read in the reverse order, as a sort
    // reversed, which puts that risk where its next one stood.
    const reversed = [...REGISTER].reverse();
    const asked: Asked = [];
    const steps = await readRiskSteps({
      risk: at(1).id,
      page: pageOf(1, 1),
      read: serving(asked, () => reversed),
    });
    expect(asked).toEqual([
      [0, 1],
      [2, 1],
    ]);
    expect(steps).toEqual({ previous: at(3), next: undefined });
  });
});
