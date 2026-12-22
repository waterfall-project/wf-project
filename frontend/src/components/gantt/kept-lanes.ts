// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The lanes a frieze holds against those its account keeps, by the rule of `kept-values.ts`: a
 * move refused stays on the screen, unless a reading came while the screen held a change.
 */
"use client";

import { useCallback } from "react";

import type { components } from "@/api/generated/schema";
import type { Dated } from "@/api/problem";
import { useKeptValues } from "@/components/grid/kept-values";
import type { KeptWrite } from "@/components/grid/settings";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

/** The lanes the account keeps of a timeline, by task. */
type KeptLanes = Readonly<Record<string, number>>;

/**
 * The lanes a frieze holds, from those the account kept: see `useKeptValues`, `settled` taking
 * the preference written.
 */
export function useKeptLanes(kept: KeptLanes | undefined) {
  const { values, setValues, settled, reread } = useKeptValues(kept, "after_reading");
  const heard = useCallback(
    (sent: TimelinePreferences | null, result: Dated, write: KeptWrite) => {
      settled(sent?.lanes, result, write);
    },
    [settled],
  );
  return { placed: values, setPlaced: setValues, settled: heard, reread };
}
