// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a user gives to the tasks and the milestones of a timeline (US-4300, WF-PLA-0140-A):
 * a presentation preference, by timeline and by task (`TimelinePreferences.colors`), kept beside
 * the lanes, which the account replaces whole with them. What a timeline alone knows of them: the
 * most it keeps, and the preference it sends; the rest is common to the screens that colour
 * (`components/colours/colours.ts`). With no directive: the frieze and its image both read it.
 */

import type { components } from "@/api/generated/schema";
import type { Colors } from "@/components/colours/colours";

import { sentLanes } from "./lanes";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

/** The most tasks of a timeline the account keeps a colour for, as the contract bounds them. */
export const KEPT_COLORS = 64;

/**
 * What the account is sent of a timeline: its lanes — those the user placed, as many as it keeps
 * — and its colours, which it replaces whole. Nothing placed and nothing coloured gives the
 * timeline back its default, `null`; without a colour, the lanes alone, as before.
 */
export function timelinePreferences(
  lanes: Readonly<Record<string, number>> | undefined,
  colors: Colors,
): TimelinePreferences | null {
  const coloured = Object.keys(colors).length > 0;
  if (lanes === undefined && !coloured) {
    return null;
  }
  const kept = sentLanes(lanes ?? {});
  return coloured ? { lanes: kept, colors: { ...colors } } : { lanes: kept };
}
