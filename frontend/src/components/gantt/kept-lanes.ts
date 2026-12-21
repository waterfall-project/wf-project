// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
"use client";

import { useCallback, useRef, useState } from "react";

import type { components } from "@/api/generated/schema";
import type { Settled } from "@/api/problem";
import { sameKept } from "@/components/colours/kept-colours";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

/** The lanes the account keeps of a timeline, by task. */
type KeptLanes = Readonly<Record<string, number>>;

/**
 * The lanes a frieze holds against those its account keeps, by the rule of its colours
 * (`kept-colours.ts`): what hears a write end (`settled`, stable), and what takes the lanes of
 * the page read anew (`reread`, stable).
 */
export function useKeptLanes(kept: KeptLanes | undefined) {
  const [placed, setPlaced] = useState(kept);
  // What the account is known to hold, and the rank of the write that told it; unknown after a
  // write lost once it had left.
  const account = useRef<{ lanes: KeptLanes | undefined; at: number; unknown: boolean }>({
    lanes: kept,
    at: 0,
    unknown: false,
  });
  const settled = useCallback(
    (sent: TimelinePreferences | null, result: Settled, order: number) => {
      const unknown = result.kind === "unreachable" && result.sent === true;
      if ((result.kind === "done" || unknown) && order > account.current.at) {
        account.current = { lanes: sent?.lanes, at: order, unknown };
      }
    },
    [],
  );
  const reread = useCallback((read: KeptLanes | undefined, pending: boolean) => {
    if (!account.current.unknown && sameKept(account.current.lanes, read)) {
      return;
    }
    account.current = { ...account.current, lanes: read, unknown: false };
    if (!pending) {
      setPlaced(read);
    }
  }, []);
  return { placed, setPlaced, settled, reread };
}
