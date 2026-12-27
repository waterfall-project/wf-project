// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The values by task a screen holds — the colours, the lanes of a frieze — against those its
 * account keeps (US-4300, US-4630, US-4820).
 *
 * The writes of a key — a timeline, the tree of a project — reach the account in the order they are
 * sent, and may end in any order. What the account holds is what the accepted write of highest rank
 * sent — or what its answer says is kept of it, when the screen takes it from there
 * (`useAnsweredColours`) —, or what the page read before any; it is known from the ends of the
 * writes alone, whatever
 * their order. The screen goes back to it when the last write sent is refused and no change waits:
 * a change that waits leaves with the screen, and is the next write, which the account judges in
 * turn. An earlier write accepted after that refusal moves what the account holds, and the screen
 * with it. Colours go back so at every refusal (`always`); lanes only when a reading came while the
 * screen held a change (`after_reading`): a move refused stays on the screen otherwise.
 *
 * A write may also end without an answer, after it left (`unreachable` with `sent`): the account
 * may hold what it sent. What it holds is then unknown until a write sent after it is accepted;
 * the screen is left as it is, and never goes back to values that may no longer be the account's.
 *
 * The page read anew brings what the account held when it was read, not when it arrives: React
 * keeps a reading back while a write is in flight, and applies it after the write has ended. The
 * reading and the end of each write are therefore dated by the server of Next, on its one clock
 * (`readAtOf`, `Dated.at`). A reading that did not begin after the end of the last write accepted,
 * or lost after it left, is ignored whole, whatever it brings — a change made elsewhere included,
 * which that write replaced, the preference being written whole; the next reading tells it
 * otherwise. A later reading is compared by value with what the account is known to hold: one
 * that differs tells a change made elsewhere, as does any reading that follows a write lost. It
 * then becomes what the account holds, and the screen shows it, unless a change waits or is in
 * flight: the screen keeps it, and it replaces the preference whole.
 *
 * A reading that bears no date is one without a session read (`readAtOf`): it brings no value,
 * whatever the account keeps, and is ignored — the screen would be emptied, and the next write
 * would take from the account what it kept. A write that bears no date is taken as it comes: it
 * makes no reading older than it was.
 */
"use client";

import { useCallback, useRef, useState } from "react";

import type { Dated } from "@/api/problem";

import type { KeptWrite } from "./settings";

/** Values kept by task; none when the account keeps none. */
export type KeptValues = Readonly<Record<string, string | number>> | undefined;

/** When the screen goes back to what the account holds, on a refusal. */
export type GoesBack = "always" | "after_reading";

/**
 * Whether two readings of a preference by key say the same: the same keys with the same values,
 * none and empty being alike.
 */
function sameKept(one: KeptValues, other: KeptValues): boolean {
  const entries = Object.entries(one ?? {});
  return (
    entries.length === Object.keys(other ?? {}).length &&
    entries.every(([key, value]) => other?.[key] === value)
  );
}

/** What the screen knows of the writes that ended and of the readings. */
interface Ledger<V extends KeptValues> {
  /** The values the account holds, as far as the writes ended and the readings tell. */
  readonly accepted: V;
  /** The rank of the write that sent them; 0, those the page read. */
  readonly acceptedAt: number;
  /** The rank of the latest write refused; 0, none. */
  readonly refusedAt: number;
  /** The rank of the latest write that ended without an answer after it left; 0, none. */
  readonly unknownAt: number;
  /** When the last write accepted or lost ended, on the clock of the server of Next. */
  readonly writtenAt: number;
  /** Whether a reading brought a change the screen does not show, having held a change. */
  readonly held: boolean;
}

/** The ledger once a write ended, which sent `sent`, and how it ended (`result`). */
function ended<V extends KeptValues>(
  ledger: Ledger<V>,
  sent: V,
  result: Dated<unknown>,
  write: KeptWrite,
): Ledger<V> {
  const unknown = result.kind === "unreachable" && result.sent === true;
  if (result.kind !== "done" && !unknown) {
    return { ...ledger, refusedAt: Math.max(ledger.refusedAt, write.order) };
  }
  const dated = { ...ledger, writtenAt: Math.max(ledger.writtenAt, result.at ?? 0) };
  if (unknown) {
    return { ...dated, unknownAt: Math.max(dated.unknownAt, write.order) };
  }
  // The screen is what the account holds once its last write is accepted and nothing waits.
  const held = dated.held && !(write.order === write.latest && write.idle);
  return write.order > dated.acceptedAt
    ? { ...dated, accepted: sent, acceptedAt: write.order, held }
    : { ...dated, held };
}

/**
 * The values a screen holds, from those the account kept, how it changes them, what hears each
 * write of them end (`settled`, stable, for `useKeptWriter`), and what takes those of the page read
 * anew (`reread`, stable), told when it was read and whether a change waits or is in flight.
 */
export function useKeptValues<V extends KeptValues>(kept: V, goesBack: GoesBack) {
  const [values, setValues] = useState(kept);
  const ledger = useRef<Ledger<V>>({
    accepted: kept,
    acceptedAt: 0,
    refusedAt: 0,
    unknownAt: 0,
    writtenAt: 0,
    held: false,
  });
  const settled = useCallback(
    (sent: V, result: Dated<unknown>, write: KeptWrite) => {
      const next = ended(ledger.current, sent, result, write);
      ledger.current = next;
      const refused =
        next.refusedAt === write.latest && write.idle && next.unknownAt <= next.acceptedAt;
      if (refused && (goesBack === "always" || next.held)) {
        setValues(next.accepted);
      }
    },
    [goesBack],
  );
  const reread = useCallback((read: V, readAt: number | undefined, pending: boolean) => {
    const { accepted, acceptedAt, unknownAt, writtenAt } = ledger.current;
    const stale = readAt === undefined || readAt <= writtenAt;
    if (stale || (unknownAt <= acceptedAt && sameKept(accepted, read))) {
      return;
    }
    ledger.current = { ...ledger.current, accepted: read, unknownAt: 0, held: pending };
    if (!pending) {
      setValues(read);
    }
  }, []);
  return { values, setValues, settled, reread };
}
