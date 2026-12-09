// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grids a revision can be compared in (WF-REV-0080, US-2330): the permission to consult a grid
 * is enough to read a comparison in it. The history offers them all in a menu, the marking the
 * first one in a link.
 */
import type { components } from "@/api/generated/schema";
import type { ProjectContext } from "@/navigation/context";
import {
  functionHref,
  functionOf,
  type NavigationFunction,
  readableGroups,
} from "@/navigation/functions";

type PermissionCode = components["schemas"]["PermissionCode"];

/** The grids that compare, in the order of the FBS: the planning, the estimate, the remaining. */
const COMPARING = ["planning", "estimate", "remaining"] as const;

/** A grid the comparison may be read in: its function, its label to translate, and its address. */
export interface ComparisonTarget {
  readonly key: (typeof COMPARING)[number];
  readonly label: NavigationFunction["label"];
  readonly href: string;
}

/**
 * The grids a session may read that compare, each at the address of the revision read with a
 * revision as its base; none when no revision is read, which no grid can be opened in.
 */
export function comparisonTargets(
  context: ProjectContext,
  base: string,
  permissions: readonly PermissionCode[],
): ComparisonTarget[] {
  const readable = new Set(
    readableGroups(permissions).flatMap((group) => group.functions.map((fn) => fn.permission)),
  );
  return COMPARING.filter((permission) => readable.has(permission)).flatMap((permission) => {
    const fn = functionOf(permission);
    const href = functionHref(fn, { ...context, base });
    return href === undefined ? [] : [{ key: permission, label: fn.label, href }];
  });
}
