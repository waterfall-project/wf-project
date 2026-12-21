// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a screen holds against those its account keeps (US-4300, WF-PLA-0140-A; US-4630):
 * a colour the service refuses leaves the screen, and so the exported image and the next write,
 * which both read the screen; the screen goes back to the colours the account holds. A timeline and
 * the task tree hold theirs alike, each with the preference it writes them in.
 *
 * The writes of a key — a timeline, the tree of a project — reach the account in the order they are
 * sent, and may end in any order. What the account holds is what the accepted write of highest rank
 * sent, or what the page read before any; it is known from the ends of the writes alone, whatever
 * their order. The screen goes back to it when the last write sent is refused and no change waits:
 * a change that waits leaves with the screen, and is the next write, which the account judges in
 * turn. An earlier write accepted after that refusal moves what the account holds, and the screen
 * with it.
 *
 * A write may also end without an answer, after it left (`unreachable` with `sent`): the account
 * may hold what it sent. What it holds is then unknown until a write sent after it is accepted;
 * the screen is left as it is, and never goes back to colours that may no longer be the account's.
 *
 * The page read anew (US-4820) brings what the account holds when it arrives: the server actions
 * of Next run one after the other, so a reading that comes back before a write has ended was made
 * before it. Its colours are compared by value with those the account is known to hold — a
 * reading always brings new objects, and a write of this screen does not read the page again, so
 * a reading that differs from them tells a change made elsewhere; so does any reading that
 * follows a write lost after it left. They then become what the account holds, and the screen
 * shows them, unless a change waits or is in flight: the screen keeps it, and it replaces the
 * preference whole.
 */
"use client";

import { useCallback, useRef, useState } from "react";

import type { Settled } from "@/api/problem";
import type { KeptWrite } from "@/components/grid/settings";

import type { Colors } from "./colours";

/**
 * A preference that carries colours, as a screen writes it: those of a timeline, beside its lanes,
 * or those of a task tree; `null`, the default given back, carries none.
 */
export type Coloured = { readonly colors?: Colors } | null;

/**
 * Whether two readings of a preference by key — colours, lanes — say the same: the same keys with
 * the same values, none and empty being alike.
 */
export function sameKept(
  one: Readonly<Record<string, string | number>> | undefined,
  other: Readonly<Record<string, string | number>> | undefined,
): boolean {
  const entries = Object.entries(one ?? {});
  return (
    entries.length === Object.keys(other ?? {}).length &&
    entries.every(([key, value]) => other?.[key] === value)
  );
}

/** What the screen knows of the writes of its colours that ended. */
export interface ColourLedger {
  /** The colours the account holds, as far as the writes ended tell. */
  readonly accepted: Colors | undefined;
  /** The rank of the write that sent them; 0, those the page read. */
  readonly acceptedAt: number;
  /** The rank of the latest write refused; 0, none. */
  readonly refusedAt: number;
  /** The rank of the latest write that ended without an answer after it left; 0, none. */
  readonly unknownAt: number;
}

/** The ledger of a screen before any write: the colours the page read. */
export function readLedger(kept: Colors | undefined): ColourLedger {
  return { accepted: kept, acceptedAt: 0, refusedAt: 0, unknownAt: 0 };
}

/**
 * The ledger once a write ended, which sent `sent`, and how it ended (`result`), and the colours
 * the screen goes back to — those the account holds —, or `keep` when it keeps its own.
 */
export function settleColours(
  ledger: ColourLedger,
  sent: Colors | undefined,
  result: Settled,
  write: KeptWrite,
): { readonly ledger: ColourLedger; readonly shown: Colors | undefined | "keep" } {
  const unknown = result.kind === "unreachable" && result.sent === true;
  const next =
    result.kind === "done" && write.order > ledger.acceptedAt
      ? { ...ledger, accepted: sent, acceptedAt: write.order }
      : unknown && write.order > ledger.unknownAt
        ? { ...ledger, unknownAt: write.order }
        : result.kind !== "done" && !unknown && write.order > ledger.refusedAt
          ? { ...ledger, refusedAt: write.order }
          : ledger;
  const refused =
    next.refusedAt === write.latest && write.idle && next.unknownAt <= next.acceptedAt;
  return { ledger: next, shown: refused ? next.accepted : "keep" };
}

/**
 * The colours a screen holds, from those the account kept, how it changes them, what hears
 * each write of them end (`settled`, stable, for `useKeptWriter`), whatever preference carries
 * them, and what takes the colours of the page read anew (`reread`, stable), told whether a
 * change waits or is in flight.
 */
export function useKeptColours(kept: Colors | undefined) {
  const [colours, setColours] = useState(kept);
  const ledger = useRef(readLedger(kept));
  const settled = useCallback((sent: Coloured, result: Settled, write: KeptWrite) => {
    const ended = settleColours(ledger.current, sent?.colors, result, write);
    ledger.current = ended.ledger;
    if (ended.shown !== "keep") {
      setColours(ended.shown);
    }
  }, []);
  const reread = useCallback((read: Colors | undefined, pending: boolean) => {
    const { accepted, acceptedAt, unknownAt } = ledger.current;
    if (unknownAt <= acceptedAt && sameKept(accepted, read)) {
      return;
    }
    ledger.current = { ...ledger.current, accepted: read, unknownAt: 0 };
    if (!pending) {
      setColours(read);
    }
  }, []);
  return { colours, setColours, settled, reread };
}
