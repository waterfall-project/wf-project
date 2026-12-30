// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The queue of the gestures of a grid (US-5740): a gesture asked while a write, or the reading anew
 * that follows one, is under way is not refused, it waits its turn behind those asked before it.
 * One queue per grid, carried by the account of its writes (`StructureAccount.queue`): the gestures
 * of structure (`gesture-engine.tsx`), undo and redo (`undo-run.ts`) and the paste (`paste.ts`)
 * enter the same one, so that the order is that of the person. A grid whose account carries none —
 * the work breakdown, the organisation, the remaining to commit, out of US-5740 — refuses a gesture
 * asked meanwhile, and says so.
 *
 * Each takes its turn once nothing is under way: the engine, which knows it, calls it
 * (`TakeTurns`), one at a time, each written and read anew before the next. Its rows are found
 * again at its turn, by their keys, among those then shown (`RowsNow`): neither the neighbours, nor
 * the counter of a row, nor the version of the structure are those of when it was asked. What needs
 * the person or the server meanwhile holds the queue (`useHold`): the preview of a paste, a
 * duplication asked, a page read anew after a write lost.
 *
 * What waits belongs to the structure it was asked in (défaut n° 1 of `typescript.md`): the grid
 * showing another, or gone, forgets it. A click on a link waits for the queue as for a write
 * (`useHeldWrites`): a gesture asked is not lost for having waited.
 */
"use client";

