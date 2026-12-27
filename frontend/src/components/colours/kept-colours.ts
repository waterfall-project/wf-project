// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a screen holds against those its account keeps (US-4300, WF-PLA-0140-A; US-4630):
 * a colour the service refuses leaves the screen, and so the exported image and the next write,
 * which both read the screen; the screen goes back to the colours the account holds, by the rule
 * of `kept-values.ts`. A timeline and the task tree hold theirs alike, each with the preference it
 * writes them in; the task tree also takes from the answer of a write the colours the account
 * keeps of it (`useAnsweredColours`, US-5500).
 */
"use client";

import { useCallback } from "react";

import type { Dated } from "@/api/problem";
import { useKeptValues } from "@/components/grid/kept-values";
import type { KeptWrite } from "@/components/grid/settings";

import type { Colors } from "./colours";

/**
 * A preference that carries colours, as a screen writes it: those of a timeline, beside its lanes,
 * or those of a task tree; `null`, the default given back, carries none.
 */
export type Coloured = { readonly colors?: Colors } | null;

/**
 * The colours a screen holds, from those the account kept: see `useKeptValues`, `settled` taking
 * the preference written.
 */
export function useKeptColours(kept: Colors | undefined) {
  const { values, setValues, settled, reread } = useKeptValues(kept, "always");
  const heard = useCallback(
    (sent: Coloured, result: Dated<unknown>, write: KeptWrite) => {
      settled(sent?.colors, result, write);
    },
    [settled],
  );
  return { colours: values, setColours: setValues, settled: heard, reread };
}

/**
 * The colours a screen holds when the account may keep fewer than it is sent (US-5500): `settled`
 * hears each write end with the preference its answer says is kept, which is what the account
 * holds. The screen takes it once the last write sent is accepted and no change waits, so that the
 * next gesture starts from it. A later gesture, waiting or in flight, stays as it is on the screen:
 * it replaces the preference whole, and its own answer says what is kept of it in turn.
 */
export function useAnsweredColours(kept: Colors | undefined) {
  const { colours, setColours, settled, reread } = useKeptColours(kept);
  const heard = useCallback(
    (sent: Coloured, result: Dated<Coloured>, write: KeptWrite) => {
      const held = result.kind === "done" ? result.data : sent;
      settled(held, result, write);
      if (result.kind === "done" && write.order === write.latest && write.idle) {
        setColours(held?.colors);
      }
    },
    [settled, setColours],
  );
  return { colours, setColours, settled: heard, reread };
}
