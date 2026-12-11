// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The risks before and after the one the sheet of the detail shows (US-4360), in the order of the
 * whole register — its filter, its sort, across its pages — as the server gives it. The contract
 * cannot situate a risk, nor filter on its identifier: one outside the page — a direct link, a
 * bubble of the matrix — is found by reading the register by windows, in the server's order, in
 * parallel and a bounded number of them, what the page holds not read again. A register that does
 * not hold the risk, or holds too many, leaves the commands leading nowhere; so does a window the
 * server refuses — the filters were accepted for the page, so a refusal of a window only comes of
 * the register changing between the reads, and a secondary command does not bring the screen down
 * for it. What the server cannot answer is thrown by the read given, as the page throws its own.
 */
import type { RiskStop } from "./risk-sheet";

/** The most risks a read of the register holds (`limit`, `listRisks`). */
export const WINDOW = 500;

/**
 * The most windows read to situate a risk outside the page: 10, 5 000 risks. The windows are read
 * in parallel, one read each, so the bound is the number of reads a render may cost; beyond it,
 * the register is not read whole at each render and the commands are unavailable.
 */
export const MAX_WINDOWS = 10;

/** The risks next to the one shown; none at either end of the register, or none found. */
export interface RiskSteps {
  readonly previous?: RiskStop | undefined;
  readonly next?: RiskStop | undefined;
}

/**
 * A window of the register: `limit` risks from a place, in the server's order; `undefined` when
 * the server refused to read it.
 */
export type ReadWindow = (
  offset: number,
  limit: number,
) => Promise<readonly RiskStop[] | undefined>;

/** What the neighbours of a risk are read from. */
export interface StepsAsk {
  /** The risk the sheet shows. */
  readonly risk: string;
  /** The page the screen read: its place in the register, its risks, and the register's total. */
  readonly page: {
    readonly offset: number;
    readonly items: readonly RiskStop[];
    readonly total: number;
  };
  /** How a window of the same register — the same filter, the same sort — is read. */
  readonly read: ReadWindow;
  /** The size of a window; `WINDOW` unless said. */
  readonly window?: number;
  /** The most windows read; `MAX_WINDOWS` unless said. */
  readonly windows?: number;
}

/** What a read beside the risk gives: the neighbour, none, or that the server refused it. */
type Beside = { readonly stop: RiskStop | undefined } | "refused";

/** Read the risks before and after the one shown, in the order of the whole register. */
export async function readRiskSteps({
  risk,
  page,
  read,
  window = WINDOW,
  windows = MAX_WINDOWS,
}: StepsAsk): Promise<RiskSteps> {
  const { total } = page;
  const known = new Map<number, RiskStop>();
  const note = (from: number, items: readonly RiskStop[]) => {
    items.forEach((each, index) => {
      known.set(from + index, each);
    });
  };
  // Whether the window was read: a refusal leaves it unknown.
  const readAt = async (from: number, limit: number): Promise<boolean> => {
    const items = await read(from, limit);
    if (items === undefined) {
      return false;
    }
    note(from, items);
    return true;
  };
  const find = () => [...known].find(([, stop]) => stop.id === risk)?.[0];
  note(page.offset, page.items);
  if (find() === undefined) {
    if (total > windows * window) {
      return {};
    }
    const unread = (from: number) =>
      Array.from({ length: Math.min(from + window, total) - from }, (_, at) => from + at).some(
        (index) => !known.has(index),
      );
    const starts = Array.from({ length: Math.ceil(total / window) }, (_, each) => each * window);
    const scanned = await Promise.all(starts.filter(unread).map((from) => readAt(from, window)));
    if (!scanned.every(Boolean)) {
      return {};
    }
  }
  const place = find();
  if (place === undefined) {
    return {};
  }
  const beside = async (index: number): Promise<Beside> => {
    if (index < 0 || index >= total) {
      return { stop: undefined };
    }
    if (!known.has(index) && !(await readAt(index, 1))) {
      return "refused";
    }
    // The register moved between the reads: the neighbour is never the risk itself.
    const stop = known.get(index);
    return { stop: stop?.id === risk ? undefined : stop };
  };
  const [previous, next] = await Promise.all([beside(place - 1), beside(place + 1)]);
  if (previous === "refused" || next === "refused") {
    return {};
  }
  return { previous: previous.stop, next: next.stop };
}
