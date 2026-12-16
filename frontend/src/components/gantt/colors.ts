// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a user gives to the tasks and the milestones of a timeline (US-4300, WF-PLA-0140-A):
 * a presentation preference, by timeline and by task (`TimelinePreferences.colors`), kept beside
 * the lanes, which the account replaces whole with them. A computation of presentation, with no
 * directive: the frieze and its image both read it.
 */

import type { components } from "@/api/generated/schema";
import { isHexColor } from "@/components/ui/color-tint";

import { sentLanes } from "./lanes";

/** What the account keeps of a timeline: its lanes and its colours. */
type TimelinePreferences = components["schemas"]["TimelinePreferences"];

/** The colour of each task, by its `lineage_id`: `#rrggbb`, in lower case. */
export type Colors = Readonly<Record<string, string>>;

/** The most tasks of a timeline the account keeps a colour for, as the contract bounds them. */
export const KEPT_COLORS = 64;

/**
 * The colours the frieze shows: those the account kept for a task that is still inscribed, and
 * that are a colour of the contract. A colour kept for a task that no longer is, is ignored.
 */
export function shownColors(
  kept: Colors | undefined,
  inscribed: ReadonlySet<string>,
): Record<string, string> {
  return Object.fromEntries(
    Object.entries(kept ?? {}).filter(([id, colour]) => inscribed.has(id) && isHexColor(colour)),
  );
}

/**
 * The colours once some tasks are given a colour, or the default one (`undefined`), which takes
 * theirs away; `full` when the account would keep more than it holds (`KEPT_COLORS`), and nothing
 * is changed.
 */
export function painted(
  colors: Colors,
  ids: readonly string[],
  colour: string | undefined,
): Record<string, string> | "full" {
  const others = Object.entries(colors).filter(([id]) => colour !== undefined || !ids.includes(id));
  const given = colour === undefined ? [] : ids.map((id): [string, string] => [id, colour]);
  const next = Object.fromEntries([...others, ...given]);
  return Object.keys(next).length > KEPT_COLORS ? "full" : next;
}

/** The colour that all of some tasks share; none when they differ, or when one has none. */
export function sharedColor(colors: Colors, ids: readonly string[]): string | undefined {
  const [first, ...others] = ids.map((id) => colors[id]);
  return others.every((colour) => colour === first) ? first : undefined;
}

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
