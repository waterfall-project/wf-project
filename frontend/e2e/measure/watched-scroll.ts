// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The scroll of a grid in the measure (US-5840): `scrollToPosition` of the paths, within the bound
 * of the other waits of the measure (`LOADED`), saying why when it fails. It comes before a
 * gesture, outside every duration measured.
 *
 * The measure records no trace (`playwright.config.ts`), which would weigh on what it measures: one
 * is started only for a scroll already slower than the bound of the paths, thrown away if the
 * scroll ends, written under `frontend/.e2e/`, which no run empties, if it fails. Nothing of the
 * diagnosis replaces the error of the scroll.
 *
 * So a scroll that fails in less than `SLOW` keeps no trace: only one recorded from the start of
 * every scroll would hold it, and it would weigh on the measure. A trace recording may weigh on the
 * durations of the other users, who play in the same process: the log says when one starts, and how
 * long the scroll took if it then ends.
 */
import { randomUUID } from "node:crypto";
import { join } from "node:path";

import type { BrowserContext, Locator } from "@playwright/test";

import { LOADED } from "../bounds";
import { scrollToPosition as scrolled } from "../scroll";

/** How long a scroll takes before its trace is recorded: the bound of an assertion of the paths. */
export const SLOW = 5_000;

/** Where the traces of the scrolls that failed are written. */
export const TRACES = join(import.meta.dirname, "../../.e2e/measure-traces");

/**
 * How long each part of the diagnosis is waited for, in milliseconds: all of them end within the
 * time a step past its bound is given to stop (`STOP_BOUND`), after the scroll itself.
 */
const DIAGNOSED = 10_000;

/** The user of each browser context of the measure, by which a failure names it. */
const users = new WeakMap<BrowserContext, string>();

/** Name the user of a browser context. */
export function nameUser(context: BrowserContext, name: string): void {
  users.set(context, name);
}

/** Scroll a grid until the row at a position is rendered and in view, and give that row. */
export async function scrollToPosition(grid: Locator, position: number): Promise<Locator> {
  const context = grid.page().context();
  const user = users.get(context) ?? "unnamed";
  const scroll = `scroll to position ${String(position)}`;
  const from = Date.now();
  let tracing: Promise<boolean> | undefined;
  const slow = setTimeout(() => {
    console.log(`Recording a trace of the ${scroll} for the user ${user}, slow to end`);
    tracing = started(context);
  }, SLOW);
  let failed = false;
  try {
    return await scrolled(grid, position, LOADED);
  } catch (error) {
    failed = true;
    clearTimeout(slow);
    console.log(`The ${scroll} failed for the user ${user}: ${await shownOf(grid, position)}`);
    if ((await tracing) === true) {
      const path = join(TRACES, traceName(user, position));
      if (await attempted("the trace is not kept", () => context.tracing.stop({ path }))) {
        console.log(`The trace of that scroll: ${path}`);
      }
    } else {
      console.log("No trace of that scroll was recorded");
    }
    throw error;
  } finally {
    clearTimeout(slow);
    if (!failed && tracing !== undefined) {
      const seconds = ((Date.now() - from) / 1000).toFixed(1);
      console.log(`The ${scroll} for the user ${user} ended after ${seconds} s`);
      if (await tracing) {
        await attempted("the trace is not thrown away", () => context.tracing.stop());
      }
    }
  }
}

/** Whether the trace of a context starts within the bound of the diagnosis. */
async function started(context: BrowserContext): Promise<boolean> {
  const start = context.tracing.start({ screenshots: true, snapshots: true });
  const inTime = await attempted("the trace is not started", () => start);
  if (!inTime) {
    // Started past the bound, it would record until the context ends and keep the next ones from
    // starting: stopped as soon as it answers. A start that fails is already said.
    start
      .then(
        () => context.tracing.stop(),
        () => undefined,
      )
      .catch((error: unknown) => {
        console.log(`the late trace is not stopped: ${String(error)}`);
      });
  }
  return inTime;
}

/** A name of its own for the trace of a failure. */
function traceName(user: string, position: number): string {
  const safe = user.replaceAll(/[^\w.-]/g, "_");
  return `${safe}-position-${String(position)}-${randomUUID()}.zip`;
}

/** A call within the bound of the diagnosis. */
async function within<T>(call: Promise<T>): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      reject(new Error(`no answer within ${String(DIAGNOSED / 1000)} s`));
    }, DIAGNOSED);
  });
  try {
    return await Promise.race([call, late]);
  } finally {
    clearTimeout(timer);
  }
}

/** Whether a part of the diagnosis is done; said when it is not. */
async function attempted(failure: string, part: () => Promise<unknown>): Promise<boolean> {
  try {
    await within(part());
    return true;
  } catch (error) {
    console.log(`${failure}: ${String(error)}`);
    return false;
  }
}

/** Positions as ranges: `1-30, 45`. */
export function ranges(positions: readonly number[]): string {
  const spans: [number, number][] = [];
  for (const position of [...positions].sort((left, right) => left - right)) {
    const last = spans.at(-1);
    if (last !== undefined && position === last[1] + 1) {
      last[1] = position;
    } else {
      spans.push([position, position]);
    }
  }
  return spans
    .map(([from, to]) => (from === to ? String(from) : `${String(from)}-${String(to)}`))
    .join(", ");
}

/**
 * What a grid shows of a position, read at one moment: whether its row is rendered and where,
 * the positions of the rows rendered, the state of the scroll. A position is an `aria-rowindex`
 * less one, the header being the first row.
 */
async function shownOf(grid: Locator, position: number): Promise<string> {
  try {
    const shown = await within(
      grid.evaluate(
        (element, target) => {
          const box = element.parentElement ?? element;
          const outer = box.getBoundingClientRect();
          const rows = [...element.querySelectorAll("tbody tr[aria-rowindex]")];
          const positions = rows.map((row) => Number(row.getAttribute("aria-rowindex")) - 1);
          const row = rows[positions.indexOf(target)]?.getBoundingClientRect();
          return {
            positions,
            row: row === undefined ? null : [row.top, row.bottom].map(Math.round),
            view: [Math.max(outer.top, 0), Math.min(outer.bottom, window.innerHeight)].map(
              Math.round,
            ),
            scroll: [box.scrollTop, box.scrollHeight, box.clientHeight].map(Math.round),
            count: element.getAttribute("aria-rowcount"),
            busy: element.getAttribute("aria-busy"),
          };
        },
        position,
        { timeout: DIAGNOSED },
      ),
    );
    const [viewTop = 0, viewBottom = 0] = shown.view;
    const [top = 0, bottom = 0] = shown.row ?? [];
    const out = top < viewTop || bottom > viewBottom;
    const row =
      shown.row === null
        ? "its row is not rendered"
        : `its row is rendered, ${out ? "out of" : "in"} view ` +
          `(top/bottom ${shown.row.join("/")}, view ${shown.view.join("/")})`;
    const [scrollTop, height, client] = shown.scroll.map(String);
    return (
      `${row}; rows rendered at positions ${ranges(shown.positions) || "none"}; ` +
      `scrolled ${String(scrollTop)} of ${String(height)}, height ${String(client)}; ` +
      `aria-rowcount ${shown.count ?? "none"}, aria-busy ${shown.busy ?? "none"}`
    );
  } catch (error) {
    return `the grid is not read: ${String(error)}`;
  }
}
