// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a screen holds against those its account keeps (US-4300, WF-PLA-0140-A; US-4630):
 * a colour the service refuses leaves the screen, and so the exported image and the next write,
 * which both read the screen; the screen goes back to the colours the account holds, by the rule
 * of `kept-values.ts`. A timeline and the task tree hold theirs alike, each with the preference it
 * writes them in.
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
    (sent: Coloured, result: Dated, write: KeptWrite) => {
      settled(sent?.colors, result, write);
    },
    [settled],
  );
  return { colours: values, setColours: setValues, settled: heard, reread };
}
