// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a user gives to the items of a screen, by the key of each item (US-4300, US-4630):
 * the tasks and the milestones of a timeline (`TimelinePreferences.colors`), the tasks of the task
 * tree and its project (`TaskTreePreferences.colors`). What a screen shows of the colours its
 * account keeps, how a gesture changes them, and the colour a selection shares, whatever the
 * screen; the most the account keeps is the screen's (`bound`), as is what it sends. A computation
 * of presentation, with no directive: a screen and its image both read it.
 */

import { isHexColor } from "@/components/ui/color-tint";

/** The colour of each item, by its key: `#rrggbb`, in lower case. */
export type Colors = Readonly<Record<string, string>>;

/** The colours kept that are a colour of the contract: another value is ignored. */
export function keptColors(kept: Colors | undefined): Record<string, string> {
  return Object.fromEntries(Object.entries(kept ?? {}).filter(([, colour]) => isHexColor(colour)));
}

/**
 * The colours a screen shows: those the account kept for an item it draws, and that are a colour
 * of the contract. A colour kept for an item that no longer is, is ignored.
 */
export function shownColors(
  kept: Colors | undefined,
  drawn: ReadonlySet<string>,
): Record<string, string> {
  return Object.fromEntries(Object.entries(keptColors(kept)).filter(([id]) => drawn.has(id)));
}

/**
 * The colours once some items are given a colour, or the default one (`undefined`), which takes
 * theirs away; `full` when the account would keep more than `bound`, the most it holds for the
 * screen, and nothing is changed.
 */
export function painted(
  colors: Colors,
  ids: readonly string[],
  colour: string | undefined,
  bound: number,
): Record<string, string> | "full" {
  const others = Object.entries(colors).filter(([id]) => colour !== undefined || !ids.includes(id));
  const given = colour === undefined ? [] : ids.map((id): [string, string] => [id, colour]);
  const next = Object.fromEntries([...others, ...given]);
  return Object.keys(next).length > bound ? "full" : next;
}

/** The colour that all of some items share; none when they differ, or when one has none. */
export function sharedColor(colors: Colors, ids: readonly string[]): string | undefined {
  const [first, ...others] = ids.map((id) => colors[id]);
  return others.every((colour) => colour === first) ? first : undefined;
}
