// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours a user gives to the task tree of a project (US-4630, WF-PLA-0110-A): a presentation
 * preference, by project and by the lineage of each task (`TaskTreePreferences.colors`), which the
 * revision after a marking keeps; the project under the reserved key `project`. What the tree alone
 * knows of them — the key of its root, the most it keeps, the preference it sends —; the rest is
 * common to the screens that colour (`components/colours/colours.ts`). With no directive.
 */

import type { components } from "@/api/generated/schema";
import type { Colors } from "@/components/colours/colours";

/** What the account keeps of the task tree of a project: its colours. */
type TaskTreePreferences = components["schemas"]["TaskTreePreferences"];

/** The key of the root of the tree, the project, among the colours: reserved by the contract. */
export const PROJECT_KEY = "project";

/** The most tasks of a tree the account keeps a colour for, as the contract bounds them. */
export const TREE_COLORS = 200;

/**
 * What the account is sent of the tree of a project: its colours, which it replaces whole; none
 * gives the tree back its default, `null`.
 */
export function taskTreePreferences(colors: Colors): TaskTreePreferences | null {
  return Object.keys(colors).length === 0 ? null : { colors: { ...colors } };
}
