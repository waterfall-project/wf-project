// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a grid of a structure reads anew once a gesture is written (US-5740): its nodes alone, or
 * its page whole for one of the reasons below — the closed list the conception of US-5740 arrests
 * (`docs/roadmap/EP-40-lectures-et-performance.md`). A gesture that has the page read whole for
 * another reason, or declares nothing, keeps that reading, and it is written in the log of the
 * server of the front (`noteUnlistedReading`), the user seeing nothing of it: the list grows by a
 * decision, never by a gesture added. No directive: the grids and the server action both read it.
 */

/**
 * A reading of the page whole the list allows.
 *
 * - `compared`: the grid is compared to a base (US-5430), whose marks, values and differences come
 *   with the comparison, not with the nodes.
 * - `stale`: a refusal says the reading gone stale, or the write held back by an update the screen
 *   told: all the page shows may have moved, not the nodes alone. A gesture lost once sent is read
 *   anew likewise, by `useReadAnew` (US-2240), which every screen shares.
 * - `lost`: the nodes read alone were refused or did not come: the page shows them, or says why it
 *   cannot.
 * - `returned`: the grid is found again by the history (`return-reading.ts`), on a page the router
 *   kept from before its writes.
 * - `emptied`: the grid empties, or takes its first row: the offer of the skeleton is a command of
 *   the revision, which the page reads.
 * - `updatedFirst`: the own estimate of a risk in arrears, updated before it is written
 *   (`updatedFirstReading`): its commands and its note change with it.
 * - `otherScreen`: the screen does not carry the reading of its nodes: the remaining to commit, the
 *   work breakdown, the organisation, out of US-5740 as the pane « Détails » is.
 */
export type ListedReading =
  "compared" | "stale" | "lost" | "returned" | "emptied" | "updatedFirst" | "otherScreen";

/**
 * The gestures known to have the page read whole out of the list, by what they are:
 *
 * - `undeclared`: the write says nothing of what it has read anew.
 * - `amendmentInArrears`: an amendment in arrears, updated before it is written
 *   (`updatedFirstReading`): its commands and its note change with it, but the conception names the
 *   own estimate alone.
 * - `submenu`: a choice of the submenus « Chronologies » and « Sous-projet » of a cell, the first
 *   of which may create a timeline, which the page lists.
 * - `undoneStructure`: the start date or the label of a structure undone or redone, which the page
 *   shows out of the grid.
 * - `undoneRisk`: an entry of a risk undone or redone: the answer gives no version of the structure
 *   its provision moved on, which the page reads.
 * - `undoneUnshown`: a change undone or redone on nodes the grid has not shown — a row a filter
 *   hides, the last row deleted before the grid was mounted anew —: the history is that of the
 *   revision, so the change may be of another structure too, whose version is another.
 */
export const UNLISTED_READINGS = [
  "undeclared",
  "amendmentInArrears",
  "submenu",
  "undoneStructure",
  "undoneRisk",
  "undoneUnshown",
] as const;
export type UnlistedReading = (typeof UNLISTED_READINGS)[number];

/** Why a structure updated before it is written has its page read whole, by its nature. */
export type UpdatedFirstReading = "updatedFirst" | "amendmentInArrears";

/** Why the page is read whole. */
export type WholeReading = ListedReading | UnlistedReading;

/** What a gesture has read anew: the nodes of its grid alone, or the page whole, and why. */
export type Rereads = "nodes" | WholeReading;

/** Whether a value — one a request may have sent — names a reading out of the list. */
export function isUnlisted(why: string): why is UnlistedReading {
  return (UNLISTED_READINGS as readonly string[]).includes(why);
}
