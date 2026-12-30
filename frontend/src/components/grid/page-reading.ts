// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The page of a grid read anew whole (`router.refresh`), which says why (`WholeReading`): out of
 * the closed list of these readings, it is written in the log of the server of the front (US-5740).
 */
"use client";

import { useRouter } from "next/navigation";
import { useCallback, useLayoutEffect, useRef, useState, useTransition } from "react";

import { noteUnlistedReading } from "@/api/actions/readings";

import { isUnlisted, type WholeReading } from "./whole-readings";

/** Read the page anew by its router, and note a reading out of the list. */
export function refreshPage(router: { readonly refresh: () => void }, why: WholeReading): void {
  if (isUnlisted(why)) {
    // A note lost is no matter of the user, whose gesture is written and whose page is read.
    noteUnlistedReading(why, window.location.pathname).catch(() => undefined);
  }
  router.refresh();
}

/** How a grid reads its page anew. */
export interface PageRead {
  /**
   * Read it, and tell when the tree read anew is shown: the promise settles once the transition
   * that asked it is committed — a state set within it, committed with the tree the router read —,
   * or once the grid is gone. Next resolves an action before it shows the tree read anew: what
   * waits for the reading waits for this, never for the answer (US-3910). The same function for the
   * life of the grid.
   */
  readonly read: (why: WholeReading) => Promise<void>;
  /** Whether it is being read. */
  readonly reading: boolean;
}

/** Read the page of a grid anew, and follow the reading. */
export function usePageRead(): PageRead {
  const router = useRouter();
  const [reading, startReading] = useTransition();
  // The last reading shown, and the readings asked, by their number, waiting for it.
  const [shown, setShown] = useState(0);
  const asked = useRef(0);
  const waiting = useRef(new Map<number, () => void>());
  useLayoutEffect(() => {
    for (const [number, settle] of waiting.current) {
      if (number <= shown) {
        waiting.current.delete(number);
        settle();
      }
    }
  }, [shown]);
  useLayoutEffect(() => {
    const left = waiting.current;
    return () => {
      for (const settle of left.values()) {
        settle();
      }
      left.clear();
    };
  }, []);
  const read = useCallback(
    (why: WholeReading) =>
      new Promise<void>((settle) => {
        asked.current += 1;
        const number = asked.current;
        waiting.current.set(number, settle);
        startReading(() => {
          setShown(number);
          refreshPage(router, why);
        });
      }),
    [router],
  );
  return { read, reading };
}
