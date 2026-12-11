// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a frieze holds against those its account keeps (US-4300, WF-PLA-0140-A): a colour
 * the service refuses leaves the screen, and so the exported image and the next write, which both
 * read the screen; the screen goes back to the colours the account holds.
 *
 * The writes of a timeline reach the account in the order they are sent, and may end in any
 * order. What the account holds is what the accepted write of highest rank sent, or what the page
 * read before any; it is known from the ends of the writes alone, whatever their order. The screen
 * goes back to it when the last write sent is refused and no change waits: a change that waits
 * leaves with the screen, and is the next write, which the account judges in turn. An earlier
 * write accepted after that refusal moves what the account holds, and the screen with it.
 */
"use client";

import { useCallback, useRef, useState } from "react";

import type { components } from "@/api/generated/schema";
import type { Settled } from "@/api/problem";
import type { KeptWrite } from "@/components/grid/settings";

import type { Colors } from "./colors";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

/** What the frieze knows of the writes of its colours that ended. */
export interface ColourLedger {
  /** The colours the account holds, as far as the writes ended tell. */
  readonly accepted: Colors | undefined;
  /** The rank of the write that sent them; 0, those the page read. */
  readonly acceptedAt: number;
  /** The rank of the latest write refused; 0, none. */
  readonly refusedAt: number;
}

/** The ledger of a frieze before any write: the colours the page read. */
export function readLedger(kept: Colors | undefined): ColourLedger {
  return { accepted: kept, acceptedAt: 0, refusedAt: 0 };
}

/**
 * The ledger once a write ended, which sent `sent`, accepted (`done`) or not, and the colours the
 * screen goes back to — those the account holds —, or `keep` when it keeps its own.
 */
export function settleColours(
  ledger: ColourLedger,
  sent: Colors | undefined,
  done: boolean,
  write: KeptWrite,
): { readonly ledger: ColourLedger; readonly shown: Colors | undefined | "keep" } {
  const next =
    done && write.order > ledger.acceptedAt
      ? { ...ledger, accepted: sent, acceptedAt: write.order }
      : !done && write.order > ledger.refusedAt
        ? { ...ledger, refusedAt: write.order }
        : ledger;
  const refused = next.refusedAt === write.latest && write.idle;
  return { ledger: next, shown: refused ? next.accepted : "keep" };
}

/**
 * The colours a frieze holds, from those the account kept, how it changes them, and what hears
 * each write of them end (`settled`, stable, for `useKeptWriter`).
 */
export function useKeptColours(kept: Colors | undefined) {
  const [colours, setColours] = useState(kept);
  const ledger = useRef(readLedger(kept));
  const settled = useCallback(
    (sent: TimelinePreferences | null, result: Settled, write: KeptWrite) => {
      const ended = settleColours(ledger.current, sent?.colors, result.kind === "done", write);
      ledger.current = ended.ledger;
      if (ended.shown !== "keep") {
        setColours(ended.shown);
      }
    },
    [],
  );
  return { colours, setColours, settled };
}