import {
  type Ref,
  useCallback,
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { useHeldWrites } from "@/components/commands/held";

import type { Duplicate } from "./gesture-engine";
import type { RowsApplied } from "./row-choices";

/** A gesture that waits: what it does at its turn, and how it tells it waits no more. */
interface Waiting {
  readonly turn: () => void;
  readonly left: () => void;
}

/** What waits, and how many things hold it. */
interface Queued {
  readonly asked: readonly Waiting[];
  readonly holds: number;
}

const NOTHING: Queued = { asked: [], holds: 0 };

/** The queue of the gestures of a grid; its functions are the same for the life of the grid. */
export interface GestureQueue {
  /** Have a gesture wait its turn, behind those that wait already. */
  readonly ask: (turn: () => void) => void;
  /** Give its turn to the first that waits, unless the queue is held. */
  readonly next: () => void;
  /** Hold the queue until the function given back is called. */
  readonly hold: () => () => void;
  /** Whether a gesture waits now: read by an answer, which may come after the last render. */
  readonly pending: () => boolean;
  /** Whether a gesture waits. */
  readonly waiting: boolean;
  /** Whether the queue is held. */
  readonly held: boolean;
}

/** The queue of the gestures of the grid of a structure; none for a grid that offers none. */
export function useGestureQueue(structure: string, offered: boolean): GestureQueue | undefined {
  // The queue itself, which a turn taken leaves at once; the state is a copy for the render.
  const live = useRef(NOTHING);
  const [shown, setShown] = useState(NOTHING);
  const holdPage = useHeldWrites();
  const change = useCallback((next: Partial<Queued>) => {
    live.current = { ...live.current, ...next };
    setShown(live.current);
  }, []);
  useLayoutEffect(
    () => () => {
      const { asked } = live.current;
      change({ asked: [] });
      for (const each of asked) {
        each.left();
      }
    },
    [structure, change],
  );
  const ask = useCallback(
    (turn: () => void) => {
      let left: () => void = () => undefined;
      holdPage(
        new Promise<boolean>((resolve) => {
          left = () => {
            resolve(true);
          };
        }),
      );
      change({ asked: [...live.current.asked, { turn, left }] });
    },
    [change, holdPage],
  );
  const next = useCallback(() => {
    const { asked, holds } = live.current;
    const [first, ...others] = asked;
    if (first === undefined || holds > 0) {
      return;
    }
    change({ asked: others });
    first.turn();
    // Its write, sent in its turn, holds the page by itself from here on.
    first.left();
  }, [change]);
  const hold = useCallback(() => {
    change({ holds: live.current.holds + 1 });
    return () => {
      change({ holds: live.current.holds - 1 });
    };
  }, [change]);
  const pending = useCallback(() => live.current.asked.length > 0, []);
  return useMemo(
    () =>
      offered
        ? {
            ask,
            next,
            hold,
            pending,
            waiting: shown.asked.length > 0,
            held: shown.holds > 0,
          }
        : undefined,
    [offered, ask, next, hold, pending, shown],
  );
}

/** Where a grid stands: what is under way, and what becomes of a gesture asked now. */
export interface Standing {
  /** Whether the grid is busy: a write or a reading under way, or a gesture about to be done. */
  readonly busy: boolean;
  /** Whether a gesture asked now waits its turn — or is refused, without a queue. */
  readonly waits: boolean;
  /** Whether a gesture asked now is refused. */
  readonly refuses: boolean;
}

/**
 * Where a grid stands, from what is under way (`underWay`), whether a dialog asks the person
 * (`asking`) and its queue. While a dialog or a hold keeps the queue, the grid is not busy for the
 * gestures behind: a paste whose preview they wait for could not be confirmed.
 */
export function standingOf(
  underWay: boolean,
  asking: boolean,
  queue: GestureQueue | undefined,
): Standing {
  if (queue === undefined) {
    return { busy: underWay, waits: underWay, refuses: underWay };
  }
  const suspended = asking || queue.held;
  return {
    busy: underWay || (queue.waiting && !suspended),
    waits: underWay || queue.waiting || suspended,
    refuses: false,
  };
}

/**
 * Hold a queue as long as something is under way that its gestures must not overtake; nothing
 * without a queue. In a layout effect: the turns are taken in the effects, after all of them.
 */
export function useHold(queue: Pick<GestureQueue, "hold"> | undefined, on: boolean): void {
  const hold = queue?.hold;
  useLayoutEffect(() => (on ? hold?.() : undefined), [hold, on]);
}

/**
 * Give their turn to the gestures that wait, one per commit, once nothing is under way (`idle`);
 * and lend how a gesture kept is done (`play`), as the engine last rendered it: with the rows, the
 * version and the texts of then. A component, for the engine calls no hook past its adapter.
 */
export function TakeTurns<Play>({
  queue,
  idle,
  play,
  ref,
}: {
  readonly queue: GestureQueue | undefined;
  readonly idle: boolean;
  readonly play: Play;
  readonly ref: Ref<Play>;
}) {
  useImperativeHandle(ref, () => play);
  useEffect(() => {
    if (idle) {
      queue?.next();
    }
  });
  return null;
}

/** What a grid lends the gestures asked on its rows, which one that waits reads at its turn. */
export interface RowsNow<Row> {
  /** Show the rows a write answered in place of the rows read, as a cell written does. */
  readonly applied: (written: RowsApplied<Row>) => void;
  /** Duplicate rows by the paste of the grid (US-4000); none for a grid that does not paste. */
  readonly duplicate: Duplicate<Row> | undefined;
  /**
   * The rows, among some, the grid still has, as it has them now and in its order: those a fold
   * hides among them, each with the counter its last write answered.
   */
  readonly still: (rows: readonly Row[]) => readonly Row[];
}

/** What a gesture is lent, in whole or in part: with no way to find its rows again, none waits. */
export type RowsLent<Row> = {
  readonly [Each in keyof RowsNow<Row>]?: RowsNow<Row>[Each] | undefined;
};

/** What a grid lends the gestures asked on its rows: the same functions for its life. */
export function useRowsNow<Row>(now: {
  /** The rows the grid has, as the cells written left them, folded away or not. */
  readonly rows: readonly Row[];
  readonly rowKey: (row: Row) => string;
  readonly applied: (written: RowsApplied<Row>) => void;
  readonly duplicate: Duplicate<Row> | undefined;
}): RowsNow<Row> {
  const live = useRef(now);
  useLayoutEffect(() => {
    live.current = now;
  });
  const duplicates = now.duplicate !== undefined;
  return useMemo(
    () => ({
      applied: (written) => {
        live.current.applied(written);
      },
      duplicate: duplicates ? (rows, cell) => live.current.duplicate?.(rows, cell) : undefined,
      still: (rows) => {
        const { rows: shown, rowKey } = live.current;
        const keys = new Set(rows.map(rowKey));
        return shown.filter((row) => keys.has(rowKey(row)));
      },
    }),
    [duplicates],
  );
}
